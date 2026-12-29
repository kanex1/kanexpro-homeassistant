"""The KanexPro card and dashboard, shipped inside the integration.

- www/kanexpro-card.js is served at /kanexpro_files/ and loaded on every Home Assistant page, so the card
  (type: custom:kanexpro-card) is in the dashboard editor's card list with no other download;
- a "KanexPro" dashboard in the sidebar (one tab per area, every KanexPro box on it as its card), added when the first
  KanexPro box is set up;
- the websocket command kanexpro/boxes: each loaded box's Sources, Displays, Walls and Presets with their entity ids,
  which is all the card reads besides the entities' own states; and for the dashboard's filters  each
  box's group and room, and the encoders and decoders added through a controller, listed on it;
- the sidebar dashboard is laid out as one page of displays and sources, by room. So each
  display and source carries the name a person gave it in Home Assistant (the entity's or its box's own name; else
  "Display N" / "Source N" for a controller's Decoder N / Encoder N), a display its Home Assistant area, and a source the
  remote and picture entities linked to it in the box's options (Configure);
- a source's live picture : the picture linked in Configure, else the encoder's own preview camera
  (camera.py) when it is set up on its own address; an AV-over-IP source with neither says why in "nopic" (behind its
  controller: Home Assistant cannot reach the controller's video network);
- "found": the KanexPro boxes waiting under Discovered (not added yet), named on the Boxes tab (1.4.19);
- each box's video format (1.4.20, H.265 1080p, H.265 4K, JPEG 2000, SDVoE, by its model's controller;
  None for a box that is not AV over IP), so the page groups sources and displays by format;
- two sidebar pages (1.4.24, AV-over-IP routing apart from the other boxes):
  "KanexPro AVOIP" (/kanexpro-avoip: routing, sources, displays and how each AV-over-IP box is doing) and "KanexPro"
  (/kanexpro: every other box). Each is in the sidebar only while a box of its kind is set up; both addresses always
  answer (a saved link to the page with nothing on it explains, /kanexpro opens AVOIP on a site with only AV over IP).
  One integration: the domain, entity ids, services and dashboard cards do not change. kanexpro/boxes also returns
  "down" (entries Home Assistant is retrying: a box not answering at start has no entities, and the page said "all
  answering" without it) and "pages" (which of the two pages has boxes, and whether KanexPro Patrol is set up).
"""
from __future__ import annotations

import logging
import os
import re
from typing import Any, Dict, List, Optional

import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import area_registry as ar, device_registry as dr, entity_registry as er

from homeassistant.const import CONF_HOST

from .const import CONF_BOX, CONF_MODEL, DOMAIN, PLATFORMS, entry_role
from .media_player import zones_for
from .preview import CONF_WEB_PASSWORD, CONF_WEB_USER, CTL_PREVIEW, ctl_encoders, NO_PIC_BOX, NO_PIC_CONTROLLER, NO_PIC_LOGIN, PREVIEW, can_capture
from .stream import SECRET_OPTIONS, STREAM_PREVIEW
from .rename import own_names
from .view import FORMAT_ORDER, is_controller, layout, video_format

_LOGGER = logging.getLogger(__name__)
URL_BASE = "/kanexpro_files"
URL_BRAND = "/kanexpro_brand"
CARD = "kanexpro-card.js"
REMOTE_KIND = {"apple_tv": "appletv", "roku": "roku", "androidtv_remote": "firetv", "androidtv": "firetv", "firetv": "firetv"}
LINK_REMOTE, LINK_PICTURE = "remote_%d", "picture_%d"
PANEL_URL = "kanexpro"
PANEL_AVOIP = "kanexpro-avoip"
PATROL_DOMAIN = "kanexpro_patrol"
WS_BOXES = "kanexpro/boxes"
_DONE = DOMAIN + "_frontend"


async def async_setup_frontend(hass: HomeAssistant, version: str) -> None:
    """Once per Home Assistant start: the websocket command always; the card's file and the sidebar dashboard when
    Home Assistant serves its web frontend."""
    if hass.data.get(_DONE):
        return
    hass.data[_DONE] = True
    websocket_api.async_register_command(hass, ws_boxes)
    if getattr(hass, "http", None) is None or "frontend" not in hass.config.components:
        return
    try:
        from homeassistant.components import frontend
        from homeassistant.components.http import StaticPathConfig
        here = os.path.dirname(__file__)
        await hass.http.async_register_static_paths([StaticPathConfig(URL_BASE, os.path.join(here, "www"), False),
                                                     StaticPathConfig(URL_BRAND, os.path.join(here, "brand"), True)])
        url = "%s/%s?v=%s" % (URL_BASE, CARD, version)
        frontend.add_extra_js_url(hass, url)
        hass.data[_URL] = url
        sync_panels(hass)
    except Exception as err:
        _LOGGER.warning("KanexPro card not added to the frontend: %s", err)


