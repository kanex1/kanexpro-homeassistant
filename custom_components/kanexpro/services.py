"""The kanexpro.* services: routing and presets by name, for the card, automations and voice alike.

- kanexpro.route: show a source on one or more displays (a display's media_player, a KanexPro device = every display it
  has, an area or a label). The source is the box's own name ("Encoder 2"), the spoken one ("Input 2") or "Source 2".
  signals (optional) switches only part of it (video, audio, usb, ir, rs232, cec) where the box has that route. A box
  reached through its controller (an AVO-IP265HD/HDK, 265-4K, SDV-4K or JPEG2000 decoder) has no part-routes of its own:
  it takes its controller's for its decoder number, so its own entity accepts what the controller's decoder entity does
  (Nothing + signals [video] on an AVO-IP265HDK-DEC's own entity, 1.3.2), whether or not the controller is set up in Home Assistant too.
  Each display is switched and then read back; the answer (a service response) is {"displays": {entity_id: {"asked",
  "now", "ok"}}}: ok is False when the box reads back something else, None when the box has no reading for that route.
  Called without asking for the answer, a display that did not switch fails the call. The source may also be the name
  the page shows ("B19 Google TV"); a display is only ever sent a source on its own controller, one video format (1.4.20,
  ): a source on another controller, or an encoder number its controller does not list, is refused in
  words ({"ok": False, "refused": True, "error": ...}) and never sent.
- kanexpro.save_preset / recall_preset / delete_preset: what every display shows (or the targeted ones), saved by name in
  Home Assistant's storage, and replayed with the same read-back (a display already showing it is not sent again). A
  name with no saved preset recalls the box's own preset of that name ("Preset 2") on the targeted device.
- kanexpro.screen_power (Row B): the screen itself on / to standby (the output's CEC screen power),
  never the picture; displays with no screen power of their own are left out (none at all: refused). The answer per
  display is {"asked", "now", "ok"}; the boxes read no screen state back, so ok is None.
- kanexpro.rename_preset: a saved preset under a new name (same displays, same sources); save_preset same_displays: true
  saves over a preset keeping only the displays it already holds (the page's Update).
- websocket kanexpro/presets: the saved presets, for the card.
- websocket kanexpro/picks, kanexpro/picks/set: each display's quick picks (picks.py, parity R5a).
- kanexpro.rename (and websocket kanexpro/rename, the page's pencil): a box, a source or a display renamed;
  written into the box where it keeps its own name, read back, and set as Home Assistant's name
  (rename.py). Target one entity or one device; source / display pick that one on a controller ("Encoder 2", 2).
"""
from __future__ import annotations

import inspect
import re
from typing import Any, Dict, List, Optional, Tuple

import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, ServiceCall, ServiceResponse, SupportsResponse, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError, Unauthorized, UnknownUser
from homeassistant.helpers import config_validation as cv, entity_registry as er
try:
    from homeassistant.helpers.target import TargetSelection as _TargetSelection
    from homeassistant.helpers.target import async_extract_referenced_entity_ids as _extract_referenced
except ImportError:
    _TargetSelection = None
    from homeassistant.helpers.service import async_extract_referenced_entity_ids as _extract_referenced
from homeassistant.helpers.service import async_register_admin_service
from homeassistant.auth.permissions.const import POLICY_CONTROL
from homeassistant.helpers.storage import Store

from . import picks as pk
from . import rename as rn
from . import room as rm
from .const import DOMAIN
from .core import Box, load_profile
from .keep import async_kept_only
from .media_player import spoken_sources, zones_for
from .view import BREAKAWAY_OPS, controller_of, decoder_number, endpoint_of, is_controller, listed_encoders, other_generation, video_format

SIGNALS = {"video": "video", "audio": "audio", "usb": "usb", "ir": "ir", "rs232": "rs232", "serial": "rs232", "cec": "cec"}
WS_PRESETS = "kanexpro/presets"
_STORE = DOMAIN + "_presets_store"
_CONTROLLERS: Dict[str, Box] = {}

