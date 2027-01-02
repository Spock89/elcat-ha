"""Živý zvuk: jedno spojení na zařízení, v HA se rozdělí posluchačům.

Malé Pi tak posílá zvuk do HA jen jednou, ať poslouchá kolik chce prohlížečů
a přehrávačů. Bez posluchačů se zvuk neposílá.
"""

from __future__ import annotations

import asyncio
from collections import deque
from collections.abc import Callable
import logging
import struct
import time
from typing import NamedTuple

import aiohttp

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback

from .api import ElcatChyba, ElcatKlient
from .const import ZVUK_KMITOCET

_LOGGER = logging.getLogger(__name__)

_ZNOVU_S = 2


class Kus(NamedTuple):
    """Kousek zvuku: PCM16 LE, u sterea prokládané kanály."""

    data: bytes
    kmitocet: int
    kanalu: int

    @property
    def sekund(self) -> float:
        return len(self.data) / (2 * self.kanalu * self.kmitocet)


class Posluchac:
    """Jeden odběratel zvuku. `None` z `dalsi()` = konec."""

    def __init__(self, nejvic: int) -> None:
        self._fronta: asyncio.Queue[Kus | None] = asyncio.Queue(nejvic)

    @callback
    def dej(self, kus: Kus | None) -> None:
        if self._fronta.full():    # nestíhá: zahodit nejstarší
            self._fronta.get_nowait()
        self._fronta.put_nowait(kus)

    async def dalsi(self) -> Kus | None:
        return await self._fronta.get()

    def hned(self) -> list[Kus | None]:
        """Všechno, co už čeká."""
        out = []
        while not self._fronta.empty():
            out.append(self._fronta.get_nowait())
        return out


class Odber:
    """Jeden přehrávač, který si bere zvukový proud — pro přehled na stránce, když to nehraje."""

    def __init__(self, kdo: str, adresa: str) -> None:
        self.kdo, self.adresa = kdo, adresa
        self.od = time.time()
        self.do: float | None = None
        self.proud: Proud | None = None
        self.zdrzeni_s = 0.0    # o kolik přehrávač odebíral pomaleji, než zvuk vznikal

    def prehled(self) -> dict[str, object]:
        p = self.proud
        return {
            "kdo": self.kdo, "adresa": self.adresa, "od": self.od, "do": self.do,
            "s": round(((self.do or time.time()) - self.od), 1),
            "zvuku_s": round(p.poslano_s, 1) if p else 0,
            "ticha_s": round(p.ticha_s, 1) if p else 0,
            "zahozeno_s": round(p.zahozeno_s, 1) if p else 0,
            "der": p.der if p else 0, "zdrzeni_s": round(self.zdrzeni_s, 1),
        }


class Rozvod:
    """Rozdává zvuk posluchačům; `prvni` / `posledni` zapíná a vypíná zdroj."""

    # Kolik kousků smí čekat na pomalého posluchače.
    fronta = 25
    # Zvuk chodí s přestávkami (skener mezi zastávkami mlčí) a pak i několik sekund naráz.
    prerusovany = False

    def __init__(self) -> None:
        self.odbery: deque[Odber] = deque(maxlen=6)    # poslední přehrávače (i ty, co už skončily)
        self.posluchaci: set[Posluchac] = set()

    @callback
    def prvni(self) -> None:
        """Začít brát zvuk ze zdroje."""

    @callback
    def posledni(self) -> None:
        """Přestat."""

    @callback
    def pridej(self) -> Posluchac:
        p = Posluchac(self.fronta)
        self.posluchaci.add(p)
        if len(self.posluchaci) == 1:
            self.prvni()
        return p

    @callback
    def odeber(self, p: Posluchac) -> None:
        if p not in self.posluchaci:
            return
        self.posluchaci.discard(p)
        if not self.posluchaci:
            self.posledni()

    @callback
    def rozdej(self, kus: Kus) -> None:
        for p in self.posluchaci:
            p.dej(kus)

    @callback
    def zavri(self) -> None:
        """Ukončí všechny posluchače (odebrání integrace, konec HA)."""
        for p in list(self.posluchaci):
            p.dej(None)
            self.odeber(p)


