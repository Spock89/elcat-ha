"""Rádio u stanice: živý stav pro stránku ELCAT a povely.

Pravidlo: rádio se dá z Home Assistantu ovládat, jen když ke stanici není
přihlášený žádný ELCAT. Hlídá se tady, ne jen na stránce — platí tedy i pro
každého, kdo by povel poslal jinudy.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback

from .api import ElcatChyba, ElcatKlient
from .const import INTERVAL_RADIA

_LOGGER = logging.getLogger(__name__)

# Co ze stavu stanice jde na stránku (adresy klientů a další provozní údaje ne).
_KLICE = (
    "radio", "stavRadia", "vysila", "ovladani", "kmitocetA", "kmitocetB", "vfo", "mod",
    "sMetr", "vykon", "napeti", "vykonMetr", "alc", "psv", "zvuk",
)


class RadioZamceno(Exception):
    """Povel teď nejde; `duvod` je klíč pro text na stránce."""

    def __init__(self, duvod: str) -> None:
        super().__init__(duvod)
        self.duvod = duvod


def pocet_elcatu(stav: dict[str, Any]) -> int | None:
    """Kolik ELCATů je ke stanici přihlášených. None = stanice to neřekla."""
    klienti = stav.get("klienti")
    if not isinstance(klienti, list):
        return None
    return sum(1 for k in klienti if k.get("prihlasen"))


def pripojene(stav: dict[str, Any]) -> bool:
    return stav.get("stavRadia") == "connected"


def kmitocet(stav: dict[str, Any], *, druhy: bool = False) -> int | None:
    """Kmitočet aktivního (nebo druhého) VFO v Hz; bez rádia None, ne poslední známý."""
    if not pripojene(stav):
        return None
    return stav.get("kmitocetB" if (stav.get("vfo") == "B") != druhy else "kmitocetA")


def zamek(stav: dict[str, Any]) -> str | None:
    """Proč rádio nejde ovládat, nebo None. Neznámý počet ELCATů = nejde."""
    if not pripojene(stav):
        return "radio"
    if stav.get("ovladani") is False:
        return "vypnuto"
    if pocet_elcatu(stav) != 0:
        return "elcat"
    if stav.get("vysila"):
        return "vysila"
    return None


class Radio:
    """Čte stav rádia, jen dokud se na něj někdo dívá, a posílá povely."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, klient: ElcatKlient) -> None:
        self._hass = hass
        self._entry = entry
        self._klient = klient
        self._odberatele: set[Callable[[dict[str, Any]], None]] = set()
        self._uloha: asyncio.Task[None] | None = None
        self._povely = asyncio.Lock()
        self._posledni: dict[str, Any] | None = None

    @callback
    def odebirej(self, odberatel: Callable[[dict[str, Any]], None]) -> Callable[[], None]:
        """Přihlásí odběr stavu (jednou za vteřinu). Vrátí odhlášení."""
        self._odberatele.add(odberatel)
        if self._posledni is not None:
            odberatel(self._posledni)
        if self._uloha is None:
            self._uloha = self._entry.async_create_background_task(
                self._hass, self._ctenar(), "elcat stav rádia"
            )

        @callback
        def odhlas() -> None:
            self._odberatele.discard(odberatel)
            if not self._odberatele:
                self.zavri()

        return odhlas

    @callback
    def zavri(self) -> None:
        """Přestane číst."""
        if self._uloha is not None:
            self._uloha.cancel()
            self._uloha = None
        self._posledni = None

    async def _ctenar(self) -> None:
        while True:
            try:
                await self._nacti()
            except ElcatChyba:
                self._rozesli({"dostupna": False, "zamek": "nedostupna"})
            except Exception:
                _LOGGER.exception("Nečekaná chyba při čtení stavu rádia")
                self._rozesli({"dostupna": False, "zamek": "nedostupna"})
            await asyncio.sleep(INTERVAL_RADIA)

    async def _nacti(self) -> dict[str, Any]:
        stav = await self._klient.stav()
        self._rozesli(
            {
                "dostupna": True,
                "zamek": zamek(stav),
                "elcatu": pocet_elcatu(stav),
                **{k: stav[k] for k in _KLICE if k in stav},
            }
        )
        return stav

    @callback
    def _rozesli(self, zprava: dict[str, Any]) -> None:
        self._posledni = zprava
        for o in list(self._odberatele):
            o(zprava)

    async def povel(self, povel: dict[str, Any]) -> None:
        """Pošle povel. Stav se čte těsně předtím znovu: ELCAT se mohl připojit."""
        async with self._povely:
            if duvod := zamek(await self._klient.stav()):
                raise RadioZamceno(duvod)
            await self._klient.povel(povel)
