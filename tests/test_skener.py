"""Skener: přihlášení, stav, povely, zámek a zvuk."""

from __future__ import annotations

import asyncio
import struct

import pytest

from homeassistant import config_entries
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_PORT
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component

from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.elcat.const import CONF_DRUH, DOMAIN, SKENER
from custom_components.elcat.krabicka import rozbal_adpcm
from custom_components.elcat.zvuk import Kus, Proud

from .falesna_krabicka import HESLO, FalesnaKrabicka


@pytest.fixture
async def krabicka(socket_enabled):
    f = FalesnaKrabicka()
    await f.start()
    yield f
    await f.stop()


def _entry(krabicka, heslo: str = HESLO) -> MockConfigEntry:
    return MockConfigEntry(
        domain=DOMAIN, title="ELCAT skener", unique_id="sk",
        data={CONF_DRUH: SKENER, CONF_HOST: "127.0.0.1", CONF_PORT: krabicka.port, CONF_PASSWORD: heslo},
    )


@pytest.fixture
async def zaznam(hass: HomeAssistant, krabicka):
    entry = _entry(krabicka)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    yield entry
    if entry.state is ConfigEntryState.LOADED:
        await hass.config_entries.async_unload(entry.entry_id)


async def _az(podminka) -> None:
    async with asyncio.timeout(5):
        while not podminka():
            await asyncio.sleep(0.02)


def _stav(hass: HomeAssistant, zaznam, platforma: str, klic: str):
    return hass.states.get(er.async_get(hass).async_get_entity_id(platforma, DOMAIN, f"{zaznam.entry_id}_{klic}"))


async def _povel(ws, zaznam, akce: str, **p):
    await ws.send_json_auto_id({"type": "elcat/skener/povel", "entry_id": zaznam.entry_id, "akce": akce, **p})
    return await ws.receive_json()


async def test_pruvodce(hass: HomeAssistant, krabicka) -> None:
    r = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    r = await hass.config_entries.flow.async_configure(r["flow_id"], {"next_step_id": "skener"})
    vstup = {CONF_HOST: "127.0.0.1", CONF_PORT: krabicka.port}
    r = await hass.config_entries.flow.async_configure(r["flow_id"], {**vstup, CONF_PASSWORD: "spatne"})
    assert r["errors"] == {"base": "invalid_auth"}
    r = await hass.config_entries.flow.async_configure(r["flow_id"], {**vstup, CONF_PORT: 1, CONF_PASSWORD: HESLO})
    assert r["errors"] == {"base": "cannot_connect"}
    r = await hass.config_entries.flow.async_configure(r["flow_id"], {**vstup, CONF_PASSWORD: HESLO})
    assert r["type"] is FlowResultType.CREATE_ENTRY
    assert r["data"][CONF_DRUH] == SKENER
    await hass.async_block_till_done()
    assert await hass.config_entries.async_unload(r["result"].entry_id)


async def test_cizi_krabicka(hass: HomeAssistant, krabicka) -> None:
    """Protějšek, který sám heslo nezná, integrace odmítne."""
    krabicka.poctiva = False
    entry = _entry(krabicka)
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_RETRY
    await hass.config_entries.async_remove(entry.entry_id)


async def test_spatne_heslo(hass: HomeAssistant, krabicka) -> None:
    entry = _entry(krabicka, "jine")
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_ERROR
    assert any(f["context"]["source"] == "reauth" for f in hass.config_entries.flow.async_progress())


async def test_entity(hass: HomeAssistant, krabicka, zaznam) -> None:
    assert _stav(hass, zaznam, "sensor", "cinnost").state == "skenuje"
    assert float(_stav(hass, zaznam, "sensor", "teplota_pi").state) == 51.3
    assert _stav(hass, zaznam, "binary_sensor", "elcat").state == "off"
    await krabicka.zmen(elcatu=1, cinnost="posloucha", druh="fm", hz=145_500_000)
    await _az(lambda: _stav(hass, zaznam, "sensor", "cinnost").state == "posloucha")
    assert _stav(hass, zaznam, "binary_sensor", "elcat").state == "on"
    assert _stav(hass, zaznam, "media_player", "poslech").attributes["media_title"] == "145.500 MHz FM"


