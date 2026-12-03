"""One entity per control the box offers, named as its row in the guide."""
from __future__ import annotations

from typing import Any, Dict, List

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, PLATFORM_OF, look, made, zone_parts
from .coordinator import KanexProCoordinator

def ctls_for(entry: ConfigEntry, platform: str) -> List[Dict[str, Any]]:
    return [c for c in entry.runtime_data.box.ctls() if PLATFORM_OF.get(c["kind"]) == platform and made(c)]


class KanexProEntity(CoordinatorEntity[KanexProCoordinator]):
    _attr_has_entity_name = True

    def __init__(self, coord: KanexProCoordinator, entry: ConfigEntry, ctl: Dict[str, Any]):
        super().__init__(coord)
        self.ctl = ctl
        uid = entry.unique_id or entry.entry_id
        self._attr_unique_id = "%s-%s" % (uid, ctl["name"])
        self._attr_name = ctl["label"]
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, uid)}, manufacturer="KanexPro", model=coord.box.p["model"], name=entry.title)
        box = coord.box
        cat, on = look(ctl, zone_parts(box.p, getattr(box, "itself", False), {c["name"] for c in box.ctls()}))
        self._attr_entity_category = {"config": EntityCategory.CONFIG, "diagnostic": EntityCategory.DIAGNOSTIC}.get(cat)
        self._attr_entity_registry_enabled_default = on

    @property
    def reading(self) -> Any:
        return self.coordinator.box.reading(self.ctl)
