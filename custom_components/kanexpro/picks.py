"""Quick picks (parity R5a, the app's display hotkeys as the page has them): up to 4 favourite sources per display,
kept in Home Assistant's storage (.storage/kanexpro.picks), shown as chips on the display's card; one tap routes.

Kept by the display's media_player unique id (an entity id renamed in Home Assistant keeps its picks); answered by its
entity id now. A pick is a name from the display's own source list; one the display no longer offers is left out of
what is answered (and kept, so it comes back if the source does). Nothing is sent to any box.

- websocket kanexpro/picks: {"picks": {entity_id: [source, ...]}}
- websocket kanexpro/picks/set {entity_id, sources}: that display's picks, in that order (an empty list clears them);
  answered with the display's picks as kept.
"""
from __future__ import annotations

from typing import Any, Dict, List

import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.storage import Store

from .const import DOMAIN

MAX_PICKS = 4
KEY = "%s.picks" % DOMAIN
_DATA = "%s_picks" % DOMAIN
WS_PICKS = "kanexpro/picks"
WS_PICKS_SET = "kanexpro/picks/set"


async def _kept(hass: HomeAssistant) -> Dict[str, Any]:
    k = hass.data.get(_DATA)
    if k is None:
        store: Store = Store(hass, 1, KEY)
        data = await store.async_load()
        k = hass.data.setdefault(_DATA, {"store": store, "picks": dict((data or {}).get("picks") or {})})
    return k


def _offered(hass: HomeAssistant, eid: str) -> List[str]:
    """The display's sources by the box's own name ("Encoder 2", what the page and kanexpro.route use) and its spoken
    one ("Input 2", the media_player's source list)."""
    st = hass.states.get(eid)
    if st is None:
        return []
    own = [str(x) for x in (st.attributes.get("source_names") or {}).values()]
    return own + [str(x) for x in (st.attributes.get("source_list") or []) if str(x) not in own]


def answer(hass: HomeAssistant, picks: Dict[str, List[str]]) -> Dict[str, List[str]]:
    reg = er.async_get(hass)
    out: Dict[str, List[str]] = {}
    for uid, names in picks.items():
        eid = reg.async_get_entity_id("media_player", DOMAIN, uid)
        if not eid:
            continue
        offered = _offered(hass, eid)
        now = [n for n in names if n in offered] if offered else []
        if now:
            out[eid] = now
    return out


@websocket_api.websocket_command({vol.Required("type"): WS_PICKS})
@websocket_api.async_response
async def ws_picks(hass: HomeAssistant, connection: Any, msg: Dict[str, Any]) -> None:
    k = await _kept(hass)
    connection.send_result(msg["id"], {"picks": answer(hass, k["picks"])})


@websocket_api.websocket_command({vol.Required("type"): WS_PICKS_SET, vol.Required("entity_id"): str,
                                  vol.Required("sources"): [str]})
@websocket_api.async_response
async def ws_picks_set(hass: HomeAssistant, connection: Any, msg: Dict[str, Any]) -> None:
    eid = msg["entity_id"]
    ent = er.async_get(hass).async_get(eid)
    if ent is None or ent.platform != DOMAIN or ent.domain != "media_player":
        connection.send_error(msg["id"], "not_found", "No such KanexPro display")
        return
    offered = _offered(hass, eid)
    names: List[str] = []
    for n in msg["sources"]:
        n = n.strip()
        if n and n not in names:
            names.append(n)
    bad = [n for n in names if n not in offered]
    if bad:
        connection.send_error(msg["id"], "not_offered", "%s cannot show %s" % (eid, ", ".join(bad)))
        return
    if len(names) > MAX_PICKS:
        connection.send_error(msg["id"], "too_many", "Up to %d quick picks per display" % MAX_PICKS)
        return
    k = await _kept(hass)
    if names:
        k["picks"][ent.unique_id] = names
    else:
        k["picks"].pop(ent.unique_id, None)
    await k["store"].async_save({"picks": k["picks"]})
    connection.send_result(msg["id"], {"entity_id": eid, "sources": names})


def async_register(hass: HomeAssistant) -> None:
    websocket_api.async_register_command(hass, ws_picks)
    websocket_api.async_register_command(hass, ws_picks_set)
