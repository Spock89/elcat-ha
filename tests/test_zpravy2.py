"""Zprávy: komu, kdy (tichý čas, fronta), APRS hlídání, výpadky, karta, média, opravy."""

from __future__ import annotations

from datetime import time, timedelta
from unittest.mock import patch

from homeassistant.config_entries import ConfigSubentryData
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er, issue_registry as ir
from homeassistant.util import dt as dt_util

from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
    async_mock_service,
)

from custom_components.elcat import karty
from custom_components.elcat.coordinator import shoda_znacky
from custom_components.elcat.zpravy import v_tichu

from .conftest import APRS, DEKODERY, ZAKLAD, STAV


def _odpovedi(mock, dekodery=None, aprs=None) -> None:
    mock.clear_requests()
    mock.get(f"{ZAKLAD}/api/dekodery", json=dekodery or DEKODERY)
    mock.get(f"{ZAKLAD}/api/stav", json=STAV)
    mock.get(f"{ZAKLAD}/api/aprs", json=aprs or APRS)
    mock.get(f"{ZAKLAD}/sstv/20261205-090000_PD120.png", content=b"\x89PNG-novy")


async def _krok(hass: HomeAssistant) -> None:
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=30))
    # Plánované obnovení koordinátoru běží jako úloha na pozadí.
    await hass.async_block_till_done(wait_background_tasks=True)


def _telegram(hass: HomeAssistant) -> str:
    tg = MockConfigEntry(
        domain="telegram_bot",
        data={},
        subentries_data=[ConfigSubentryData(data={"chat_id": 12345}, subentry_type="allowed_chat_ids",
                                            title="Já", unique_id="12345")],
    )
    tg.add_to_hass(hass)
    sub_id = next(iter(tg.subentries))
    e = er.async_get(hass).async_get_or_create(
        "notify", "telegram_bot", "12345", config_entry=tg, config_subentry_id=sub_id
    )
    return e.entity_id


NOVY = {**DEKODERY, "posledniSSTV": {**DEKODERY["posledniSSTV"], "soubor": "20261205-090000_PD120.png",
                                     "mod": "PD 120", "hotovo": True}}


async def test_sstv_telegramem_a_do_telefonu(hass: HomeAssistant, aioclient_mock, entry) -> None:
    hass.config.config_dir = hass.config.config_dir  # /config z testu
    foto = async_mock_service(hass, "telegram_bot", "send_photo")
    telefon = async_mock_service(hass, "notify", "mobile_app_pixel")
    tg = _telegram(hass)
    entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(
        entry, options={"prijemci": [tg], "telefony": ["notify.mobile_app_pixel"], "druhy": ["sstv"]}
    )
    _odpovedi(aioclient_mock)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    _odpovedi(aioclient_mock, dekodery=NOVY)
    await _krok(hass)
    assert len(foto) == 1
    assert foto[0].data["entity_id"] == tg              # novější HA: příjemce = notify entita
    assert foto[0].data["file"].endswith("www/elcat/sstv/20261205-090000_PD120.png")
    assert "PD 120" in foto[0].data["caption"]
    assert telefon[0].data["data"]["image"] == "/local/elcat/sstv/20261205-090000_PD120.png"


async def test_ticho_a_fronta(hass: HomeAssistant, aioclient_mock, entry) -> None:
    text = async_mock_service(hass, "notify", "send_message")
    hass.states.async_set("notify.nekdo", "unknown")  # příjemce musí existovat
    entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(
        entry, options={"prijemci": ["notify.nekdo"], "druhy": ["sstv"], "ticho": True,
                        "ticho_od": "00:00:00", "ticho_do": "23:59:59"}
    )
    _odpovedi(aioclient_mock)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    _odpovedi(aioclient_mock, dekodery=NOVY)
    await _krok(hass)
    assert text == []                                   # v tichu nic
    k = entry.runtime_data
    assert len(k.posilac.fronta) == 1

    with patch("custom_components.elcat.zpravy.Posilac._ticho", return_value=False):
        await _krok(hass)
    assert len(text) == 1                               # po tichu odešla
    assert k.posilac.fronta == []


