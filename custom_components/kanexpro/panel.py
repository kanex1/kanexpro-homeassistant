"""The KanexPro card and dashboard, shipped inside the integration.

- www/kanexpro-card.js is served at /kanexpro_files/ and loaded on every Home Assistant page, so the card
  (type: custom:kanexpro-card) is in the dashboard editor's card list with no other download;
- a "KanexPro" dashboard in the sidebar (one tab per area, every KanexPro box on it as its card), added when the first
  KanexPro box is set up;
- the websocket command kanexpro/boxes: each loaded box's Sources, Displays, Walls and Presets with their entity ids,
  which is all the card reads besides the entities' own states; and for the dashboard's filters  each
  box's group and room, and the encoders and decoders added through a controller, listed on it.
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

from homeassistant.const import CONF_HOST

from .const import CONF_BOX, CONF_ROLE, DOMAIN, PLATFORMS
from .media_player import zones_for
from .view import is_controller, layout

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


def _parent_of(entry: Any, ctls: Dict[str, Any]) -> Optional[Any]:
    """The controller entry an encoder or decoder was added through (its card offered it): same address, a box
    number, and its id starting with the controller's."""
    if not entry.data.get(CONF_BOX):
        return None
    for c in ctls.values():
        cu = c.unique_id or c.entry_id
        if c.entry_id != entry.entry_id and (c.data.get(CONF_HOST) == entry.data.get(CONF_HOST) or (entry.unique_id or "").startswith(cu + "-")):
            return c
    return None


def boxes(hass: HomeAssistant) -> List[Dict[str, Any]]:
    """Every loaded box as the card draws it. For the dashboard's filters each also has its group (video, switchers,
    audio, control) and room; an encoder or decoder added through its controller names that controller (parent) and is
    listed on it (endpoints) instead of being a card of its own; a controller's display is in its decoder's room when
    the decoder's own box is put in one."""
    devs = dr.async_get(hass)
    areas = ar.async_get(hass)
    loaded = [e for e in hass.config_entries.async_entries(DOMAIN) if e.state is ConfigEntryState.LOADED]
    ctls = {e.entry_id: e for e in loaded if is_controller(e.runtime_data.box.p)}
    out = []
    for entry in loaded:
        coord = entry.runtime_data
        uid = entry.unique_id or entry.entry_id
        dev = devs.async_get_device(identifiers={(DOMAIN, uid)})
        area = areas.async_get_area(dev.area_id) if dev and dev.area_id else None
        lay = _fill(layout(coord.box, zones_for(entry)), _entity_ids(hass, uid))
        b = dict(lay, entry_id=entry.entry_id, title=(dev.name_by_user if dev and dev.name_by_user else entry.title),
                 area=area.name if area else None, online=bool(coord.last_update_success))
        par = _parent_of(entry, ctls)
        if par is not None:
            b.update(parent=par.entry_id, role=entry.data.get(CONF_ROLE) or ("enc" if "-enc" in (entry.unique_id or "") else "dec"),
                     number=int(entry.data[CONF_BOX]))
        if b["kind"] == "controller":
            b["endpoints"] = []
        out.append(b)
    by = {b["entry_id"]: b for b in out}
    for b in out:
        top = by.get(b.get("parent") or "")
        if not top:
            continue
        b["group"] = top["group"]
        top.setdefault("endpoints", []).append({"title": b["title"], "model": b["model"], "role": b["role"], "number": b["number"],
                                                "area": b["area"], "online": b["online"], "entry_id": b["entry_id"]})
        if b["role"] == "dec" and b["area"]:
            for d in top["displays"]:
                if d.get("n") == b["number"]:
                    d["area"] = b["area"]
    for b in out:
        if "endpoints" in b:
            b["endpoints"].sort(key=lambda x: (x["role"] != "dec", x["number"]))
    out.sort(key=lambda b: ((b["area"] or "~").lower(), b["title"].lower()))
    return out


@websocket_api.websocket_command({vol.Required("type"): WS_BOXES})
@callback
def ws_boxes(hass: HomeAssistant, connection: Any, msg: Dict[str, Any]) -> None:
    connection.send_result(msg["id"], {"boxes": boxes(hass)})
