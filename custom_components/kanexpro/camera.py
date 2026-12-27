"""An AV-over-IP encoder's live picture as a camera (preview.py): the KanexPro page shows it for the source and for every
display showing that source, and any dashboard can use it like any other camera. Made for an encoder reached on its own
address, and for each encoder a JPEG 2000 / H.265 / SDVoE controller lists : read from the encoder itself
where its address can be reached, else from the controller's own web page, which sits on the encoders' video network.
No login is needed unless the controller's page asks for one (Configure). Nothing is set on any box; a picture is read
only when something asks this camera for one."""
from __future__ import annotations

import time

from homeassistant.components.camera import Camera
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, entry_role
from .coordinator import KanexProCoordinator
from .no_picture import NoPictureCamera, look
from .preview import (CTL_PREVIEW, NO_SIGNAL_KIND, PREVIEW, SKIP_SNAP_S, Preview, capture_for, ctl_encoders, has_preview, ip_plain,
                      link_local, placeholder, web_login)

PARALLEL_UPDATES = 0


def previews_for(entry: ConfigEntry):
    """The cameras this entry makes: its own preview, or one per encoder a picture-making controller lists."""
    box = entry.runtime_data.box
    out = []
    if has_preview(getattr(box, "itself", False), entry_role(entry.data, entry.unique_id)):
        out.append(KanexProPreview(entry.runtime_data, entry))
    out += [KanexProCtlPreview(entry.runtime_data, entry, n) for n in ctl_encoders(entry)]
    return out


async def async_setup_entry(hass, entry, add):
    from .stream_entity import stream_entities
    add(previews_for(entry))
    add(stream_entities(entry, "camera"))


class _EncoderCamera(NoPictureCamera):
    """An encoder's frames: its firmware's "no signal" picture becomes KanexPro's still, any other stand-in no picture."""

    async def _np_encoder(self, jpg, kind=""):
        kind = kind or placeholder(jpg)
        if kind == NO_SIGNAL_KIND:
            return await self._np_show(None, True, {"signal": "no"})
        if jpg is not None and (kind or await self.hass.async_add_executor_job(look, jpg)):
            jpg = None
        return await self._np_show(jpg, False if jpg is not None else None, {})


class KanexProPreview(_EncoderCamera, CoordinatorEntity[KanexProCoordinator], Camera):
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
        self._np_start()

    async def async_camera_image(self, width=None, height=None):
        return await self._np_encoder(await self.preview.picture())

    @property
    def extra_state_attributes(self):
        return dict(self.preview.state(), **self._np_attrs())


class KanexProCtlPreview(_EncoderCamera, CoordinatorEntity[KanexProCoordinator], Camera):
    """Encoder n's picture. An address Home Assistant can reach (not 169.254.x.x) is asked itself first, like an encoder on
    its own address; otherwise, or when that gives none, the controller's own web page makes it (preview.py CtlCapture):
    read only, one picture at a time per controller, at most one every 700 ms."""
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
        self.model = coord.box.p.get("model")
        self._direct = None
        self._no_direct = (None, 0.0)
        self._np_start()

    def _row(self):
        return ((getattr(self.coordinator.box, "ctl_seen", None) or {}).get("enc") or {}).get(self.n) or {}

    async def _itself(self, ip: str):
        """The picture from the encoder's own address, when it is one this host can reach at all."""
        ip = ip_plain(ip)
        if not ip or link_local(ip):
            return None
        if self._no_direct[0] == ip and time.monotonic() < self._no_direct[1]:
            return None
        if self._direct is None or self._direct[0] != ip:
            self._direct = (ip, Preview(ip))
        jpg = await self._direct[1].picture()
        if jpg is None:
            self._no_direct = (ip, time.monotonic() + SKIP_SNAP_S)
        return jpg

    async def async_camera_image(self, width=None, height=None):
        row = self._row()
        if not row.get("ip"):
            return None
        jpg = await self._itself(row["ip"])
        if jpg is not None:
            return await self._np_encoder(jpg)
        cap = capture_for(self.hass, self.host, self.login, self.model)
        jpg = await cap.picture(row["ip"], row.get("snap") or "")
        return await self._np_encoder(jpg, "" if jpg is not None else cap.kind.get(ip_plain(row["ip"]), ""))

    @property
    def extra_state_attributes(self):
        return dict(self._from(), **self._np_attrs())

    def _from(self):
        row = self._row()
        if not row.get("ip"):
            return {"via": "controller"}
        if self._direct is not None and self._direct[0] == ip_plain(row["ip"]) and self._direct[1].last_ok and not self._direct[1].fails:
            return dict(self._direct[1].state(), via="encoder")
        return capture_for(self.hass, self.host, self.login, self.model).state(row["ip"])
