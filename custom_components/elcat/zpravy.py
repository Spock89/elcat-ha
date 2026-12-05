"""Zprávy ze stanice ELCAT: co se stalo, komu a kdy to poslat.

Novinky (nový SSTV obrázek, APRS zpráva pro mě, hlídaná stanice, stanice
v okruhu, výpadek stanice) se poznají v koordinátoru. Tady se rozhodne,
jestli se pošlou hned, počkají (tichý čas, rozestup), nebo se zahodí,
a odešlou se:

- Telegram: `telegram_bot.send_photo` / `send_message` přímo do chatu
  vybrané notify entity (u SSTV i s obrázkem),
- telefon s aplikací HA: `notify.mobile_app_…` s obrázkem,
- ostatní notify entity: `notify.send_message` (jen text).

Fronta přežije restart HA (úložiště), takže v noci nic nezmizí.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, time, timedelta
import logging
from pathlib import Path
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .api import ElcatChyba, ElcatKlient
from .const import (
    CONF_DRUHY,
    CONF_JEN_HOTOVE,
    CONF_JEN_ZNACKA,
    CONF_PRIJEMCI,
    CONF_ROZESTUP,
    CONF_TELEFONY,
    CONF_TICHO,
    CONF_TICHO_DO,
    CONF_TICHO_OD,
    DOMAIN,
    VYCHOZI_DRUHY,
)

_LOGGER = logging.getLogger(__name__)

MAX_FRONTA = 30
MAX_POKUSU = 5
SLOZKA_OBRAZKU = "www/elcat/sstv"
NECHAT_OBRAZKU = 50
# Při plné frontě se zahazují nejdřív méně důležité zprávy.
PRIORITA = {"aprs_okruh": 0, "aprs_hlidana": 1, "stanice": 2, "sstv": 3, "aprs_zprava": 4}
# Kolik řádků z výšky obrázku stačí, aby se počítal jako hotový
# (konec obrazu často zanikne v šumu a dekodér ho ohlásí jako přerušený).
SKORO_HOTOVO = 0.9


@dataclass
class Zprava:
    """Jedna zpráva k odeslání."""

    druh: str
    text: str
    cas: str = field(default_factory=lambda: dt_util.utcnow().isoformat())
    soubor: str | None = None      # SSTV obrázek na stanici
    ze_ticha: bool = False         # čekala na konec tichého času
    pokusu: int = 0                # kolikrát se odeslání nepovedlo


class NikdoNedostal(Exception):
    """Zprávu nedostal žádný příjemce."""


def v_tichu(ted: time, od: time, do: time) -> bool:
    """Je teď tichý čas? (i přes půlnoc, např. 22:00–7:00)"""
    if od == do:
        return False
    if od < do:
        return od <= ted < do
    return ted >= od or ted < do


def _cas(text: str | None, vychozi: str) -> time:
    return dt_util.parse_time(text or vychozi) or dt_util.parse_time(vychozi)  # type: ignore[return-value]


def je_hotovy(p: dict[str, Any]) -> bool:
    """Dokončený obrázek — nebo skoro celý (chybí jen pár řádků na konci)."""
    if p.get("hotovo"):
        return True
    radku, vyska = p.get("radku"), p.get("vyska")
    return isinstance(radku, int) and isinstance(vyska, int) and vyska > 0 and radku >= SKORO_HOTOVO * vyska


class Posilac:
    """Fronta a odesílání zpráv jedné stanice."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, klient: ElcatKlient) -> None:
        self.hass = hass
        self.entry = entry
        self.klient = klient
        self._store: Store[dict[str, Any]] = Store(hass, 1, f"{DOMAIN}.fronta.{entry.entry_id}")
        self.fronta: list[Zprava] = []
        self._naposledy: dict[str, datetime] = {}
        # Pro diagnostiku: co se stalo s posledními zprávami.
        self.posledni_odeslana: dict[str, Any] | None = None
        self.posledni_chyba: dict[str, Any] | None = None
        self.vynechane: dict[str, Any] | None = None

    @property
    def _o(self) -> dict[str, Any]:
        return self.entry.options

    @property
    def ma_prijemce(self) -> bool:
        return bool(self._o.get(CONF_TELEFONY) or self._o.get(CONF_PRIJEMCI))

    def chce(self, druh: str) -> bool:
        return self.ma_prijemce and druh in self._o.get(CONF_DRUHY, VYCHOZI_DRUHY)

    def chce_sstv(self, p: dict[str, Any]) -> bool:
        """Podmínky pro SSTV obrázek (proč ne, se zapíše do diagnostiky a logu)."""
        duvod = None
        if not self.ma_prijemce:
            duvod = "nejsou nastavení příjemci"
        elif "sstv" not in self._o.get(CONF_DRUHY, VYCHOZI_DRUHY):
            duvod = "SSTV není mezi druhy zpráv"
        elif self._o.get(CONF_JEN_HOTOVE, True) and not je_hotovy(p):
            duvod = f"obrázek není dokončený ({p.get('radku')}/{p.get('vyska')} řádků)"
        elif self._o.get(CONF_JEN_ZNACKA, False) and not p.get("znacka"):
            duvod = "obrázek je bez značky"
        if duvod:
            self.vynechane = {"soubor": p.get("soubor"), "duvod": duvod, "cas": dt_util.utcnow().isoformat()}
            if self.ma_prijemce:
                _LOGGER.info("ELCAT: SSTV %s se neposílá — %s", p.get("soubor"), duvod)
            return False
        return True

    def _ticho(self) -> bool:
        if not self._o.get(CONF_TICHO, False):
            return False
        return v_tichu(dt_util.now().time(), _cas(self._o.get(CONF_TICHO_OD), "22:00:00"),
                       _cas(self._o.get(CONF_TICHO_DO), "07:00:00"))

    def _rozestup_ok(self, druh: str) -> bool:
        minut = float(self._o.get(CONF_ROZESTUP, 0) or 0)
        posledni = self._naposledy.get(druh)
        return not minut or posledni is None or dt_util.utcnow() - posledni >= timedelta(minutes=minut)

    async def async_nacti(self) -> None:
        data = await self._store.async_load()
        if data:
            pole = {f for f in Zprava.__dataclass_fields__}
            self.fronta = [Zprava(**{k: v for k, v in z.items() if k in pole}) for z in data.get("fronta", [])]

    async def _uloz(self) -> None:
        await self._store.async_save({"fronta": [asdict(z) for z in self.fronta]})

    def _orizni(self) -> None:
        """Plná fronta: zahodit nejstarší zprávu s nejnižší prioritou."""
        while len(self.fronta) > MAX_FRONTA:
            nejmene = min(range(len(self.fronta)), key=lambda i: (PRIORITA.get(self.fronta[i].druh, 2), i))
            zahozena = self.fronta.pop(nejmene)
            _LOGGER.info("ELCAT: plná fronta zpráv, zahozena: %s", zahozena.text)

    async def pridej(self, z: Zprava) -> None:
        """Nová zpráva: hned, nebo do fronty."""
        self.fronta.append(z)
        self._orizni()
        await self.async_odesli_frontu()

    async def async_odesli_frontu(self) -> None:
        """Pošle, co smí (po tichém čase vše, co čekalo). Co se nepovede, zkusí příště znovu."""
        if self._ticho():
            zmena = False
            for z in self.fronta:
                if not z.ze_ticha:
                    z.ze_ticha = True
                    zmena = True
            if zmena:
                await self._uloz()
            return
        zbyva: list[Zprava] = []
        for z in self.fronta:
            if not (z.ze_ticha or self._rozestup_ok(z.druh)):
                zbyva.append(z)
                continue
            try:
                await self._posli(z)
            except Exception as err:  # noqa: BLE001 — zpráva nesmí shodit koordinátor
                z.pokusu += 1
                self.posledni_chyba = {"text": z.text, "chyba": str(err), "pokus": z.pokusu,
                                       "cas": dt_util.utcnow().isoformat()}
                if z.pokusu < MAX_POKUSU:
                    _LOGGER.warning("ELCAT: zprávu se nepodařilo poslat (pokus %s/%s, zkusím znovu): %s",
                                    z.pokusu, MAX_POKUSU, err)
                    zbyva.append(z)
                else:
                    _LOGGER.error("ELCAT: zprávu se nepodařilo poslat ani na %s. pokus, zahazuji: %s — %s",
                                  z.pokusu, z.text, err)
                continue
            self._naposledy[z.druh] = dt_util.utcnow()
            self.posledni_odeslana = {"text": z.text, "cas": dt_util.utcnow().isoformat()}
        self.fronta = zbyva
        await self._uloz()

    # -------------------------------------------------------------- odeslání

    async def _obrazek(self, soubor: str) -> Path | None:
        """Stáhne obrázek do /config/www/elcat/sstv (Telegram i telefon ho tam najdou)."""
        slozka = Path(self.hass.config.path(SLOZKA_OBRAZKU))
        cil = slozka / soubor
        if not await self.hass.async_add_executor_job(cil.exists):
            try:
                data = await self.klient.obrazek(soubor)
            except ElcatChyba as err:
                _LOGGER.warning("ELCAT: obrázek %s nejde stáhnout, pošlu jen text: %s", soubor, err)
                return None

            def zapis() -> None:
                slozka.mkdir(parents=True, exist_ok=True)
                cil.write_bytes(data)
                stare = sorted(f for f in slozka.glob("*.png") if f != cil)[:-(NECHAT_OBRAZKU - 1)]
                for f in stare:
                    f.unlink(missing_ok=True)

            await self.hass.async_add_executor_job(zapis)
        return cil

    async def _volej(self, domena: str, sluzba: str, data: dict[str, Any]) -> None:
        """Volání akce s čekáním na výsledek — chyba se tak dozví a zaloguje."""
        await self.hass.services.async_call(domena, sluzba, data, blocking=True)

    async def _posli(self, z: Zprava) -> None:
        """Každému příjemci zvlášť: jeden rozbitý nezastaví ostatní.

        Vyhodí NikdoNedostal, jen když zprávu nedostal nikdo (pak se zkusí znovu).
        """
        cesta = await self._obrazek(z.soubor) if z.soubor else None
        titulek = "ELCAT"
        doslo, chyby = 0, []

        # Telefony s aplikací HA — obrázek přes /local (www).
        for sluzba in self._o.get(CONF_TELEFONY, []):
            jmeno = sluzba.removeprefix("notify.")
            data: dict[str, Any] = {"title": titulek, "message": z.text}
            if cesta is not None:
                data["data"] = {"image": f"/local/elcat/sstv/{cesta.name}"}
            try:
                await self._volej("notify", jmeno, data)
                doslo += 1
            except Exception as err:  # noqa: BLE001
                chyby.append(f"notify.{jmeno}: {err}")

        # Notify entity: Telegram přímo do chatu (s obrázkem), ostatní text.
        registr = er.async_get(self.hass)
        ostatni: list[str] = []
        for entita in self._o.get(CONF_PRIJEMCI, []):
            zaznam = registr.async_get(entita)
            if zaznam is None or zaznam.platform != "telegram_bot":
                if self.hass.states.get(entita) is None:
                    chyby.append(f"{entita}: entita neexistuje")
                else:
                    ostatni.append(entita)
                continue
            try:
                if cesta is not None:
                    try:
                        await self._telegram(zaznam, "send_photo", {"file": str(cesta), "caption": z.text})
                    except Exception as err:  # noqa: BLE001 — obrázek nešel, aspoň text
                        _LOGGER.warning("ELCAT: Telegram neposlal obrázek (%s), posílám jen text", err)
                        await self._telegram(zaznam, "send_message", {"message": z.text})
                else:
                    await self._telegram(zaznam, "send_message", {"message": z.text})
                doslo += 1
            except Exception as err:  # noqa: BLE001
                chyby.append(f"{entita}: {err}")
        for entita in ostatni:
            try:
                await self._volej("notify", "send_message", {"entity_id": entita, "message": z.text, "title": titulek})
                doslo += 1
            except Exception as err:  # noqa: BLE001
                chyby.append(f"{entita}: {err}")

        if chyby:
            _LOGGER.warning("ELCAT: zpráva „%s“ — chyby u příjemců: %s", z.text, "; ".join(chyby))
            self.posledni_chyba = {"text": z.text, "chyba": "; ".join(chyby), "cas": dt_util.utcnow().isoformat()}
        if not doslo:
            raise NikdoNedostal("; ".join(chyby) or "žádný příjemce")

    async def _telegram(self, zaznam: er.RegistryEntry, sluzba: str, data: dict[str, Any]) -> None:
        """Telegram akce pro notify entitu chatu.

        Novější HA berou příjemce jako `entity_id` (notify entita), starší jako
        `config_entry_id` + `chat_id`/`target`. Zkusí se nový tvar, a když ho
        HA nezná (chyba schématu), starší.
        """
        varianty: list[dict[str, Any]] = [{"entity_id": zaznam.entity_id}]
        chat = self._telegram_chat(zaznam)
        if chat is not None:
            entry_id, chat_id = chat
            varianty += [{"config_entry_id": entry_id, "chat_id": [chat_id]},
                         {"config_entry_id": entry_id, "target": [chat_id]}]
        posledni: Exception | None = None
        for v in varianty:
            try:
                await self._volej("telegram_bot", sluzba, {**data, **v})
                return
            except (vol.Invalid, ServiceValidationError) as err:
                posledni = err        # tenhle tvar HA nezná — zkusit další
        assert posledni is not None
        raise posledni

    def _telegram_chat(self, zaznam: er.RegistryEntry | None) -> tuple[str, int | str] | None:
        """Notify entita Telegramu → (config entry, chat_id). Jinak None."""
        if zaznam is None or zaznam.platform != "telegram_bot" or not zaznam.config_entry_id:
            return None
        tg = self.hass.config_entries.async_get_entry(zaznam.config_entry_id)
        if tg is None or not zaznam.config_subentry_id:
            return None
        sub = tg.subentries.get(zaznam.config_subentry_id)
        if sub is None or "chat_id" not in sub.data:
            return None
        return tg.entry_id, sub.data["chat_id"]


