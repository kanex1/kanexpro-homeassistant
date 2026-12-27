"""Where each set-up box is on the network now, so nothing of ours opens a second connection to a box that already has one.

An entry holds what was typed: an IP address or a host name (with or without .local). A box is told by its own address
(the one its open connection is on, else what the name leads to now) and by its own MAC, before anything is dialled. The
address and MAC a box had while it answered are kept in Home Assistant's storage (.storage/kanexpro.places), so a name
that leads nowhere any more, or an old address, is still known to be that box. IPv4 only, as the search.

One address can hold the entries of two boxes: controllers all announce the name controller.local, so an announcement could carry
one controller's MAC with another's address, and an earlier version then moved the first onto the second . So
the entries at an address are split into boxes (boxes_of), each moves with its own encoders and decoders only (async_move), and of
two boxes on one address the one that is not there is a stray: it is not set up, and gets its own address when it is found.
"""
from __future__ import annotations

import asyncio
import ipaddress
import logging
import time
from typing import Any, Dict, List, Optional, Set

from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from . import discovery as disc
from .const import CONF_BOX, CONF_MODEL, DOMAIN
from .discovery import norm_mac, oui

_LOGGER = logging.getLogger(__name__)
KEY = "%s.places" % DOMAIN
_DATA = "%s_places" % DOMAIN
NAME_WAIT = 3.0
_LOOKS = "%s_looks" % DOMAIN
LOOK_FOR = 300.0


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


def boxes_of(entries: List[ConfigEntry], controllers: Dict[str, Any]) -> List[List[ConfigEntry]]:
    """The entries at one address, a list for each box; a controller's own entry comes first, then its encoders and decoders.
    One box answers on one port, so two entries with no box number on the same port are two boxes. (A control expander and the
    boxes on its serial ports are on different ports: one box here.)"""
    def through(e: ConfigEntry) -> str:
        return next((c for c, by in controllers.items() if any(e.data.get(CONF_MODEL) in v for v in by.values())), "")

    def typed(e: ConfigEntry) -> str:
        """The address in an id made from it (MODEL-ADDRESS-BOX)."""
        return next((x for x in (e.unique_id or "").split("-") if ipv4(x)), "")
    alone = [e for e in entries if not e.data.get(CONF_BOX)]
    ports = [e.data.get(CONF_PORT) for e in alone]
    heads = [e for e in alone if ports.count(e.data.get(CONF_PORT)) > 1] or alone[:1]
    out = [[h] for h in heads]
    rest: Dict[str, List[ConfigEntry]] = {}
    for e in entries:
        if e in heads:
            continue
        ctl = through(e) if e.data.get(CONF_BOX) else ""
        own = [g for g in out if g[0].unique_id and (e.unique_id or "").startswith("%s-" % g[0].unique_id)]
        own = own or [g for g in out if not ctl or g[0].data.get(CONF_MODEL) == ctl]
        if len(own) > 1:
            own = [g for g in own if typed(e) and typed(g[0]) == typed(e)]
        (own[0] if len(own) == 1 else rest.setdefault(ctl, [])).append(e)
    return out + list(rest.values())


class Place:
    """One set-up box, at one address or name. ips: its addresses now; last: the one it had when it last answered."""

    def __init__(self, host: str) -> None:
        self.host = host
        self.model = ""
        self.by_mac = False
        self.stray = False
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
    """Each set-up box, once (a controller with its encoders and decoders)."""
    kept = (await _kept(hass))["at"]
    controllers = (await hass.async_add_executor_job(disc.data))["controllers"]
    at: Dict[str, List[ConfigEntry]] = {}
    for e in hass.config_entries.async_entries(DOMAIN):
        host = str(e.data.get(CONF_HOST) or "").strip()
        if host:
            at.setdefault(host, []).append(e)
    places: List[Place] = []
    for host, entries in at.items():
        shared = [_place(host, es, kept, controllers) for es in boxes_of(entries, controllers)]
        places += shared
        if len(shared) > 1:
            await _find_strays(hass, shared)
    names = [p for p in places if p.named]
    for p, got in zip(names, await asyncio.gather(*(addresses_of(p.host) for p in names))):
        p.ips.update(got)
        if not p.here and len(got) == 1:
            p.here = got[0]
    for p in places:
        if not p.named:
            p.here = ipv4(p.host)
            p.ips.add(p.here)
    return places


