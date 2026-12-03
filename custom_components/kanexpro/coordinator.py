"""Polls one box's reads and keeps its link."""
from __future__ import annotations

import logging
from datetime import timedelta
from typing import Any, Dict

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import DOMAIN, EVENT
from .core import Box
from .link import LinkError, link_for

_LOGGER = logging.getLogger(__name__)


class KanexProCoordinator(DataUpdateCoordinator):
    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, box: Any, host: str, port: int, poll: int):
        super().__init__(hass, _LOGGER, config_entry=entry, name="%s %s" % (DOMAIN, entry.title), update_interval=timedelta(seconds=poll))
        self.box = box
        self.host = host
        self.link = link_for(box, host, port, self._event)

    @callback
    def _event(self, ev: Dict[str, Any]) -> None:
        self.hass.bus.async_fire(EVENT, dict(ev, model=self.box.p["model"], host=self.host))
        self.async_set_updated_data(dict(self.box.state))

    async def _async_update_data(self) -> Dict[str, Any]:
        try:
            await self.link.poll()
        except LinkError as err:
            raise UpdateFailed(str(err)) from err
        return dict(self.box.state)

    async def async_set(self, ctl: Dict[str, Any], value: Any = None) -> None:
        try:
            await self.link.set(ctl, value)
        except (LinkError, ValueError) as err:
            raise HomeAssistantError(str(err)) from err
        self.async_set_updated_data(dict(self.box.state))