# ------------------------------------------------------------------ texty


def _mhz(hz: Any) -> str:
    return f"{hz / 1e6:.3f} MHz" if isinstance(hz, (int, float)) and hz else ""


def _kdy(text: str | None) -> str:
    d = dt_util.parse_datetime(text) if text else None
    return dt_util.as_local(d).strftime("%-d. %-m. %H:%M") if d else ""


def text_sstv(p: dict[str, Any]) -> str:
    casti = [f"📷 SSTV {p.get('mod') or ''}".strip(), p.get("znacka"), _mhz(p.get("kmitocetHz")), _kdy(p.get("cas"))]
    if not je_hotovy(p):
        casti.append("nedokončený")
    return " · ".join(c for c in casti if c)


def text_aprs_zprava(z: dict[str, Any]) -> str:
    return f"✉️ APRS zpráva od {z.get('od')} pro {z.get('komu')}: {z.get('text')}"


def text_hlidana(s: dict[str, Any], km: float | None) -> str:
    casti = [f"📡 {s.get('znacka')} se ozval", f"{km:.0f} km" if km is not None else None, s.get("komentar")]
    return " · ".join(c for c in casti if c)


def text_okruh(s: dict[str, Any], km: float) -> str:
    casti = [f"📡 Nová stanice v okruhu: {s.get('znacka')}", f"{km:.1f} km", s.get("komentar")]
    return " · ".join(c for c in casti if c)
