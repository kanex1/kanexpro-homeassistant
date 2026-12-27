"""The outputs' own levels of a box whose regular reads leave them out, asked one at a time so what is shown, and what a
voice assistant's "turn it up" counts from, is never more than a minute old.

One question a minute for each output, the outputs' turns spread evenly over the minute. A turn waits behind every change a
person makes. It is skipped, never made up for, while the last regular reads did not say the box is on and well: in standby,
no answer, E00, or a slow answer. A level that could not be asked again in time is not shown any more."""
from __future__ import annotations

import logging
import time
from datetime import timedelta
from typing import Any, Dict, List, Optional, Tuple

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.event import async_call_later, async_track_time_interval

from .link import LinkError

_LOGGER = logging.getLogger(__name__)
EVERY = 60.0
GRACE = 5.0
MOST = 6


def asked(box: Any) -> List[Dict[str, Any]]:
    """The output levels to ask for: all of a box's, when a volume zone's level is among those no regular read reports."""
    if not hasattr(box, "level_ask"):
        return []
    out = [c for c in box.ctls() if "out" in (c.get("fixed") or {}) and box.level_ask(c)]
    zones = {z["volume"] for z in box.p.get("zones") or [] if isinstance(z.get("volume"), str)}
    return out if len(out) <= MOST and any(c["name"] in zones for c in out) else []


class Levels:
    def __init__(self, coord: Any):
        self.coord = coord
        self.ctls = asked(coord.box)
        self.names = {c["name"] for c in self.ctls}
        self.got: Dict[str, Tuple[float, float]] = {}
        self.at = 0
        self.asking = False
        self._late: Dict[str, Any] = {}

    def heard(self, ctl: Dict[str, Any], value: Optional[float]) -> None:
        """The box said this level, or took it."""
        if ctl["name"] in self.names and value is not None:
            self.got[ctl["name"]] = (value, time.monotonic())

    def level(self, ctl: Dict[str, Any]) -> Optional[float]:
        """The level to show: None once it is older than a minute."""
        v = self.got.get(ctl["name"])
        return v[0] if v is not None and time.monotonic() - v[1] <= EVERY + GRACE else None

    def start(self, hass: HomeAssistant, entry: Any) -> None:
        if not self.ctls:
            return
        self.hass = hass
        entry.async_on_unload(async_track_time_interval(hass, self.turn, timedelta(seconds=EVERY / len(self.ctls)), cancel_on_shutdown=True))
        entry.async_on_unload(self.stop)

    @callback
    def stop(self) -> None:
        for off in self._late.values():
            off()
        self._late.clear()

    async def turn(self, _now: Any = None) -> None:
        """The next output's question."""
        ctl = self.ctls[self.at]
        self.at = (self.at + 1) % len(self.ctls)
        v = None
        if not self.asking:
            self.asking = True
            try:
                v = await self.coord.link.quiet_level(ctl, GRACE)
            except LinkError as err:
                _LOGGER.debug("%s: %s was not read (%s)", self.coord.host, ctl["name"], err)
            finally:
                self.asking = False
        if v is None:
            self._expire(ctl["name"])
            return
        old = self.level(ctl)
        self.heard(ctl, v)
        if v != old:
            self.coord.async_update_listeners()

    def _expire(self, name: str) -> None:
        """Not read in its turn: what it shows is taken down when it is a minute old."""
        had = self.got.get(name)
        if had is None:
            return
        off = self._late.pop(name, None)
        if off is not None:
            off()

        @callback
        def over(_now: Any) -> None:
            self._late.pop(name, None)
            self.coord.async_update_listeners()
        self._late[name] = async_call_later(self.hass, max(0.0, EVERY + GRACE - (time.monotonic() - had[1])) + 0.1, over)
