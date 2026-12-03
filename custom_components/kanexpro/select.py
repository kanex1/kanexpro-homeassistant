from __future__ import annotations

from homeassistant.components.select import SelectEntity

from .entity import KanexProEntity, ctls_for
from .view import listed

PARALLEL_UPDATES = 1


async def async_setup_entry(hass, entry, add):
    add(KanexProSelect(entry.runtime_data, entry, c) for c in ctls_for(entry, "select"))


class KanexProSelect(KanexProEntity, SelectEntity):
    def __init__(self, *a):
        super().__init__(*a)
        self._attr_options = list(self.ctl["choices"])
        self._sent = None
        self._pick_listed = listed(self.coordinator.box) is not None and any(str(c).startswith("Encoder ") for c in self._attr_options)

    @property
    def options(self):
        if not self._pick_listed:
            return self._attr_options
        now = listed(self.coordinator.box) or set()
        encs = {"Encoder %d" % n for r, n in now if r == "enc"}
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
