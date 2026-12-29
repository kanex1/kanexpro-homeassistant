"""KanexPro: control a KanexPro box over its network control port. Works with Home Assistant."""
from __future__ import annotations

import os

from homeassistant.config_entries import SOURCE_INTEGRATION_DISCOVERY, ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryError, ConfigEntryNotReady
from homeassistant.helpers import config_validation as cv, device_registry as dr, discovery_flow

from .const import CONF_BOX, CONF_CONNECT, CONF_MODEL, CONF_POLL, CONF_ROLE, DEFAULT_POLL, DOMAIN, PLATFORMS
from .coordinator import KanexProCoordinator
from .core import CONNECT_BOX, load_profile, make_box
from .discovery import data as disc_data
from .health import firmware_text
from .keep import NoProfile, async_profile
from .orphans import drop_orphans
from .panel import async_setup_frontend, sync_panels
from .places import async_is_stray
from .search import async_start as start_search, async_start_serial
from .services import async_setup_services
from .view import is_controller, listed

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config) -> bool:
    """The kanexpro.* services (route, presets) are there from start, whether or not a box is set up yet."""
    await async_setup_services(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    try:
        profile = await async_profile(hass, entry.data[CONF_MODEL], load_profile)
    except NoProfile as e:
        raise ConfigEntryError(str(e)) from None
    await async_setup_frontend(hass, await hass.async_add_executor_job(_version))
    sync_panels(hass)
    if await async_is_stray(hass, entry):
        raise ConfigEntryNotReady("another box is at %s; this one gets its own address when it is found. To set it now: Reconfigure" % entry.data[CONF_HOST])
    box = make_box(profile, entry.data.get(CONF_CONNECT), entry.data[CONF_HOST], entry.data.get(CONF_BOX), entry.data.get(CONF_ROLE))
    poll = entry.options.get(CONF_POLL, DEFAULT_POLL)
    coord = KanexProCoordinator(hass, entry, box, entry.data[CONF_HOST], entry.data[CONF_PORT], poll)
    try:
        await coord.async_config_entry_first_refresh()
        entry.runtime_data = coord
        drop_orphans(hass, entry)
        await hass.config_entries.async_forward_entry_setups(entry, platforms_of(entry))
    except BaseException:
        await coord.link.close()
        raise
    entry.async_on_unload(entry.add_update_listener(_reload))
    _watch_listed(hass, entry, coord)
    _watch_firmware(hass, entry, coord)
    coord.levels.start(hass, entry)
    await _offer_listed(hass, entry, box)
    start_search(hass, entry)
    async_start_serial(hass, entry)
    return True


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """A box taken out: a sidebar page whose last box it was leaves the sidebar (its address still answers)."""
    sync_panels(hass, without=entry.entry_id)


def _watch_firmware(hass: HomeAssistant, entry: ConfigEntry, coord) -> None:
    """The box's firmware on its Home Assistant device page (sw_version), where its model reads it ;
    set again when a poll reads another (an update on the box)."""
    uid = entry.unique_id or entry.entry_id
    seen = {"fw": None}

    def check() -> None:
        fw = firmware_text(coord.data or {})
        if not fw or fw == seen["fw"]:
            return
        reg = dr.async_get(hass)
        dev = next((d for d in dr.async_entries_for_config_entry(reg, entry.entry_id) if (DOMAIN, uid) in d.identifiers), None)
        if dev is None:
            return
        seen["fw"] = fw
        if dev.sw_version != fw:
            reg.async_update_device(dev.id, sw_version=fw)

    check()
    entry.async_on_unload(coord.async_add_listener(check))


def platforms_of(entry: ConfigEntry):
    """The platforms this entry uses: the camera only for an encoder that gives a picture (camera.py), so Home Assistant's
    camera integration is not loaded for every other box."""
    from .preview import camera_names
    if camera_names(entry):
        return PLATFORMS
    return [p for p in PLATFORMS if p != "camera"]


def _version() -> str:
    import json
    with open(os.path.join(os.path.dirname(__file__), "manifest.json"), encoding="utf-8") as fh:
        return str(json.load(fh).get("version") or "0")


def _watch_listed(hass: HomeAssistant, entry: ConfigEntry, coord) -> None:
    """A controller's entities are made for the boxes it lists at setup; one that joins its list later gets its
    entities by reloading the entry (once), one that leaves reads unavailable until it is back."""
    if not is_controller(coord.box.p):
        return
    made = listed(coord.box) or set()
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
    ok = await hass.config_entries.async_unload_platforms(entry, platforms_of(entry))
    if ok:
        await entry.runtime_data.link.close()
    return ok
