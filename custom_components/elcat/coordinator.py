"""Koordinátor: jednou za chvíli načte stav stanice a pozná novinky."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util
from homeassistant.util.location import distance

from .api import ElcatChyba, ElcatKlient, ElcatSpatneHeslo
from .const import (
    CONF_HLIDANE,
    CONF_HODIN,
    CONF_KLID,
    CONF_OKRUH,
    CONF_ZNACKA,
    DOMAIN,
    INTERVAL,
    MIN_VERZE_STANICE,
    UDALOST_APRS_HLIDANA,
    UDALOST_APRS_ZPRAVA,
    UDALOST_SSTV,
    VYCHOZI_HODIN,
    VYCHOZI_KLID,
)
from .radio import Radio, kmitocet
from .zpravy import Posilac, Zprava, text_aprs_zprava, text_hlidana, text_okruh, text_sstv
from .zvuk import Zvuk

_LOGGER = logging.getLogger(__name__)

# Po kolika nezdarech za sebou ohlásit, že stanice neodpovídá (~1 min).
NEZDARU_NA_ZPRAVU = 3


@dataclass
class ElcatData:
    """Co se ze stanice načetlo při jednom dotazu."""

    dekodery: dict[str, Any]
    aprs: dict[str, Any]
    # Stav rádia z /api/stav (kmitočet, mód, připojené ELCATy).
    stav: dict[str, Any]


type ElcatConfigEntry = ConfigEntry[ElcatKoordinator]


def _verze(text: str | None) -> tuple[int, ...]:
    try:
        return tuple(int(c) for c in (text or "0").split("."))
    except ValueError:
        return (0,)


def _zaklad(znacka: str) -> str:
    return znacka.split("-")[0].strip().upper()


def shoda_znacky(hledana: str, znacka: str) -> bool:
    """OK1EL najde OK1EL i OK1EL-7; OK1EL-7 jen přesně OK1EL-7."""
    h = hledana.strip().upper()
    if not h:
        return False
    return znacka.upper() == h if "-" in h else _zaklad(znacka) == h


class ElcatKoordinator(DataUpdateCoordinator[ElcatData]):
    """Načítá dekodéry a APRS stanice, hlídá novinky a posílá zprávy."""

    config_entry: ElcatConfigEntry

    def __init__(self, hass: HomeAssistant, entry: ElcatConfigEntry, klient: ElcatKlient) -> None:
        super().__init__(hass, _LOGGER, config_entry=entry, name=DOMAIN, update_interval=INTERVAL)
        self.klient = klient
        self.posilac = Posilac(hass, entry, klient)
        self.radio = Radio(hass, entry, klient)
        self.zvuk = Zvuk(hass, entry, klient)
        self._prvni = True
        self._posledni_sstv: str | None = None
        # Viděné APRS zprávy v pořadí příchodu (dict drží pořadí — ořez bere nejstarší).
        self._videne_zpravy: dict[tuple[str, ...], None] = {}
        self._hlidane: dict[str, datetime] = {}
        self._v_okruhu: set[str] = set()
        self._nezdaru = 0
        self._hlaseno_offline = False
        self._radio_pripojeno: bool | None = None

    @property
    def hodin(self) -> float:
        """Jak staré APRS stanice ještě ukazovat."""
        return float(self.config_entry.options.get(CONF_HODIN, VYCHOZI_HODIN))

    @property
    def zarizeni(self) -> DeviceInfo:
        """Zařízení v HA, pod které patří entity."""
        entry = self.config_entry
        return DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=f"ELCAT stanice {entry.data[CONF_HOST]}",
            manufacturer="ELCAT",
            model="Stanice u rádia",
            sw_version=self.data.dekodery.get("verze"),
            configuration_url=f"http://{entry.data[CONF_HOST]}:{entry.data[CONF_PORT]}",
        )

    @property
    def nazev_poslechu(self) -> str | None:
        """Co hraje, pro přehrávač."""
        if (hz := kmitocet(self.data.stav)) is None:
            return None
        return f"{hz / 1e6:.3f} MHz {self.data.stav.get('mod') or ''}".strip()

    @callback
    def zavri(self) -> None:
        """Konec: stav rádia i posluchači."""
        self.radio.zavri()
        self.zvuk.zavri()

    async def _async_setup(self) -> None:
        await self.posilac.async_nacti()

    async def _async_update_data(self) -> ElcatData:
        try:
            dekodery = await self.klient.dekodery()
            aprs = await self.klient.aprs(self.hodin)
            stav = await self.klient.stav()
        except ElcatSpatneHeslo as err:
            raise ConfigEntryAuthFailed from err
        except ElcatChyba as err:
            await self._nezdar()
            raise UpdateFailed(f"Stanice neodpovídá: {err}") from err

        if self._hlaseno_offline and self.posilac.chce("stanice"):
            await self.posilac.pridej(Zprava("stanice", "✅ Stanice ELCAT zase odpovídá."))
        self._nezdaru = 0
        self._hlaseno_offline = False

        prvni, self._prvni = self._prvni, False
        await self._novinky(dekodery, aprs, prvni)
        self._kontrola_verze(dekodery.get("verze"))
        await self.posilac.async_odesli_frontu()
        return ElcatData(dekodery=dekodery, aprs=aprs, stav=stav)

    async def _nezdar(self) -> None:
        self._nezdaru += 1
        if self._nezdaru == NEZDARU_NA_ZPRAVU and not self._prvni:
            self._hlaseno_offline = True
            if self.posilac.chce("stanice"):
                await self.posilac.pridej(Zprava("stanice", "⚠️ Stanice ELCAT neodpovídá."))

    # ------------------------------------------------------------ novinky

    async def _novinky(self, dekodery: dict[str, Any], aprs: dict[str, Any], prvni: bool) -> None:
        """Po startu HA se jen zapamatuje stav — nic starého se neohlašuje."""
        await self._sstv(dekodery.get("posledniSSTV"), prvni)
        await self._radio(dekodery.get("stavRadia"), prvni)
        o = self.config_entry.options
        await self._zpravy(aprs.get("zpravy", []), o.get(CONF_ZNACKA, ""), prvni)
        await self._hlidani(aprs.get("stanice", []), o, prvni)

    async def _sstv(self, p: dict[str, Any] | None, prvni: bool) -> None:
        soubor = (p or {}).get("soubor")
        if not p or not soubor or soubor == self._posledni_sstv:
            return
        self._posledni_sstv = soubor
        if prvni:
            return
        self.hass.bus.async_fire(
            UDALOST_SSTV,
            {
                "config_entry_id": self.config_entry.entry_id,
                "soubor": soubor,
                "mod": p.get("mod"),
                "znacka": p.get("znacka"),
                "cas": p.get("cas"),
                "kmitocet_hz": p.get("kmitocetHz"),
                "hotovo": p.get("hotovo"),
            },
        )
        if self.posilac.chce_sstv(p):
            await self.posilac.pridej(Zprava("sstv", text_sstv(p), soubor=soubor))

    async def _radio(self, stav: str | None, prvni: bool) -> None:
        pripojeno = stav == "connected"
        drive, self._radio_pripojeno = self._radio_pripojeno, pripojeno
        if prvni or drive is None or drive == pripojeno or not self.posilac.chce("stanice"):
            return
        text = "✅ Rádio u stanice je zase připojené." if pripojeno else f"⚠️ Rádio u stanice se odpojilo ({stav})."
        await self.posilac.pridej(Zprava("stanice", text))

    async def _zpravy(self, zpravy: list[dict[str, Any]], znacka: str, prvni: bool) -> None:
        for z in zpravy:
            # Stejná zpráva přijde vícekrát (odesílatel opakuje, než dostane ack,
            # nebo ji předá víc digipeaterů) — pozná se podle čísla zprávy.
            if z.get("cislo"):
                klic: tuple[str, ...] = (z.get("od", ""), z.get("komu", ""), z["cislo"], z.get("text", ""))
            else:
                klic = (z.get("od", ""), z.get("komu", ""), z.get("text", ""), (z.get("cas") or "")[:15])
            if klic in self._videne_zpravy:
                continue
            self._videne_zpravy[klic] = None
            if prvni or not shoda_znacky(znacka, z.get("komu", "")):
                continue
            self.hass.bus.async_fire(UDALOST_APRS_ZPRAVA, {"config_entry_id": self.config_entry.entry_id, **z})
            if self.posilac.chce("aprs_zprava"):
                await self.posilac.pridej(Zprava("aprs_zprava", text_aprs_zprava(z)))
        if len(self._videne_zpravy) > 2000:
            for k in list(self._videne_zpravy)[:-500]:
                del self._videne_zpravy[k]

    def _km(self, s: dict[str, Any]) -> float | None:
        if s.get("lat") is None or s.get("lon") is None:
            return None
        m = distance(self.hass.config.latitude, self.hass.config.longitude, s["lat"], s["lon"])
        return m / 1000 if m is not None else None

    async def _hlidani(self, stanice: list[dict[str, Any]], o: dict[str, Any], prvni: bool) -> None:
        hlidane = [h for h in (o.get(CONF_HLIDANE) or "").replace(";", ",").split(",") if h.strip()]
        klid = timedelta(hours=float(o.get(CONF_KLID, VYCHOZI_KLID)))
        okruh = float(o.get(CONF_OKRUH, 0) or 0)
        v_okruhu: set[str] = set()
        for s in stanice:
            znacka = s.get("znacka", "")
            naposledy = dt_util.parse_datetime(s.get("naposledy") or "")
            km = self._km(s)
            if naposledy and any(shoda_znacky(h, znacka) for h in hlidane):
                drive = self._hlidane.get(znacka)
                self._hlidane[znacka] = naposledy
                if not prvni and (drive is None or naposledy - drive >= klid) and naposledy != drive:
                    self.hass.bus.async_fire(
                        UDALOST_APRS_HLIDANA,
                        {"config_entry_id": self.config_entry.entry_id, "znacka": znacka, "km": km,
                         "komentar": s.get("komentar"), "lat": s.get("lat"), "lon": s.get("lon")},
                    )
                    if self.posilac.chce("aprs_hlidana"):
                        await self.posilac.pridej(Zprava("aprs_hlidana", text_hlidana(s, km)))
            if okruh and km is not None and km <= okruh:
                v_okruhu.add(znacka)
                if not prvni and znacka not in self._v_okruhu and self.posilac.chce("aprs_okruh"):
                    await self.posilac.pridej(Zprava("aprs_okruh", text_okruh(s, km)))
        self._v_okruhu = v_okruhu

    # ------------------------------------------------------------ opravy

    def _kontrola_verze(self, verze: str | None) -> None:
        """Zastaralá stanice → oprava s návodem, jak ji aktualizovat."""
        id_ = f"stanice_zastarala_{self.config_entry.entry_id}"
        if _verze(verze) < _verze(MIN_VERZE_STANICE):
            ir.async_create_issue(
                self.hass, DOMAIN, id_,
                is_fixable=False,
                severity=ir.IssueSeverity.WARNING,
                translation_key="stanice_zastarala",
                translation_placeholders={"verze": verze or "?", "potreba": MIN_VERZE_STANICE,
                                          "stanice": self.config_entry.title},
            )
        else:
            ir.async_delete_issue(self.hass, DOMAIN, id_)
