from __future__ import annotations

from homeassistant.components.select import SelectEntity

from .entity import KanexProEntity, ctls_for
from .stream_entity import stream_entities
from .view import encoders_for

PARALLEL_UPDATES = 1


async def async_setup_entry(hass, entry, add):
    add(KanexProSelect(entry.runtime_data, entry, c) for c in ctls_for(entry, "select"))
    add(stream_entities(entry, "select"))


class KanexProSelect(KanexProEntity, SelectEntity):
    def __init__(self, *a):
        super().__init__(*a)
        self._attr_options = list(self.ctl["choices"])
        self._sent = None
        self._pick_listed = any(str(c).startswith("Encoder ") for c in self._attr_options)

    @property
    def options(self):
        now = encoders_for(self.coordinator.box, self.ctl) if self._pick_listed else None
        if now is None:
            return self._attr_options
        encs = {"Encoder %d" % n for n in now}
        cur = self.current_option
        out = [c for c in self._attr_options if c in encs or c == cur or c.lower() in ("nothing", "off", "none")]
        return out or self._attr_options

    @property
    def current_option(self):
        r = self.reading
        return self._sent if r is None else r

    async def async_select_option(self, option: str) -> None:
        await self.coordinator.async_set(self.ctl, option)
        self._sent = option
        self.async_write_ha_state()
