"""Entities this box no longer makes: removed from Home Assistant when the box is set up .

An update that stops making an entity (a controller's Decoder 1..16 that its list never had, a step control, a renamed
reading) leaves it in Home Assistant's entity registry, shown as "restored" and unavailable for ever: the mini's Home
Assistant had 518 of them on the 265 and 265HD. On every setup, each registry entity of this config entry that the
integration does not make now is removed (a disabled one it does make is kept, still disabled).

A controller before its first list (it could not be read): nothing is removed, so a box that is only out for a moment
keeps its entities and their names and rooms.
"""
from __future__ import annotations

import logging
from typing import Set

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from .const import DOMAIN, PLATFORMS, entry_role
from .entity import ctls_for
from .health_entity import health_entities
from .media_player import zones_for
from .preview import PREVIEW, has_preview
from .view import is_controller, listed

_LOGGER = logging.getLogger(__name__)


def made_names(entry: ConfigEntry) -> Set[str]:
    """The name part ("<entry uid>-<name>") of every entity this entry makes now, on every platform."""
    out: Set[str] = set()
    for p in PLATFORMS:
        if p == "media_player":
            out.update(z["name"] for z, _ in zones_for(entry))
            continue
        if p == "camera":
            if has_preview(getattr(entry.runtime_data.box, "itself", False), entry_role(entry.data, entry.unique_id)):
                out.add(PREVIEW)
            continue
        out.update(c["name"] for c in ctls_for(entry, p))
        out.update(h.unique_id[len((entry.unique_id or entry.entry_id)) + 1:] for h in health_entities(entry, p))
    return out


def drop_orphans(hass: HomeAssistant, entry: ConfigEntry) -> int:
    """Remove this entry's registry entities that it does not make now; how many were removed."""
    box = entry.runtime_data.box
    if is_controller(box.p) and listed(box) is None:
        return 0
    reg = er.async_get(hass)
    pre = (entry.unique_id or entry.entry_id) + "-"
    keep = made_names(entry)
    gone = [e for e in er.async_entries_for_config_entry(reg, entry.entry_id)
            if e.platform == DOMAIN and not (e.unique_id.startswith(pre) and e.unique_id[len(pre):] in keep)]
    for e in gone:
        reg.async_remove(e.entity_id)
    if gone:
        _LOGGER.info("%s: removed %d entities it no longer has (%s)", entry.title, len(gone),
                     ", ".join(e.entity_id for e in gone[:5]) + (" ..." if len(gone) > 5 else ""))
    return len(gone)