ROUTE_SCHEMA = cv.make_entity_service_schema({
    vol.Required("source"): cv.string,
    vol.Optional("signals"): vol.All(cv.ensure_list, [vol.In(sorted(SIGNALS))]),
})
SAVE_SCHEMA = vol.Schema({**cv.ENTITY_SERVICE_FIELDS, vol.Required("name"): vol.All(cv.string, vol.Length(min=1, max=40)),
                          vol.Optional("same_displays", default=False): cv.boolean})
RECALL_SCHEMA = vol.Schema({**cv.ENTITY_SERVICE_FIELDS, vol.Required("name"): cv.string})
DELETE_SCHEMA = vol.Schema({vol.Required("name"): cv.string})
RENAME_PRESET_SCHEMA = vol.Schema({vol.Required("name"): cv.string, vol.Required("new_name"): vol.All(cv.string, vol.Length(min=1, max=40))})
SCREEN_SCHEMA = cv.make_entity_service_schema({vol.Required("state"): vol.In(["on", "off"])})
RENAME_SCHEMA = vol.Schema({**cv.ENTITY_SERVICE_FIELDS, vol.Required("name"): vol.Any(None, cv.string),
                            vol.Optional("source"): vol.Any(cv.positive_int, cv.string),
                            vol.Optional("display"): vol.Any(cv.positive_int, cv.string)})
WS_RENAME = "kanexpro/rename"
WS_ROOM = "kanexpro/room"


def controller_model(profile: Dict[str, Any]) -> Optional[str]:
    """The controller a box is reached through ("Through the AVO-IPCTL-265HD: its IP address ..."), else None."""
    if not profile["wire"].get("box"):
        return None
    m = re.match(r"Through the (\S+?):", profile["wire"].get("via") or "")
    return m.group(1) if m else None


def breakaway_of(box: Any, sig: str, n: int) -> Optional[Dict[str, Any]]:
    """Decoder n's route of one signal among a box's controls (its breakaway), if it has one."""
    tail = "_%s_out%d" % (SIGNALS[sig], int(n))
    for c in box.ctls():
        if c.get("op") in BREAKAWAY_OPS and c["name"].endswith(tail):
            return c
    return None


async def controller_box(hass: HomeAssistant, model: str) -> Optional[Box]:
    """The controller's profile as a Box (read once, off the event loop); None if this build has no such profile."""
    if model not in _CONTROLLERS:
        try:
            _CONTROLLERS[model] = Box(await hass.async_add_executor_job(load_profile, model))
        except (OSError, ValueError, KeyError):
            try:
                _CONTROLLERS[model] = Box(await async_kept_only(hass, model))
            except KeyError:
                return None
    return _CONTROLLERS[model]


class Display:
    """One zone of one loaded box, as a service finds it."""

    def __init__(self, entity_id: str, uid: str, coord: Any, zone: Dict[str, Any], parts: Dict[str, Any]):
        self.entity_id, self.uid, self.coord, self.zone, self.parts = entity_id, uid, coord, zone, parts
        self.src = parts.get("source") if isinstance(parts.get("source"), dict) and "name" in parts["source"] else None
        self.via: Optional[Box] = None

    def choice(self, said: str, ctl: Optional[Dict[str, Any]] = None) -> Optional[str]:
        """The box's own choice for what was said, or None."""
        choices = [str(c) for c in ((ctl or self.src) or {}).get("choices") or []]
        s = said.strip()
        low = {c.lower(): c for c in choices}
        if s.lower() in low:
            return low[s.lower()]
        spoken = {k.lower(): v for k, v in spoken_sources(choices).items()}
        k = re.sub(r"\s+", " ", re.sub(r"(?i)^(input|source)\s*(\d+)$", r"\1 \2", s)).lower()
        if k in spoken:
            return spoken[k]
        m = re.fullmatch(r"(?i)source\s*(\d+)", s)
        if m and ("encoder %s" % m.group(1)) in low:
            return low["encoder %s" % m.group(1)]
        return None

    def signal_ctl(self, sig: str) -> Optional[Dict[str, Any]]:
        """The decoder's route of one signal (its breakaway control), if the box has one."""
        part = self.signal_part(sig)
        return part[0] if part else None

    def signal_part(self, sig: str) -> Optional[Tuple[Dict[str, Any], Optional[Box]]]:
        """(control, None) for the box's own route of one signal; (control, controller) for a box reached through a
        controller, whose part-routes are the controller's for its decoder number; None if neither has one."""
        end = endpoint_of(self.coord.box.p, self.src) if self.src else None
        n = end[1] if end else (self.src or {}).get("fixed", {}).get("out")
        own = breakaway_of(self.coord.box, sig, n) if n is not None else None
        if own:
            return own, None
        boxn = getattr(self.coord.box, "boxn", None)
        if self.via is not None and boxn and int(boxn) >= 1:
            c = breakaway_of(self.via, sig, int(boxn))
            if c:
                return c, self.via
        return None

    def now(self, ctl: Dict[str, Any]) -> Any:
        r = self.coord.box.reading(ctl)
        return None if r is None else str(r)

    async def put(self, ctl: Dict[str, Any], choice: str, skip_if_same: bool = False, via: Optional[Box] = None) -> Dict[str, Any]:
        if via is not None:
            try:
                await self.coord.async_set_via(via, ctl, choice)
            except HomeAssistantError as err:
                return {"asked": choice, "now": None, "ok": False, "error": str(err)}
            return {"asked": choice, "now": None, "ok": None}
        if skip_if_same and self.now(ctl) == choice:
            return {"asked": choice, "now": choice, "ok": True}
        try:
            await self.coord.async_set(ctl, choice)
        except HomeAssistantError as err:
            return {"asked": choice, "now": self.now(ctl), "ok": False, "error": str(err)}
        now = self.now(ctl)
        return {"asked": choice, "now": now, "ok": None if now is None else now == choice}


