"""Set up a box: its model, then its IP address (and its number, for a box driven through its controller).

A box that also has its own web port (its profile's box_itself) is asked first how to connect: Controller (as before)
or The box itself (its own address, port 80, no box number). A box controlled only on its own address (box_only: the USB
extender) is asked its address straight away. Setting up only reads the box; nothing is changed on it.

Found by itself: Home Assistant starts a flow for a DHCP request from our maker prefix or a matching announcement
(manifest dhcp / zeroconf). The box is identified read-only first (discovery.py); a card shows only when it answers as
one of our models, titled with our model and its IP address. Its unique id is its MAC, so a new IP address updates
the entry. A controller, once set up, offers each encoder and decoder in its list as a card of its own.

Add integration -> KanexPro first offers Search the network (search.py: Home Assistant's own networks, a connect check,
then the same read-only look): each box it names is a Discovered card. Type an IP address is the model form as before.
A control expander, once set up, offers the box on each of its serial ports that answers as one of our models.

Reconfigure (the entry's menu): a box's new IP address, for that entry and every entry set up at its old address, with the
unique ids and entity ids kept (a controller that moved to a new DHCP address, ).
"""
from __future__ import annotations

import asyncio
import logging
from typing import Any, Dict, List, Optional

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import callback
from homeassistant.helpers import selector

from .const import CONF_BOX, CONF_CONNECT, CONF_MODEL, CONF_POLL, CONF_ROLE, DEFAULT_POLL, DOMAIN, entry_role
from .core import CONNECT_BOX, CONNECT_CONTROLLER, load_profile, make_box, models
from .discovery import data as disc_data, identify, mac_of, neighbours, norm_mac
from .keep import NoProfile, async_profile
from .places import async_move, async_places, boxes_of, own_mac, went, whose
from .preview import CONF_WEB_PASSWORD, CONF_WEB_USER, can_capture
from . import stream as S
from .link import LinkError, NotProven, link_for
from .proof import NO, STARTING
from .search import _found_models, async_offer, async_search
from .strangers import answered, async_let_be, async_note
from .view import is_controller, listed

_LOGGER = logging.getLogger(__name__)
ROLE_WORD = {"enc": "encoder", "dec": "decoder"}


def _controller_of(model: str, ctls: Dict[str, Any]) -> Optional[str]:
    for c, by in ctls.items():
        if any(model in v for v in by.values()):
            return c
    return None


TRIES, TRY_PAUSE = 3, 2.0


async def _try(profile: Dict[str, Any], data: Dict[str, Any]) -> None:
    box = make_box(profile, data.get(CONF_CONNECT), data[CONF_HOST], data.get(CONF_BOX), data.get(CONF_ROLE))
    for n in range(1, TRIES + 1):
        link = link_for(box, data[CONF_HOST], data[CONF_PORT])
        try:
            await link.connect()
            await link.poll()
            return
        except LinkError as err:
            _LOGGER.info("add %s %s:%s, try %d of %d: %s", profile.get("model"), data[CONF_HOST], data[CONF_PORT], n, TRIES, err)
            if n == TRIES or (isinstance(err, NotProven) and err.why == NO):
                raise
        finally:
            await link.close()
        await asyncio.sleep(TRY_PAUSE)


def _why(err: Exception) -> str:
    """The form's words for a box that could not be added (strings.json error)."""
    return {NO: "not_that_model", STARTING: "still_starting"}.get(getattr(err, "why", ""), "cannot_connect")


def _card_name(cands: List[str], host: str, part: str = "", other: str = "box") -> str:
    """A card's title: the model only when the box can be no other ("KanexPro box (192.168.4.34)" when it can)."""
    return "KanexPro %s (%s)" % (" ".join(x for x in (cands[0] if len(cands) == 1 else other, part) if x), host)


