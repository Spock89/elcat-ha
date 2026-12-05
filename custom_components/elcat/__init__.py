"""ELCAT — SSTV obrázky a APRS stanice z ELCAT stanice na Raspberry Pi."""

from __future__ import annotations

from pathlib import Path

from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_PORT, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.typing import ConfigType

from .api import ElcatKlient
from .const import DOMAIN, KARTA_URL
from .coordinator import ElcatConfigEntry, ElcatKoordinator
from .http import async_registruj_pohledy
from .services import async_registruj_sluzby

PLATFORMS = [
    Platform.BINARY_SENSOR,
    Platform.GEO_LOCATION,
    Platform.IMAGE,
    Platform.SENSOR,
    Platform.TEXT,
]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Akce ELCAT (patří integraci, ne jedné stanici)."""
    async_registruj_sluzby(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ElcatConfigEntry) -> bool:
    """Připojení ke stanici."""
    klient = ElcatKlient(
        async_get_clientsession(hass),
        entry.data[CONF_HOST],
        entry.data[CONF_PORT],
        entry.data[CONF_PASSWORD],
    )
    koordinator = ElcatKoordinator(hass, entry, klient)
    await koordinator.async_config_entry_first_refresh()
    entry.runtime_data = koordinator

    await _async_registruj_kartu(hass)
    async_registruj_pohledy(hass)

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_zmena_voleb))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ElcatConfigEntry) -> bool:
    """Odpojení od stanice."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def _async_zmena_voleb(hass: HomeAssistant, entry: ElcatConfigEntry) -> None:
    """Po změně voleb (mapa, stáří stanic) načíst znovu."""
    await hass.config_entries.async_reload(entry.entry_id)


async def _async_registruj_kartu(hass: HomeAssistant) -> None:
    """Karta s mapou APRS a galerií SSTV — načte se v HA sama, bez ruční registrace."""
    data = hass.data.setdefault(DOMAIN, {})
    if data.get("karta"):
        return
    soubor = Path(__file__).parent / "www" / "elcat-card.js"
    await hass.http.async_register_static_paths(
        [StaticPathConfig(KARTA_URL, str(soubor), cache_headers=False)]
    )
    add_extra_js_url(hass, KARTA_URL)
    data["karta"] = True
