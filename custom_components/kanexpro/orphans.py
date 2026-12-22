"""Entities this box no longer makes: removed from Home Assistant when the box is set up .

An update that stops making an entity (a controller's Decoder 1..16 that its list never had, a step control, a renamed
reading) leaves it in Home Assistant's entity registry, shown as "restored" and unavailable for ever: the mini's Home
Assistant had 518 of them on the 265 and 265HD. On every setup, each registry entity of this config entry that the
integration does not make now is removed (a disabled one it does make is kept, still disabled).

A controller before its first list (it could not be read): nothing is removed, so a box that is only out for a moment
keeps its entities and their names and rooms.

A controller's encoder or decoder that is not in its list right now (unplugged, rebooting, off the network) keeps its
entities too: they read unavailable until it is listed again, with their names, rooms and automations intact. Only an
entity the profile cannot make for ANY listing is removed (hacs/default#15518 review, 1.4.21).
"""
from __future__ import annotations

import logging
import re
from typing import Set

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from .const import DOMAIN, PLATFORM_OF, PLATFORMS, made
from .entity import ctls_for
from .health_entity import health_entities
from .media_player import zones_for
from .stream import names_for
from .view import endpoint_of, is_controller, listed

_LOGGER = logging.getLogger(__name__)


def made_names(entry: ConfigEntry) -> Set[str]:
    """The name part ("<entry uid>-<name>") of every entity this entry makes now, on every platform."""
    out: Set[str] = set()
    for p in PLATFORMS:
        if p == "media_player":
            out.update(z["name"] for z, _ in zones_for(entry))
            continue
        if p == "camera":
            from .preview import camera_names
            out.update(camera_names(entry))
            continue
        out.update(c["name"] for c in ctls_for(entry, p))
        out.update(h.unique_id[len((entry.unique_id or entry.entry_id)) + 1:] for h in health_entities(entry, p))
        out.update(names_for(entry.runtime_data.box, p))
    return out


_PER_LISTING = re.compile(r"^(source_in|screen_out|preview_enc)\d+$")


def unlisted_names(entry: ConfigEntry) -> Set[str]:
    """The names a controller makes for an encoder or decoder whenever it is listed, whether or not it is listed now:
    its controls of that endpoint and the zones built on them. Kept by drop_orphans, so a box that drops out of the
    list for a while does not lose its entities. Empty for any other box."""
    box = entry.runtime_data.box
    if not is_controller(box.p):
        return set()
    ends = [c for c in box.ctls() if PLATFORM_OF.get(c["kind"]) and made(c) and endpoint_of(box.p, c) is not None]
    out = {c["name"] for c in ends}
    names = {c["name"] for c in ends}
    for z in ([] if getattr(box, "itself", False) else box.p.get("zones", [])):
        if any(isinstance(z.get(k), str) and z.get(k) in names for k in ("source", "power", "volume", "mute", "tv")):
            out.add(z["name"])
    return out


def drop_orphans(hass: HomeAssistant, entry: ConfigEntry) -> int:
    """Remove this entry's registry entities that it cannot make (a controller's unlisted boxes are kept); how many."""
    box = entry.runtime_data.box
    if is_controller(box.p) and listed(box) is None:
        return 0
    reg = er.async_get(hass)
    pre = (entry.unique_id or entry.entry_id) + "-"
    keep = made_names(entry) | unlisted_names(entry)
    ctl = is_controller(box.p)

    from .preview import can_capture
    pictures = can_capture(box.p.get("model"))

    def kept(name: str) -> bool:
        if name in keep:
            return True
        return ctl and bool(_PER_LISTING.match(name)) and (pictures or not name.startswith("preview_enc"))

    gone = [e for e in er.async_entries_for_config_entry(reg, entry.entry_id)
            if e.platform == DOMAIN and not (e.unique_id.startswith(pre) and kept(e.unique_id[len(pre):]))]
    for e in gone:
        reg.async_remove(e.entity_id)
    if gone:
        _LOGGER.info("%s: removed %d entities it no longer has (%s)", entry.title, len(gone),
                     ", ".join(e.entity_id for e in gone[:5]) + (" ..." if len(gone) > 5 else ""))
    return len(gone)
