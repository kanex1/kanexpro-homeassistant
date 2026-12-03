"""Config entry diagnostics (Home Assistant's "Download diagnostics"): the box's setup with its address hidden, and the
same dump as its "Send diagnostics" button."""
from __future__ import annotations

from typing import Any, Dict

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant

from .health import hide
from .health_entity import addresses, health_dump

TO_REDACT = {CONF_HOST}


async def async_get_config_entry_diagnostics(hass: HomeAssistant, entry: ConfigEntry) -> Dict[str, Any]:
    coord = entry.runtime_data
    return hide({
        "entry": {"title": entry.title, "data": async_redact_data(dict(entry.data), TO_REDACT), "options": dict(entry.options)},
        "last_update_success": coord.last_update_success,
        "box": health_dump(coord, entry),
    }, addresses(coord, entry))
