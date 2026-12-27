from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode

from .entity import KanexProEntity, ctls_for

PARALLEL_UPDATES = 1


async def async_setup_entry(hass, entry, add):
    add(KanexProNumber(entry.runtime_data, entry, c) for c in ctls_for(entry, "number"))


class KanexProNumber(KanexProEntity, NumberEntity):
    def __init__(self, *a):
        super().__init__(*a)
        self._attr_native_min_value = self.ctl["min"]
        self._attr_native_max_value = self.ctl["max"]
        self._attr_native_step = 1
        self._attr_mode = NumberMode.SLIDER if self.ctl["max"] - self.ctl["min"] <= 256 else NumberMode.BOX
        self._sent = None

    @property
    def native_value(self):
        if self.level_asked:
            return self.coordinator.levels.level(self.ctl)
        r = self.reading
        return self._sent if r is None else r

    async def async_set_native_value(self, value: float) -> None:
        await self.coordinator.async_set(self.ctl, value)
        self._sent = int(round(value))
        self.async_write_ha_state()
