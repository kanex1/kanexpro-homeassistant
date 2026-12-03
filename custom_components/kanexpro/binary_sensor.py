from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity

from .entity import KanexProEntity, ctls_for
from .health_entity import health_entities

PARALLEL_UPDATES = 0


async def async_setup_entry(hass, entry, add):
    add(KanexProBinary(entry.runtime_data, entry, c) for c in ctls_for(entry, "binary_sensor"))
    add(health_entities(entry, "binary_sensor"))


class KanexProBinary(KanexProEntity, BinarySensorEntity):
    def __init__(self, *a):
        super().__init__(*a)
        if self.ctl.get("ctlrow"):
            self._attr_device_class = BinarySensorDeviceClass.PLUG

    @property
    def is_on(self):
        return self.reading
