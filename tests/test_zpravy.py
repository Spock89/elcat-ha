"""Nový SSTV obrázek: událost, uložení do souboru, ikony APRS."""

from __future__ import annotations

from datetime import timedelta
from http import HTTPStatus
import io

from PIL import Image

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.util import dt as dt_util

import pytest
from pytest_homeassistant_custom_component.common import async_capture_events, async_fire_time_changed

from custom_components.elcat.symboly import ADRESA

from .conftest import APRS, DEKODERY, ZAKLAD, STAV


async def _nastav(hass: HomeAssistant, entry) -> None:
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def test_udalost_noveho_sstv(hass: HomeAssistant, aioclient_mock, entry) -> None:
    aioclient_mock.get(f"{ZAKLAD}/api/dekodery", json=DEKODERY)
    aioclient_mock.get(f"{ZAKLAD}/api/stav", json=STAV)
    aioclient_mock.get(f"{ZAKLAD}/api/aprs", json=APRS)
    udalosti = async_capture_events(hass, "elcat_novy_sstv")
    await _nastav(hass, entry)
    assert udalosti == []          # starý obrázek po startu se neohlašuje

    novy = {**DEKODERY, "posledniSSTV": {**DEKODERY["posledniSSTV"], "soubor": "20261205-090000_PD120.png", "mod": "PD 120"}}
    aioclient_mock.clear_requests()
    aioclient_mock.get(f"{ZAKLAD}/api/dekodery", json=novy)
    aioclient_mock.get(f"{ZAKLAD}/api/stav", json=STAV)
    aioclient_mock.get(f"{ZAKLAD}/api/aprs", json=APRS)
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=30))
    await hass.async_block_till_done()
    assert len(udalosti) == 1
    assert udalosti[0].data["soubor"] == "20261205-090000_PD120.png"
    assert udalosti[0].data["mod"] == "PD 120"


async def test_uloz_obrazek(hass: HomeAssistant, stanice, entry, tmp_path) -> None:
    await _nastav(hass, entry)
    hass.config.allowlist_external_dirs = {str(tmp_path)}
    cil = tmp_path / "elcat" / "posledni.png"
    r = await hass.services.async_call("elcat", "uloz_obrazek", {"cesta": str(cil)}, blocking=True, return_response=True)
    assert cil.read_bytes() == b"\x89PNG-test"
    assert r["soubor"] == "20261205-080000_Scottie1.png"


async def test_uloz_obrazek_mimo_povolene(hass: HomeAssistant, stanice, entry, tmp_path) -> None:
    await _nastav(hass, entry)
    hass.config.allowlist_external_dirs = {str(tmp_path / "jinde")}
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call("elcat", "uloz_obrazek", {"cesta": str(tmp_path / "x.png")}, blocking=True)


def _sada(barva) -> bytes:
    b = io.BytesIO()
    Image.new("RGBA", (768, 288), barva).save(b, "PNG")
    return b.getvalue()


async def test_ikony(hass: HomeAssistant, stanice, entry, hass_client_no_auth) -> None:
    for i, barva in enumerate([(255, 0, 0, 255), (0, 255, 0, 255), (0, 0, 255, 128)]):
        stanice.get(ADRESA.format(i), content=_sada(barva))
    await _nastav(hass, entry)
    klient = await hass_client_no_auth()
    r = await klient.get("/api/elcat/symbol/2f3e.png")      # „/>“ auto
    assert r.status == HTTPStatus.OK
    obr = Image.open(io.BytesIO(await r.read()))
    assert obr.size == (48, 48)
    assert obr.getpixel((0, 0))[:3] == (255, 0, 0)          # primární sada
    r = await klient.get("/api/elcat/symbol/3123.png")      # překryv „1“ přes druhou sadu
    assert Image.open(io.BytesIO(await r.read())).getpixel((0, 0))[2] > 0
    r = await klient.get("/api/elcat/symbol/zz.png")
    assert r.status == HTTPStatus.NOT_FOUND
