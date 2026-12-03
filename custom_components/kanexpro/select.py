from __future__ import annotations

from homeassistant.components.select import SelectEntity

from .entity import KanexProEntity, ctls_for


async def async_setup_entry(hass, entry, add):
    add(KanexProSelect(entry.runtime_data, entry, c) for c in ctls_for(entry, "select"))


class KanexProSelect(KanexProEntity, SelectEntity):
    def __init__(self, *a):
        super().__init__(*a)
        self._attr_options = list(self.ctl["choices"])
        self._sent = None

    @property
    def current_option(self):
        r = self.reading
        return self._sent if r is None else r

    async def async_select_option(self, option: str) -> None:
        await self.coordinator.async_set(self.ctl, option)
        self._sent = option
        self.async_write_ha_state()
