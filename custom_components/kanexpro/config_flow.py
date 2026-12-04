"""Set up a box: its model, then its IP address (and its number, for a box driven through its controller).

A box that also has its own web port (its profile's box_itself) is asked first how to connect: Controller (as before)
or The box itself (its own address, port 80, no box number). Setting up only reads the box; nothing is changed on it.

Found by itself: Home Assistant starts a flow for a DHCP request from our maker prefix or a matching announcement
(manifest dhcp / zeroconf). The box is identified read-only first (discovery.py); a card shows only when it answers as
one of our models, titled with our model and its IP address. Its unique id is its MAC, so a new IP address updates
the entry. A controller, once set up, offers each encoder and decoder in its list as a card of its own.
"""
from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import callback
from homeassistant.helpers import selector

from .const import CONF_BOX, CONF_CONNECT, CONF_MODEL, CONF_POLL, CONF_ROLE, DEFAULT_POLL, DOMAIN
from .core import CONNECT_BOX, CONNECT_CONTROLLER, load_profile, make_box, models
from .discovery import candidates, data as disc_data, identify, mac_of, norm_mac
from .link import LinkError, link_for
from .view import listed

_LOGGER = logging.getLogger(__name__)
ROLE_WORD = {"enc": "encoder", "dec": "decoder"}


def _reachable(model: str) -> bool:
    """Can a box of this model be set up at its own address? A box driven through its controller only when it has a
    web port of its own (Connect to = The box itself)."""
    p = load_profile(model)
    return not p["wire"].get("box") or bool(p.get("box_itself"))


def _found_models(res: Dict[str, Any], fps: List[Dict[str, Any]]) -> List[str]:
    return candidates(res, fps, models(), _reachable)


def _controller_of(model: str, ctls: Dict[str, Any]) -> Optional[str]:
    for c, by in ctls.items():
        if any(model in v for v in by.values()):
            return c
    return None


async def _try(profile: Dict[str, Any], data: Dict[str, Any]) -> None:
    box = make_box(profile, data.get(CONF_CONNECT), data[CONF_HOST], data.get(CONF_BOX), data.get(CONF_ROLE))
    link = link_for(box, data[CONF_HOST], data[CONF_PORT])
    try:
        await link.connect()
        await link.poll()
    finally:
        await link.close()


class KanexProFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    def __init__(self) -> None:
        self.model: Optional[str] = None
        self.profile: Optional[Dict[str, Any]] = None
        self.found: Dict[str, Any] = {}

    async def async_step_user(self, user_input: Optional[Dict[str, Any]] = None):
        have = await self.hass.async_add_executor_job(models)
        if not have:
            return self.async_abort(reason="no_models")
        if user_input is not None:
            self.model = user_input[CONF_MODEL]
            self.profile = await self.hass.async_add_executor_job(load_profile, self.model)
            if self.profile.get("box_itself"):
                return await self.async_step_connect()
            return await self.async_step_box()
        return self.async_show_form(step_id="user", data_schema=vol.Schema({vol.Required(CONF_MODEL): vol.In(have)}))

    async def async_step_connect(self, user_input: Optional[Dict[str, Any]] = None):
        """Connect to: Controller (default) or The box itself."""
        if user_input is not None:
            if user_input[CONF_CONNECT] == CONNECT_BOX:
                return await self.async_step_box_itself()
            return await self.async_step_box()
        return self.async_show_form(step_id="connect", data_schema=vol.Schema({
            vol.Required(CONF_CONNECT, default=CONNECT_CONTROLLER): vol.In({CONNECT_CONTROLLER: CONNECT_CONTROLLER, CONNECT_BOX: CONNECT_BOX})}),
            description_placeholders={"model": self.model or "", "via": (self.profile or {}).get("wire", {}).get("via") or ""})

    async def _create(self, data: Dict[str, Any], errors: Dict[str, str], found: bool = False):
        if not found:
            uid = "%s-%s-%s" % (self.model, data[CONF_HOST], data.get(CONF_BOX, ""))
            await self.async_set_unique_id(uid)
        self._abort_if_unique_id_configured()
        assert self.profile is not None
        try:
            await _try(self.profile, data)
        except LinkError:
            errors["base"] = "cannot_connect"
        else:
            title = "%s %s" % (self.model, data.get(CONF_BOX) or data[CONF_HOST])
            return self.async_create_entry(title=title, data=data)
        return None

    async def async_step_box(self, user_input: Optional[Dict[str, Any]] = None):
        assert self.profile is not None
        wire = self.profile["wire"]
        errors: Dict[str, str] = {}
        if user_input is not None:
            data = dict(user_input, **{CONF_MODEL: self.model})
            if self.profile.get("box_itself"):
                data[CONF_CONNECT] = CONNECT_CONTROLLER
            done = await self._create(data, errors)
            if done is not None:
                return done
        schema: Dict[Any, Any] = {vol.Required(CONF_HOST): str, vol.Required(CONF_PORT, default=wire["port"]): int}
        if wire.get("box"):
            schema[vol.Required(CONF_BOX, default=1)] = vol.All(int, vol.Range(min=1, max=999))
        if wire.get("set_as"):
            schema[vol.Required(CONF_ROLE, default="dec")] = vol.In({"dec": "Decoder", "enc": "Encoder"})
        return self.async_show_form(step_id="box", data_schema=vol.Schema(schema), errors=errors,
                                    description_placeholders={"model": self.model or "", "via": wire.get("via") or ""})

    async def async_step_box_itself(self, user_input: Optional[Dict[str, Any]] = None):
        """The box's own address; it is reached on its port 80, with no box number."""
        assert self.profile is not None
        port = self.profile["box_itself"]["port"]
        errors: Dict[str, str] = {}
        if user_input is not None:
            data = {CONF_HOST: user_input[CONF_HOST].strip(), CONF_PORT: port, CONF_MODEL: self.model, CONF_CONNECT: CONNECT_BOX}
            done = await self._create(data, errors)
            if done is not None:
                return done
        return self.async_show_form(step_id="box_itself", data_schema=vol.Schema({vol.Required(CONF_HOST): str}), errors=errors,
                                    description_placeholders={"model": self.model or "", "port": str(port)})

    def _entries_at(self, host: str, box: Optional[int] = None) -> List[Any]:
        return [e for e in self._async_current_entries(include_ignore=False)
                if e.data.get(CONF_HOST) == host and (e.data.get(CONF_BOX) or None) == box]

    async def async_step_dhcp(self, discovery_info: Any):
        return await self._discovered(discovery_info.ip, norm_mac(discovery_info.macaddress), discovery_info.hostname or "")

    async def async_step_zeroconf(self, discovery_info: Any):
        ip = getattr(discovery_info, "ip_address", None)
        host = str(ip) if ip is not None else discovery_info.host
        inst = (discovery_info.name or "").split("._")[0]
        hostname = (discovery_info.hostname or "").rstrip(".")
        if hostname.lower().endswith(".local"):
            hostname = hostname[:-6]
        return await self._discovered(host, mac_of(inst) or mac_of(hostname), hostname or inst)

    async def _discovered(self, host: str, mac: str, name: str):
        """A box seen on the network: identify it read-only, then a card only for one of our models."""
        if not host or ":" in host or host.startswith("169.254."):
            return self.async_abort(reason="not_kanexpro")
        await self.async_set_unique_id(mac or "host-%s" % host)
        if mac:
            for e in self._async_current_entries(include_ignore=False):
                if e.unique_id == mac:
                    old = e.data.get(CONF_HOST)
                    if old and old != host:
                        for e2 in self._async_current_entries(include_ignore=False):
                            if e2.data.get(CONF_HOST) == old:
                                self.hass.config_entries.async_update_entry(e2, data=dict(e2.data, **{CONF_HOST: host}))
                                self.hass.config_entries.async_schedule_reload(e2.entry_id)
                    return self.async_abort(reason="already_configured")
        self._abort_if_unique_id_configured()
        here = self._entries_at(host)
        if here:
            if mac and not (here[0].unique_id or "").count(":") == 5:
                self.hass.config_entries.async_update_entry(here[0], unique_id=mac)
            return self.async_abort(reason="already_configured")
        d = await self.hass.async_add_executor_job(disc_data)
        try:
            res = await identify(host, mac, name, d)
        except Exception:
            _LOGGER.debug("no answer from %s", host, exc_info=True)
            return self.async_abort(reason="not_kanexpro")
        cands = await self.hass.async_add_executor_job(_found_models, res, d["fps"])
        if not cands:
            return self.async_abort(reason="not_kanexpro")
        ctl = _controller_of(cands[0], d["controllers"])
        if ctl:
            busy = [f for f in self._async_in_progress(include_uninitialized=True) if (f.get("context") or {}).get("kanexpro_model") == ctl]
            if busy or any(e.data.get(CONF_MODEL) == ctl for e in self._async_current_entries(include_ignore=False)):
                return self.async_abort(reason="through_controller")
        self.found = {"host": host, "models": cands}
        self.context["kanexpro_model"] = cands[0]
        return await self._ask_found("KanexPro %s (%s)" % (cands[0], host))

    async def async_step_integration_discovery(self, discovery_info: Dict[str, Any]):
        """A box in a set-up controller's list: its number and whether it is an encoder or a decoder."""
        host, role, n = discovery_info["host"], discovery_info["role"], int(discovery_info["box_number"])
        await self.async_set_unique_id("%s-%s%d" % (discovery_info.get("controller_uid") or host, role, n))
        self._abort_if_unique_id_configured()
        if self._entries_at(host, n):
            return self.async_abort(reason="already_configured")
        cands = list(discovery_info["models"])
        if not cands:
            return self.async_abort(reason="not_kanexpro")
        self.found = {"host": host, "models": cands, "box": n, "role": role}
        return await self._ask_found("KanexPro %s %s %d (%s)" % (cands[0], ROLE_WORD.get(role, role), n, host))

    async def _ask_found(self, name: str):
        self.found["name"] = name
        self.context["title_placeholders"] = {"name": name}
        return await self.async_step_discovery_confirm()

    async def async_step_discovery_confirm(self, user_input: Optional[Dict[str, Any]] = None):
        """The card: Add, after picking the model when the box looks like more than one."""
        f = self.found
        cands = f["models"]
        errors: Dict[str, str] = {}
        if user_input is not None:
            self.model = user_input.get(CONF_MODEL) or cands[0]
            self.profile = await self.hass.async_add_executor_job(load_profile, self.model)
            p = self.profile
            if f.get("box"):
                data = {CONF_HOST: f["host"], CONF_PORT: p["wire"]["port"], CONF_MODEL: self.model, CONF_BOX: f["box"]}
                if p["wire"].get("set_as"):
                    data[CONF_ROLE] = f["role"]
                if p.get("box_itself"):
                    data[CONF_CONNECT] = CONNECT_CONTROLLER
            elif p["wire"].get("box"):
                data = {CONF_HOST: f["host"], CONF_PORT: p["box_itself"]["port"], CONF_MODEL: self.model, CONF_CONNECT: CONNECT_BOX}
            else:
                data = {CONF_HOST: f["host"], CONF_PORT: p["wire"]["port"], CONF_MODEL: self.model}
            done = await self._create(data, errors, found=True)
            if done is not None:
                return done
        schema: Dict[Any, Any] = {}
        if len(cands) > 1:
            schema[vol.Required(CONF_MODEL, default=cands[0])] = vol.In(cands)
        else:
            self._set_confirm_only()
        return self.async_show_form(step_id="discovery_confirm", data_schema=vol.Schema(schema), errors=errors,
                                    description_placeholders={"name": f["name"], "models": ", ".join(cands)})

    @staticmethod
    @callback
    def async_get_options_flow(entry):
        return KanexProOptions()


LINKS_MAX = 32


def _encoders(entry: Any) -> List[int]:
    """The encoders a controller lists now (its sources), for the links; none for any other box."""
    coord = getattr(entry, "runtime_data", None)
    now = listed(coord.box) if coord is not None else None
    return sorted(n for r, n in (now or ()) if r == "enc" and n <= LINKS_MAX)


class KanexProOptions(config_entries.OptionsFlow):
    async def async_step_init(self, user_input: Optional[Dict[str, Any]] = None):
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)
        opts = self.config_entry.options
        schema: Dict[Any, Any] = {vol.Required(CONF_POLL, default=opts.get(CONF_POLL, DEFAULT_POLL)): vol.All(int, vol.Range(min=2, max=3600))}
        for n in _encoders(self.config_entry):
            for key, dom in (("remote_%d" % n, ["remote"]), ("picture_%d" % n, ["camera", "image"])):
                schema[vol.Optional(key, description={"suggested_value": opts.get(key)})] = selector.EntitySelector(selector.EntitySelectorConfig(domain=dom))
        return self.async_show_form(step_id="init", data_schema=vol.Schema(schema))
