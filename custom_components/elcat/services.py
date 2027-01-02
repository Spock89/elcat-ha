"""Akce ELCAT: naladit rádio, uložit SSTV obrázek, zkušební zpráva."""

from __future__ import annotations

from pathlib import Path

import voluptuous as vol

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, ServiceCall, ServiceResponse, SupportsResponse
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
import homeassistant.helpers.config_validation as cv
from homeassistant.helpers.service import async_register_admin_service

from .api import ElcatChyba
from .const import DOMAIN, MODY, SLUZBA_NALADIT, SLUZBA_TEST, SLUZBA_ULOZ
from .coordinator import ElcatKoordinator
from .radio import RadioZamceno
from .zpravy import Zprava, text_sstv

SCHEMA = vol.Schema(
    {
        vol.Required("cesta"): cv.string,
        vol.Optional("soubor"): cv.string,
        vol.Optional("config_entry_id"): cv.string,
    }
)


SCHEMA_NALADIT = vol.All(
    vol.Schema(
        {
            vol.Optional("kmitocet"): vol.All(vol.Coerce(float), vol.Range(min=0.030001, max=1999.999999)),
            vol.Optional("mod"): vol.In(MODY),
            vol.Optional("vfo"): vol.In(["A", "B"]),
            vol.Optional("config_entry_id"): cv.string,
        }
    ),
    cv.has_at_least_one_key("kmitocet", "mod", "vfo"),
)

SCHEMA_TEST = vol.Schema({vol.Optional("config_entry_id"): cv.string})


def _koordinator(hass: HomeAssistant, entry_id: str | None):
    for entry in hass.config_entries.async_entries(DOMAIN):
        if entry.state is ConfigEntryState.LOADED and isinstance(entry.runtime_data, ElcatKoordinator) and entry_id in (
            None, entry.entry_id
        ):
            return entry.runtime_data
    raise ServiceValidationError(translation_domain=DOMAIN, translation_key="neni_stanice")


def async_registruj_sluzby(hass: HomeAssistant) -> None:
    """Zaregistruje akce (jednou pro všechny stanice)."""
    if hass.services.has_service(DOMAIN, SLUZBA_ULOZ):
        return

    async def naladit(call: ServiceCall) -> None:
        """Nejdřív VFO, pak kmitočet a nakonec mód: s pásmem si rádio mód samo mění."""
        k = _koordinator(hass, call.data.get("config_entry_id"))
        povely = []
        if vfo := call.data.get("vfo"):
            povely.append({"povel": "vfo", "vfo": vfo})
        if (mhz := call.data.get("kmitocet")) is not None:
            povely.append({"povel": "kmitocet", "hz": round(mhz * 1_000_000)})
        if mod := call.data.get("mod"):
            povely.append({"povel": "mod", "mod": mod})
        try:
            for povel in povely:
                await k.radio.povel(povel)
        except RadioZamceno as err:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key=f"zamek_{err.duvod}") from err
        except ElcatChyba as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="povel_nevysel", translation_placeholders={"chyba": str(err)}
            ) from err
        await k.async_request_refresh()

    # Automatizace smí; uživatel, který není správce, ne (stejně jako na stránce).
    async_register_admin_service(hass, DOMAIN, SLUZBA_NALADIT, naladit, schema=SCHEMA_NALADIT)

    async def test(call: ServiceCall) -> ServiceResponse:
        """Pošle zkušební zprávu s posledním SSTV obrázkem všem příjemcům — hned,
        bez ohledu na tichý čas a podmínky. Vrátí, co se povedlo."""
        k = _koordinator(hass, call.data.get("config_entry_id"))
        if not k.posilac.ma_prijemce:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="nejsou_prijemci")
        p = (k.data.dekodery.get("posledniSSTV") or {}) if k.data else {}
        text = "🧪 Zkouška zpráv ELCAT" + (" — " + text_sstv(p) if p else "")
        k.posilac.posledni_chyba = None
        try:
            await k.posilac._posli(Zprava("test", text, soubor=p.get("soubor")))  # noqa: SLF001
        except Exception as err:  # noqa: BLE001
            return {"odeslano": False, "chyby": str(err)}
        return {"odeslano": True, "chyby": (k.posilac.posledni_chyba or {}).get("chyba")}

    hass.services.async_register(DOMAIN, SLUZBA_TEST, test, schema=SCHEMA_TEST,
                                 supports_response=SupportsResponse.OPTIONAL)

    async def uloz(call: ServiceCall) -> ServiceResponse:
        koordinator = _koordinator(hass, call.data.get("config_entry_id"))
        soubor = call.data.get("soubor") or (koordinator.data.dekodery.get("posledniSSTV") or {}).get("soubor")
        if not soubor:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="neni_obrazek")
        cesta = Path(call.data["cesta"])
        if not cesta.is_absolute():
            cesta = Path(hass.config.path(str(cesta)))
        if cesta.suffix.lower() != ".png":
            cesta = cesta / soubor
        if not hass.config.is_allowed_path(str(cesta)):
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="cesta_nepovolena", translation_placeholders={"cesta": str(cesta)}
            )
        try:
            data = await koordinator.klient.obrazek(soubor)
        except ElcatChyba as err:
            raise HomeAssistantError(f"Stanice neodpovídá: {err}") from err

        def zapis() -> None:
            cesta.parent.mkdir(parents=True, exist_ok=True)
            cesta.write_bytes(data)

        await hass.async_add_executor_job(zapis)
        return {"cesta": str(cesta), "soubor": soubor}

    hass.services.async_register(DOMAIN, SLUZBA_ULOZ, uloz, schema=SCHEMA, supports_response=SupportsResponse.OPTIONAL)
