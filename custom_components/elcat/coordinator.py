"""Koordinátor: jednou za chvíli načte stav stanice."""

from __future__ import annotations

from dataclasses import dataclass
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import ElcatChyba, ElcatKlient, ElcatSpatneHeslo
from .const import CONF_HODIN, DOMAIN, INTERVAL, VYCHOZI_HODIN

_LOGGER = logging.getLogger(__name__)


@dataclass
class ElcatData:
    """Co se ze stanice načetlo při jednom dotazu."""

    dekodery: dict[str, Any]
    aprs: dict[str, Any]


type ElcatConfigEntry = ConfigEntry[ElcatKoordinator]


class ElcatKoordinator(DataUpdateCoordinator[ElcatData]):
    """Načítá dekodéry a APRS stanice."""

    config_entry: ElcatConfigEntry

    def __init__(self, hass: HomeAssistant, entry: ElcatConfigEntry, klient: ElcatKlient) -> None:
        super().__init__(hass, _LOGGER, config_entry=entry, name=DOMAIN, update_interval=INTERVAL)
        self.klient = klient

    @property
    def hodin(self) -> float:
        """Jak staré APRS stanice ještě ukazovat."""
        return float(self.config_entry.options.get(CONF_HODIN, VYCHOZI_HODIN))

    async def _async_update_data(self) -> ElcatData:
        try:
            dekodery = await self.klient.dekodery()
            aprs = await self.klient.aprs(self.hodin)
        except ElcatSpatneHeslo as err:
            raise ConfigEntryAuthFailed from err
        except ElcatChyba as err:
            raise UpdateFailed(f"Stanice neodpovídá: {err}") from err
        return ElcatData(dekodery=dekodery, aprs=aprs)
