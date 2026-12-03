"""Set up a box: its model, then its IP address (and its number, for a box driven through its controller).

A box that also has its own web port (its profile's box_itself) is asked first how to connect: Controller (as before)
or The box itself (its own address, port 80, no box number). Setting up only reads the box; nothing is changed on it.
"""
from __future__ import annotations

from typing import Any, Dict, Optional

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import callback

from .const import CONF_BOX, CONF_CONNECT, CONF_MODEL, CONF_POLL, CONF_ROLE, DEFAULT_POLL, DOMAIN
from .core import CONNECT_BOX, CONNECT_CONTROLLER, load_profile, make_box, models
from .link import LinkError, link_for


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

    async def _create(self, data: Dict[str, Any], errors: Dict[str, str]):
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

    @staticmethod
    @callback
    def async_get_options_flow(entry):
        return KanexProOptions()


class KanexProOptions(config_entries.OptionsFlow):
    async def async_step_init(self, user_input: Optional[Dict[str, Any]] = None):
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)
        now = self.config_entry.options.get(CONF_POLL, DEFAULT_POLL)
        return self.async_show_form(step_id="init", data_schema=vol.Schema({vol.Required(CONF_POLL, default=now): vol.All(int, vol.Range(min=2, max=3600))}))
