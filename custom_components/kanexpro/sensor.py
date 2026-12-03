from __future__ import annotations

from homeassistant.components.sensor import SensorEntity

from .entity import KanexProEntity, ctls_for


async def async_setup_entry(hass, entry, add):
    add(KanexProSensor(entry.runtime_data, entry, c) for c in ctls_for(entry, "sensor"))


class KanexProSensor(KanexProEntity, SensorEntity):
    @property
    def native_value(self):
        return self.reading
