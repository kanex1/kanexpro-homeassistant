"""The KanexPro card and dashboard, shipped inside the integration.

- www/kanexpro-card.js is served at /kanexpro_files/ and loaded on every Home Assistant page, so the card
  (type: custom:kanexpro-card) is in the dashboard editor's card list with no other download;
- a "KanexPro" dashboard in the sidebar (one tab per area, every KanexPro box on it as its card), added when the first
  KanexPro box is set up;
- the websocket command kanexpro/boxes: each loaded box's Sources, Displays, Walls and Presets with their entity ids,
  which is all the card reads besides the entities' own states.
"""
from __future__ import annotations

import logging
import os
from typing import Any, Dict, List, Optional

import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import area_registry as ar, device_registry as dr, entity_registry as er

from .const import DOMAIN, PLATFORMS
from .media_player import zones_for
from .view import layout

_LOGGER = logging.getLogger(__name__)
URL_BASE = "/kanexpro_files"
URL_BRAND = "/kanexpro_brand"
CARD = "kanexpro-card.js"
PANEL_URL = "kanexpro"
WS_BOXES = "kanexpro/boxes"
_DONE = DOMAIN + "_frontend"


async def async_setup_frontend(hass: HomeAssistant, version: str) -> None:
    """Once per Home Assistant start: the websocket command always; the card's file and the sidebar dashboard when
    Home Assistant serves its web frontend."""
    if hass.data.get(_DONE):
        return
    hass.data[_DONE] = True
    websocket_api.async_register_command(hass, ws_boxes)
    if getattr(hass, "http", None) is None or "frontend" not in hass.config.components:
        return
    try:
        from homeassistant.components import frontend
        from homeassistant.components.http import StaticPathConfig
        here = os.path.dirname(__file__)
        await hass.http.async_register_static_paths([StaticPathConfig(URL_BASE, os.path.join(here, "www"), False),
                                                     StaticPathConfig(URL_BRAND, os.path.join(here, "brand"), True)])
        url = "%s/%s?v=%s" % (URL_BASE, CARD, version)
        frontend.add_extra_js_url(hass, url)
        frontend.async_register_built_in_panel(
            hass, component_name="custom", sidebar_title="KanexPro", sidebar_icon="mdi:television-guide",
            frontend_url_path=PANEL_URL, require_admin=False,
            config={"_panel_custom": {"name": "kanexpro-panel", "module_url": url, "embed_iframe": False, "trust_external": False}})
    except Exception as err:
        _LOGGER.warning("KanexPro card not added to the frontend: %s", err)


def _entity_ids(hass: HomeAssistant, uid: str) -> Dict[str, str]:
    """control name -> entity id, for one box (by its entities' unique ids)."""
    reg = er.async_get(hass)
    out: Dict[str, str] = {}
    pre = uid + "-"
    for ent in reg.entities.values():
        if ent.platform == DOMAIN and ent.unique_id.startswith(pre) and ent.domain in PLATFORMS and not ent.disabled_by:
            out[ent.unique_id[len(pre):]] = ent.entity_id
    return out


def _fill(lay: Any, ids: Dict[str, str]) -> Any:
    """The layout with every control name in it turned into its entity id; an item whose controls are not entities
    (disabled ones) is left out."""
    keys = ("zone", "source", "volume", "mute", "power", "screen", "state", "button", "control", "all", "on", "standby", "count")

    def one(d: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        o: Dict[str, Any] = {}
        for k, v in d.items():
            if k in keys:
                if v in ids:
                    o[k] = ids[v]
            elif k == "layouts":
                o[k] = [ids[x] for x in v if x in ids]
            else:
                o[k] = v
        return o

    out = dict(lay)
    for k in ("displays", "sources", "presets", "walls"):
        out[k] = [x for x in (one(d) for d in lay[k]) if x and (k == "sources" or len(x) > 1)]
    out["presets"] = [p for p in out["presets"] if "button" in p]
    out["walls"] = [w for w in out["walls"] if "control" in w]
    out["box"] = one(lay["box"])
    return out


def boxes(hass: HomeAssistant) -> List[Dict[str, Any]]:
    devs = dr.async_get(hass)
    areas = ar.async_get(hass)
    out = []
    for entry in hass.config_entries.async_entries(DOMAIN):
        if entry.state is not ConfigEntryState.LOADED:
            continue
        coord = entry.runtime_data
        uid = entry.unique_id or entry.entry_id
        dev = devs.async_get_device(identifiers={(DOMAIN, uid)})
        area = areas.async_get_area(dev.area_id) if dev and dev.area_id else None
        lay = _fill(layout(coord.box, zones_for(entry)), _entity_ids(hass, uid))
        out.append(dict(lay, entry_id=entry.entry_id, title=(dev.name_by_user if dev and dev.name_by_user else entry.title),
                        area=area.name if area else None, online=bool(coord.last_update_success)))
    out.sort(key=lambda b: ((b["area"] or "~").lower(), b["title"].lower()))
    return out


@websocket_api.websocket_command({vol.Required("type"): WS_BOXES})
@callback
def ws_boxes(hass: HomeAssistant, connection: Any, msg: Dict[str, Any]) -> None:
    connection.send_result(msg["id"], {"boxes": boxes(hass)})
