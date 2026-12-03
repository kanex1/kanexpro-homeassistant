from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorEntity

from .entity import KanexProEntity, ctls_for


async def async_setup_entry(hass, entry, add):
    add(KanexProBinary(entry.runtime_data, entry, c) for c in ctls_for(entry, "binary_sensor"))


class KanexProBinary(KanexProEntity, BinarySensorEntity):
    @property
    def is_on(self):
        return self.reading