_URL = DOMAIN + "_frontend_url"
_PANELS = DOMAIN + "_panels"


def is_av(model: Any) -> bool:
    """An AV-over-IP box (a controller, an encoder or a decoder), by its model: these are on the KanexPro AVOIP page."""
    m = str(model or "").upper()
    return bool(video_format(m)) or m.startswith("AVO-")


def pages(hass: HomeAssistant, without: Optional[str] = None) -> Dict[str, bool]:
    """Which of the two pages has a box: every entry counts, loaded or not (a controller that is not answering is
    still an AV-over-IP box of this site). without: an entry being removed."""
    models = [e.data.get(CONF_MODEL) for e in hass.config_entries.async_entries(DOMAIN) if e.entry_id != without and not e.disabled_by]
    return {"av": any(is_av(m) for m in models), "lan": any(not is_av(m) for m in models)}


@callback
def sync_panels(hass: HomeAssistant, without: Optional[str] = None) -> None:
    """The two sidebar pages, each with its sidebar item only while a box of its kind is set up. Called at each entry's
    setup and removal; a change of what is shown registers the panel again (update)."""
    url = hass.data.get(_URL)
    if not url:
        return
    from homeassistant.components import frontend
    has = pages(hass, without)
    want = (has["av"], has["lan"])
    if hass.data.get(_PANELS) == want:
        return
    first = _PANELS not in hass.data
    hass.data[_PANELS] = want
    for path, title, icon, page, on in ((PANEL_AVOIP, "KanexPro AVOIP", "mdi:television-guide", "avoip", has["av"]),
                                        (PANEL_URL, "KanexPro", "mdi:tune-variant", "lan", has["lan"])):
        frontend.async_register_built_in_panel(
            hass, component_name="custom", sidebar_title=title if on else None, sidebar_icon=icon if on else None,
            frontend_url_path=path, require_admin=False, update=not first,
            config={"page": page, "_panel_custom": {"name": "kanexpro-panel", "module_url": url, "embed_iframe": False, "trust_external": False}})


def _entity_ids(hass: HomeAssistant, uid: str) -> Dict[str, str]:
    """control name -> entity id, for one box (by its entities' unique ids)."""
    reg = er.async_get(hass)
    out: Dict[str, str] = {}
    pre = uid + "-"
    for ent in reg.entities.values():
        if ent.platform == DOMAIN and ent.unique_id.startswith(pre) and ent.domain in PLATFORMS and not ent.disabled_by:
            out[ent.unique_id[len(pre):]] = ent.entity_id
    return out


