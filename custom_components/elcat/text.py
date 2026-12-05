"""Pravidla dekodérů na stanici: kdy poslouchat SSTV a APRS (kmitočet + mód)."""

from __future__ import annotations

from homeassistant.components.text import TextEntity
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .api import ElcatChyba
from .coordinator import ElcatConfigEntry, ElcatKoordinator
from .entity import ElcatEntita


async def async_setup_entry(
    hass: HomeAssistant, entry: ElcatConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    k = entry.runtime_data
    async_add_entities([ElcatPravidla(k, "sstv"), ElcatPravidla(k, "aprs")])


class ElcatPravidla(ElcatEntita, TextEntity):
    """Např. „14.230 USB; 14.233 USB“. Prázdné = dekodér běží pořád."""

    _attr_native_max = 255

    def __init__(self, koordinator: ElcatKoordinator, dekoder: str) -> None:
        super().__init__(koordinator, f"{dekoder}_kmitocty")
        self._dekoder = dekoder

    @property
    def native_value(self) -> str | None:
        return (self.coordinator.data.dekodery.get(self._dekoder) or {}).get("pravidla")

    async def async_set_value(self, value: str) -> None:
        try:
            await self.coordinator.klient.nastav({f"{self._dekoder}_kmitocty": value.strip()})
        except ElcatChyba as err:
            raise HomeAssistantError(f"Stanice pravidla nepřijala: {err}") from err
        await self.coordinator.async_request_refresh()
