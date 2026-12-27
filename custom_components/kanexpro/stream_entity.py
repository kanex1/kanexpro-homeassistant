"""The Stream entities of a streaming encoder (stream.py): Go live, Quality, Live status, Live for, Input, Preview.
Everyday entities (no category, on the default dashboard); the box's other controls and readings sit under
Configuration / Diagnostic, disabled (entity.py)."""
from __future__ import annotations

from typing import Any, List

from homeassistant.components.camera import Camera
from homeassistant.components.select import SelectEntity
from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, UnitOfTime
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import KanexProCoordinator
from .link import LinkError
from .no_picture import NoPictureCamera
from .stream import (CUSTOM, GO_LIVE, INPUT_NOW, LIVE, LIVE_FOR, LIVE_STATES, LIVE_STATUS, PUSH_SENDS, QUALITY, STREAM_PREVIEW,
                     StreamError, WebPreview, input_text, live_state, names_for, push_sends, push_target, quality_of, web_login)


class _StreamEntity(CoordinatorEntity[KanexProCoordinator]):
    _attr_has_entity_name = True

    def __init__(self, coord: KanexProCoordinator, entry: ConfigEntry, name: str, label: str, icon: str):
        super().__init__(coord)
        self.entry = entry
        uid = entry.unique_id or entry.entry_id
        self._attr_unique_id = "%s-%s" % (uid, name)
        self._attr_name = label
        self._attr_icon = icon
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, uid)}, manufacturer="KanexPro", model=coord.box.p["model"], name=entry.title)

    @property
    def strm(self):
        return self.coordinator.stream

    @property
    def st(self):
        return self.coordinator.box.state

    async def _run(self, coro) -> None:
        try:
            await coro
        except (StreamError, LinkError) as err:
            raise HomeAssistantError(str(err)) from err
        finally:
            self.coordinator.async_set_updated_data(dict(self.coordinator.box.state))


def stream_entities(entry: ConfigEntry, platform: str) -> List[Any]:
    coord = entry.runtime_data
    if not names_for(coord.box, platform):
        return []
    return {"switch": lambda: [GoLive(coord, entry)], "select": lambda: [Quality(coord, entry)],
            "sensor": lambda: [LiveStatus(coord, entry), LiveFor(coord, entry), InputNow(coord, entry), PushSends(coord, entry)],
            "camera": lambda: [StreamPreview(coord, entry)]}[platform]()


class GoLive(_StreamEntity, SwitchEntity):
    """On = live (the push on); turning it on sends the push address + key, the main stream Start and the push On."""

    def __init__(self, coord, entry):
        super().__init__(coord, entry, GO_LIVE, "Go live", "mdi:broadcast")

    @property
    def is_on(self):
        s = live_state(self.st)
        return None if s is None else s != "Not live"

    @property
    def extra_state_attributes(self):
        opts = self.entry.options
        try:
            ready = push_target(self.strm.spec, opts) is not None
        except StreamError:
            ready = False
        return {"platform": opts.get("stream_platform") or None, "stream_key_saved": bool(opts.get("stream_key")), "ready": ready}

    async def async_turn_on(self, **kw) -> None:
        await self._run(self.strm.go_live(self.coordinator.link, dict(self.entry.options)))

    async def async_turn_off(self, **kw) -> None:
        await self._run(self.strm.end(self.coordinator.link))


class Quality(_StreamEntity, SelectEntity):
    def __init__(self, coord, entry):
        super().__init__(coord, entry, QUALITY, "Quality", "mdi:quality-high")
        self._attr_options = [p["name"] for p in coord.stream.spec["presets"]] + [CUSTOM]

    @property
    def current_option(self):
        return quality_of(self.strm.spec, self.st, self.strm.codec_back)

    async def async_select_option(self, option: str) -> None:
        await self._run(self.strm.set_quality(self.coordinator.link, option))


class LiveStatus(_StreamEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = list(LIVE_STATES)

    def __init__(self, coord, entry):
        super().__init__(coord, entry, LIVE_STATUS, "Live status", "mdi:access-point")

    @property
    def native_value(self):
        return live_state(self.st)

    @property
    def extra_state_attributes(self):
        return {"push_status": self.st.get("rtmp_status")}


class LiveFor(_StreamEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.DURATION
    _attr_native_unit_of_measurement = UnitOfTime.MINUTES

    def __init__(self, coord, entry):
        super().__init__(coord, entry, LIVE_FOR, "Live for", "mdi:timer-outline")

    @property
    def native_value(self):
        return self.strm.live_for() if live_state(self.st) == LIVE else None


class InputNow(_StreamEntity, SensorEntity):
    def __init__(self, coord, entry):
        super().__init__(coord, entry, INPUT_NOW, "Input signal", "mdi:video-input-hdmi")

    @property
    def native_value(self):
        return input_text(self.st)


class PushSends(_StreamEntity, SensorEntity):
    """What Go live sends: '4K in H.264 for YouTube'. The push is always H.264; a Best 4K (H.265) main stream is switched
    for the push and put back at End (stream.py)."""

    def __init__(self, coord, entry):
        super().__init__(coord, entry, PUSH_SENDS, "Sends", "mdi:upload-network")

    @property
    def native_value(self):
        return push_sends(self.st, self.entry.options)

    @property
    def extra_state_attributes(self):
        return {"h265_back_at_end": self.strm.codec_back is not None}


class StreamPreview(NoPictureCamera, _StreamEntity, Camera):
    """The unit's own 1280x720 web preview, up to 5 frames a second while a card shows it. When the unit gives its gray card
    instead of a picture, KanexPro's still and why (no_picture.py)."""
    _attr_frame_interval = 0.2

    def __init__(self, coord, entry):
        _StreamEntity.__init__(self, coord, entry, STREAM_PREVIEW, "Preview", "mdi:video-image")
        Camera.__init__(self)
        self.preview = WebPreview(async_get_clientsession(coord.hass), entry.data.get(CONF_HOST) or coord.host,
                                  coord.stream.spec, web_login(entry.options), coord.link)
        self._np_start()

    async def async_camera_image(self, width=None, height=None):
        return await self._np_show(await self.preview.picture(), None, self.st)

    @property
    def extra_state_attributes(self):
        self._np_state = self.st
        return dict({"why": self.preview.why} if self.preview.why else {}, **self._np_attrs())