def where_of(d: "Display") -> Tuple[str, Optional[str]]:
    """(controller address, controller model) a display is on; for a box not on a controller, (its address, None)."""
    p = d.coord.box.p
    return str(getattr(d.coord, "host", "") or "").strip().lower(), (p["model"] if is_controller(p) else controller_model(p))


def named_sources(hass: HomeAssistant) -> List[Dict[str, Any]]:
    """Every source by the name the page shows (a person's, or an encoder's own entry's: "B19 Google TV"), with its name
    on its box ("Encoder 1"), the controller it is on (address, model) and its format (1.4.20, )."""
    from .panel import boxes as page_boxes
    out: List[Dict[str, Any]] = []
    for b in page_boxes(hass):
        if b.get("parent"):
            continue
        ctl = b["model"] if b.get("kind") == "controller" else controller_of(b["model"])
        for s in b.get("sources") or []:
            for said in {s.get("label"), s["name"] if not re.fullmatch(r"(?i)(encoder|input|source) \d+", s["name"]) else None} - {None}:
                out.append({"said": said.strip().lower(), "show": said, "name": s["name"], "host": str(b.get("host") or "").strip().lower(),
                            "ctl": ctl, "format": video_format(b["model"]), "box": b.get("title") or b["model"]})
    return out


def _display_name(hass: HomeAssistant, d: "Display") -> str:
    st = hass.states.get(d.entity_id)
    return st.name if st is not None and st.name else d.entity_id


def cross_format(hass: HomeAssistant, src: Dict[str, Any], d: "Display") -> str:
    """Why a display cannot show a source of another controller: each one's format and controller, in words."""
    host, ctl = where_of(d)
    fmt = video_format(ctl or d.coord.box.p["model"])
    art = "an" if str(src.get("format") or "").startswith("H.") else "a"
    there = "%s %s source on the %s" % (art, src["format"], src["ctl"]) if src.get("format") else "a source on %s" % src["box"]
    here = "the %s %s at %s" % (fmt, ctl, host) if fmt and ctl else "%s" % d.coord.box.p["model"]
    return ("%s is %s; %s is on %s. A display shows only sources on its own controller (one video format), so it was "
            "not sent." % (src["show"], there, _display_name(hass, d), here))


def unpaired(hass: HomeAssistant, d: "Display", choice: str) -> Optional[str]:
    """Why an encoder number the display's controller does not list now, or lists as the other JPEG 2000 generation,
    cannot be shown (None: it can)."""
    m = re.fullmatch(r"Encoder (\d+)", choice or "")
    now = listed_encoders(d.coord.box)
    gen = other_generation(d.coord.box, int(m.group(1)), decoder_number(d.coord.box, d.src)) if m and now and d.src else None
    if gen:
        return "%s works with Gen %d displays only, and %s is Gen %d, so it was not sent." % (choice, gen[0], _display_name(hass, d), gen[1])
    if not m or now is None or int(m.group(1)) in now:
        return None
    host, ctl = where_of(d)
    has = ", ".join("Encoder %d" % n for n in sorted(now)) or "no encoder"
    return "%s is not paired with the %s at %s (it lists %s), so %s was not sent." % (choice, ctl or "controller", host, has, _display_name(hass, d))


