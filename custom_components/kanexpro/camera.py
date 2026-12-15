"""An AV-over-IP encoder's live picture as a camera (preview.py): the KanexPro page shows it for the source and for every
display showing that source, and any dashboard can use it like any other camera. Made for an encoder reached on its own
address, and for each encoder of a JPEG 2000 / H.265 controller given its web login in Configure ((b));
nothing is set on any box."""
from __future__ import annotations

from homeassistant.components.camera import Camera
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, entry_role
from .coordinator import KanexProCoordinator
from .preview import CTL_PREVIEW, PREVIEW, Preview, capture_for, ctl_encoders, has_preview, web_login

PARALLEL_UPDATES = 0


def previews_for(entry: ConfigEntry):
    """The cameras this entry makes: its own preview, or one per encoder behind a controller given its web login."""
    box = entry.runtime_data.box
    out = []
    if has_preview(getattr(box, "itself", False), entry_role(entry.data, entry.unique_id)):
        out.append(KanexProPreview(entry.runtime_data, entry))
    out += [KanexProCtlPreview(entry.runtime_data, entry, n) for n in ctl_encoders(entry)]
    return out


async def async_setup_entry(hass, entry, add):
    add(previews_for(entry))


class KanexProPreview(CoordinatorEntity[KanexProCoordinator], Camera):
    _attr_has_entity_name = True
    _attr_name = "Preview"
    _attr_icon = "mdi:video-image"
    _attr_frame_interval = 1.0

    def __init__(self, coord: KanexProCoordinator, entry: ConfigEntry):
        CoordinatorEntity.__init__(self, coord)
        Camera.__init__(self)
        uid = entry.unique_id or entry.entry_id
        self._attr_unique_id = "%s-%s" % (uid, PREVIEW)
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, uid)}, manufacturer="KanexPro", model=coord.box.p["model"], name=entry.title)
        self.preview = Preview(entry.data.get(CONF_HOST) or coord.host)

    async def async_camera_image(self, width=None, height=None):
        return await self.preview.picture()

    @property
    def extra_state_attributes(self):
        return self.preview.state()


class KanexProCtlPreview(CoordinatorEntity[KanexProCoordinator], Camera):
    """Encoder n's picture, made by its controller's own web page (preview.py CtlCapture): read only, one picture at a time
    per controller, at most one every 700 ms."""
    _attr_has_entity_name = True
    _attr_icon = "mdi:video-image"
    _attr_frame_interval = 1.0

    def __init__(self, coord: KanexProCoordinator, entry: ConfigEntry, n: int):
        CoordinatorEntity.__init__(self, coord)
        Camera.__init__(self)
        uid = entry.unique_id or entry.entry_id
        self.n = n
        self._attr_name = "Encoder %d preview" % n
        self._attr_unique_id = "%s-%s" % (uid, CTL_PREVIEW % n)
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, uid)}, manufacturer="KanexPro", model=coord.box.p["model"], name=entry.title)
        self.host = entry.data.get(CONF_HOST) or coord.host
        self.login = web_login(entry.options)

    def _row(self):
        return ((getattr(self.coordinator.box, "ctl_seen", None) or {}).get("enc") or {}).get(self.n) or {}

    async def async_camera_image(self, width=None, height=None):
        row = self._row()
        if not row.get("ip") or self.login is None:
            return None
        return await capture_for(self.hass, self.host, self.login).picture(row["ip"], row.get("snap") or "")

    @property
    def extra_state_attributes(self):
        row = self._row()
        if not row.get("ip") or self.login is None:
            return {"via": "controller"}
        return capture_for(self.hass, self.host, self.login).state(row["ip"])
