"""Rádio z Home Assistantu: stav, povely, zámek při připojeném ELCATu, zvuk."""

from __future__ import annotations

import asyncio
from http import HTTPStatus

from aiohttp.test_utils import TestServer
import pytest

from homeassistant.components.frontend import DATA_PANELS
from homeassistant.components.media_source import async_resolve_media
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_PORT
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component

from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.elcat.const import DOMAIN

from .falesna_stanice import HESLO, FalesnaStanice

ELCAT = {"id": 1, "adresa": "100.64.0.2:5000", "prihlasen": True}


@pytest.fixture
async def falesna(socket_enabled):
    f = FalesnaStanice()
    server = TestServer(f.app, host="127.0.0.1")
    await server.start_server()
    f.port = server.port
    yield f
    await server.close()


@pytest.fixture
async def zaznam(hass: HomeAssistant, falesna):
    entry = MockConfigEntry(
        domain=DOMAIN, title="ELCAT zkouška", unique_id="x",
        data={CONF_HOST: "127.0.0.1", CONF_PORT: falesna.port, CONF_PASSWORD: HESLO},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    yield entry
    if entry.state is ConfigEntryState.LOADED:
        await hass.config_entries.async_unload(entry.entry_id)


async def _povel(ws, zaznam, **p):
    await ws.send_json_auto_id({"type": "elcat/povel", "entry_id": zaznam.entry_id, **p})
    return await ws.receive_json()


async def test_povely(hass: HomeAssistant, falesna, zaznam, hass_ws_client) -> None:
    ws = await hass_ws_client(hass)
    for p in ({"kmitocet": 7_074_000}, {"mod": "LSB"}, {"vykon": 20}, {"vfo": "B"}):
        assert (await _povel(ws, zaznam, **p))["success"]
    assert falesna.povely == [
        {"povel": "kmitocet", "hz": 7_074_000}, {"povel": "mod", "mod": "LSB"},
        {"povel": "vykon", "w": 20.0}, {"povel": "vfo", "vfo": "B"},
    ]
    assert falesna.prihlaseni == 1    # přihlášení se drží, neopakuje se u každého povelu


async def test_povel_po_restartu_stanice(hass: HomeAssistant, falesna, zaznam, hass_ws_client) -> None:
    ws = await hass_ws_client(hass)
    assert (await _povel(ws, zaznam, mod="CW"))["success"]
    falesna.relace.clear()
    assert (await _povel(ws, zaznam, mod="FM"))["success"]
    assert falesna.prihlaseni == 2


@pytest.mark.parametrize(
    ("zmena", "kod"),
    [
        ({"klienti": [ELCAT]}, "zamek_elcat"),
        ({"klienti": None}, "zamek_elcat"),    # stanice neřekla, kdo je připojený → raději ne
        ({"vysila": True}, "zamek_vysila"),
        ({"stavRadia": "disconnected"}, "zamek_radio"),
        ({"ovladani": False}, "zamek_vypnuto"),
    ],
)
async def test_zamek(hass: HomeAssistant, falesna, zaznam, hass_ws_client, zmena, kod) -> None:
    falesna.stav.update(zmena)
    r = await _povel(await hass_ws_client(hass), zaznam, kmitocet=7_074_000)
    assert r["error"]["code"] == kod
    assert falesna.povely == []


async def test_nedokonceny_klient_nezamyka(hass: HomeAssistant, falesna, zaznam, hass_ws_client) -> None:
    falesna.stav["klienti"] = [{**ELCAT, "prihlasen": False}]
    assert (await _povel(await hass_ws_client(hass), zaznam, kmitocet=7_074_000))["success"]


async def test_odmitnuti_stanici(hass: HomeAssistant, falesna, zaznam, hass_ws_client) -> None:
    r = await _povel(await hass_ws_client(hass), zaznam, kmitocet=666_000)
    assert r["error"] == {"code": "odmitnuto", "message": "neplatný kmitočet"}


async def test_povel_jen_spravce(hass: HomeAssistant, falesna, zaznam, hass_ws_client, hass_read_only_access_token) -> None:
    ws = await hass_ws_client(hass, hass_read_only_access_token)
    r = await _povel(ws, zaznam, kmitocet=7_074_000)
    assert r["error"]["code"] == "unauthorized"
    assert falesna.povely == []


async def test_odber_stavu(hass: HomeAssistant, falesna, zaznam, hass_ws_client) -> None:
    ws = await hass_ws_client(hass)
    await ws.send_json_auto_id({"type": "elcat/radio", "entry_id": zaznam.entry_id})
    assert (await ws.receive_json())["success"]
    s = (await ws.receive_json())["event"]
    assert (s["kmitocetA"], s["mod"], s["zamek"], s["elcatu"]) == (14_074_000, "USB", None, 0)
    assert "klienti" not in s    # adresy připojených na stránku nepatří
    falesna.stav["klienti"] = [ELCAT]
    s = (await ws.receive_json())["event"]
    assert (s["zamek"], s["elcatu"]) == ("elcat", 1)


async def _podepsana(ws, cesta: str) -> str:
    await ws.send_json_auto_id({"type": "auth/sign_path", "path": cesta})
    return (await ws.receive_json())["result"]["path"]


async def test_poslech(hass: HomeAssistant, falesna, zaznam, hass_ws_client, hass_client_no_auth) -> None:
    klient = await hass_client_no_auth()
    cesta = f"/api/elcat/poslech/{zaznam.entry_id}"
    assert (await klient.get(cesta)).status == HTTPStatus.UNAUTHORIZED
    podepsana = await _podepsana(await hass_ws_client(hass), cesta)
    async with klient.ws_connect(podepsana) as a, klient.ws_connect(podepsana) as b:
        assert len(await a.receive_bytes(timeout=3)) == 1280
        assert len(await b.receive_bytes(timeout=3)) == 1280
        assert falesna.nejvic_posluchacu == 1    # na stanici jde jedno spojení
        # Vysílání zatím není: stanice se o něm nesmí dozvědět, stránka dostane odmítnutí.
        await a.send_str("ptt1")
        async with asyncio.timeout(3):
            while isinstance(z := (await a.receive()).data, bytes):
                pass
        assert z.startswith("tx0 ")
    async with asyncio.timeout(3):
        while falesna.posluchacu:    # po posledním posluchači se spojení zavře
            await asyncio.sleep(0.02)


async def test_proud_pro_prehravace(hass: HomeAssistant, falesna, zaznam, hass_client) -> None:
    assert await async_setup_component(hass, "media_source", {})
    await hass.async_block_till_done()
    m = await async_resolve_media(hass, f"media-source://elcat/{zaznam.entry_id}/radio", None)
    assert m.mime_type == "audio/wav"
    r = await (await hass_client()).get(m.url)
    assert r.headers["icy-name"]
    hlavicka = await r.content.readexactly(4)
    assert hlavicka == b"RIFF"
    assert any(await r.content.readexactly(4000))
    # Zvuk ze stanice se odmlčí → dál teče ticho a přehrávač neskončí.
    falesna.hraje = False
    async with asyncio.timeout(5):
        while any(await r.content.readexactly(3200)):
            pass
    r.close()


async def test_panel(hass: HomeAssistant, falesna, zaznam, hass_client) -> None:
    assert hass.data[DATA_PANELS]["elcat"].sidebar_title == "ELCAT"
    assert (await (await hass_client()).get("/elcat/elcat-panel.js")).status == HTTPStatus.OK
    assert await hass.config_entries.async_reload(zaznam.entry_id)
    assert "elcat" in hass.data[DATA_PANELS]
    # Ani dočasně odpojená stanice (změna voleb) stránku nezavře.
    assert await hass.config_entries.async_unload(zaznam.entry_id)
    assert "elcat" in hass.data[DATA_PANELS]
    await hass.config_entries.async_remove(zaznam.entry_id)
    await hass.async_block_till_done()
    assert "elcat" not in hass.data[DATA_PANELS]
