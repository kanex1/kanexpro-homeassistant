"""Our own search for KanexPro boxes, for where Home Assistant's own discovery cannot see them.

Home Assistant starts a KanexPro card by itself for a DHCP request from our maker prefix and for our boxes' announced
names (manifest dhcp / zeroconf). Where it cannot see DHCP (Home Assistant Core on a Mac, or in Docker without host
networking) and a box announces nothing, this finds it: Home Assistant's own networks (a /22 at most around its own
address), a connect check on our control ports (open and close, nothing sent; a few at a time), then the same read-only
look a DHCP card gets (discovery.identify). Each box it names becomes a Discovered card, as if Home Assistant had found
it. Runs when someone picks Search the network, and once any box is set up, 30 seconds later and every 6 hours.
A box already set up is left alone, by address or by name (places.py): some boxes take one connection at a time, and Home
Assistant's own is open.

A box on a control expander's serial port has no network of its own: a set-up CR-EXPAND asks each of its serial ports
the identity questions (reads only) and offers a card for the box that answers.
"""
from __future__ import annotations

import asyncio
import logging
from datetime import timedelta
from typing import Any, Callable, Dict, List, Optional

from homeassistant.config_entries import SOURCE_INTEGRATION_DISCOVERY, ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PORT, EVENT_HOMEASSISTANT_STOP
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import discovery_flow
from homeassistant.helpers.event import async_call_later, async_track_time_interval

from . import discovery as disc
from .const import CONF_MODEL, DOMAIN
from .core import load_profile, models
from .discovery import candidates, identify, serial_look
from .discovery import data as disc_data
from .places import async_keep, async_places, went, whose
from .strangers import answered as gave_answer, async_let_be, async_note

_LOGGER = logging.getLogger(__name__)

FIRST = 30
EVERY = timedelta(hours=6)
LOOKS_AT_ONCE = 8
_KEY = "kanexpro_search"


def reachable(model: str) -> bool:
    """Can a box of this model be set up at its own address? A box driven through its controller only when it has a
    web port of its own (Connect to = The box itself)."""
    p = load_profile(model)
    return not p["wire"].get("box") or bool(p.get("box_itself"))


def _found_models(res: Dict[str, Any], fps: List[Dict[str, Any]]) -> List[str]:
    return candidates(res, fps, models(), reachable)


async def async_networks(hass: HomeAssistant) -> List[Any]:
    """Home Assistant's own IPv4 networks: (address, prefix) of each enabled adapter."""
    try:
        from homeassistant.components import network
        adapters = await network.async_get_adapters(hass)
    except Exception:
        _LOGGER.debug("no network adapters", exc_info=True)
        return []
    return [(a["address"], a["network_prefix"]) for ad in adapters if ad.get("enabled") for a in ad.get("ipv4") or []]


def _known_hosts(hass: HomeAssistant) -> List[str]:
    """Addresses already set up (or ignored), and those with a KanexPro card already up."""
    out = [e.data.get(CONF_HOST) for e in hass.config_entries.async_entries(DOMAIN, include_ignore=True)]
    out += [(f.get("context") or {}).get("kanexpro_host") for f in hass.config_entries.flow.async_progress_by_handler(DOMAIN)]
    return [h for h in out if h]


async def async_search(hass: HomeAssistant, on_found: Optional[Callable[[Dict[str, Any]], None]] = None,
                       person: bool = False) -> List[Dict[str, Any]]:
    """Look for KanexPro boxes on Home Assistant's own networks; each one the look names: {host, models, name}.
    on_found: called with each box as soon as its own look names it, not when the whole search ends (a search of the
    Office /22 takes about 140 s; the 12-20 walk gave it 90 s and saw nothing offered).
    person: somebody picked Search the network, so a box known to be none of ours is asked too (strangers.py)."""
    d = await hass.async_add_executor_job(disc_data)
    nets = await async_networks(hass)
    own = [a for a, _ in nets]
    places = await async_places(hass)
    table = await disc.neighbours(hass)
    await async_keep(hass, places, table)
    theirs = [h for p in places for h in p.ips]
    theirs += [h for h, m in table.items() if any(p.live and whose([p], h, m) for p in places)]
    hosts = disc.hosts_of(nets, own=own + _known_hosts(hass) + theirs)
    if not hosts:
        return []
    ports = list(d.get("scan_ports") or [])
    answered = await disc.sweep(hosts, ports)
    macs = await disc.neighbours(hass)
    again = disc.quiet_hosts(hosts, answered, macs)
    if again:
        answered.update(await disc.sweep(again, ports, every_port=True))
    order = sorted(answered, key=lambda h: tuple(int(x) for x in h.split(".")))
    seen_mac: set = set()
    hosts_once: List[str] = []
    for h in order:
        m = macs.get(h, "")
        if m and m in seen_mac:
            continue
        seen_mac.add(m) if m else None
        hosts_once.append(h)
    sem = asyncio.Semaphore(LOOKS_AT_ONCE)
    found: List[Dict[str, Any]] = []

    async def look(host: str) -> None:
        p = whose(places, host, macs.get(host, ""))
        if p is not None:
            if went(p, host, macs.get(host, "")):
                e = hass.config_entries.async_get_entry(p.ids[0])
                f = {"host": host, "models": [e.data.get(CONF_MODEL)] if e else [], "mac": macs[host]}
                found.append(f)
                if on_found is not None:
                    on_found(f)
            return
        mac = macs.get(host, "")
        if not person and await async_let_be(hass, host, mac):
            return
        async with sem:
            try:
                res = await identify(host, mac, "", d)
            except Exception:
                _LOGGER.debug("no answer from %s", host, exc_info=True)
                res = {}
        cands = await hass.async_add_executor_job(_found_models, res, d["fps"]) if res else []
        if not cands:
            await async_note(hass, host, mac, answered=gave_answer(res))
        if cands:
            f = {"host": host, "models": cands, "mac": macs.get(host, "")}
            found.append(f)
            if on_found is not None:
                on_found(f)
    await asyncio.gather(*(look(h) for h in hosts_once))
    found.sort(key=lambda f: tuple(int(x) for x in f["host"].split(".")))
    return found


