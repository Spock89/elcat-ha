"""Skener ELCAT (krabička s SDR): stav, povely a zvuk pro HA.

Spojení je trvalé a krabička změny posílá sama. Ovládat jde, jen když k ní
není přihlášený žádný ELCAT; hlídá to i krabička sama.
"""

from __future__ import annotations

import asyncio
from collections import deque
from collections.abc import Callable
from datetime import UTC, datetime
import logging
import re
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryNotReady
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.event import async_call_later
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from .const import DOMAIN
from .krabicka import KrabickaChyba, KrabickaKlient, KrabickaSpatneHeslo, Spojeni
from .ma import POLOZKA
from .radio import RadioZamceno
from .zvuk import ZvukSkeneru

_LOGGER = logging.getLogger(__name__)

_ZNOVU_S = (2, 5, 15, 30)
# Stránka se překresluje nejvýš takhle často.
_STRANKA_S = 0.4
# Jak často dostane otevřená stránka stav, i když se nic nemění (stránka po 6 s ticha odběr obnovuje).
_TEP_S = 2.5

# Druhy ručního poslechu, jak je nabízí stránka.
POSLECH = ["FM", "FM-N", "AM", "WFM", "USB", "LSB", "CW"]
# Povely stránky → povely krabičky.
POVELY = {
    "pokracuj": "skenuj", "samostatne": "samostatne", "zastav": "zastav", "podrz": "podrz", "pust": "pust",
    "preskoc": "preskoc", "vyrad": "vyrad", "vrat": "vrat", "poslech": "poslech", "dab_hledej": "dab_hledej",
    "dab_spust": "dab_spust", "dab_stanice": "dab_stanice",
    # Zapnutí vstupování skenu do hrajícího rádia; umí to jen krabička, která ve stavu posílá „vstup“.
    "vstup": "vstup",
    # Sken vybraných pásem nebo rozsahu (krabička od 0.4.6, která posílá zprávu „pasma“).
    "sken_vyber": "skenuj",
}
STAVY = ["skenuje", "posloucha", "dekoduje", "klid"]
# Druh poslechu v adrese pro Music Assistant → druh pro krabičku.
_DRUHY_MA = {"fm": "fm", "fmn": "fm-n", "am": "am", "wfm": "wfm", "usb": "usb", "lsb": "lsb", "cw": "cw"}

type SkenerConfigEntry = ConfigEntry[SkenerKoordinator]


