"""ELCAT — skener, rádio, SSTV obrázky a APRS stanice z ELCAT stanice na Raspberry Pi."""

from __future__ import annotations

from pathlib import Path

from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_PORT, EVENT_HOMEASSISTANT_STOP, Platform
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.typing import ConfigType

from .api import ElcatKlient
from .const import CONF_DRUH, DOMAIN, KARTA_URL, SKENER
from .coordinator import ElcatConfigEntry, ElcatKoordinator
from .http import async_registruj_pohledy
from .krabicka import KrabickaKlient
from .panel import async_odeber_panel, async_pridej_panel
from .services import async_registruj_sluzby
from .skener import SkenerConfigEntry, SkenerKoordinator

PLATFORMS = [
    Platform.BINARY_SENSOR,
    Platform.GEO_LOCATION,
    Platform.IMAGE,
    Platform.MEDIA_PLAYER,
    Platform.SENSOR,
    Platform.TEXT,
]
PLATFORMS_SKENER = [Platform.BINARY_SENSOR, Platform.MEDIA_PLAYER, Platform.SENSOR]


def je_skener(entry: ElcatConfigEntry | SkenerConfigEntry) -> bool:
    return entry.data.get(CONF_DRUH) == SKENER

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Akce ELCAT (patří integraci, ne jedné stanici)."""
    async_registruj_sluzby(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ElcatConfigEntry | SkenerConfigEntry) -> bool:
    """Připojení ke stanici nebo skeneru."""
    if je_skener(entry):
        skener = SkenerKoordinator(
            hass,
            entry,
            KrabickaKlient(
                async_get_clientsession(hass), entry.data[CONF_HOST], entry.data[CONF_PORT], entry.data[CONF_PASSWORD]
            ),
        )
        await skener.async_start()
        await _async_dokonci(hass, entry, skener, PLATFORMS_SKENER)
        return True

    klient = ElcatKlient(
        async_get_clientsession(hass),
        entry.data[CONF_HOST],
        entry.data[CONF_PORT],
        entry.data[CONF_PASSWORD],
    )
    koordinator = ElcatKoordinator(hass, entry, klient)
    await koordinator.async_config_entry_first_refresh()
    await _async_dokonci(hass, entry, koordinator, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_zmena_voleb))
    return True


async def _async_dokonci(
    hass: HomeAssistant,
    entry: ElcatConfigEntry | SkenerConfigEntry,
    koordinator: ElcatKoordinator | SkenerKoordinator,
    platformy: list[Platform],
) -> None:
    """Společné pro stanici i skener: stránka, karta, entity a úklid na konci."""
    entry.runtime_data = koordinator
    await _async_registruj_kartu(hass)
    async_registruj_pohledy(hass)
    await async_pridej_panel(hass)

    @callback
    def konec(_: Event | None = None) -> None:
        koordinator.zavri()

    entry.async_on_unload(konec)
    entry.async_on_unload(hass.bus.async_listen(EVENT_HOMEASSISTANT_STOP, konec))

    await hass.config_entries.async_forward_entry_setups(entry, platformy)


async def async_unload_entry(hass: HomeAssistant, entry: ElcatConfigEntry | SkenerConfigEntry) -> bool:
    """Odpojení od zařízení."""
    if not await hass.config_entries.async_unload_platforms(entry, PLATFORMS_SKENER if je_skener(entry) else PLATFORMS):
        return False
    # Při pouhém načtení znovu (změna voleb) stránka zůstává — jinak by zmizela
    # každému, kdo ji má zrovna otevřenou.
    if entry.disabled_by is not None:
        async_odeber_panel(hass, entry.entry_id)
    return True


async def async_remove_entry(hass: HomeAssistant, entry: ElcatConfigEntry) -> None:
    """Po odebrání posledního zařízení zmizí i stránka."""
    async_odeber_panel(hass, entry.entry_id)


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
