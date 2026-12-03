"""The "Health" group every box gets: online, last reply, errors since start, and a "Send
diagnostics" button that writes the dump (the same text as the config entry's diagnostics) to the log.
These read the link's own record (health.py): nothing is asked of the box. They stay available while the box is
offline, which is when they matter."""
from __future__ import annotations

import json
import logging
from datetime import datetime, timezone

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.components.button import ButtonEntity
from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, EntityCategory
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import KanexProCoordinator
from .health import dump, hide

_LOGGER = logging.getLogger(__name__)
HEALTH_PREFIX = "health_"


def addresses(coord: KanexProCoordinator, entry: ConfigEntry):
    return [entry.data.get(CONF_HOST, ""), coord.host]


def health_dump(coord: KanexProCoordinator, entry: ConfigEntry):
    box = coord.box
    return dump(box.p["model"], box.p.get("version", ""), coord.link.health, dict(box.state), addresses(coord, entry))


class HealthEntity(CoordinatorEntity[KanexProCoordinator]):
    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    what = ""
    label = ""

    def __init__(self, coord: KanexProCoordinator, entry: ConfigEntry):
        super().__init__(coord)
        self.entry = entry
        uid = entry.unique_id or entry.entry_id
        self._attr_unique_id = "%s-%s%s" % (uid, HEALTH_PREFIX, self.what)
        self._attr_name = self.label
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, uid)}, manufacturer="KanexPro", model=coord.box.p["model"], name=entry.title)

    @property
    def available(self) -> bool:
        return True

    @property
    def health(self):
        return self.coordinator.link.health


class HealthOnline(HealthEntity, BinarySensorEntity):
    what, label = "online", "Health online"
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY

    @property
    def is_on(self):
        if self.health.online is None:
            return None
        return bool(self.coordinator.last_update_success)


class HealthLastReply(HealthEntity, SensorEntity):
    what, label = "last_reply", "Health last reply"
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_entity_registry_enabled_default = False

    @property
    def native_value(self):
        t = self.health.last_reply
        return None if t is None else datetime.fromtimestamp(t, timezone.utc)


class HealthErrors(HealthEntity, SensorEntity):
    what, label = "errors", "Health errors since start"
    _attr_state_class = SensorStateClass.TOTAL_INCREASING

    @property
    def native_value(self):
        return self.health.errors

    @property
    def extra_state_attributes(self):
        return {"refused": self.health.refused, "no_answer": self.health.no_answer}


class SendDiagnostics(HealthEntity, ButtonEntity):
    what, label = "send_diagnostics", "Send diagnostics"

    async def async_press(self) -> None:
        _LOGGER.warning("KanexPro %s diagnostics: %s", hide(self.entry.title, addresses(self.coordinator, self.entry)), json.dumps(health_dump(self.coordinator, self.entry), indent=1, default=str))


def health_entities(entry: ConfigEntry, platform: str):
    coord = entry.runtime_data
    kinds = {"binary_sensor": [HealthOnline], "sensor": [HealthLastReply, HealthErrors], "button": [SendDiagnostics]}.get(platform, [])
    return [k(coord, entry) for k in kinds]
