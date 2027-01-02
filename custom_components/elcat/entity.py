"""Společný základ entit ELCAT."""

from __future__ import annotations

from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .coordinator import ElcatKoordinator
from .skener import SkenerKoordinator


class ElcatEntita[K: ElcatKoordinator | SkenerKoordinator = ElcatKoordinator](CoordinatorEntity[K]):
    """Entita patřící k jedné stanici nebo skeneru."""

    _attr_has_entity_name = True

    def __init__(self, koordinator: K, klic: str) -> None:
        super().__init__(koordinator)
        self._attr_unique_id = f"{koordinator.config_entry.entry_id}_{klic}"
        self._attr_translation_key = klic
        self._attr_device_info = koordinator.zarizeni


class SkenerEntita(ElcatEntita[SkenerKoordinator]):
    """Entita skeneru; bez spojení nedostupná."""

    @property
    def available(self) -> bool:
        return self.coordinator.dostupny
