"""One media_player 'zone' per output / decoder / amp output (profile["zones"]).

A zone sends nothing of its own: each part is a control the box already offers (its switch / select / number stays as
it is), so power, source, volume and mute here are those controls' commands. This is the entity Home Assistant's
HomeKit Bridge shows as a TV with an input picker, and the one its Alexa / Google exposure handles best.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Set

from homeassistant.components.media_player import MediaPlayerDeviceClass, MediaPlayerEntity, MediaPlayerEntityFeature, MediaPlayerState
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import KanexProCoordinator
from .view import decoder_number, encoders_for, endpoint_of, listed, listed_encoders, other_generation, shown, through_listed

PARALLEL_UPDATES = 1

NOT_AN_INPUT = {"nothing", "off", "none", "picture muted", "test pattern"}


def spoken_sources(choices: List[str]) -> Dict[str, str]:
    """The zone's source list as Alexa and Google know it, spoken name -> the box's own choice.
    Home Assistant's Alexa side keeps only source names Alexa recognises ('Input 1'..'Input 10', 'HDMI 1', 'AUX' ...) and
    drops the rest ('Dante in 1', 'Mixer 1'), so every input is 'Input 1'..'Input N' in the box's own order; a choice
    that picks no input keeps its name. A box whose inputs are already 'Input 1'.. maps each to itself."""
    out: Dict[str, str] = {}
    n = 0
    for c in choices:
        if str(c).strip().lower() in NOT_AN_INPUT:
            out[c] = c
        else:
            n += 1
            out["Input %d" % n] = c
    return out


def offered(spoken: Dict[str, str], now: Optional[Set[int]], cur: Any = None) -> Dict[str, str]:
    """The spoken -> box choices a zone offers (1.4.23): on a controller, or a box reached through one, only the encoders
    it lists now (and a choice that picks no input, and what it shows now), like the 'Picture from' select; every choice
    before the first read or on any other box. Each keeps its number ('Input 3' stays Encoder 3), so a scene or a voice
    command made before an encoder was unplugged still means the same one."""
    if now is None:
        return dict(spoken)
    encs = {"Encoder %d" % n for n in now}
    out = {k: v for k, v in spoken.items()
           if not str(v).startswith("Encoder ") or v in encs or v == cur}
    return out or dict(spoken)


def zones_for(entry) -> list:
    """The profile's zones, each part resolved to the control it names (a control of the role this box is not set as is
    left out; a zone left with no source and no volume is not a zone)."""
    box = entry.runtime_data.box
    by_name = {c["name"]: c for c in box.ctls()}
    out = []
    for z in ([] if getattr(box, "itself", False) else box.p.get("zones", [])):
        parts: Dict[str, Any] = {}
        for part in ("source", "power", "volume", "mute", "tv"):
            ref = z.get(part)
            if isinstance(ref, dict):
                if ref.get("on") in by_name and ref.get("off") in by_name:
                    parts[part] = {"pair": (by_name[ref["on"]], by_name[ref["off"]]), "key": ref.get("key")}
            elif ref in by_name:
                parts[part] = by_name[ref]
        if not (parts.get("source") or parts.get("volume")):
            continue
        if any(isinstance(c, dict) and "name" in c and not shown(box, c) for c in parts.values()):
            continue
        out.append((z, parts))
    return out


async def async_setup_entry(hass, entry, add):
    add(KanexProZone(entry.runtime_data, entry, z, parts) for z, parts in zones_for(entry))


class KanexProZone(CoordinatorEntity[KanexProCoordinator], MediaPlayerEntity):
    _attr_has_entity_name = True
    _attr_device_class = MediaPlayerDeviceClass.TV

    def __init__(self, coord: KanexProCoordinator, entry, zone: Dict[str, Any], parts: Dict[str, Any]):
        super().__init__(coord)
        self.zone = zone
        self.parts = parts
        uid = entry.unique_id or entry.entry_id
        self._attr_unique_id = "%s-%s" % (uid, zone["name"])
        self._attr_name = zone.get("label")
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, uid)}, manufacturer="KanexPro", model=coord.box.p["model"], name=entry.title)
        self._spoken: Dict[str, str] = {}
        self._box_name: Dict[str, str] = {}
        f = MediaPlayerEntityFeature(0)
        if parts.get("source"):
            f |= MediaPlayerEntityFeature.SELECT_SOURCE
            self._spoken = spoken_sources(list(parts["source"]["choices"]))
            self._box_name = {v: k for k, v in self._spoken.items()}
            self._attr_source_list = list(self._spoken)
        if parts.get("power"):
            f |= MediaPlayerEntityFeature.TURN_ON | MediaPlayerEntityFeature.TURN_OFF
        if parts.get("volume"):
            f |= MediaPlayerEntityFeature.VOLUME_SET | MediaPlayerEntityFeature.VOLUME_STEP
        if parts.get("mute"):
            f |= MediaPlayerEntityFeature.VOLUME_MUTE
        self._attr_supported_features = f
        self._sent: Dict[str, Any] = {}
        src = parts.get("source")
        self._end = endpoint_of(coord.box.p, src) if isinstance(src, dict) and "name" in src else None
        self._attr_assumed_state = not any(self._key(p) for p in ("source", "power", "volume", "mute") if p in parts)

    @staticmethod
    def _one(part: Any) -> Optional[Dict[str, Any]]:
        return None if part is None or "pair" in part else part

    def _key(self, part: str) -> bool:
        c = self.parts.get(part)
        return bool(c and c.get("key"))

    def _read(self, part: str) -> Any:
        p = self.parts.get(part)
        c = self._one(p)
        if c:
            r = self.coordinator.box.reading(c)
        elif p and p.get("key"):
            v = self.coordinator.box.state.get(p["key"])
            r = v if isinstance(v, bool) else None
        else:
            r = None
        return self._sent.get(part) if r is None else r

    @property
    def available(self) -> bool:
        """A decoder the controller no longer lists reads unavailable, never On."""
        if not super().available:
            return False
        if self._end is None:
            return through_listed(self.coordinator.box) is not False
        now = listed(self.coordinator.box)
        return now is not None and self._end in now

    @property
    def state(self) -> MediaPlayerState:
        if self.parts.get("power"):
            on = self._read("power")
            if on is False:
                return MediaPlayerState.OFF
        if self._end is not None and self._end[0] == "dec" and self._sent.get("power") is None:
            row = ((self.coordinator.box.ctl_seen or {}).get("dec") or {}).get(self._end[1]) or {}
            if row.get("hdmi") is False:
                return MediaPlayerState.OFF
        return MediaPlayerState.ON

    def _offered(self) -> Dict[str, str]:
        if not self._spoken:
            return {}
        src = self._one(self.parts.get("source"))
        now = encoders_for(self.coordinator.box, src) if src else listed_encoders(self.coordinator.box)
        return offered(self._spoken, now, self._read("source"))

    @property
    def source_list(self) -> Optional[List[str]]:
        """Only the encoders the controller lists (1.4.23, ), so the picker, HomeKit, Alexa and
        Google never offer one this display cannot show."""
        return list(self._offered()) if self._spoken else None

    @property
    def source(self) -> Optional[str]:
        """The spoken name ('Input 2') of the box's choice it reads ('Dante in 2')."""
        r = self._read("source")
        return None if r is None else self._box_name.get(r, r)

    @property
    def media_title(self) -> Optional[str]:
        """The box's own name for what the zone plays: the line Home Assistant's media card shows under the zone."""
        if not self.parts.get("source") or self.state == MediaPlayerState.OFF:
            return None
        r = self._read("source")
        return None if r is None else str(r)

    @property
    def extra_state_attributes(self) -> Optional[Dict[str, Any]]:
        if not self._spoken:
            return None
        r = self._read("source")
        return {"source_name": r, "source_names": self._offered()}

    @property
    def volume_level(self) -> Optional[float]:
        c = self.parts.get("volume")
        v = self._read("volume") if c else None
        if v is None or c["max"] <= c["min"]:
            return None
        return max(0.0, min(1.0, (float(v) - c["min"]) / (c["max"] - c["min"])))

    @property
    def is_volume_muted(self) -> Optional[bool]:
        m = self._read("mute") if self.parts.get("mute") else None
        return None if m is None else bool(m)

    async def _toggle(self, part: str, on: bool) -> None:
        p = self.parts[part]
        if "pair" in p:
            await self.coordinator.async_set(p["pair"][0] if on else p["pair"][1])
            if p.get("key"):
                self.coordinator.box.state[p["key"]] = on
                self.coordinator.async_set_updated_data(dict(self.coordinator.box.state))
        else:
            await self.coordinator.async_set(p, on)
        self._sent[part] = on
        self.async_write_ha_state()

    async def async_turn_on(self) -> None:
        await self._toggle("power", True)

    async def async_turn_off(self) -> None:
        await self._toggle("power", False)

    async def async_mute_volume(self, mute: bool) -> None:
        await self._toggle("mute", mute)

    def box_choice(self, source: str) -> str:
        """A spoken name back to the box's choice; the box's own name (an older automation) is taken as it is."""
        if source in self._spoken:
            return self._spoken[source]
        if source in self._box_name:
            return source
        low = {k.lower().replace(" ", ""): v for k, v in self._spoken.items()}
        hit = low.get(str(source).lower().replace(" ", ""))
        if hit is None:
            raise HomeAssistantError("%s is not a source of %s" % (source, self.zone.get("label") or self.zone["name"]))
        return hit

    async def async_select_source(self, source: str) -> None:
        choice = self.box_choice(source)
        now = listed_encoders(self.coordinator.box)
        if now is not None and str(choice).startswith("Encoder ") and choice not in self._offered().values():
            enc = int(choice.split()[-1])
            src = self._one(self.parts.get("source"))
            gen = other_generation(self.coordinator.box, enc, decoder_number(self.coordinator.box, src)) if src and enc in now else None
            if gen:
                raise HomeAssistantError("%s works with Gen %d displays only, and %s is Gen %d, so it was not sent."
                                         % (choice, gen[0], self.zone.get("label") or self.zone["name"], gen[1]))
            has = ", ".join("Encoder %d" % n for n in sorted(now)) or "no encoder"
            raise HomeAssistantError("%s is not paired with the controller (it lists %s), so %s was not sent."
                                     % (choice, has, self.zone.get("label") or self.zone["name"]))
        await self.coordinator.async_set(self.parts["source"], choice)
        self._sent["source"] = choice
        self.async_write_ha_state()

    async def async_set_volume_level(self, volume: float) -> None:
        c = self.parts["volume"]
        v = int(round(c["min"] + max(0.0, min(1.0, volume)) * (c["max"] - c["min"])))
        await self.coordinator.async_set(c, v)
        self._sent["volume"] = v
        self.async_write_ha_state()

    async def async_volume_up(self) -> None:
        await self._step(1)

    async def async_volume_down(self) -> None:
        await self._step(-1)

    async def _step(self, sign: int) -> None:
        c = self.parts["volume"]
        now = self._read("volume")
        if now is None:
            raise HomeAssistantError("The volume of %s has not been read, so it cannot be stepped up or down: set a level instead"
                                     % (self.zone.get("label") or self.zone["name"]))
        step = max(1, int(round((c["max"] - c["min"]) / 20)))
        v = max(c["min"], min(c["max"], int(now) + sign * step))
        await self.coordinator.async_set(c, v)
        self._sent["volume"] = v
        self.async_write_ha_state()