def _place(host: str, entries: List[ConfigEntry], kept: Dict[str, Any], controllers: Dict[str, Any]) -> Place:
    """One box's place, from its entries and what was kept of it."""
    p = Place(host)
    model = entries[0].data.get(CONF_MODEL) or ""
    p.model = next((c for c, by in controllers.items() if entries[0].data.get(CONF_BOX) and any(model in v for v in by.values())), model)
    for e in entries:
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
        own = own_mac(e.unique_id if (e.unique_id or "").count(":") == 5 else "")
        p.by_mac = p.by_mac or bool(own)
        p.mac = own or p.mac or own_mac(k.get("mac"))
    return p


async def _find_strays(hass: HomeAssistant, shared: List[Place]) -> None:
    """Boxes set up at one address: which of them is there. By the MAC the network shows there, else by the model that answers a
    look. When neither says (two of one model, no MAC), none is a stray."""
    for p in shared:
        if not p.by_mac and any(q is not p and q.mac == p.mac for q in shared):
            p.mac = ""
    host = next((a for p in shared for a in p.ips), "") or ipv4(shared[0].host)
    if not host:
        return
    there = own_mac((await disc.neighbours(hass)).get(host))
    here = [p for p in shared if there and p.mac == there]
    if not here:
        here = [p for p in shared if not (there and p.mac)]
        if len(here) > 1:
            models = await _looks_like(hass, host)
            here = [p for p in here if p.model in models] or here
    for p in shared:
        p.stray = p not in here
        p.live = p.live and not p.stray


async def _looks_like(hass: HomeAssistant, host: str) -> List[str]:
    """The models the box at this address answers as (the read-only look a new box gets), kept for a while."""
    from .search import _found_models
    st = hass.data.setdefault(_LOOKS, {"lock": asyncio.Lock(), "at": {}})
    async with st["lock"]:
        when, models = st["at"].get(host, (0.0, []))
        if not models or time.monotonic() - when > LOOK_FOR:
            d = await hass.async_add_executor_job(disc.data)
            try:
                models = await hass.async_add_executor_job(_found_models, await disc.identify(host, "", "", d), d["fps"])
            except Exception:
                _LOGGER.debug("no answer from %s", host, exc_info=True)
                models = []
            st["at"][host] = (time.monotonic(), models)
        return list(models)


async def async_is_stray(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Another box is at this entry's address, its own is not. Asks nothing unless two boxes are set up there."""
    host = str(entry.data.get(CONF_HOST) or "").strip()
    here = [e for e in hass.config_entries.async_entries(DOMAIN) if str(e.data.get(CONF_HOST) or "").strip() == host]
    if len(here) < 2 or len(boxes_of(here, (await hass.async_add_executor_job(disc.data))["controllers"])) < 2:
        return False
    return any(p.stray and entry.entry_id in p.ids for p in await async_places(hass))


def async_move(hass: HomeAssistant, p: Place, host: str) -> None:
    """This box is at another address: its entry goes there with its own encoders and decoders, and nobody else's."""
    for i in p.ids:
        e = hass.config_entries.async_get_entry(i)
        if e is not None:
            hass.config_entries.async_update_entry(e, data=dict(e.data, **{CONF_HOST: host}))
            hass.config_entries.async_schedule_reload(i)


async def async_keep(hass: HomeAssistant, places: List[Place], macs: Dict[str, str]) -> None:
    """What the network says of each box that answers now (macs: address -> MAC), on the place and in storage."""
    k = await _kept(hass)
    at: Dict[str, Any] = {}
    for p in places:
        if p.stray:
            continue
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
    m = own_mac(mac)
    at = [p for p in places if host in p.ips and not p.stray]
    if at:
        return next((p for p in at if m and p.mac == m), at[0])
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
