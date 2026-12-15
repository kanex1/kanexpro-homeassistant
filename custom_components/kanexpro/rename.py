"""Rename a box, a source or a display, the way the KanexPro app does.

Where the name is written:
  - an H.265 controller's encoder or decoder (the controller's own entry, by number, or the encoder's / decoder's own entry
    set up through it): into the box itself (SET ENC|DEC n NAME, core.py Box.name_cmds), then read back from the box;
  - and always Home Assistant's own name, so automations, voice ("Den TV") and every list use it: a controller's display /
    source -> the name of its media_player / source entity; an encoder's or decoder's own entry (and any other box) -> its
    device's name. One box, one name: renaming decoder 2 on the controller also names the HDK-DEC 2 entry's device, and the
    other way round.
  - any other box keeps no name of its own: Home Assistant's name only, nothing is sent.
An empty name puts back the box's own default (Decoder 001) and clears Home Assistant's names. If the box refuses or
answers something else, Home Assistant's names are left as they were and the answer says so.

The answer: {"name", "ok", "box": {"asked", "now", "ok", "was"} or None (a box with no name of its own),
"ha": [{"entity_id" | "device_id", "now"}]}.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import device_registry as dr, entity_registry as er

from .const import CONF_BOX, DOMAIN, entry_role
from .link import LinkError

MAX_HA = 40


def _loaded(hass: HomeAssistant) -> List[Any]:
    return [e for e in hass.config_entries.async_entries(DOMAIN) if e.state is ConfigEntryState.LOADED]


def _uid(entry: Any) -> str:
    return entry.unique_id or entry.entry_id


def _is_ctl(entry: Any) -> bool:
    from .view import is_controller
    return is_controller(entry.runtime_data.box.p)


def _same_controller(a: Any, b: Any) -> bool:
    """Two entries on the same controller: the same address (an encoder / decoder shares its controller's link)."""
    return a.runtime_data.host == b.runtime_data.host


class Thing:
    """What is renamed: the entry whose link writes the box's name (role/n; n None = the entry's own box number), and every
    Home Assistant name that is this same box."""

    def __init__(self, entry: Any, role: Optional[str], n: Optional[int], own: bool):
        self.entry, self.role, self.n = entry, role, n
        self.own = own
        self.entities: List[str] = []
        self.devices: List[str] = []


def _number(said: Any, word: str) -> Optional[int]:
    if said is None or said == "":
        return None
    if isinstance(said, int):
        return said
    m = re.fullmatch(r"(?i)\s*(?:%s|source|display|input|output)?\s*0*(\d+)\s*" % word, str(said))
    return int(m.group(1)) if m else None


def _ctl_entity(hass: HomeAssistant, entry: Any, role: str, n: int) -> Optional[str]:
    """The controller's entity for its display n (media_player zone_out<n>) or source n (its source_in<n> reading)."""
    key = "%s-%s%d" % (_uid(entry), "zone_out" if role == "dec" else "source_in", n)
    for ent in er.async_get(hass).entities.values():
        if ent.platform == DOMAIN and ent.unique_id == key and ent.config_entry_id == entry.entry_id:
            return ent.entity_id
    return None


def _device_id(hass: HomeAssistant, entry: Any) -> Optional[str]:
    from .panel import device_of
    dev = device_of(dr.async_get(hass), _uid(entry), entry.entry_id)
    return dev.id if dev else None


def _fill(hass: HomeAssistant, t: Thing, role: Optional[str], n: Optional[int]) -> Thing:
    """Every Home Assistant name of this same box: the controller's entity for it, and its own entry's device."""
    if role is None:
        d = _device_id(hass, t.entry)
        if d:
            t.devices.append(d)
        return t
    for e in _loaded(hass):
        if e is not t.entry and not _same_controller(e, t.entry):
            continue
        if _is_ctl(e):
            eid = _ctl_entity(hass, e, role, n)
            if eid:
                t.entities.append(eid)
        elif e.data.get(CONF_BOX) and int(e.data[CONF_BOX]) == n and entry_role(e.data, e.unique_id) == role:
            d = _device_id(hass, e)
            if d:
                t.devices.append(d)
    return t


def find(hass: HomeAssistant, entry: Any, what: str, n: Optional[int]) -> Thing:
    """The thing on one loaded entry: what = "display" / "source" (n: its number on a controller) or "box"."""
    box = entry.runtime_data.box
    if what in ("display", "source") and _is_ctl(entry):
        role = "dec" if what == "display" else "enc"
        if n is None or _ctl_entity(hass, entry, role, n) is None:
            raise ServiceValidationError("No %s %s on this controller" % (what, n if n is not None else ""))
        return _fill(hass, Thing(entry, role, n, bool(box.names_spec())), role, n)
    if entry.data.get(CONF_BOX):
        role, num = entry_role(entry.data, entry.unique_id), int(entry.data[CONF_BOX])
        return _fill(hass, Thing(entry, role, None, bool(box.names_spec())), role, num)
    return _fill(hass, Thing(entry, None, None, False), None, None)


def find_target(hass: HomeAssistant, entity_ids: List[str], device_ids: List[str], source: Any, display: Any) -> Thing:
    """The thing a service call names: one entity (a controller's display / source entity, or any entity of a box), or
    one device (with source / display: that one on a controller)."""
    ents, devs = er.async_get(hass), dr.async_get(hass)
    by_id = {e.entry_id: e for e in _loaded(hass)}
    entry, ent = None, None
    if entity_ids:
        ent = ents.async_get(entity_ids[0])
        if ent is None or ent.platform != DOMAIN:
            raise ServiceValidationError("%s is not a KanexPro entity" % entity_ids[0])
        entry = by_id.get(ent.config_entry_id or "")
    elif device_ids:
        dev = devs.async_get(device_ids[0])
        entry = next((by_id[c] for c in (dev.config_entries if dev else ()) if c in by_id), None)
    if entry is None:
        raise ServiceValidationError("Pick one KanexPro box, display or source")
    if len(entity_ids) + len(device_ids) > 1:
        raise ServiceValidationError("Rename one thing at a time")
    sn, dn = _number(source, "encoder"), _number(display, "decoder")
    if sn is not None:
        return find(hass, entry, "source", sn)
    if dn is not None:
        return find(hass, entry, "display", dn)
    if ent is not None and _is_ctl(entry):
        tail = ent.unique_id[len(_uid(entry)) + 1:]
        m = re.fullmatch(r"(zone_out|source_in)(\d+)", tail)
        if m:
            return find(hass, entry, "display" if m.group(1) == "zone_out" else "source", int(m.group(2)))
    if ent is not None and ent.domain == "media_player" and not entry.data.get(CONF_BOX) and not _is_ctl(entry):
        from .media_player import zones_for
        if len(zones_for(entry)) > 1:
            t = Thing(entry, None, None, False)
            t.entities.append(ent.entity_id)
            return t
    return find(hass, entry, "box", None)


async def rename(hass: HomeAssistant, t: Thing, name: str) -> Dict[str, Any]:
    name = " ".join(str(name or "").split())
    box = t.entry.runtime_data.box
    out: Dict[str, Any] = {"name": name, "box": None, "ha": [], "ok": True}
    if len(name) > MAX_HA:
        raise ServiceValidationError("A name is up to %d characters" % MAX_HA)
    if t.own:
        try:
            box.name_check(name)
        except ValueError as err:
            raise ServiceValidationError(str(err)) from err
        link = t.entry.runtime_data.link
        try:
            was = await link.read_name(t.role, t.n)
            now = await link.rename(t.role, t.n, name)
        except LinkError as err:
            out["box"] = {"asked": name, "now": None, "ok": False, "error": str(err)}
            out["ok"] = False
            return out
        asked = name or box.name_cmds(t.role, t.n, "")[0].split(" NAME ", 1)[1]
        out["box"] = {"asked": asked, "now": now, "ok": now == asked, "was": was}
        for e in _loaded(hass):
            if _same_controller(e, t.entry):
                e.runtime_data.box.names_at = None
        if now != asked:
            out["ok"] = False
            return out
    ents, devs = er.async_get(hass), dr.async_get(hass)
    for eid in t.entities:
        ents.async_update_entity(eid, name=name or None)
        e = ents.async_get(eid)
        out["ha"].append({"entity_id": eid, "now": e.name if e else None})
    for did in t.devices:
        devs.async_update_device(did, name_by_user=name or None)
        d = devs.async_get(did)
        out["ha"].append({"device_id": did, "now": d.name_by_user if d else None})
    return out


def own_names(entry: Any) -> bool:
    """The box keeps its encoders' / decoders' names itself (the page says the name is saved in the box)."""
    return bool(entry.runtime_data.box.names_spec())

