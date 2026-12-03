from __future__ import annotations

from homeassistant.components.button import ButtonEntity

from .entity import KanexProEntity, ctls_for
from .health_entity import health_entities

PARALLEL_UPDATES = 1


async def async_setup_entry(hass, entry, add):
    add(KanexProButton(entry.runtime_data, entry, c) for c in ctls_for(entry, "button"))
    add(health_entities(entry, "button"))


class KanexProButton(KanexProEntity, ButtonEntity):
    async def async_press(self) -> None:
        await self.coordinator.async_set(self.ctl)
