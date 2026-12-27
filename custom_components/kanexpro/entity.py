"""One entity per control the box offers, named as its row in the guide."""
from __future__ import annotations

from typing import Any, Dict, List

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, PLATFORM_OF, look, made, zone_parts
from .coordinator import KanexProCoordinator
from .view import endpoint_of, extra_ctls, label, listed, row_value, shown, through_listed


def ctls_for(entry: ConfigEntry, platform: str) -> List[Dict[str, Any]]:
    """The controls made on this platform: a controller's only for the encoders and decoders it lists, plus its
    reading of each of them (a Source's state, a decoder's screen)."""
    box = entry.runtime_data.box
    now = listed(box)
    every = list(box.ctls()) + extra_ctls(box)
    return [c for c in every if PLATFORM_OF.get(c["kind"]) == platform and made(c) and shown(box, c, now)]


class KanexProEntity(CoordinatorEntity[KanexProCoordinator]):
    _attr_has_entity_name = True

    def __init__(self, coord: KanexProCoordinator, entry: ConfigEntry, ctl: Dict[str, Any]):
        super().__init__(coord)
        self.ctl = ctl
        uid = entry.unique_id or entry.entry_id
        self._attr_unique_id = "%s-%s" % (uid, ctl["name"])
        self._attr_name = label(coord.box.p, ctl)
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, uid)}, manufacturer="KanexPro", model=coord.box.p["model"], name=entry.title)
        self._end = endpoint_of(coord.box.p, ctl)
        if ctl.get("ctlrow"):
            self._attr_entity_category = None
            self._attr_entity_registry_enabled_default = True
            return
        box = coord.box
        cat, on = look(ctl, zone_parts(box.p, getattr(box, "itself", False), {c["name"] for c in box.ctls()}))
        if self._end is not None and ctl.get("op") == "route":
            cat, on = None, True
        if box.p.get("stream"):
            cat, on = ("config" if ctl.get("op") else "diagnostic"), False
        self._attr_entity_category = {"config": EntityCategory.CONFIG, "diagnostic": EntityCategory.DIAGNOSTIC}.get(cat)
        self._attr_entity_registry_enabled_default = on

    @property
    def available(self) -> bool:
        """A decoder or encoder the controller no longer lists reads unavailable (never a stale On)."""
        if not super().available:
            return False
        if self._end is None:
            return self.ctl.get("kind") == "led" or through_listed(self.coordinator.box) is not False
        now = listed(self.coordinator.box)
        return now is not None and self._end in now

    @property
    def reading(self) -> Any:
        if self.ctl.get("ctlrow"):
            return row_value(self.coordinator.box, self.ctl)
        return self.coordinator.box.reading(self.ctl)

    @property
    def level_asked(self) -> bool:
        """An output's level that is asked once a minute (levels.py): shown as the box said it, never as last sent."""
        return self.ctl["name"] in self.coordinator.levels.names