async def test_aprs_zprava_hlidana_okruh(hass: HomeAssistant, aioclient_mock, entry) -> None:
    text = async_mock_service(hass, "notify", "send_message")
    hass.states.async_set("notify.nekdo", "unknown")  # příjemce musí existovat
    hass.config.latitude, hass.config.longitude = 50.08, 14.42
    entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(
        entry, options={"prijemci": ["notify.nekdo"], "druhy": ["aprs_zprava", "aprs_hlidana", "aprs_okruh"],
                        "znacka": "OK1EL", "hlidane": "OK2BEZ", "okruh": 20}
    )
    _odpovedi(aioclient_mock)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert text == []                                   # po startu nic starého

    aprs = {**APRS,
            "zpravy": [{"od": "OK1XYZ-9", "komu": "OK1EL-7", "text": "ahoj", "cas": "2026-12-05T09:00:00Z"},
                       {"od": "OK1XYZ-9", "komu": "OK2CIZI", "text": "cizi_zprava", "cas": "2026-12-05T09:00:01Z"}],
            "stanice": [*APRS["stanice"],
                        {"znacka": "OK1NEW", "naposledy": "2026-12-05T09:00:00Z", "pocet": 1, "lat": 50.1, "lon": 14.4,
                         "stopa": [], "paket": "x", "cesta": []},
                        {**APRS["stanice"][1], "naposledy": "2026-12-05T12:00:00Z"}]}
    _odpovedi(aioclient_mock, aprs=aprs)
    await _krok(hass)
    texty = [c.data["message"] for c in text]
    assert any("ahoj" in t for t in texty)
    assert not any("cizi_zprava" in t for t in texty)
    assert any("OK1NEW" in t for t in texty)
    assert any("OK2BEZ" in t for t in texty)


async def test_vypadek_stanice(hass: HomeAssistant, aioclient_mock, entry) -> None:
    text = async_mock_service(hass, "notify", "send_message")
    hass.states.async_set("notify.nekdo", "unknown")  # příjemce musí existovat
    entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(entry, options={"prijemci": ["notify.nekdo"], "druhy": ["stanice"]})
    _odpovedi(aioclient_mock)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    aioclient_mock.clear_requests()
    aioclient_mock.get(f"{ZAKLAD}/api/dekodery", exc=TimeoutError)
    for _ in range(3):
        await _krok(hass)
    assert any("neodpovídá" in c.data["message"] for c in text)
    _odpovedi(aioclient_mock)
    await _krok(hass)
    assert any("zase odpovídá" in c.data["message"] for c in text)


async def test_pravidla_z_ha(hass: HomeAssistant, stanice, entry) -> None:
    stanice.post(f"{ZAKLAD}/api/nastaveni", json={"ok": True, "restart": False})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    ent = er.async_get(hass).async_get_entity_id("text", "elcat", f"{entry.entry_id}_sstv_kmitocty")
    assert hass.states.get(ent).state == "14.230 USB"
    await hass.services.async_call("text", "set_value", {"entity_id": ent, "value": "14.230 USB; 14.233 USB"}, blocking=True)
    post = [c for c in stanice.mock_calls if c[0] == "POST"]
    assert post[0][2] == {"sstv_kmitocty": "14.230 USB; 14.233 USB"}


async def test_karta_a_stav(hass: HomeAssistant, stanice, entry) -> None:
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    text = karty.vytvor(hass, entry.entry_id, "stranka", 6)
    assert "custom:elcat-card" in text and "geo_location_sources" in text
    assert "binary_sensor." in text and "image." in text
    import yaml
    assert yaml.safe_load(text)["type"] == "sections"
    reg = er.async_get(hass)
    radio = reg.async_get_entity_id("binary_sensor", "elcat", f"{entry.entry_id}_radio")
    assert hass.states.get(radio).state == "on"


async def test_oprava_zastarale_stanice(hass: HomeAssistant, aioclient_mock, entry) -> None:
    _odpovedi(aioclient_mock, dekodery={**DEKODERY, "verze": "1.3.1"})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert ir.async_get(hass).async_get_issue("elcat", f"stanice_zastarala_{entry.entry_id}")


async def test_media(hass: HomeAssistant, stanice, entry) -> None:
    from homeassistant.components import media_source
    from homeassistant.setup import async_setup_component

    assert await async_setup_component(hass, "media_source", {})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    obsah = await media_source.async_browse_media(hass, "media-source://elcat")
    assert obsah.children[0].identifier == f"{entry.entry_id}/radio"
    assert obsah.children[1].identifier.endswith("20261205-080000_Scottie1.png")
    hra = await media_source.async_resolve_media(hass, obsah.children[1].media_content_id, None)
    # Stanice v cestě (ne v dotazu), aby HA adresu podepsal a obrázek se načetl.
    assert hra.url.startswith(f"/api/elcat/sstv/stanice/{entry.entry_id}/20261205-080000_Scottie1.png")
    from homeassistant.components.media_player import async_process_play_media_url
    hass.config.internal_url = "http://example.local:8123"
    assert "authSig=" in async_process_play_media_url(hass, hra.url)


def test_ticho_pres_pulnoc() -> None:
    assert v_tichu(time(23, 0), time(22, 0), time(7, 0))
    assert v_tichu(time(3, 0), time(22, 0), time(7, 0))
    assert not v_tichu(time(12, 0), time(22, 0), time(7, 0))


def test_shoda_znacky() -> None:
    assert shoda_znacky("OK1EL", "OK1EL-7")
    assert shoda_znacky("ok1el", "OK1EL")
    assert not shoda_znacky("OK1EL-7", "OK1EL-9")
    assert not shoda_znacky("", "OK1EL")
