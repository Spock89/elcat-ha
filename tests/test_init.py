"""Chování integrace navenek: entity, body na mapě, rozhraní pro kartu."""

from __future__ import annotations

from datetime import timedelta
from http import HTTPStatus

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from pytest_homeassistant_custom_component.common import async_fire_time_changed

from .conftest import APRS, DEKODERY, ZAKLAD, STAV


async def _nastav(hass: HomeAssistant, entry) -> None:
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def test_entity(hass: HomeAssistant, stanice, entry) -> None:
    await _nastav(hass, entry)
    assert entry.state is ConfigEntryState.LOADED
    s = hass.states.get("sensor.elcat_stanice_stanice_test_sstv_decoder")
    assert s.state == "posloucha"
    assert s.attributes["pravidla"] == "14.230 USB"
    assert hass.states.get("sensor.elcat_stanice_stanice_test_aprs_decoder").state == "spi"
    assert hass.states.get("sensor.elcat_stanice_stanice_test_last_aprs").state == "OK1XYZ-9"
    assert hass.states.get("sensor.elcat_stanice_stanice_test_aprs_stations_heard").state == "2"
    assert hass.states.get("sensor.elcat_stanice_stanice_test_last_sstv").state == "2026-12-05T08:00:00+00:00"
    assert hass.states.get("image.elcat_stanice_stanice_test_sstv_image") is not None


async def test_obrazek(hass: HomeAssistant, stanice, entry, hass_client) -> None:
    await _nastav(hass, entry)
    klient = await hass_client()
    r = await klient.get("/api/image_proxy/image.elcat_stanice_stanice_test_sstv_image")
    assert r.status == HTTPStatus.OK
    assert await r.read() == b"\x89PNG-test"


async def test_body_na_mape(hass: HomeAssistant, aioclient_mock, entry) -> None:
    aioclient_mock.get(f"{ZAKLAD}/api/dekodery", json=DEKODERY)
    aioclient_mock.get(f"{ZAKLAD}/api/stav", json=STAV)
    aioclient_mock.get(f"{ZAKLAD}/api/aprs", json=APRS)
    await _nastav(hass, entry)
    body = hass.states.async_entity_ids("geo_location")
    assert len(body) == 1    # stanice bez polohy se na mapu nedává
    s = hass.states.get(body[0])
    assert s.attributes["source"] == "elcat_aprs"
    assert s.attributes["latitude"] == 50.08
    assert s.attributes["komentar"] == "mobil"

    # Stanice zmizí ze stanice → zmizí i z mapy.
    aioclient_mock.clear_requests()
    aioclient_mock.get(f"{ZAKLAD}/api/dekodery", json=DEKODERY)
    aioclient_mock.get(f"{ZAKLAD}/api/stav", json=STAV)
    aioclient_mock.get(f"{ZAKLAD}/api/aprs", json={"stanice": [], "pakety": []})
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=30))
    await hass.async_block_till_done()
    assert hass.states.async_entity_ids("geo_location") == []


async def test_spatne_heslo_pri_behu(hass: HomeAssistant, aioclient_mock, entry) -> None:
    aioclient_mock.get(f"{ZAKLAD}/api/dekodery", status=401)
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_ERROR
    assert any(f["context"]["source"] == "reauth" for f in hass.config_entries.flow.async_progress())


async def test_rozhrani_karty(hass: HomeAssistant, stanice, entry, hass_client) -> None:
    await _nastav(hass, entry)
    klient = await hass_client()
    r = await klient.get("/api/elcat/aprs?hodin=6")
    assert r.status == HTTPStatus.OK
    assert (await r.json())["stanice"][0]["znacka"] == "OK1XYZ-9"
    r = await klient.get("/api/elcat/sstv?limit=5")
    assert (await r.json())["obrazky"][0]["mod"] == "Scottie 1"
    r = await klient.get("/api/elcat/sstv/20261205-080000_Scottie1.png")
    assert await r.read() == b"\x89PNG-test"
    r = await klient.get("/api/elcat/sstv/..%2Fneco.png")
    assert r.status in (HTTPStatus.BAD_REQUEST, HTTPStatus.NOT_FOUND)
    r = await klient.get("/elcat/elcat-card.js")
    assert r.status == HTTPStatus.OK


async def test_rozhrani_bez_prihlaseni(hass: HomeAssistant, stanice, entry, hass_client_no_auth) -> None:
    await _nastav(hass, entry)
    klient = await hass_client_no_auth()
    r = await klient.get("/api/elcat/aprs")
    assert r.status == HTTPStatus.UNAUTHORIZED


async def test_odebrani(hass: HomeAssistant, stanice, entry) -> None:
    await _nastav(hass, entry)
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.NOT_LOADED