def output_key(d: "Display") -> Tuple[Any, ...]:
    """The physical output a display drives: (controller address, port, 'dec', n) for a controller's decoder n, whether
    the entity is the controller's own zone or the decoder's own entry reached through it (a decoder added through its
    controller and the controller's Decoder n are both DEC n); a box's own output otherwise."""
    where = (str(getattr(d.coord, "host", "") or "").strip().lower(), getattr(getattr(d.coord, "link", None), "port", None))
    box = d.coord.box
    end = endpoint_of(box.p, d.src) if d.src else None
    if end and end[0] == "dec":
        return where + ("dec", int(end[1]))
    boxn = getattr(box, "boxn", None)
    if boxn is not None and controller_model(box.p) and str(boxn).isdigit() and int(boxn) >= 1:
        return where + ("dec", int(boxn))
    return where + ("zone", d.uid)


def by_output(ds: List["Display"]) -> List[List["Display"]]:
    """The displays grouped by the physical output they drive, in their steady order; in each group the one whose
    command is sent first: the controller's own decoder entity (it reads every decoder back in one GET STATUS), else the
    first by entity id."""
    groups: Dict[Tuple[Any, ...], List[Display]] = {}
    for d in ds:
        groups.setdefault(output_key(d), []).append(d)
    out = []
    for g in groups.values():
        own = [d for d in g if endpoint_of(d.coord.box.p, d.src or {})]
        out.append(own[:1] + [d for d in g if d not in own[:1]])
    return out


