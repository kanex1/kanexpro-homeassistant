"""Put a display in a room from the KanexPro page, the way the KanexPro app puts a box in a group.

A room is a Home Assistant area (no store of our own): the page's Rooms tab, kanexpro.route with area_id, voice and
every other Home Assistant list use the same one. The display is found the way rename.py finds it (one display = its
controller's media_player for it, and its decoder's own device when that decoder is set up on its own), and every one of
those takes the room, so the display is in one room wherever it is shown:
  - a controller's display n: the controller's media_player for it, and that decoder's own device;
  - a decoder's (or any one-display box's) own entry: its device, and its display entities follow the device;
  - one output of a matrix or an amplifier: that output's media_player only.
Nothing is sent to the box: a room is Home Assistant's alone.

An empty room takes the display out of every room (it then shows under its box's room, or "Not in a room yet"). A room
name that is no area yet makes the area. The answer reads the registries back: {"room", "ok", "ha": [{"entity_id" |
"device_id", "now"}]}.
"""
from __future__ import annotations

from typing import Any, Dict, Optional

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import area_registry as ar, device_registry as dr, entity_registry as er

from .const import DOMAIN
from .rename import Thing

MAX_ROOM = 40


def _area_id(hass: HomeAssistant, room: str) -> Optional[str]:
    """The area of that name (any case), made if there is none; None for no room."""
    if not room:
        return None
    areas = ar.async_get(hass)
    a = areas.async_get_area_by_name(room)
    if a is None:
        a = areas.async_get_or_create(room)
    return a.id


def _area_name(hass: HomeAssistant, area_id: Optional[str]) -> Optional[str]:
    a = ar.async_get(hass).async_get_area(area_id) if area_id else None
    return a.name if a else None


async def set_room(hass: HomeAssistant, t: Thing, room: str) -> Dict[str, Any]:
    room = " ".join(str(room or "").split())
    if len(room) > MAX_ROOM:
        raise ServiceValidationError("A room name is up to %d characters" % MAX_ROOM)
    aid = _area_id(hass, room)
    ents, devs = er.async_get(hass), dr.async_get(hass)
    out: Dict[str, Any] = {"room": _area_name(hass, aid) or "", "ha": [], "ok": True}
    for eid in t.entities:
        try:
            ents.async_update_entity(eid, area_id=aid)
        except ValueError as err:
            raise ServiceValidationError("Not moved: %s" % err) from err
    for did in t.devices:
        devs.async_update_device(did, area_id=aid)
        for e in er.async_entries_for_device(ents, did):
            if e.platform == DOMAIN and e.domain == "media_player" and e.area_id and e.area_id != aid and e.entity_id not in t.entities:
                ents.async_update_entity(e.entity_id, area_id=None)
    await hass.async_block_till_done()
    for eid in t.entities:
        e = ents.async_get(eid)
        now = e.area_id if e else None
        out["ha"].append({"entity_id": eid, "now": _area_name(hass, now)})
        out["ok"] = out["ok"] and now == aid
    for did in t.devices:
        d = devs.async_get(did)
        now = d.area_id if d else None
        out["ha"].append({"device_id": did, "now": _area_name(hass, now)})
        out["ok"] = out["ok"] and now == aid
    if not out["ha"]:
        raise ServiceValidationError("Nothing of this display can be put in a room")
    return out
