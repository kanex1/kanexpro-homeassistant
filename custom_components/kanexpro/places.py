"""Where each set-up box is on the network now, so nothing of ours opens a second connection to a box that already has one.

An entry holds what was typed: an IP address or a host name (with or without .local). A box is told by its own address
(the one its open connection is on, else what the name leads to now) and by its own MAC, before anything is dialled. The
address and MAC a box had while it answered are kept in Home Assistant's storage (.storage/kanexpro.places), so a name
that leads nowhere any more, or an old address, is still known to be that box. IPv4 only, as the search.
"""
from __future__ import annotations

import asyncio
import ipaddress
import logging
from typing import Any, Dict, List, Optional, Set

from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from .const import DOMAIN
from .discovery import norm_mac, oui

_LOGGER = logging.getLogger(__name__)
KEY = "%s.places" % DOMAIN
_DATA = "%s_places" % DOMAIN
NAME_WAIT = 3.0


def ipv4(text: Any) -> str:
    """The text as an IPv4 address, or "" when it is not one (a host name, IPv6)."""
    try:
        return str(ipaddress.IPv4Address(str(text or "").strip()))
    except ValueError:
        return ""


def own_mac(mac: Any) -> str:
    """The MAC when it is of our boxes' blocks, else "": behind a Wi-Fi extender every device can show the extender's."""
    m = norm_mac(str(mac or ""))
    return m if m and oui(m) == "6cdffb" else ""


class Place:
    """One set-up address or name, and the box there. ips: its addresses now; last: the one it had when it last answered."""

    def __init__(self, host: str) -> None:
        self.host = host
        self.ids: List[str] = []
        self.ips: Set[str] = set()
        self.here = ""
        self.last = ""
        self.mac = ""
        self.live = False

    @property
    def named(self) -> bool:
        return not ipv4(self.host)


async def _kept(hass: HomeAssistant) -> Dict[str, Any]:
    k = hass.data.get(_DATA)
    if k is None:
        store: Store = Store(hass, 1, KEY)
        data = await store.async_load()
        k = hass.data.setdefault(_DATA, {"store": store, "at": dict(data or {})})
    return k


async def addresses_of(name: str) -> List[str]:
    """The IPv4 addresses a name leads to now, looked up the way the connection itself does; none when it leads nowhere."""
    try:
        got = await asyncio.wait_for(asyncio.get_running_loop().getaddrinfo(name, None), NAME_WAIT)
    except (OSError, UnicodeError, asyncio.TimeoutError):
        return []
    return list(dict.fromkeys(a for a in (ipv4(x[4][0]) for x in got) if a))


def _coordinator(entry: ConfigEntry) -> Any:
    return getattr(entry, "runtime_data", None) if entry.state is ConfigEntryState.LOADED else None


async def async_places(hass: HomeAssistant) -> List[Place]:
    """Each address or name that is set up, once (a controller and its encoders and decoders are at one)."""
    kept = (await _kept(hass))["at"]
    by: Dict[str, Place] = {}
    for e in hass.config_entries.async_entries(DOMAIN):
        host = str(e.data.get(CONF_HOST) or "").strip()
        if not host:
            continue
        p = by.setdefault(host, Place(host))
        p.ids.append(e.entry_id)
        coord = _coordinator(e)
        if coord is not None and coord.last_update_success:
            p.live = True
            at = ipv4(getattr(coord.link, "peer", ""))
            if at:
                p.here = at
                p.ips.add(at)
        k = kept.get(e.entry_id) or {}
        p.last = p.last or k.get("ip") or ""
        p.mac = own_mac(e.unique_id if (e.unique_id or "").count(":") == 5 else "") or p.mac or own_mac(k.get("mac"))
    names = [p for p in by.values() if p.named]
    for p, got in zip(names, await asyncio.gather(*(addresses_of(p.host) for p in names))):
        p.ips.update(got)
        if not p.here and len(got) == 1:
            p.here = got[0]
    for p in by.values():
        if not p.named:
            p.here = ipv4(p.host)
            p.ips.add(p.here)
    return list(by.values())


async def async_keep(hass: HomeAssistant, places: List[Place], macs: Dict[str, str]) -> None:
    """What the network says of each box that answers now (macs: address -> MAC), on the place and in storage."""
    k = await _kept(hass)
    at: Dict[str, Any] = {}
    for p in places:
        if p.live and p.here:
            p.last = p.here
            p.mac = own_mac(macs.get(p.here)) or p.mac
        if p.last or p.mac:
            at.update({i: {"ip": p.last, "mac": p.mac} for i in p.ids})
    if at != k["at"]:
        k["at"] = at
        await k["store"].async_save(at)


def whose(places: List[Place], host: str, mac: str) -> Optional[Place]:
    """The set-up box at this address: by the address, then by the MAC; with no MAC to go by, a name that leads nowhere is
    taken to be the box that was last at that address."""
    for p in places:
        if host in p.ips:
            return p
    m = own_mac(mac)
    for p in places:
        if m and p.mac == m:
            return p
    for p in places:
        if p.last == host and not p.ips and not (m and p.mac):
            return p
    return None


def went(p: Place, host: str, mac: str) -> bool:
    """The box of this entry is at this other address now: its MAC is there, and what is set up gets no answer."""
    m = own_mac(mac)
    return bool(m and p.mac == m and host not in p.ips and not p.live)