def _pick_model(have: List[str]) -> Dict[Any, Any]:
    """The Model field, with nothing picked and a search box. Home Assistant's page fills a required list with its first
    option unless a value is suggested (here: none), and draws the search box only when typed text is allowed (_picked checks it)."""
    return {vol.Required(CONF_MODEL, description={"suggested_value": ""}): selector.SelectSelector(selector.SelectSelectorConfig(
        options=have, custom_value=True, mode=selector.SelectSelectorMode.DROPDOWN))}


def _picked(have: List[str], typed: str) -> Optional[str]:
    return next((m for m in have if m.lower() == typed.strip().lower()), None)


class KanexProFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    def __init__(self) -> None:
        self.model: Optional[str] = None
        self.profile: Optional[Dict[str, Any]] = None
        self.found: Dict[str, Any] = {}
        self._search_task: Optional[asyncio.Task] = None
        self._searched: List[Dict[str, Any]] = []

    async def async_step_user(self, user_input: Optional[Dict[str, Any]] = None):
        """Search the network (first) or Type an IP address."""
        return self.async_show_menu(step_id="user", menu_options=["search", "manual"])

    async def async_step_search(self, user_input: Optional[Dict[str, Any]] = None):
        """Our own search, with a progress screen; then each box it names is a Discovered card."""
        if self._search_task is None:
            self._search_task = self.hass.async_create_task(async_search(self.hass, person=True))
        if not self._search_task.done():
            return self.async_show_progress(step_id="search", progress_action="search", progress_task=self._search_task)
        try:
            self._searched = self._search_task.result()
        except Exception:
            _LOGGER.debug("search failed", exc_info=True)
            self._searched = []
        return self.async_show_progress_done(next_step_id="search_done")

    async def async_step_search_done(self, user_input: Optional[Dict[str, Any]] = None):
        if not self._searched:
            return await self.async_step_manual(errors={"base": "none_found"})
        async_offer(self.hass, self._searched)
        return self.async_abort(reason="search_done", description_placeholders={"found": str(len(self._searched))})

    async def async_step_manual(self, user_input: Optional[Dict[str, Any]] = None, errors: Optional[Dict[str, str]] = None):
        """Type an IP address: the model first."""
        have = await self.hass.async_add_executor_job(models)
        if not have:
            return self.async_abort(reason="no_models")
        errors = dict(errors or {})
        if user_input is not None:
            self.model = _picked(have, user_input[CONF_MODEL])
            if self.model is None:
                errors[CONF_MODEL] = "unknown_model"
        if user_input is not None and not errors:
            self.profile = await self.hass.async_add_executor_job(load_profile, self.model)
            if self.profile.get("box_only"):
                return await self.async_step_box_itself()
            if self.profile.get("box_itself"):
                return await self.async_step_connect()
            return await self.async_step_box()
        return self.async_show_form(step_id="manual", data_schema=vol.Schema(_pick_model(have)), errors=errors)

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
        except LinkError as err:
            errors["base"] = _why(err)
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

    def _entries_at(self, host: str, box: Optional[int] = None, role: Optional[str] = None) -> List[Any]:
        """The entries at this address and box number; with a role, only that role's (a controller's encoder 1 and
        decoder 1 are two boxes: , the Home 265HD's decoder 1 was dropped for its encoder 1)."""
        return [e for e in self._async_current_entries(include_ignore=False)
                if e.data.get(CONF_HOST) == host and (e.data.get(CONF_BOX) or None) == box
                and (role is None or entry_role(e.data, e.unique_id) == role)]

    async def async_step_dhcp(self, discovery_info: Any):
        return await self._discovered(discovery_info.ip, norm_mac(discovery_info.macaddress), discovery_info.hostname or "")

    async def async_step_zeroconf(self, discovery_info: Any):
        ip = getattr(discovery_info, "ip_address", None)
        host = str(ip) if ip is not None else discovery_info.host
        inst = (discovery_info.name or "").split("._")[0]
        hostname = (discovery_info.hostname or "").rstrip(".")
        if hostname.lower().endswith(".local"):
            hostname = hostname[:-6]
        return await self._discovered(host, mac_of(inst) or mac_of(hostname), hostname or inst, inst)

    async def _discovered(self, host: str, mac: str, name: str, inst: str = ""):
        """A box seen on the network: identify it read-only, then a card only for one of our models."""
        if not host or ":" in host or host.startswith("169.254."):
            return self.async_abort(reason="not_kanexpro")
        sure = self.source == config_entries.SOURCE_DHCP
        if not sure:
            there = own_mac((await neighbours(self.hass)).get(host))
            mac, sure = there or mac, bool(there)
        await self.async_set_unique_id(mac or "host-%s" % host)
        moved = await self._moved(host, mac, sure)
        if moved is not None:
            return moved
        self._abort_if_unique_id_configured()
        if self._entries_at(host):
            return self.async_abort(reason="already_configured")
        if self._card_at(host):
            return self.async_abort(reason="already_in_progress")
        if await async_let_be(self.hass, host, mac, (name, inst)):
            return self.async_abort(reason="not_kanexpro")
        self.context["kanexpro_host"] = host
        d = await self.hass.async_add_executor_job(disc_data)
        return await self._identified(host, mac, name, d, inst)

    async def _moved(self, host: str, mac: str, sure: bool = True):
        """A box already set up, told by its address or its MAC (places.py): nothing to add. At a new address, its entry and
        those set up through it (a controller's encoders and decoders) get it. A name that leads here is kept.
        sure: the MAC is known to be the one at this address."""
        places = await async_places(self.hass)
        p = whose(places, host, mac)
        if p is None or (p.host == host and not p.stray):
            return None
        by_id = p.by_mac and p.mac == own_mac(mac) and not p.named and self.source != config_entries.SOURCE_INTEGRATION_DISCOVERY
        if (went(p, host, mac) or (by_id and not await self._answers(p))) and (sure or await self._only_one_there(host, p, places)):
            async_move(self.hass, p, host)
        return self.async_abort(reason="already_configured")

    async def _answers(self, p: Any) -> bool:
        """The box still answers where it is set up (on the connection it already has)."""
        entry = self.hass.config_entries.async_get_entry(p.ids[0])
        coord = getattr(entry, "runtime_data", None) if p.live else None
        if coord is None:
            return False
        try:
            await coord.link.poll()
        except LinkError:
            return False
        return True

    async def _only_one_there(self, host: str, p: Any, places: List[Any]) -> bool:
        """With no MAC to go by: the box at this address answers as this model, and no other of that model is set up."""
        if any(q is not p and q.model == p.model for q in places):
            return False
        d = await self.hass.async_add_executor_job(disc_data)
        try:
            res = await identify(host, "", "", d)
        except Exception:
            return False
        return p.model in await self.hass.async_add_executor_job(_found_models, res, d["fps"])

    async def _back_home(self, host: str, mac: str, cands: List[str]) -> bool:
        """The box found here is one whose entries sit at another box's address (places.py, a stray): they get this address.
        Only when there is no doubt which: one such box of this model, and no other MAC known for it."""
        lost = [p for p in await async_places(self.hass) if p.stray and p.model in cands and (not p.mac or not own_mac(mac) or p.mac == own_mac(mac))]
        if len(lost) != 1:
            return False
        async_move(self.hass, lost[0], host)
        return True

    async def _identified(self, host: str, mac: str, name: str, d: Dict[str, Any], inst: str = ""):
        try:
            res = await identify(host, mac, name, d, inst)
        except Exception:
            _LOGGER.debug("no answer from %s", host, exc_info=True)
            res = {}
        cands = await self.hass.async_add_executor_job(_found_models, res, d["fps"]) if res else []
        if not cands:
            await async_note(self.hass, host, mac, (name, inst), answered(res))
            return self.async_abort(reason="not_kanexpro")
        if await self._back_home(host, mac, cands):
            return self.async_abort(reason="already_configured")
        ctl = _controller_of(cands[0], d["controllers"])
        if ctl:
            busy = [f for f in self._async_in_progress(include_uninitialized=True) if (f.get("context") or {}).get("kanexpro_model") == ctl]
            if busy or any(e.data.get(CONF_MODEL) == ctl for e in self._async_current_entries(include_ignore=False)):
                return self.async_abort(reason="through_controller")
        self.found = {"host": host, "models": cands}
        self.context["kanexpro_model"] = cands[0]
        return await self._ask_found(_card_name(cands, host))

    def _card_at(self, host: str, port: Optional[int] = None) -> bool:
        """Another KanexPro card for this address (and serial port) is already up."""
        for f in self._async_in_progress(include_uninitialized=True):
            c = f.get("context") or {}
            if f["flow_id"] != self.flow_id and c.get("kanexpro_host") == host and c.get("kanexpro_port") == port:
                return True
        return False

    async def async_step_integration_discovery(self, discovery_info: Dict[str, Any]):
        """A box our own search found (kind scan), the box on a control expander's serial port (kind serial), or a box in
        a set-up controller's list: its number and whether it is an encoder or a decoder."""
        kind = discovery_info.get("kind")
        if kind == "scan":
            return await self._searched_card(discovery_info)
        if kind == "serial":
            return await self._serial_card(discovery_info)
        host, role, n = discovery_info["host"], discovery_info["role"], int(discovery_info["box_number"])
        await self.async_set_unique_id("%s-%s%d" % (discovery_info.get("controller_uid") or host, role, n))
        self._abort_if_unique_id_configured()
        if self._entries_at(host, n, role):
            return self.async_abort(reason="already_configured")
        cands = list(discovery_info["models"])
        if not cands:
            return self.async_abort(reason="not_kanexpro")
        self.found = {"host": host, "models": cands, "box": n, "role": role}
        return await self._ask_found(_card_name(cands, host, "%s %d" % (ROLE_WORD.get(role, role), n), other=""))

    async def _searched_card(self, info: Dict[str, Any]):
        """A box our own search named: already identified (read-only), no MAC (the address is its id until DHCP brings one)."""
        host, cands, mac = info["host"], list(info.get("models") or []), norm_mac(info.get("mac") or "")
        if not cands:
            return self.async_abort(reason="not_kanexpro")
        await self.async_set_unique_id(mac or "host-%s" % host)
        moved = await self._moved(host, mac)
        if moved is not None:
            return moved
        self._abort_if_unique_id_configured()
        if self._entries_at(host):
            return self.async_abort(reason="already_configured")
        if await self._back_home(host, mac, cands):
            return self.async_abort(reason="already_configured")
        if self._card_at(host):
            return self.async_abort(reason="already_in_progress")
        d = await self.hass.async_add_executor_job(disc_data)
        ctl = _controller_of(cands[0], d["controllers"])
        if ctl and any(e.data.get(CONF_MODEL) == ctl for e in self._async_current_entries(include_ignore=False)):
            return self.async_abort(reason="through_controller")
        self.context["kanexpro_host"] = host
        self.context["kanexpro_model"] = cands[0]
        self.found = {"host": host, "models": cands}
        return await self._ask_found(_card_name(cands, host))

    async def _serial_card(self, info: Dict[str, Any]):
        """The box on a control expander's serial port: reached on the expander's address and that port's TCP port."""
        host, port, cands = info["host"], int(info["port"]), list(info.get("models") or [])
        if not cands:
            return self.async_abort(reason="not_kanexpro")
        await self.async_set_unique_id(info.get("uid") or "%s-serial%d" % (host, port))
        self._abort_if_unique_id_configured()
        if any(e.data.get(CONF_HOST) == host and e.data.get(CONF_PORT) == port for e in self._async_current_entries(include_ignore=False)):
            return self.async_abort(reason="already_configured")
        self.context["kanexpro_host"] = host
        self.context["kanexpro_port"] = port
        self.found = {"host": host, "models": cands, "port": port}
        return await self._ask_found(_card_name(cands, host, "on serial port %d" % port))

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
            self.model = cands[0] if len(cands) == 1 else _picked(cands, user_input[CONF_MODEL])
            if self.model is None:
                errors[CONF_MODEL] = "unknown_model"
        if user_input is not None and not errors:
            self.profile = await self.hass.async_add_executor_job(load_profile, self.model)
            p = self.profile
            if f.get("box"):
                data = {CONF_HOST: f["host"], CONF_PORT: p["wire"]["port"], CONF_MODEL: self.model, CONF_BOX: f["box"]}
                if p["wire"].get("set_as"):
                    data[CONF_ROLE] = f["role"]
                if p.get("box_itself"):
                    data[CONF_CONNECT] = CONNECT_CONTROLLER
            elif f.get("port"):
                data = {CONF_HOST: f["host"], CONF_PORT: f["port"], CONF_MODEL: self.model}
            elif p["wire"].get("box"):
                data = {CONF_HOST: f["host"], CONF_PORT: p["box_itself"]["port"], CONF_MODEL: self.model, CONF_CONNECT: CONNECT_BOX}
            else:
                data = {CONF_HOST: f["host"], CONF_PORT: p["wire"]["port"], CONF_MODEL: self.model}
            done = await self._create(data, errors, found=True)
            if done is not None:
                return done
        schema: Dict[Any, Any] = {}
        if len(cands) > 1:
            schema = _pick_model(cands)
        else:
            self._set_confirm_only()
        return self.async_show_form(step_id="discovery_confirm", data_schema=vol.Schema(schema), errors=errors,
                                    description_placeholders={"name": f["name"], "models": ", ".join(cands)})

    async def async_step_reconfigure(self, user_input: Optional[Dict[str, Any]] = None):
        """Reconfigure: the box's new IP address. That entry and the others of the same box (a controller's encoders and
        decoders) move to it, as a box found again by its MAC does (_moved). The unique ids are kept, so every
        entity id, its history and its room stay. Only a connect + one read at the new address is sent; nothing is set."""
        entry = self._get_reconfigure_entry()
        old = entry.data.get(CONF_HOST) or ""
        controllers = (await self.hass.async_add_executor_job(disc_data))["controllers"]
        here = [e for e in self._async_current_entries(include_ignore=False) if e.data.get(CONF_HOST) == old]
        with_it = [e for es in boxes_of(here, controllers) if entry in es for e in es if e is not entry]
        errors: Dict[str, str] = {}
        if user_input is not None:
            host = (user_input.get(CONF_HOST) or "").strip()
            if not host:
                errors["base"] = "cannot_connect"
            elif host != old and any(e.data.get(CONF_HOST) == host and e.data.get(CONF_MODEL) == entry.data.get(CONF_MODEL)
                                     and (e.data.get(CONF_BOX) or None) == (entry.data.get(CONF_BOX) or None)
                                     for e in self._async_current_entries(include_ignore=False)):
                return self.async_abort(reason="already_configured")
            else:
                self.model = entry.data[CONF_MODEL]
                try:
                    self.profile = await async_profile(self.hass, self.model, load_profile)
                    await _try(self.profile, dict(entry.data, **{CONF_HOST: host}))
                except (LinkError, NoProfile) as err:
                    errors["base"] = _why(err)
            if not errors:
                def title(e: Any) -> str:
                    return e.title.replace(old, host) if old and old in (e.title or "").split() else e.title
                for e2 in with_it:
                    self.hass.config_entries.async_update_entry(e2, title=title(e2), data=dict(e2.data, **{CONF_HOST: host}))
                    self.hass.config_entries.async_schedule_reload(e2.entry_id)
                for f in self._async_in_progress(include_uninitialized=True):
                    if f["flow_id"] != self.flow_id and (f.get("context") or {}).get("kanexpro_host") == host:
                        self.hass.config_entries.flow.async_abort(f["flow_id"])
                return self.async_update_reload_and_abort(entry, title=title(entry), data_updates={CONF_HOST: host})
        return self.async_show_form(step_id="reconfigure", data_schema=vol.Schema({vol.Required(CONF_HOST, default=old): str}), errors=errors,
                                    description_placeholders={"model": entry.data.get(CONF_MODEL) or "", "old": old, "with": str(len(with_it))})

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
        spec = _stream_spec(self.config_entry)
        errors: Dict[str, str] = {}
        if user_input is not None:
            data = _keep_login(self.config_entry.options, user_input)
            if spec:
                data = S.keep_secrets(self.config_entry.options, data)
                bad = S.check_target(spec, data)
                if bad:
                    errors["base"] = bad
            if not errors:
                return self.async_create_entry(title="", data=data)
        opts = self.config_entry.options
        schema: Dict[Any, Any] = {vol.Required(CONF_POLL, default=opts.get(CONF_POLL, DEFAULT_POLL)): vol.All(int, vol.Range(min=2, max=3600))}
        for n in _encoders(self.config_entry):
            for key, dom in (("remote_%d" % n, ["remote"]), ("picture_%d" % n, ["camera", "image"])):
                schema[vol.Optional(key, description={"suggested_value": opts.get(key)})] = selector.EntitySelector(selector.EntitySelectorConfig(domain=dom))
        if _captures(self.config_entry):
            schema[vol.Optional(CONF_WEB_USER, description={"suggested_value": opts.get(CONF_WEB_USER)})] = selector.TextSelector()
            schema[vol.Optional(CONF_WEB_PASSWORD)] = selector.TextSelector(selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD))
        if spec:
            names = [p["name"] for p in spec["platforms"]]
            schema[vol.Optional(S.CONF_PLATFORM, description={"suggested_value": opts.get(S.CONF_PLATFORM)})] = selector.SelectSelector(
                selector.SelectSelectorConfig(options=names, mode=selector.SelectSelectorMode.DROPDOWN))
            schema[vol.Optional(S.CONF_CUSTOM_URL, description={"suggested_value": opts.get(S.CONF_CUSTOM_URL)})] = selector.TextSelector()
            schema[vol.Optional(S.CONF_STREAM_KEY)] = selector.TextSelector(selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD))
            if opts.get(S.CONF_STREAM_KEY):
                schema[vol.Optional(S.CONF_KEY_CLEAR, default=False)] = selector.BooleanSelector()
            schema[vol.Optional(S.CONF_WEB_USER, description={"suggested_value": opts.get(S.CONF_WEB_USER)})] = selector.TextSelector()
            schema[vol.Optional(S.CONF_WEB_PASSWORD)] = selector.TextSelector(selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD))
        return self.async_show_form(step_id="init", data_schema=vol.Schema(schema), errors=errors,
                                    description_placeholders={"key": "saved" if opts.get(S.CONF_STREAM_KEY) else "not set"})


