"""A kept copy of each set-up box's profile, so a copy of the integration that lacks one never stops that box.

A one-model download carries custom_components/kanexpro with that model's profile only. Copied over an install by
replacing the folder (the way most file tools copy a folder), it took every other model's profile away, and each of
those entries failed setup with a bare KeyError. The same happens when an every-model package no longer carries a
model a home already has.

Now every profile a box is set up with is kept in Home Assistant's storage (.storage/kanexpro.profiles). When this
copy has no profile for an entry's model, the kept one is used (with a warning that says which package to install).
With none kept either, setup stops with words that say so, not a KeyError.
"""
from __future__ import annotations

import logging
from typing import Any, Callable, Dict

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from .const import DOMAIN
from .core import load_profile

_LOGGER = logging.getLogger(__name__)
KEY = "%s.profiles" % DOMAIN
_DATA = "%s_kept_profiles" % DOMAIN


class NoProfile(Exception):
    """This copy has no profile for the model, and none is kept."""


async def _kept(hass: HomeAssistant) -> Dict[str, Any]:
    k = hass.data.get(_DATA)
    if k is None:
        store: Store = Store(hass, 1, KEY)
        data = await store.async_load()
        k = hass.data.setdefault(_DATA, {"store": store, "profiles": dict(data or {})})
    return k


def missing_words(model: str) -> str:
    return ("This copy of the KanexPro integration has no profile for the %s. Install the every-model package "
            "(KanexPro-HomeAssistant), which has every model, and restart Home Assistant." % model)


async def async_profile(hass: HomeAssistant, model: str, load: Callable[[str], Dict[str, Any]] = load_profile) -> Dict[str, Any]:
    """The model's profile from this copy (and kept); else the kept one; else NoProfile."""
    k = await _kept(hass)
    try:
        profile = await hass.async_add_executor_job(load, model)
    except (KeyError, OSError, ValueError):
        profile = k["profiles"].get(model)
        if profile is None:
            raise NoProfile(missing_words(model)) from None
        _LOGGER.warning("%s Using the %s profile kept from when it was set up.", missing_words(model), model)
        return profile
    if k["profiles"].get(model) != profile:
        k["profiles"][model] = profile
        k["store"].async_delay_save(lambda: k["profiles"], 1)
    return profile


async def async_kept_only(hass: HomeAssistant, model: str) -> Dict[str, Any]:
    """The kept profile alone (for a controller this copy may not carry); KeyError if none."""
    return (await _kept(hass))["profiles"][model]