class SkenerKoordinator(DataUpdateCoordinator[None]):
    """Drží spojení s krabičkou a poslední stav."""

    config_entry: SkenerConfigEntry

    def __init__(self, hass: HomeAssistant, entry: SkenerConfigEntry, klient: KrabickaKlient) -> None:
        super().__init__(hass, _LOGGER, config_entry=entry, name=f"{DOMAIN} skener", update_interval=None)
        self._klient = klient
        self._spojeni: Spojeni | None = None
        self._odberatele: set[Callable[[dict[str, Any]], None]] = set()
        self._ceka_stranka: Callable[[], None] | None = None
        self._konec = False
        self._tep: Callable[[], None] | None = None
        self._pro_entity: tuple[Any, ...] | None = None
        self._ulozeni: Store[dict[str, Any]] = Store(hass, 1, f"{DOMAIN}_skener_{entry.entry_id}")
        self.zvuk = ZvukSkeneru(self._chci_zvuk)
        # Poslední stav od krabičky (prázdný = nepřipojeno nebo ještě nepřišel).
        self.stav: dict[str, Any] = {}
        self._multiplexy: list[dict[str, Any]] = []
        # Stanice DAB+, jak je krabička kdy ukázala: blok → [{sid, nazev}]. Pro adresy do Music Assistantu.
        self._dab_stanice: dict[str, list[dict[str, str]]] = {}
        self._ladi: asyncio.Task[None] | None = None
        self._slyseno: deque[dict[str, Any]] = deque(maxlen=30)
        self._zpravy: deque[dict[str, Any]] = deque(maxlen=50)
        # Co jde skenovat: pásma, poslední výběr a vyřazené kanály; None = krabička to neumí.
        self._pasma: dict[str, Any] | None = None
        # Poslední odmítnutý povel; číslo roste, aby stránka poznala nový.
        self._nelze: dict[str, Any] = {"cislo": 0, "duvod": None}

    # ——— Spojení ———

    async def async_start(self) -> None:
        """První přihlášení (chyba = HA to zkusí později), pak spojení drží úloha."""
        if ulozene := await self._ulozeni.async_load():
            self._multiplexy = ulozene.get("multiplexy", [])
            self._dab_stanice = ulozene.get("stanice", {})
        try:
            self._spojeni = await self._klient.pripoj()
            # Stav přijde hned po přihlášení; entity tak nezačínají prázdné.
            async with asyncio.timeout(5):
                while not self.stav:
                    self._zpracuj(*await self._spojeni.dalsi())
        except KrabickaSpatneHeslo as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except (KrabickaChyba, TimeoutError) as err:
            await self._odpoj()
            raise ConfigEntryNotReady(f"Skener neodpovídá: {err}") from err
        self.config_entry.async_create_background_task(self.hass, self._drz(), "elcat skener")

    async def _drz(self) -> None:
        pokus = 0
        while True:
            try:
                if self._spojeni is None:
                    self._spojeni = await self._klient.pripoj()
                if self.zvuk.posluchaci:
                    await self._spojeni.posli({"t": "zvuk", "chci": True})
                while True:
                    self._zpracuj(*await self._spojeni.dalsi())
                    pokus = 0
            except KrabickaSpatneHeslo:
                await self._odpoj()
                self.config_entry.async_start_reauth(self.hass)
                return
            except KrabickaChyba as err:
                _LOGGER.debug("Skener: %s", err)
            except Exception:
                _LOGGER.exception("Nečekaná chyba ve spojení se skenerem")
            finally:
                await self._odpoj()
            await asyncio.sleep(_ZNOVU_S[min(pokus, len(_ZNOVU_S) - 1)])
            pokus += 1

    async def _odpoj(self) -> None:
        spojeni, self._spojeni = self._spojeni, None
        self.stav = {}
        self._pasma = None
        self._zmena()
        if spojeni is not None:
            await spojeni.zavri()

    @callback
    def zavri(self) -> None:
        """Konec: posluchači a časovač stránky. Spojení zavře úloha, která ho drží, až ji HA zruší."""
        self._konec = True
        self.zvuk.zavri()
        if self._ceka_stranka:
            self._ceka_stranka()
            self._ceka_stranka = None
        if self._tep:
            self._tep()
            self._tep = None

    @callback
    def _chci_zvuk(self, _: bool) -> None:
        self.config_entry.async_create_background_task(self.hass, self._posli_zvuk(), "elcat skener zvuk")

    async def _posli_zvuk(self) -> None:
        # Platí stav ve chvíli odeslání, ne ve chvíli, kdy se úloha zakládala.
        if self._spojeni is not None:
            try:
                await self._spojeni.posli({"t": "zvuk", "chci": bool(self.zvuk.posluchaci)})
            except KrabickaChyba:
                pass    # po návratu spojení se pošle znovu

    # ——— Zprávy krabičky ———

    @callback
    def _zpracuj(self, typ: str, d: Any) -> None:
        if typ == "zvuk":
            self.zvuk.rozdej(d)
            return
        if typ == "stav":
            if d.get("cinnost") == "skenuje" and (hz := d.get("hz")) and hz != self.stav.get("hz"):
                self._slysel(hz, d.get("druh") == "am")
            # Zachyceno na druhém přijímači, zatímco hraje rádio.
            if (v := d.get("vstup") or {}) and (hz := v.get("hz")) and hz != (self.stav.get("vstup") or {}).get("hz"):
                self._slysel(hz, v.get("druh") == "am")
            hledani = d.get("dabHledani") or {}
            if hledani.get("nalezene") and not hledani.get("bezi") and hledani["nalezene"] != self._multiplexy:
                self._multiplexy = hledani["nalezene"]
                self._uloz()
            if (dab := d.get("dab")) and dab.get("blok") and dab.get("stanice"):
                stanice = [{"sid": x["sid"], "nazev": x["nazev"]} for x in dab["stanice"]]
                if self._dab_stanice.get(dab["blok"]) != stanice:
                    self._dab_stanice[dab["blok"]] = stanice
                    self._uloz()
            self.stav = d
        elif typ == "zprava":
            self._zpravy.appendleft({
                "cas": datetime.fromtimestamp(d["cas"], UTC).isoformat(), "hz": d.get("hz"),
                "druh": d.get("druh"), "komu": d.get("komu"), "text": d.get("text"),
            })
        elif typ == "pasma":
            self._pasma = {k: d.get(k) for k in ("pasma", "vyber", "vyrazene")}
        elif typ == "nelze":
            self._nelze = {"cislo": self._nelze["cislo"] + 1, "duvod": d.get("duvod")}
        else:
            return
        self._zmena()

    def _uloz(self) -> None:
        self._ulozeni.async_delay_save(lambda: {"multiplexy": self._multiplexy, "stanice": self._dab_stanice}, 5)

    def _slysel(self, hz: float, am: bool) -> None:
        for stary in self._slyseno:
            if abs(stary["hz"] - hz) < 3_000:
                self._slyseno.remove(stary)
                break
        self._slyseno.appendleft({"hz": hz, "am": am, "cas": datetime.now(UTC).isoformat()})

    # ——— Stav pro entity a stránku ———

    @property
    def dostupny(self) -> bool:
        return bool(self.stav)

    @property
    def elcatu(self) -> int | None:
        return self.stav.get("elcatu")

    @property
    def zamek(self) -> str | None:
        if self.elcatu is None:
            return "nedostupna"
        return "elcat" if self.elcatu else None

    @property
    def cinnost(self) -> str | None:
        """Co krabička dělá (jeden ze STAVY)."""
        return self.stav.get("cinnost")

    @property
    def nazev_poslechu(self) -> str:
        """Co hraje, pro přehrávač. Ve skenu se nemění s každou zastávkou."""
        s = self.stav
        if dab := s.get("dab"):
            stanice = next((x["nazev"] for x in dab.get("stanice", []) if x["sid"] == dab.get("hraje")), None)
            return stanice or f"DAB+ {dab.get('blok', '')}"
        if s.get("cinnost") == "posloucha" and (hz := s.get("hz")):
            return (s.get("rds") or {}).get("nazev") or f"{hz / 1e6:.3f} MHz {(s.get('druh') or '').upper()}".strip()
        return "Skener"

    @property
    def zarizeni(self) -> DeviceInfo:
        entry = self.config_entry
        return DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=f"ELCAT skener {entry.data[CONF_HOST]}",
            manufacturer="ELCAT",
            model="Skener",
            sw_version=self.stav.get("verze"),
        )

    @callback
    def _pro_stranku(self) -> dict[str, Any]:
        s = self.stav
        if not s:
            return {"dostupna": False, "zamek": "nedostupna"}
        hledani = s.get("dabHledani")
        return {
            "dostupna": True, "zamek": self.zamek, "elcatu": self.elcatu, "cinnost": s.get("cinnost"),
            "ma_sken": bool(s.get("maSken")), "samostatne": s.get("samostatne"),
            "verze": s.get("verze"), "teplota": s.get("teplota"), "zdroj": s.get("zdroj"),
            "hz": s.get("hz"), "druh": (s.get("druh") or "").upper() or None,
            "podrzeno": bool(s.get("podrzeno")), "kanalu": s.get("kanalu"), "kolo_ms": s.get("koloMs"),
            "nad_sumem": s.get("nadSumem"), "ctcss": s.get("ctcss"), "hlaska": s.get("hlaska"),
            "rds": s.get("rds"), "dab": s.get("dab"), "dab_znam": self._dab_stanice, "vstup": s.get("vstup"),
            "sken": self._pasma, "nelze": self._nelze,
            "dab_hledani": hledani and {k: hledani.get(k) for k in ("bezi", "hotovo", "celkem", "prave", "hlaska")},
            "dodavka": self.zvuk.dodavka, "odbery": [o.prehled() for o in self.zvuk.odbery], "ma": self._pro_ma(), "multiplexy": self._multiplexy, "slyseno": list(self._slyseno), "zpravy": list(self._zpravy),
        }

    @callback
    def _zmena(self) -> None:
        """Entity jen při skutečné změně, stránka nejvýš několikrát za vteřinu."""
        pro_entity = (self.cinnost, self.elcatu, self.stav.get("teplota"), self.nazev_poslechu)
        if pro_entity != self._pro_entity:
            self._pro_entity = pro_entity
            self.async_update_listeners()
        if self._odberatele and self._ceka_stranka is None and not self._konec:
            self._ceka_stranka = async_call_later(self.hass, _STRANKA_S, self._posli_strance)

    @callback
    def _posli_strance(self, _: datetime) -> None:
        self._ceka_stranka = None
        zprava = self._pro_stranku()
        for o in list(self._odberatele):
            o(zprava)

    @callback
    def odebirej(self, odberatel: Callable[[dict[str, Any]], None]) -> Callable[[], None]:
        """Přihlásí odběr stavu pro stránku. Vrátí odhlášení."""
        self._odberatele.add(odberatel)
        odberatel(self._pro_stranku())
        if self._tep is None and not self._konec:
            self._tep = async_call_later(self.hass, _TEP_S, self._tepni)
        return lambda: self._odberatele.discard(odberatel)

    @callback
    def _tepni(self, _: datetime) -> None:
        """Krabička mluví jen při změně; stránka podle pravidelných zpráv pozná, že odběr žije."""
        self._tep = None
        if not self._odberatele or self._konec:
            return
        self._tep = async_call_later(self.hass, _TEP_S, self._tepni)
        if self._ceka_stranka is None:
            self._posli_strance(_)

    # ——— Music Assistant ———

    def _pro_ma(self) -> list[dict[str, str]]:
        """Co jde přidat do Music Assistantu: právě naladěný kmitočet a známé stanice DAB+."""
        s, polozky = self.stav, []
        if s.get("cinnost") == "posloucha" and not s.get("dab") and (hz := s.get("hz")) and s.get("druh"):
            polozky.append({"id": f"p_{int(hz)}_{s['druh'].replace('-', '')}", "nazev": self.nazev_poslechu})
        for blok, stanice in sorted(self._dab_stanice.items()):
            polozky += [{"id": f"dab_{blok}_{x['sid']}", "nazev": f"{x['nazev'].strip()} · DAB+ {blok}"} for x in stanice]
        return polozky

    def nazev_pro_ma(self, polozka: re.Match[str]) -> str:
        if blok := polozka["blok"]:
            return next((x["nazev"].strip() for x in self._dab_stanice.get(blok, []) if x["sid"] == polozka["sid"]),
                        f"DAB+ {blok}")
        if polozka["hz"]:
            return f"{int(polozka['hz']) / 1e6:.3f} MHz {_DRUHY_MA[polozka['druh']].upper()}"
        return self.config_entry.title

    @callback
    def nalad_pro_ma(self, polozka: re.Match[str]) -> None:
        """Přehrávač spustil adresu se stanicí: naladit, smí-li se. Nečeká se — zvuk mezitím běží."""
        if not (polozka["blok"] or polozka["hz"]):
            return
        if self._ladi:
            self._ladi.cancel()
        self._ladi = self.config_entry.async_create_background_task(self.hass, self._nalad(polozka), "elcat skener ladění")

    async def _nalad(self, polozka: re.Match[str]) -> None:
        try:
            if polozka["hz"]:
                hz, druh, s = int(polozka["hz"]), _DRUHY_MA[polozka["druh"]], self.stav
                if not (s.get("cinnost") == "posloucha" and not s.get("dab") and s.get("hz") == hz and s.get("druh") == druh):
                    await self.povel("poslech", hz=hz, druh=druh)
                return
            blok, sid = polozka["blok"], polozka["sid"]
            if (self.stav.get("dab") or {}).get("blok") != blok:
                await self.povel("dab_spust", blok=blok)
            # Multiplex se chvíli chytá; stanice jde zvolit, až ji krabička nabídne.
            async with asyncio.timeout(40):
                while True:
                    dab = self.stav.get("dab") or {}
                    if dab.get("blok") == blok and any(x["sid"] == sid for x in dab.get("stanice", [])):
                        break
                    await asyncio.sleep(0.5)
            if dab.get("hraje") != sid:
                await self.povel("dab_stanice", sid=sid)
        except RadioZamceno as err:
            _LOGGER.debug("Music Assistant: neladí se (%s), hraje, co běží", err.duvod)
        except TimeoutError:
            _LOGGER.debug("Music Assistant: stanice %s v bloku %s se neobjevila", polozka["sid"], polozka["blok"])

    @callback
    def nalad_dab(self, blok: str, sid: str) -> None:
        """Stanice DAB+ jedním povelem, i když multiplex ještě neběží."""
        if duvod := self.zamek:
            raise RadioZamceno(duvod)
        if co := POLOZKA.match(f"dab_{blok}_{sid}"):
            self.nalad_pro_ma(co)

    # ——— Povely ———

    async def povel(self, akce: str, **udaje: Any) -> None:
        """Povel ze stránky (klíč z POVELY); `udaje`: hz, druh, blok, sid."""
        if duvod := self.zamek:
            raise RadioZamceno(duvod)
        if self._spojeni is None:
            raise RadioZamceno("nedostupna")
        if "druh" in udaje:
            udaje["druh"] = udaje["druh"].lower()
        try:
            await self._spojeni.posli({"t": "povel", "akce": POVELY[akce], **udaje})
        except KrabickaChyba as err:
            raise RadioZamceno("nedostupna") from err