def _fill(lay: Any, ids: Dict[str, str]) -> Any:
    """The layout with every control name in it turned into its entity id; an item whose controls are not entities
    (disabled ones) is left out."""
    keys = ("zone", "source", "volume", "mute", "power", "screen", "tv", "tv_on", "tv_off", "state", "button", "control", "all", "on", "standby", "count")

    def one(d: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        o: Dict[str, Any] = {}
        for k, v in d.items():
            if k in keys:
                if v in ids:
                    o[k] = ids[v]
            elif k == "layouts":
                o[k] = [ids[x] for x in v if x in ids]
            else:
                o[k] = v
        return o

    out = dict(lay)
    for k in ("displays", "sources", "presets", "walls"):
        out[k] = [x for x in (one(d) for d in lay[k]) if x and (k == "sources" or len(x) > 1)]
    out["presets"] = [p for p in out["presets"] if "button" in p]
    out["walls"] = [w for w in out["walls"] if "control" in w]
    out["box"] = one(lay["box"])
    return out


def _parent_of(entry: Any, ctls: Dict[str, Any]) -> Optional[Any]:
    """The controller entry an encoder or decoder was added through (its card offered it): same address, a box
    number, and its id starting with the controller's."""
    if not entry.data.get(CONF_BOX):
        return None
    for c in ctls.values():
        cu = c.unique_id or c.entry_id
        if c.entry_id != entry.entry_id and (c.data.get(CONF_HOST) == entry.data.get(CONF_HOST) or (entry.unique_id or "").startswith(cu + "-")):
            return c
    return None


def device_of(devs: Any, uid: str, entry_id: Optional[str] = None) -> Any:
    """A box's device. HA 2026.12 deprecates async_get_device (identifiers are unique per config entry only); older HA
    has only that one."""
    if entry_id and hasattr(devs, "async_get_device_by_identifier"):
        return devs.async_get_device_by_identifier((DOMAIN, uid), entry_id)
    return devs.async_get_device(identifiers={(DOMAIN, uid)})


def boxes(hass: HomeAssistant) -> List[Dict[str, Any]]:
    """Every loaded box as the card draws it. For the dashboard's filters each also has its group (video, switchers,
    audio, control) and room; an encoder or decoder added through its controller names that controller (parent) and is
    listed on it (endpoints) instead of being a card of its own; a controller's display is in its decoder's room when
    the decoder's own box is put in one."""
    devs = dr.async_get(hass)
    areas = ar.async_get(hass)
    loaded = [e for e in hass.config_entries.async_entries(DOMAIN) if e.state is ConfigEntryState.LOADED]
    ctls = {e.entry_id: e for e in loaded if is_controller(e.runtime_data.box.p)}
    out = []
    for entry in loaded:
        coord = entry.runtime_data
        uid = entry.unique_id or entry.entry_id
        dev = device_of(devs, uid, entry.entry_id)
        area = areas.async_get_area(dev.area_id) if dev and dev.area_id else None
        ids = _entity_ids(hass, uid)
        lay = _fill(layout(coord.box, zones_for(entry)), ids)
        b = dict(lay, entry_id=entry.entry_id, title=(dev.name_by_user if dev and dev.name_by_user else entry.title),
                 area=area.name if area else None, online=bool(coord.last_update_success),
                 host=entry.data.get(CONF_HOST))
        b["format"] = video_format(b["model"])
        b["av"] = is_av(b["model"])
        b["_cam"] = ids.get(PREVIEW) or ids.get(STREAM_PREVIEW)
        b["_named"] = dev.name_by_user if dev and dev.name_by_user else None
        b["own_names"] = own_names(entry)
        b["_links"] = {k: v for k, v in entry.options.items() if k not in (CONF_WEB_USER, CONF_WEB_PASSWORD) and k not in SECRET_OPTIONS}
        b["_boxnames"] = getattr(coord.box, "box_names", None) or {}
        b["_ctlcams"] = {n: ids.get(CTL_PREVIEW % n) for n in ctl_encoders(entry) if ids.get(CTL_PREVIEW % n)}
        b["_cancap"] = can_capture(b["model"]) and is_controller(coord.box.p)
        par = _parent_of(entry, ctls)
        if par is not None:
            b.update(parent=par.entry_id, role=entry_role(entry.data, entry.unique_id),
                     number=int(entry.data[CONF_BOX]))
        if b["kind"] == "controller":
            b["endpoints"] = []
        out.append(b)
    by = {b["entry_id"]: b for b in out}
    for b in out:
        top = by.get(b.get("parent") or "")
        if not top:
            continue
        b["group"] = top["group"]
        top.setdefault("endpoints", []).append({"title": b["title"], "model": b["model"], "format": b["format"], "role": b["role"], "number": b["number"], "own_names": b["own_names"],
                                                "area": b["area"], "online": b["online"], "entry_id": b["entry_id"], "host": b["host"]})
        if b["role"] == "dec" and b["area"]:
            for d in top["displays"]:
                if d.get("n") == b["number"]:
                    d["area"] = b["area"]
    for b in out:
        if "endpoints" in b:
            b["endpoints"].sort(key=lambda x: (x["role"] != "dec", x["number"]))
    _names_rooms_links(hass, out)
    out.sort(key=lambda b: ((b["area"] or "~").lower(), b["title"].lower()))
    return out


def _num(name: str, word: str) -> Optional[int]:
    m = re.match(r"^%s (\d+)$" % word, name or "")
    return int(m.group(1)) if m else None


def _names_rooms_links(hass: HomeAssistant, out: List[Dict[str, Any]]) -> None:
    """Each display's and source's name as a person gave it in Home Assistant, a display's room from its own entity's
    area, and a source's linked remote and picture. A source keeps its name (the choice its
    decoders' Picture from lists send) and gets a label to show."""
    ents = er.async_get(hass)
    areas = ar.async_get(hass)
    by = {b["entry_id"]: b for b in out}

    def user(eid: Optional[str]) -> Optional[str]:
        ent = ents.async_get(eid) if eid else None
        return ent.name if ent is not None and ent.name else None

    for b in out:
        kids = {}
        for e in b.get("endpoints") or []:
            k = by.get(e["entry_id"])
            if k is not None:
                kids[(e["role"], e["number"])] = k
        for d in b["displays"]:
            ent = ents.async_get(d["zone"]) if d.get("zone") else None
            kid = kids.get(("dec", d.get("n")))
            n = _num(d["name"], "Decoder")
            kept = (b.get("_boxnames") or {}).get("dec", {}).get(n) if n else None
            d["name"] = user(d.get("zone")) or (kid or {}).get("_named") or kept or ("Display %d" % n if n else d["name"])
            if ent is not None and ent.area_id:
                a = areas.async_get_area(ent.area_id)
                if a:
                    d["area"] = a.name
        links = b.get("_links") or {}
        for i, s in enumerate(b["sources"]):
            n = _num(s["name"], "Encoder")
            kid = kids.get(("enc", n)) if n else None
            kept = (b.get("_boxnames") or {}).get("enc", {}).get(n) if n else None
            label = user(s.get("state")) or (kid or {}).get("_named") or kept or ("Source %d" % n if n else None)
            if label and label != s["name"]:
                s["label"] = label
            k = n or (i + 1)
            rem, pic = links.get(LINK_REMOTE % k), links.get(LINK_PICTURE % k)
            if rem and hass.states.get(rem) is not None:
                rent = ents.async_get(rem)
                s["remote"] = {"entity": rem, "kind": REMOTE_KIND.get(rent.platform if rent else "", "remote")}
            if pic and hass.states.get(pic) is not None:
                s["preview"] = pic
            elif (kid or {}).get("_cam"):
                s["preview"], s["live"] = kid["_cam"], True
            elif b.get("_cam") and len(b["sources"]) == 1:
                s["preview"], s["live"] = b["_cam"], True
            elif n and (b.get("_ctlcams") or {}).get(n):
                cam = hass.states.get(b["_ctlcams"][n])
                if cam is not None and cam.attributes.get("why") == "login":
                    s["nopic"] = NO_PIC_LOGIN
                else:
                    s["preview"], s["live"] = b["_ctlcams"][n], True
            if "preview" not in s and "nopic" not in s and b["kind"] in ("controller", "avoip"):
                if b.get("_cancap") and not b.get("_ctlcams"):
                    s["nopic"] = NO_PIC_BOX
                else:
                    s["nopic"] = NO_PIC_CONTROLLER if (b["kind"] == "controller" or b.get("parent")) else NO_PIC_BOX
        if b.get("_cam") and not b["sources"] and not b.get("parent"):
            b["sources"].append({"name": b["title"], "preview": b["_cam"], "live": True})
    for b in out:
        b.pop("_named", None)
        b.pop("_links", None)
        b.pop("_cam", None)
        for k in ("_boxnames", "_ctlcams", "_cancap"):
            b.pop(k, None)


@websocket_api.websocket_command({vol.Required("type"): WS_BOXES})
@callback
def ws_boxes(hass: HomeAssistant, connection: Any, msg: Dict[str, Any]) -> None:
    connection.send_result(msg["id"], {"boxes": boxes(hass), "found": found(hass), "formats": FORMAT_ORDER, "down": down(hass),
                                       "pages": dict(pages(hass), patrol=bool(hass.config_entries.async_entries(PATROL_DOMAIN)))})


_DOWN = (ConfigEntryState.SETUP_RETRY, ConfigEntryState.SETUP_ERROR)


def down(hass: HomeAssistant) -> List[Dict[str, Any]]:
    """The boxes set up in Home Assistant that are not loaded: not answering since the start (Home Assistant keeps
    retrying), or refused. They have no entities, so nothing else on the page would name them (1.4.24: the header said
    "all answering" while the AVO-IPCTL-SDV at Home was retrying)."""
    out: List[Dict[str, Any]] = []
    for e in hass.config_entries.async_entries(DOMAIN):
        if e.disabled_by or e.state not in _DOWN:
            continue
        model = str(e.data.get(CONF_MODEL) or "")
        out.append({"entry_id": e.entry_id, "title": e.title, "model": model, "host": e.data.get(CONF_HOST), "format": video_format(model),
                    "av": is_av(model), "endpoint": bool(e.data.get(CONF_BOX)),
                    "state": "error" if e.state is ConfigEntryState.SETUP_ERROR else "retrying"})
    return sorted(out, key=lambda x: (x["model"], x["host"] or ""))


_FOUND_RE = re.compile(r"^KanexPro (\S+) \(([^)]+)\)$")


def found(hass: HomeAssistant) -> List[Dict[str, str]]:
    """The KanexPro boxes Home Assistant found and offers under Discovered, not added yet: model and address, from each
    card's own title. A controller's encoder or decoder card ("<model> encoder 1 (<ip>)") is left out: its controller's
    Boxes card already lists it as paired, not set up."""
    out: List[Dict[str, str]] = []
    for f in hass.config_entries.flow.async_progress_by_handler(DOMAIN):
        name = ((f.get("context") or {}).get("title_placeholders") or {}).get("name") or ""
        m = _FOUND_RE.match(name)
        one = m and {"model": "KanexPro box" if m.group(1) == "box" else m.group(1), "host": m.group(2)}
        if one and one not in out:
            out.append(one)
    return sorted(out, key=lambda x: (x["model"], x["host"]))
