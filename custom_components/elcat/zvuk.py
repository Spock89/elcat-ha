"""Živý zvuk z rádia: jedno spojení na stanici, v HA se rozdělí posluchačům.

Stanice (malé Pi) tak posílá zvuk do HA jen jednou, ať poslouchá kolik chce
prohlížečů a přehrávačů. Bez posluchačů se spojení zavře.
"""

from __future__ import annotations

import asyncio
import logging
import struct

import aiohttp

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback

from .api import ElcatChyba, ElcatKlient
from .const import ZVUK_KMITOCET, ZVUK_RAMEC_S

_LOGGER = logging.getLogger(__name__)

# Nejvýš 1 s zvuku čeká na pomalého posluchače, pak se zahazuje nejstarší.
_FRONTA = int(1 / ZVUK_RAMEC_S)
_ZNOVU_S = 2


class Posluchac:
    """Jeden odběratel zvuku. `None` z `dalsi()` = konec."""

    def __init__(self) -> None:
        self._fronta: asyncio.Queue[bytes | None] = asyncio.Queue(_FRONTA)

    @callback
    def dej(self, data: bytes | None) -> None:
        if self._fronta.full():
            self._fronta.get_nowait()
        self._fronta.put_nowait(data)

    async def dalsi(self) -> bytes | None:
        return await self._fronta.get()


class Zvuk:
    """Rozděluje zvuk ze stanice."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, klient: ElcatKlient) -> None:
        self._hass = hass
        self._entry = entry
        self._klient = klient
        self._posluchaci: set[Posluchac] = set()
        self._uloha: asyncio.Task[None] | None = None

    @callback
    def pridej(self) -> Posluchac:
        p = Posluchac()
        self._posluchaci.add(p)
        if self._uloha is None:
            self._uloha = self._entry.async_create_background_task(
                self._hass, self._prijem(), "elcat zvuk z rádia"
            )
        return p

    @callback
    def odeber(self, p: Posluchac) -> None:
        self._posluchaci.discard(p)
        if not self._posluchaci and self._uloha is not None:
            self._uloha.cancel()
            self._uloha = None

    @callback
    def zavri(self) -> None:
        """Ukončí všechny posluchače (odebrání integrace, konec HA)."""
        for p in list(self._posluchaci):
            p.dej(None)
            self.odeber(p)

    async def _prijem(self) -> None:
        while True:
            try:
                ws = await self._klient.poslech()
                try:
                    async for zprava in ws:
                        if zprava.type is aiohttp.WSMsgType.BINARY:
                            for p in self._posluchaci:
                                p.dej(zprava.data)
                finally:
                    await ws.close()
            except ElcatChyba as err:
                _LOGGER.debug("Zvuk ze stanice nejde: %s", err)
            except Exception:
                _LOGGER.exception("Nečekaná chyba při příjmu zvuku")
            await asyncio.sleep(_ZNOVU_S)


def wav_hlavicka(nazev: str) -> bytes:
    """Hlavička WAV bez konce (živý proud) s názvem, který přehrávače ukážou."""
    jmeno = nazev.encode() + b"\0"
    jmeno += b"\0" * (len(jmeno) % 2)
    info = b"INFO" + b"INAM" + struct.pack("<I", len(jmeno)) + jmeno
    bez_konce = 0xFFFFFFFF
    return (
        b"RIFF" + struct.pack("<I", bez_konce) + b"WAVE"
        + b"fmt " + struct.pack("<IHHIIHH", 16, 1, 1, ZVUK_KMITOCET, ZVUK_KMITOCET * 2, 2, 16)
        + b"LIST" + struct.pack("<I", len(info)) + info
        + b"data" + struct.pack("<I", bez_konce)
    )


def ticho(sekund: float) -> bytes:
    return bytes(int(ZVUK_KMITOCET * sekund) * 2)
