"""An AV-over-IP encoder's live picture as a camera (preview.py): the KanexPro page shows it for the source and for every
display showing that source, and any dashboard can use it like any other camera. Made only for an encoder reached on its
own address; nothing is set on the box."""
from __future__ import annotations

from homeassistant.components.camera import Camera
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, entry_role
from .coordinator import KanexProCoordinator
from .preview import PREVIEW, Preview, has_preview

PARALLEL_UPDATES = 0


def previews_for(entry: ConfigEntry):
    """The one preview camera this entry makes, or none."""
    box = entry.runtime_data.box
    if not has_preview(getattr(box, "itself", False), entry_role(entry.data, entry.unique_id)):
        return []
    return [KanexProPreview(entry.runtime_data, entry)]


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
