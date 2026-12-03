"""KanexPro: control a KanexPro box over its network control port. Works with Home Assistant."""
from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import HomeAssistant

from .const import CONF_BOX, CONF_CONNECT, CONF_MODEL, CONF_POLL, CONF_ROLE, DEFAULT_POLL, PLATFORMS
from .coordinator import KanexProCoordinator
from .core import load_profile, make_box


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    profile = await hass.async_add_executor_job(load_profile, entry.data[CONF_MODEL])
    box = make_box(profile, entry.data.get(CONF_CONNECT), entry.data[CONF_HOST], entry.data.get(CONF_BOX), entry.data.get(CONF_ROLE))
    poll = entry.options.get(CONF_POLL, DEFAULT_POLL)
    coord = KanexProCoordinator(hass, entry, box, entry.data[CONF_HOST], entry.data[CONF_PORT], poll)
    await coord.async_config_entry_first_refresh()
    entry.runtime_data = coord
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_reload))
    return True


async def _reload(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if ok:
        await entry.runtime_data.link.close()
    return ok