async def test_povely(hass: HomeAssistant, krabicka, zaznam, hass_ws_client) -> None:
    ws = await hass_ws_client(hass)
    for akce, p in (("pokracuj", {}), ("vyrad", {"hz": 145_500_000}), ("poslech", {"hz": 94_600_000, "druh": "WFM"}),
                    ("dab_spust", {"blok": "12D"})):
        assert (await _povel(ws, zaznam, akce, **p))["success"]
    assert not (await _povel(ws, zaznam, "poslech", hz=94_600_000))["success"]
    assert not (await _povel(ws, zaznam, "dab_spust", blok="99X"))["success"]
    await _az(lambda: len(krabicka.prijato) == 4)
    assert krabicka.prijato == [
        {"t": "povel", "akce": "skenuj"},
        {"t": "povel", "akce": "vyrad", "hz": 145_500_000},
        {"t": "povel", "akce": "poslech", "hz": 94_600_000, "druh": "wfm"},
        {"t": "povel", "akce": "dab_spust", "blok": "12D"},
    ]


async def test_zamek(hass: HomeAssistant, krabicka, zaznam, hass_ws_client) -> None:
    await krabicka.zmen(elcatu=1)
    await _az(lambda: zaznam.runtime_data.elcatu == 1)
    r = await _povel(await hass_ws_client(hass), zaznam, "zastav")
    assert r["error"]["code"] == "zamek_elcat"
    assert krabicka.prijato == []


async def test_stranka(hass: HomeAssistant, krabicka, zaznam, hass_ws_client) -> None:
    ws = await hass_ws_client(hass)
    await ws.send_json_auto_id({"type": "elcat/radio", "entry_id": zaznam.entry_id})
    assert (await ws.receive_json())["success"]
    assert (await ws.receive_json())["event"]["cinnost"] == "skenuje"
    await krabicka.zmen(hz=127_000_000, druh="am")
    await krabicka.posli(t="zprava", cas=1798848000, hz=1, druh="POCSAG1200", komu="123", text="ahoj")
    async with asyncio.timeout(5):
        while not (s := (await ws.receive_json())["event"])["zpravy"]:
            pass
    assert (s["hz"], s["druh"], s["kanalu"], s["ma_sken"]) == (127_000_000, "AM", 12, True)
    assert (s["slyseno"][0]["hz"], s["slyseno"][0]["am"]) == (127_000_000, True)
    assert (s["zpravy"][0]["text"], s["zpravy"][0]["cas"]) == ("ahoj", "2027-01-02T00:00:00+00:00")


async def test_navrat_spojeni(hass: HomeAssistant, krabicka, zaznam) -> None:
    await krabicka.odpoj()
    await _az(lambda: _stav(hass, zaznam, "sensor", "cinnost").state == "unavailable")
    await _az(lambda: _stav(hass, zaznam, "sensor", "cinnost").state == "skenuje")
    assert krabicka.prihlaseni == 2


async def test_zvuk(hass: HomeAssistant, krabicka, zaznam, hass_client) -> None:
    assert await async_setup_component(hass, "media_source", {})
    r = await (await hass_client()).get(f"/api/elcat/proud/{zaznam.entry_id}/radio.wav")
    await _az(lambda: {"t": "zvuk", "chci": True} in krabicka.prijato)
    pcm = struct.pack("<2400h", *([8000] * 2400))
    for _ in range(5):
        await krabicka.zvuk(pcm, 24_000)
    async with asyncio.timeout(5):
        while struct.pack("<h", 8000) * 50 not in await r.content.readexactly(7680):
            pass
    r.close()
    await _az(lambda: {"t": "zvuk", "chci": False} in krabicka.prijato)


def test_proud() -> None:
    p = Proud(48_000, 2)
    assert p.vydej() == bytes(7680)
    p.dej(Kus(struct.pack("<2400h", *([1000] * 2400)), 24_000, 1))    # 0,1 s: nejdřív se čeká na zásobu
    assert not any(p.vydej())
    vydano = b"".join(p.vydej() for _ in range(20))
    assert vydano.count(struct.pack("<hh", 1000, 1000)) == 4800    # nic se neztratilo ani nepřibylo


def test_adpcm() -> None:
    # Stereo: levý kanál stoupá, pravý klesá; hlavička = počet, počáteční hodnoty a indexy.
    d = struct.pack("<I", 4) + struct.pack("<hBB", 0, 40, 0) * 2 + bytes([0xF7] * 4)
    v = struct.unpack("<8h", rozbal_adpcm(d, 2))
    assert list(v[0::2]) == sorted(v[0::2]) and v[0] > 0
    assert list(v[1::2]) == [-x for x in v[0::2]]
    assert rozbal_adpcm(d[:-1], 2) == b""