@callback
def async_offer(hass: HomeAssistant, found: List[Dict[str, Any]]) -> None:
    """Each box found: a Discovered card (the flow's integration_discovery step, kind scan)."""
    for f in found:
        discovery_flow.async_create_flow(hass, DOMAIN, context={"source": SOURCE_INTEGRATION_DISCOVERY},
                                         data={"kind": "scan", "host": f["host"], "models": list(f["models"]), "mac": f.get("mac") or ""})


async def _run(hass: HomeAssistant) -> None:
    st = hass.data.get(_KEY)
    if not st or st.get("running"):
        return
    st["running"] = True
    try:
        await async_search(hass, on_found=lambda f: async_offer(hass, [f]))
    except Exception:
        _LOGGER.debug("search failed", exc_info=True)
    finally:
        st["running"] = False


@callback
def async_start(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """The background search, once for all KanexPro entries: 30 seconds after the first is set up, then every 6 hours;
    stopped with the last one (or when Home Assistant stops)."""
    st = hass.data.get(_KEY)
    if st is None:
        st = hass.data[_KEY] = {"entries": set(), "unsubs": [], "running": False}

        @callback
        def go(_now: Any = None) -> None:
            hass.async_create_background_task(_run(hass), "kanexpro search")
        st["unsubs"] = [async_call_later(hass, FIRST, go), async_track_time_interval(hass, go, EVERY),
                        hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STOP, lambda _e: _stop(hass))]
    st["entries"].add(entry.entry_id)

    @callback
    def done() -> None:
        s = hass.data.get(_KEY)
        if s is None:
            return
        s["entries"].discard(entry.entry_id)
        if not s["entries"]:
            _stop(hass, stopping=False)
    entry.async_on_unload(done)


@callback
def _stop(hass: HomeAssistant, stopping: bool = True) -> None:
    st = hass.data.pop(_KEY, None)
    if not st:
        return
    for i, u in enumerate(st["unsubs"]):
        if stopping and i == 2:
            continue
        try:
            u()
        except Exception:
            pass


def _serial_uid(entry: ConfigEntry, port: int) -> str:
    return "%s-serial%d" % (entry.unique_id or entry.data.get(CONF_HOST), port)


async def async_serial_look(hass: HomeAssistant, entry: ConfigEntry) -> int:
    """A set-up control expander: ask each serial port not already set up what is on it (reads only); a card for each
    box that answers as one of our models. How many new cards."""
    d = await hass.async_add_executor_job(disc_data)
    ports = (d.get("serial") or {}).get(entry.data.get(CONF_MODEL)) or []
    host = entry.data[CONF_HOST]
    have = await hass.async_add_executor_job(models)
    n = 0
    for port in ports:
        uid = _serial_uid(entry, port)
        if any(e.unique_id == uid or (e.data.get(CONF_HOST) == host and e.data.get(CONF_PORT) == port)
               for e in hass.config_entries.async_entries(DOMAIN, include_ignore=True)):
            continue
        if any((f.get("context") or {}).get("unique_id") == uid for f in hass.config_entries.flow.async_progress_by_handler(DOMAIN)):
            continue
        try:
            got = [m for m in await serial_look(host, port, d) if m in have]
        except Exception:
            _LOGGER.debug("serial look %s:%s", host, port, exc_info=True)
            continue
        if got:
            discovery_flow.async_create_flow(hass, DOMAIN, context={"source": SOURCE_INTEGRATION_DISCOVERY}, data={
                "kind": "serial", "host": host, "port": port, "models": got, "uid": uid,
                "via": entry.data.get(CONF_MODEL)})
            n += 1
    return n


@callback
def async_start_serial(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """A control expander: its serial ports looked at a minute after it is set up, then every 6 hours."""
    if entry.data.get(CONF_MODEL) not in ("CR-EXPAND1", "CR-EXPAND4"):
        return

    @callback
    def go(_now: Optional[Any] = None) -> None:
        entry.async_create_background_task(hass, async_serial_look(hass, entry), "kanexpro serial look")
    entry.async_on_unload(async_call_later(hass, 60, go))
    entry.async_on_unload(async_track_time_interval(hass, go, EVERY))