async def same_output(lead: "Display", rest: List["Display"], asked: Dict[str, str], r: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    """The other entities of one physical output after its one command: each read again (no second command is sent)
    and answered by its own reading against what it was asked (asked: entity id -> its own name for the source); ok as
    the sent one when it has no reading."""
    res: Dict[str, Dict[str, Any]] = {}
    for d in rest:
        key = (d.src or {}).get("key")
        await d.coord.async_reread([key] if key else None)
        now = d.now(d.src) if d.src else None
        want = asked.get(d.entity_id, r.get("asked"))
        ok = r.get("ok") if now is None or r.get("ok") is False else now == want
        res[d.entity_id] = {"asked": want, "now": now, "ok": ok, "same_output_as": lead.entity_id}
    return res


def reread_others(hass: HomeAssistant, sent: List["Display"], done: set) -> None:
    """After a route: every other entity of the same physical output read again, picked or not, so none of them keeps
    showing the old source until its next poll. Not waited for: the answer goes out as soon as the display that was
    switched has read back (these reads take 1 to 3 s more on a controller). A preset saved or recalled meanwhile is safe:
    save reads a pair that disagrees again, and recall skips a display only when every entity of it reads the source."""
    keys = {output_key(d) for d in sent}
    for d in _every(hass):
        if d.entity_id not in done and output_key(d) in keys:
            key = (d.src or {}).get("key")
            d.coord.config_entry.async_create_task(hass, d.coord.async_reread([key] if key else None), "kanexpro re-read")


def displays_of(hass: HomeAssistant, entity_ids) -> List[Display]:
    """The KanexPro displays among these entities (media_player zones of loaded boxes), in a steady order."""
    reg = er.async_get(hass)
    out: List[Display] = []
    cache: Dict[str, List[Tuple[str, Dict[str, Any], Dict[str, Any]]]] = {}
    for eid in sorted(entity_ids):
        ent = reg.async_get(eid)
        if not ent or ent.platform != DOMAIN or ent.domain != "media_player" or not ent.config_entry_id:
            continue
        entry = hass.config_entries.async_get_entry(ent.config_entry_id)
        coord = getattr(entry, "runtime_data", None) if entry else None
        if coord is None:
            continue
        uid = entry.unique_id or entry.entry_id
        if entry.entry_id not in cache:
            cache[entry.entry_id] = [("%s-%s" % (uid, z["name"]), z, parts) for z, parts in zones_for(entry)]
        for zid, z, parts in cache[entry.entry_id]:
            if zid == ent.unique_id:
                out.append(Display(eid, zid, coord, z, parts))
    return out


def referenced_entity_ids(hass: HomeAssistant, call: ServiceCall) -> List[str]:
    """Every entity a call's target names, directly or through a device, area, floor or label, on old and new Home Assistant alike."""
    ref = _extract_referenced(hass, _TargetSelection(call.data) if _TargetSelection else call)
    return sorted(ref.referenced | ref.indirectly_referenced)


def _targets(hass: HomeAssistant, call: ServiceCall) -> List[Display]:
    return displays_of(hass, referenced_entity_ids(hass, call))


def _every(hass: HomeAssistant) -> List[Display]:
    reg = er.async_get(hass)
    return displays_of(hass, [e.entity_id for e in reg.entities.values() if e.platform == DOMAIN and e.domain == "media_player"])


def _targeted(call: ServiceCall) -> bool:
    return any(call.data.get(k) for k in ("entity_id", "device_id", "area_id", "floor_id", "label_id"))


def _answer(call: ServiceCall, res: Dict[str, Dict[str, Any]]) -> ServiceResponse:
    if call.return_response:
        return {"displays": res}
    bad = [e for e, r in res.items() if r.get("ok") is False]
    if bad:
        raise HomeAssistantError("Did not switch: %s" % ", ".join("%s (%s)" % (e, res[e]["error"] if res[e].get("refused") else "still %s" % res[e].get("now")) for e in bad))
    return None


async def async_setup_services(hass: HomeAssistant) -> None:
    if hass.services.has_service(DOMAIN, "route"):
        return
    store: Store = Store(hass, 1, "%s.presets" % DOMAIN)
    data = await store.async_load() or {"presets": {}}
    hass.data[_STORE] = (store, data)

    def find(name: str) -> Optional[str]:
        return next((k for k in data["presets"] if k.lower() == name.strip().lower()), None)

    async def route(call: ServiceCall) -> ServiceResponse:
        ds = [d for d in _targets(hass, call) if d.src]
        if not ds:
            raise ServiceValidationError("No KanexPro display in what was picked")
        said, sigs = call.data["source"], call.data.get("signals") or []
        plan: List[Tuple[Display, List[Tuple[Dict[str, Any], Optional[Box]]], str]] = []
        refused: Dict[str, str] = {}
        named: Optional[List[Dict[str, Any]]] = None
        for d in ds:
            model = controller_model(d.coord.box.p) if sigs else None
            if model:
                d.via = await controller_box(hass, model)
            parts = [d.signal_part(s) for s in sigs] if sigs else [(d.src, None)]
            parts = [p for p in parts if p]
            ch = d.choice(said, parts[0][0]) if parts else None
            if ch is None and parts:
                named = named_sources(hass) if named is None else named
                hits = [x for x in named if x["said"] == said.strip().lower()]
                same = [x for x in hits if (x["host"], x["ctl"]) == where_of(d)]
                if same:
                    ch = d.choice(same[0]["name"], parts[0][0])
                elif hits:
                    refused[d.entity_id] = cross_format(hass, hits[0], d)
            why = unpaired(hass, d, ch) if ch is not None else None
            if why:
                refused[d.entity_id], ch = why, None
            if ch is not None:
                plan.append((d, parts, ch))
        if not plan:
            if refused:
                raise ServiceValidationError(" ".join(dict.fromkeys(refused.values())))
            raise ServiceValidationError("No display picked can show %s" % said)
        res: Dict[str, Dict[str, Any]] = {e: {"asked": said, "now": None, "ok": False, "error": w, "refused": True} for e, w in refused.items()}
        planned = {d.entity_id: (parts, ch) for d, parts, ch in plan}
        for group in by_output([d for d, _, _ in plan]):
            lead = group[0]
            parts, ch = planned[lead.entity_id]
            r: Dict[str, Any] = {}
            for c, via in parts:
                r = await lead.put(c, ch, via=via)
                if r.get("ok") is False:
                    break
            res[lead.entity_id] = r
            res.update(await same_output(lead, [d for d in group[1:] if not sigs], {d.entity_id: planned[d.entity_id][1] for d in group}, r))
            for d in group[1:]:
                if sigs:
                    res[d.entity_id] = dict(r, same_output_as=lead.entity_id)
        if not sigs:
            reread_others(hass, [d for d, _, _ in plan], set(res))
        return _answer(call, res)

    async def save(call: ServiceCall) -> None:
        ds = [d for d in (_targets(hass, call) if _targeted(call) else _every(hass)) if d.src]
        held = data["presets"].get(find(call.data["name"]) or "") if call.data.get("same_displays") else None
        if held:
            ds = [d for d in ds if d.uid in held]
        for group in by_output(ds):
            if len({d.now(d.src) for d in group}) > 1:
                for d in group:
                    key = (d.src or {}).get("key")
                    await d.coord.async_reread([key] if key else None)
        snap = {d.uid: d.now(d.src) for d in ds if d.now(d.src) is not None}
        if not snap:
            raise ServiceValidationError("No KanexPro display to save")
        name = call.data["name"].strip()
        data["presets"].pop(find(name) or name, None)
        data["presets"][name] = snap
        await store.async_save(data)

    async def recall(call: ServiceCall) -> ServiceResponse:
        key = find(call.data["name"])
        if key is None:
            return await _box_preset(hass, call)
        snap = data["presets"][key]
        res: Dict[str, Dict[str, Any]] = {}
        for group in by_output([d for d in _every(hass) if d.uid in snap and d.src]):
            lead = group[0]
            want = snap[lead.uid]
            why = unpaired(hass, lead, want)
            if why:
                now = lead.now(lead.src)
                why = "Preset %s: %s%s Save the preset again to update it." % (key, why, " It stays on %s." % now if now else "")
                for d in group:
                    res[d.entity_id] = {"asked": snap[d.uid], "now": d.now(d.src), "ok": False, "error": why, "refused": True}
                continue
            if all(d.now(d.src) == want for d in group):
                r = {"asked": want, "now": want, "ok": True}
            else:
                r = await lead.put(lead.src, want)
            res[lead.entity_id] = r
            res.update(await same_output(lead, group[1:], {d.entity_id: snap[d.uid] for d in group}, r))
        reread_others(hass, [d for d in _every(hass) if d.entity_id in res and not res[d.entity_id].get("refused")], set(res))
        return _answer(call, res)

    async def rename_preset(call: ServiceCall) -> None:
        key = find(call.data["name"])
        if key is None:
            raise ServiceValidationError("No preset called %s" % call.data["name"])
        new = call.data["new_name"].strip()
        other = find(new)
        if not new or (other is not None and other != key):
            raise ServiceValidationError("There is already a preset called %s" % (other or new))
        snap = data["presets"].pop(key)
        data["presets"][new] = snap
        await store.async_save(data)

    async def delete(call: ServiceCall) -> None:
        key = find(call.data["name"])
        if key is None:
            raise ServiceValidationError("No preset called %s" % call.data["name"])
        del data["presets"][key]
        await store.async_save(data)

    hass.services.async_register(DOMAIN, "route", route, ROUTE_SCHEMA, supports_response=SupportsResponse.OPTIONAL)
    hass.services.async_register(DOMAIN, "save_preset", save, SAVE_SCHEMA)
    hass.services.async_register(DOMAIN, "recall_preset", recall, RECALL_SCHEMA, supports_response=SupportsResponse.OPTIONAL)
    hass.services.async_register(DOMAIN, "delete_preset", delete, DELETE_SCHEMA)
    hass.services.async_register(DOMAIN, "rename_preset", rename_preset, RENAME_PRESET_SCHEMA)

    async def screen(call: ServiceCall) -> ServiceResponse:
        ds = [d for d in _targets(hass, call) if d.parts.get("tv")]
        if not ds:
            raise ServiceValidationError("No KanexPro display picked has its own screen power")
        on = call.data["state"] == "on"
        res: Dict[str, Dict[str, Any]] = {}
        for d in ds:
            tv = d.parts["tv"]
            try:
                if "pair" in tv:
                    await d.coord.async_set(tv["pair"][0 if on else 1], None)
                    now = None
                else:
                    sw = er.async_get(hass).async_get_entity_id("switch", DOMAIN, "%s-%s" % (d.uid[: -len(d.zone["name"]) - 1], tv["name"]))
                    if sw and hass.states.get(sw) is not None:
                        await hass.services.async_call("switch", "turn_on" if on else "turn_off", {"entity_id": sw}, blocking=True)
                    else:
                        await d.coord.async_set(tv, on)
                    r = d.coord.box.reading(tv) if tv.get("key") else None
                    now = None if r is None else ("on" if r else "off")
            except HomeAssistantError as err:
                res[d.entity_id] = {"asked": call.data["state"], "now": None, "ok": False, "error": str(err)}
                continue
            res[d.entity_id] = {"asked": call.data["state"], "now": now, "ok": None if now is None else now == call.data["state"]}
        return _answer(call, res)

    hass.services.async_register(DOMAIN, "screen_power", screen, SCREEN_SCHEMA, supports_response=SupportsResponse.OPTIONAL)

    async def rename_call(call: ServiceCall) -> ServiceResponse:
        t = rn.find_target(hass, list(call.data.get("entity_id") or []), list(call.data.get("device_id") or []),
                           call.data.get("source"), call.data.get("display"))
        r = await rn.rename(hass, t, call.data.get("name") or "")
        if not call.return_response and r["ok"] is False:
            raise HomeAssistantError("Not renamed: the box %s" % ((r["box"] or {}).get("error") or "reads back %s" % (r["box"] or {}).get("now")))
        return r if call.return_response else None

    _register_admin(hass, "rename", rename_call, RENAME_SCHEMA, SupportsResponse.OPTIONAL)
    websocket_api.async_register_command(hass, ws_presets)
    websocket_api.async_register_command(hass, ws_rename)
    websocket_api.async_register_command(hass, ws_room)
    pk.async_register(hass)


def _register_admin(hass: HomeAssistant, name: str, func: Any, schema: Any, supports: Any) -> None:
    """An administrator-only service. Home Assistant 2025.8+ takes supports_response in async_register_admin_service;
    before that (hacs.json's minimum is older) the same check is made here: a call by a user who is not an
    administrator is refused with Unauthorized, as async_register_admin_service does."""
    if "supports_response" in inspect.signature(async_register_admin_service).parameters:
        async_register_admin_service(hass, DOMAIN, name, func, schema, supports_response=supports)
        return

    async def admin_only(call: ServiceCall) -> Any:
        if call.context.user_id:
            user = await hass.auth.async_get_user(call.context.user_id)
            if user is None:
                raise UnknownUser(context=call.context, permission=POLICY_CONTROL, user_id=call.context.user_id)
            if not user.is_admin:
                raise Unauthorized(context=call.context)
        return await func(call)

    hass.services.async_register(DOMAIN, name, admin_only, schema, supports_response=supports)


def _box_buttons(hass: HomeAssistant, call: ServiceCall) -> List[str]:
    """The buttons of every targeted box: the targeted entities, and every entity of the devices targeted or of the
    entities targeted. Home Assistant's own target expansion leaves out config entities (a box's preset buttons are
    under Configuration), so a device or a display as the target would find none of them."""
    reg = er.async_get(hass)
    ids = referenced_entity_ids(hass, call)
    devs = set(cv.ensure_list(call.data.get("device_id") or []))
    devs |= {e.device_id for e in (reg.async_get(i) for i in ids) if e and e.device_id}
    out = list(ids)
    for d in sorted(devs):
        out += [e.entity_id for e in er.async_entries_for_device(reg, d) if e.entity_id not in out]
    return out


async def _box_preset(hass: HomeAssistant, call: ServiceCall) -> ServiceResponse:
    """No saved preset of that name: the targeted box's own preset button of that name ("Preset 2")."""
    name = call.data["name"].strip().lower()
    if not _targeted(call):
        raise ServiceValidationError("No preset called %s" % call.data["name"])
    reg = er.async_get(hass)
    num = re.fullmatch(r"(?:matrix\s+)?presets?\s*(\d+)", name)
    have: Dict[str, List[int]] = {}
    for eid in _box_buttons(hass, call):
        ent = reg.async_get(eid)
        st = hass.states.get(eid)
        if ent and ent.platform == DOMAIN and ent.domain == "button" and st is not None:
            nm = str(st.attributes.get("friendly_name") or "").lower()
            own = re.search(r"-(?:matrix_)?preset_(\d+)$", ent.unique_id or "") if num else None
            entry = hass.config_entries.async_get_entry(ent.config_entry_id) if own and ent.config_entry_id else None
            if own and entry is not None:
                have.setdefault(str(entry.data.get("model") or entry.title), []).append(int(own.group(1)))
            by_num = bool(num) and re.search(r"-(?:matrix_)?preset_%s$" % num.group(1), ent.unique_id or "") is not None
            if by_num or nm.endswith(name):
                await hass.services.async_call("button", "press", {"entity_id": eid}, blocking=True)
                return {"displays": {}} if call.return_response else None
    if have:
        raise ServiceValidationError("No preset called %s: %s" % (call.data["name"], ", ".join(
            "%s has presets %d to %d" % (m, min(n), max(n)) for m, n in sorted(have.items()))))
    raise ServiceValidationError("No preset called %s" % call.data["name"])


@websocket_api.websocket_command({vol.Required("type"): WS_PRESETS})
@callback
def ws_presets(hass: HomeAssistant, connection: Any, msg: Dict[str, Any]) -> None:
    _, data = hass.data.get(_STORE) or (None, {"presets": {}})
    out = [{"name": k, "displays": len(v)} for k, v in sorted(data["presets"].items(), key=lambda kv: kv[0].lower())]
    connection.send_result(msg["id"], {"presets": out})


@websocket_api.websocket_command({vol.Required("type"): WS_RENAME, vol.Optional("entry_id"): str, vol.Optional("entity_id"): str,
                                  vol.Optional("what", default="box"): vol.In(["box", "display", "source"]),
                                  vol.Optional("n"): vol.Any(None, int), vol.Required("name"): vol.Any(None, str)})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_rename(hass: HomeAssistant, connection: Any, msg: Dict[str, Any]) -> None:
    """The page's rename: one box, or display / source n of a controller, by its entry; or one entity (a matrix's output)."""
    entry = hass.config_entries.async_get_entry(msg["entry_id"]) if msg.get("entry_id") else None
    if not msg.get("entity_id") and (entry is None or entry.domain != DOMAIN or getattr(entry, "runtime_data", None) is None):
        connection.send_error(msg["id"], "not_found", "No such KanexPro box")
        return
    try:
        t = (rn.find_target(hass, [msg["entity_id"]], [], None, None) if msg.get("entity_id")
             else rn.find(hass, entry, msg["what"], msg.get("n")))
        r = await rn.rename(hass, t, msg.get("name") or "")
    except (ServiceValidationError, HomeAssistantError) as err:
        connection.send_error(msg["id"], "not_renamed", str(err))
        return
    connection.send_result(msg["id"], r)


@websocket_api.websocket_command({vol.Required("type"): WS_ROOM, vol.Optional("entry_id"): str, vol.Optional("entity_id"): str,
                                  vol.Optional("what", default="box"): vol.In(["box", "display"]),
                                  vol.Optional("n"): vol.Any(None, int), vol.Required("room"): vol.Any(None, str)})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_room(hass: HomeAssistant, connection: Any, msg: Dict[str, Any]) -> None:
    """The page's room picker: the same display the rename box names (room.py); an empty room takes it out of its room."""
    entry = hass.config_entries.async_get_entry(msg["entry_id"]) if msg.get("entry_id") else None
    if not msg.get("entity_id") and (entry is None or entry.domain != DOMAIN or getattr(entry, "runtime_data", None) is None):
        connection.send_error(msg["id"], "not_found", "No such KanexPro box")
        return
    try:
        t = (rn.find_target(hass, [msg["entity_id"]], [], None, None) if msg.get("entity_id")
             else rn.find(hass, entry, msg["what"], msg.get("n")))
        r = await rm.set_room(hass, t, msg.get("room") or "")
    except (ServiceValidationError, HomeAssistantError) as err:
        connection.send_error(msg["id"], "not_moved", str(err))
        return
    connection.send_result(msg["id"], r)