class Zvuk(Rozvod):
    """Zvuk z rádia u stanice."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, klient: ElcatKlient) -> None:
        super().__init__()
        self._hass = hass
        self._entry = entry
        self._klient = klient
        self._uloha: asyncio.Task[None] | None = None

    @callback
    def prvni(self) -> None:
        self._uloha = self._entry.async_create_background_task(self._hass, self._prijem(), "elcat zvuk z rádia")

    @callback
    def posledni(self) -> None:
        if self._uloha is not None:
            self._uloha.cancel()
            self._uloha = None

    async def _prijem(self) -> None:
        while True:
            try:
                ws = await self._klient.poslech()
                try:
                    async for zprava in ws:
                        if zprava.type is aiohttp.WSMsgType.BINARY:
                            self.rozdej(Kus(zprava.data, ZVUK_KMITOCET, 1))
                finally:
                    await ws.close()
            except ElcatChyba as err:
                _LOGGER.debug("Zvuk ze stanice nejde: %s", err)
            except Exception:
                _LOGGER.exception("Nečekaná chyba při příjmu zvuku")
            await asyncio.sleep(_ZNOVU_S)


class ZvukSkeneru(Rozvod):
    """Zvuk skeneru. Krabičce se říká, jestli ho má posílat."""

    fronta = 400
    prerusovany = True
    _OKNO_S = 20

    def __init__(self, chci: Callable[[bool], None]) -> None:
        super().__init__()
        self._chci = chci
        self._okno: deque[tuple[float, float]] = deque()    # (kdy přišlo, kolik vteřin zvuku)

    @callback
    def rozdej(self, kus: Kus) -> None:
        ted = time.monotonic()
        self._okno.append((ted, len(kus.data) / (2 * kus.kanalu * kus.kmitocet)))
        while self._okno[0][0] < ted - self._OKNO_S:
            self._okno.popleft()
        super().rozdej(kus)

    @property
    def dodavka(self) -> int | None:
        """Kolik procent zvuku za posledních pár vteřin z krabičky dorazilo (100 = plynule); None, když se neposlouchá."""
        if not self.posluchaci or not self._okno or self._okno[-1][0] < time.monotonic() - 2:
            return None
        # Od první dávky po poslední: první dávka se nepočítá, její zvuk patří času před ní.
        prvni = self._okno[0][0]
        doba = self._okno[-1][0] - prvni
        return round(100 * sum(s for kdy, s in self._okno if kdy - prvni > 0.1) / doba) if doba > 3 else None

    @callback
    def prvni(self) -> None:
        self._chci(True)

    @callback
    def posledni(self) -> None:
        self._chci(False)


def wav_hlavicka(nazev: str, kmitocet: int = ZVUK_KMITOCET, kanalu: int = 1) -> bytes:
    """Hlavička WAV bez konce (živý proud) s názvem, který přehrávače ukážou."""
    jmeno = nazev.encode() + b"\0"
    jmeno += b"\0" * (len(jmeno) % 2)
    info = b"INFO" + b"INAM" + struct.pack("<I", len(jmeno)) + jmeno
    bez_konce = 0xFFFFFFFF
    return (
        b"RIFF" + struct.pack("<I", bez_konce) + b"WAVE"
        + b"fmt " + struct.pack("<IHHIIHH", 16, 1, kanalu, kmitocet, kmitocet * 2 * kanalu, 2 * kanalu, 16)
        + b"LIST" + struct.pack("<I", len(info)) + info
        + b"data" + struct.pack("<I", bez_konce)
    )


class Proud:
    """Proud pro přehrávač: pevný formát a náskok jako u internetového rádia.

    Přehrávač (a Music Assistant před ním) si drží zásobu zvuku a z ní hraje. Kdyby
    dostával zvuk jen tempem hraní, zásobu by nikdy neměl a každé zakolísání by bylo
    slyšet. Proto se nejdřív nabere `naskok_s` skutečného zvuku (mezitím jde ticho
    tempem hraní, aby spojení žilo) a ten se pošle naráz. Potom jde zvuk tak, jak
    přichází — i po dávkách. Když zdroj mlčí tak dlouho, že by přehrávači zásoba
    došla (hledání stanic, přeladění, sken mezi hovory), drží ji nad nulou ticho
    a náskok se nabírá celý znovu; jinak by se po návratu hrálo skoro bez zásoby
    a každá opožděná dávka by byla slyšet.
    """

    KROK_S = 0.04
    # Jak dlouho bez nových dat čekat na plný náskok, než se začne s tím, co je.
    _CEKAT_S = 3.0
    # O kolik smí zásoba přehrávače přerůst náskok, než se starý zvuk zahodí.
    _NAVIC_S = 6.0

    def __init__(self, kmitocet: int, kanalu: int, naskok_s: float) -> None:
        self.kmitocet, self.kanalu = kmitocet, kanalu
        self._naskok_s = naskok_s
        self._bajtu_s = kmitocet * kanalu * 2
        self._ramec = kanalu * 2
        self._zasobnik = bytearray()
        self._zbytek = 0.0    # zaokrouhlení při převodu vzorkování
        self._ted: float | None = None       # čas posledního `vydej`
        self._od_dat_s = 0.0                 # jak dlouho nic nepřišlo
        self._nabira = True                  # nabírá se náskok, zatím jde ticho
        self._podlaha_s = 0.0                # pod kolik nesmí zásoba přehrávače klesnout (na začátku žádnou nemá)
        self._napred_s = 0.0                 # kolik zvuku má přehrávač navíc proti hodinám
        # Pro přehled na stránce.
        self.poslano_s = 0.0
        self.ticha_s = 0.0
        self.zahozeno_s = 0.0
        self.der = 0

    def _preved(self, kus: Kus) -> bytes:
        if (kus.kmitocet, kus.kanalu) == (self.kmitocet, self.kanalu):
            return kus.data
        import numpy as np  # noqa: PLC0415 — jen pro skener, stanice převod nepotřebuje

        x = np.frombuffer(kus.data[: len(kus.data) // (2 * kus.kanalu) * 2 * kus.kanalu], "<i2").reshape(-1, kus.kanalu)
        if not len(x):
            return b""
        presne = len(x) * self.kmitocet / kus.kmitocet + self._zbytek
        n = int(presne)
        self._zbytek = presne - n
        poloha = np.arange(n) * kus.kmitocet / self.kmitocet
        kanaly = [np.interp(poloha, np.arange(len(x)), x[:, c]) for c in range(kus.kanalu)]
        if self.kanalu == 1 and kus.kanalu == 2:
            kanaly = [(kanaly[0] + kanaly[1]) / 2]
        elif self.kanalu == 2 and kus.kanalu == 1:
            kanaly *= 2
        return np.stack(kanaly, axis=1).round().astype("<i2").tobytes()

    def dej(self, kus: Kus) -> None:
        self._zasobnik += self._preved(kus)
        self._od_dat_s = 0.0

    def _ticho(self, doba_s: float) -> bytes:
        n = int(doba_s * self.kmitocet) * self._ramec
        self.ticha_s += n / self._bajtu_s
        return bytes(n)

    def vydej(self, ted: float) -> bytes:
        """Co teď poslat přehrávači; `ted` je čas smyčky. Volá se jednou za `KROK_S`."""
        # Skutečně uplynulý čas, i když zápis přehrávači chvíli stál: ten mezitím hrál ze své zásoby.
        uplynulo = ted - self._ted if self._ted is not None else self.KROK_S
        self._ted = ted
        self._od_dat_s += uplynulo
        self._napred_s -= uplynulo
        mam_s = len(self._zasobnik) / self._bajtu_s
        if not self._nabira and self._napred_s + mam_s < self._podlaha_s:
            self._nabira = True
            self.der += 1
        out = b""
        if self._nabira:
            if (chybi := self._podlaha_s - self._napred_s) > 0:
                out = self._ticho(chybi)
                self._napred_s += len(out) / self._bajtu_s
            # Hrát se začne s plným náskokem, nebo když už nic dalšího nechodí (krátký hovor).
            self._nabira = self._napred_s + mam_s < self._naskok_s - 0.001 and not (
                mam_s and self._od_dat_s > self._CEKAT_S
            )
        if not self._nabira:
            self._podlaha_s = self._naskok_s / 4
            zvuk = bytes(self._zasobnik)
            self._zasobnik.clear()
            self._napred_s += mam_s
            if (navic := self._napred_s - self._naskok_s - self._NAVIC_S) > 0:
                # Zdroj dodal víc, než se stihne přehrát: zahodit nejstarší, ať zpoždění neroste.
                n = min(len(zvuk), int(navic * self.kmitocet) * self._ramec)
                zvuk = zvuk[n:]
                self._napred_s -= n / self._bajtu_s
                self.zahozeno_s += n / self._bajtu_s
            out += zvuk
        self.poslano_s += len(out) / self._bajtu_s
        return out
