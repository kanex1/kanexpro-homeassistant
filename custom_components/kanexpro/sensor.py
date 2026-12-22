from __future__ import annotations

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass

from .entity import KanexProEntity, ctls_for
from .health_entity import health_entities
from .stream_entity import stream_entities
from .view import SOURCE_STATES, box_count, is_controller

PARALLEL_UPDATES = 0


async def async_setup_entry(hass, entry, add):
    add(KanexProSensor(entry.runtime_data, entry, c) for c in ctls_for(entry, "sensor"))
    add(health_entities(entry, "sensor"))
    add(stream_entities(entry, "sensor"))


class KanexProSensor(KanexProEntity, SensorEntity):
    def __init__(self, *a):
        super().__init__(*a)
        self._count = self.ctl.get("key") == "boxes" and is_controller(self.coordinator.box.p)
        if self.ctl.get("ctlrow"):
            self._attr_device_class = SensorDeviceClass.ENUM
            self._attr_options = list(SOURCE_STATES)
            self._attr_icon = "mdi:video-input-hdmi"
        elif self._count:
            self._attr_native_unit_of_measurement = "boxes"
            self._attr_state_class = SensorStateClass.MEASUREMENT
            self._attr_icon = "mdi:lan"

    @property
    def native_value(self):
        if self._count:
            return box_count(self.coordinator.box)
        return self.reading
