from __future__ import annotations

from homeassistant.components.text import TextEntity

from .entity import KanexProEntity, ctls_for

PARALLEL_UPDATES = 1


async def async_setup_entry(hass, entry, add):
    add(KanexProText(entry.runtime_data, entry, c) for c in ctls_for(entry, "text"))


class KanexProText(KanexProEntity, TextEntity):
    def __init__(self, *a):
        super().__init__(*a)
        self._attr_native_min = 0
        self._attr_native_max = self.ctl.get("max") or 20
        if self.ctl.get("digits"):
            n = int(self.ctl["digits"])
            self._attr_native_min = self._attr_native_max = n
            self._attr_pattern = r"^[0-9]{%d}$" % n
        self._sent = None

    @property
    def native_value(self):
        r = self.reading
        return self._sent if r is None else r

    async def async_set_value(self, value: str) -> None:
        await self.coordinator.async_set(self.ctl, value)
        self._sent = value
        self.async_write_ha_state()
