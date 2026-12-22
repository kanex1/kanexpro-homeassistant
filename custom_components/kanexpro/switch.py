from __future__ import annotations

from homeassistant.components.switch import SwitchEntity

from .entity import KanexProEntity, ctls_for
from .stream_entity import stream_entities

PARALLEL_UPDATES = 1


async def async_setup_entry(hass, entry, add):
    add(KanexProSwitch(entry.runtime_data, entry, c) for c in ctls_for(entry, "switch"))
    add(stream_entities(entry, "switch"))


class KanexProSwitch(KanexProEntity, SwitchEntity):
    def __init__(self, *a):
        super().__init__(*a)
        self._sent = None
        self._attr_assumed_state = not self.ctl.get("key")

    @property
    def is_on(self):
        r = self.reading
        return self._sent if r is None else r

    async def async_turn_on(self, **kw) -> None:
        await self.coordinator.async_set(self.ctl, True)
        self._sent = True
        self.async_write_ha_state()

    async def async_turn_off(self, **kw) -> None:
        await self.coordinator.async_set(self.ctl, False)
        self._sent = False
        self.async_write_ha_state()
