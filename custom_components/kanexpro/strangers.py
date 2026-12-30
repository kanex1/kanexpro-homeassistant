"""What answered our look as none of our models, so it is not asked again and again .

Home Assistant hands over a box at each announcement and each DHCP request, and our own search comes by every 6 hours. A box that
answered and is none of our models is left alone from then on, by its MAC, until it has a new address or name, or this integration is
a new version. One of our own maker block is asked a second time, as it may have been starting. A box that gave no answer is asked
later, after longer and longer pauses. Search the network, which a person starts, always asks. Kept in Home Assistant's storage
(.storage/kanexpro.strangers).
"""
from __future__ import annotations

import time
from typing import Any, Dict, Iterable

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store
from homeassistant.loader import async_get_integration

from .const import DOMAIN
from .places import own_mac

KEY = "%s.strangers" % DOMAIN
_DATA = "%s_strangers" % DOMAIN
PAUSES = (600, 3600, 6 * 3600, 24 * 3600)
BOXES, SEEN = 500, 8


async def _kept(hass: HomeAssistant) -> Dict[str, Any]:
    k = hass.data.get(_DATA)
    if k is None:
        store: Store = Store(hass, 1, KEY)
        data = await store.async_load() or {}
        now = str((await async_get_integration(hass, DOMAIN)).version)
        k = hass.data.setdefault(_DATA, {"store": store, "v": now, "at": dict(data.get("at") or {}) if data.get("v") == now else {}})
    return k


def _is_new(was: Dict[str, Any], host: str, names: Iterable[str]) -> bool:
    return host not in was["hosts"] or any(n and n not in was["names"] for n in names)


async def async_let_be(hass: HomeAssistant, host: str, mac: str, names: Iterable[str] = ()) -> bool:
    """This box has been asked, and is not to be asked now."""
    was = (await _kept(hass))["at"].get(mac or host)
    return bool(was) and not _is_new(was, host, names) and (was["next"] is None or time.time() < was["next"])


async def async_note(hass: HomeAssistant, host: str, mac: str, names: Iterable[str] = (), answered: bool = False) -> None:
    """It was asked just now, and is none of our models. answered: it said something; else it is asked again later."""
    k = await _kept(hass)
    was = k["at"].pop(mac or host, None)
    if was is None or _is_new(was, host, names):
        was = {"hosts": (was or {}).get("hosts", []), "names": (was or {}).get("names", []), "looks": 0}
    looks = was["looks"] + 1
    settled = answered and (looks > 1 or not own_mac(mac))
    k["at"][mac or host] = {
        "hosts": list(dict.fromkeys([*was["hosts"], host]))[-SEEN:], "names": list(dict.fromkeys([*was["names"], *filter(None, names)]))[-SEEN:],
        "looks": looks, "next": None if settled else time.time() + PAUSES[min(looks, len(PAUSES)) - 1]}
    for old in list(k["at"])[:-BOXES]:
        del k["at"][old]
    k["store"].async_delay_save(lambda: {"v": k["v"], "at": k["at"]}, 10)


def answered(res: Dict[str, Any]) -> bool:
    """The look got an answer: some port was open, and the box did not go quiet in the middle."""
    obs = res.get("obs") or {}
    return bool(obs.get("ports")) and not obs.get("stopped")
