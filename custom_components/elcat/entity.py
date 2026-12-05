"""Společný základ entit ELCAT."""

from __future__ import annotations

from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import ElcatKoordinator


class ElcatEntita(CoordinatorEntity[ElcatKoordinator]):
    """Entita patřící k jedné stanici."""

    _attr_has_entity_name = True

    def __init__(self, koordinator: ElcatKoordinator, klic: str) -> None:
        super().__init__(koordinator)
        entry = koordinator.config_entry
        self._attr_unique_id = f"{entry.entry_id}_{klic}"
        self._attr_translation_key = klic
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=f"ELCAT stanice {entry.data[CONF_HOST]}",
            manufacturer="ELCAT",
            model="Stanice u rádia",
            sw_version=koordinator.data.dekodery.get("verze"),
            configuration_url=f"http://{entry.data[CONF_HOST]}:{entry.data[CONF_PORT]}",
        )
