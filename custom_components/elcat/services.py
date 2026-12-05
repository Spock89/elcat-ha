"""Akce ELCAT: uložit SSTV obrázek do souboru (pro poslání zprávou)."""

from __future__ import annotations

from pathlib import Path

import voluptuous as vol

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, ServiceCall, ServiceResponse, SupportsResponse
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
import homeassistant.helpers.config_validation as cv

from .api import ElcatChyba
from .const import DOMAIN, SLUZBA_ULOZ

SCHEMA = vol.Schema(
    {
        vol.Required("cesta"): cv.string,
        vol.Optional("soubor"): cv.string,
        vol.Optional("config_entry_id"): cv.string,
    }
)


def async_registruj_sluzby(hass: HomeAssistant) -> None:
    """Zaregistruje akce (jednou pro všechny stanice)."""
    if hass.services.has_service(DOMAIN, SLUZBA_ULOZ):
        return

    async def uloz(call: ServiceCall) -> ServiceResponse:
        entry_id = call.data.get("config_entry_id")
        koordinator = None
        for entry in hass.config_entries.async_entries(DOMAIN):
            if entry.state is ConfigEntryState.LOADED and entry_id in (None, entry.entry_id):
                koordinator = entry.runtime_data
                break
        if koordinator is None:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="neni_stanice")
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