def _stream_spec(entry: Any) -> Optional[Dict[str, Any]]:
    """A streaming encoder's Stream section (Configure offers Go live's platform and key), else None."""
    coord = getattr(entry, "runtime_data", None)
    return S.stream_of(coord.box) if coord is not None else None


def _captures(entry: Any) -> bool:
    """A controller whose web page makes its encoders' pictures (Configure offers its web login)."""
    if entry.data.get(CONF_CONNECT) == CONNECT_BOX or entry.data.get(CONF_BOX):
        return False
    coord = getattr(entry, "runtime_data", None)
    return can_capture(entry.data.get(CONF_MODEL)) and (coord is None or is_controller(coord.box.p))


def _keep_login(old: Any, new: Dict[str, Any]) -> Dict[str, Any]:
    """Configure's answer to keep: an empty password keeps the one given before (same user); an empty user clears both."""
    out = dict(new)
    user = str(out.get(CONF_WEB_USER) or "").strip()
    if not user:
        out.pop(CONF_WEB_USER, None)
        out.pop(CONF_WEB_PASSWORD, None)
        return out
    out[CONF_WEB_USER] = user
    if not out.get(CONF_WEB_PASSWORD):
        if (old or {}).get(CONF_WEB_PASSWORD) and (old or {}).get(CONF_WEB_USER) == user:
            out[CONF_WEB_PASSWORD] = old[CONF_WEB_PASSWORD]
        else:
            out.pop(CONF_WEB_PASSWORD, None)
    return out
