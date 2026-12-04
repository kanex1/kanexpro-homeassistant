"""KanexPro: control a KanexPro box over its network control port. Works with Home Assistant."""
from __future__ import annotations

import os

from homeassistant.config_entries import SOURCE_INTEGRATION_DISCOVERY, ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import HomeAssistant
from homeassistant.helpers import discovery_flow

from .const import CONF_BOX, CONF_CONNECT, CONF_MODEL, CONF_POLL, CONF_ROLE, DEFAULT_POLL, DOMAIN, PLATFORMS
from .coordinator import KanexProCoordinator
from .core import CONNECT_BOX, load_profile, make_box
from .discovery import data as disc_data
from .orphans import drop_orphans
from .panel import async_setup_frontend
from .view import listed


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    profile = await hass.async_add_executor_job(load_profile, entry.data[CONF_MODEL])
    box = make_box(profile, entry.data.get(CONF_CONNECT), entry.data[CONF_HOST], entry.data.get(CONF_BOX), entry.data.get(CONF_ROLE))
    poll = entry.options.get(CONF_POLL, DEFAULT_POLL)
    coord = KanexProCoordinator(hass, entry, box, entry.data[CONF_HOST], entry.data[CONF_PORT], poll)
    await coord.async_config_entry_first_refresh()
    entry.runtime_data = coord
    drop_orphans(hass, entry)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_reload))
    _watch_listed(hass, entry, coord)
    await _offer_listed(hass, entry, box)
    await async_setup_frontend(hass, await hass.async_add_executor_job(_version))
    return True


def _version() -> str:
    import json
    with open(os.path.join(os.path.dirname(__file__), "manifest.json"), encoding="utf-8") as fh:
        return str(json.load(fh).get("version") or "0")


def _watch_listed(hass: HomeAssistant, entry: ConfigEntry, coord) -> None:
    """A controller's entities are made for the boxes it lists at setup; one that joins its list later gets its
    entities by reloading the entry (once), one that leaves reads unavailable until it is back."""
    made = listed(coord.box)
    if made is None:
        return
    asked = []

    def check() -> None:
        now = listed(coord.box)
        if now is not None and now - made and not asked:
            asked.append(True)
            hass.config_entries.async_schedule_reload(entry.entry_id)
    entry.async_on_unload(coord.async_add_listener(check))


async def _offer_listed(hass: HomeAssistant, entry: ConfigEntry, box) -> None:
    """A controller: each encoder and decoder in its list (its GET STATUS, already read) as a card of its own. Boxes
    already set up, and cards the dealer ignored, do not come back."""
    if entry.data.get(CONF_CONNECT) == CONNECT_BOX or not getattr(box, "ctl_seen", None):
        return
    ctls = (await hass.async_add_executor_job(disc_data))["controllers"]
    by = ctls.get(entry.data[CONF_MODEL])
    if not by:
        return
    for role in ("enc", "dec"):
        if not by.get(role):
            continue
        for n in sorted(box.ctl_seen.get(role) or {}):
            discovery_flow.async_create_flow(hass, DOMAIN, context={"source": SOURCE_INTEGRATION_DISCOVERY}, data={
                "host": entry.data[CONF_HOST], "controller_uid": entry.unique_id or "", "role": role, "box_number": int(n),
                "models": list(by[role])})


async def _reload(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if ok:
        await entry.runtime_data.link.close()
    return ok
