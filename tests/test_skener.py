"""Skener: přihlášení, stav, povely, zámek a zvuk."""

from __future__ import annotations

import asyncio
import random
from datetime import timedelta
import struct

import pytest

from homeassistant import config_entries
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_PORT
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util

from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_time_changed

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


async def test_dab_jednim_klepnutim(hass: HomeAssistant, krabicka, zaznam, hass_ws_client) -> None:
    """Stanice z multiplexu, který zrovna neběží: integrace ho spustí a stanici zvolí sama."""
    ws = await hass_ws_client(hass)
    assert (await _povel(ws, zaznam, "dab_nalad", blok="12C", sid="2301"))["success"]
    await _az(lambda: {"t": "povel", "akce": "dab_spust", "blok": "12C"} in krabicka.prijato)
    await krabicka.zmen(cinnost="posloucha", dab={"blok": "12C", "nazev": "ČRo", "stanice": [{"sid": "2301", "nazev": "Vltava"}]})
    await _az(lambda: {"t": "povel", "akce": "dab_stanice", "sid": "2301"} in krabicka.prijato)
    assert zaznam.runtime_data._pro_stranku()["dab_znam"] == {"12C": [{"sid": "2301", "nazev": "Vltava"}]}
    await krabicka.zmen(elcatu=1)
    await _az(lambda: zaznam.runtime_data.elcatu == 1)
    assert (await _povel(ws, zaznam, "dab_nalad", blok="12C", sid="2301"))["error"]["code"] == "zamek_elcat"


async def test_sken_do_radia(hass: HomeAssistant, krabicka, zaznam, hass_ws_client) -> None:
    """Krabička hlásí, co sken na druhém přijímači pustil do hrajícího rádia."""
    k = zaznam.runtime_data
    assert k._pro_stranku()["vstup"] is None    # dnešní krabička to neumí a stránka volbu neukáže
    ws = await hass_ws_client(hass)
    assert (await _povel(ws, zaznam, "vstup", zapnuto=True))["success"]
    await _az(lambda: {"t": "povel", "akce": "vstup", "zapnuto": True} in krabicka.prijato)
    await krabicka.zmen(cinnost="posloucha", hz=94_600_000, druh="wfm", vstup={"zapnuto": True, "hz": 145_500_000, "druh": "fm"})
    await _az(lambda: (k._pro_stranku()["vstup"] or {}).get("hz") == 145_500_000)
    s = k._pro_stranku()
    assert s["hz"] == 94_600_000 and s["slyseno"][0]["hz"] == 145_500_000


async def test_vyber_skenu(hass: HomeAssistant, krabicka, zaznam, hass_ws_client) -> None:
    """Pásma z krabičky dostane stránka a vybraný sken jde krabičce i s vlastním rozsahem."""
    k = zaznam.runtime_data
    assert k._pro_stranku()["sken"] is None    # krabička do 0.4.5 pásma neposílá
    pasma = {"pasma": [{"id": "v:2 m", "nazev": "2 m", "useky": [[144e6, 146e6]], "kanalu": 3}], "vyber": None, "vyrazene": [145.5e6]}
    await krabicka.posli(t="pasma", **pasma)
    await _az(lambda: k._pro_stranku()["sken"] == pasma)
    ws = await hass_ws_client(hass)
    assert (await _povel(ws, zaznam, "sken_vyber", pasma=["v:2 m"], hledat=False))["success"]
    assert (await _povel(ws, zaznam, "sken_vyber", pasma=[], od=438e6, do=440e6, hledat=True))["success"]
    assert (await _povel(ws, zaznam, "vrat", hz=145.5e6))["success"]
    assert not (await _povel(ws, zaznam, "sken_vyber", hledat=True))["success"]
    await _az(lambda: len(krabicka.prijato) == 3)
    assert krabicka.prijato == [
        {"t": "povel", "akce": "skenuj", "pasma": ["v:2 m"], "hledat": False},
        {"t": "povel", "akce": "skenuj", "pasma": [], "od": 438e6, "do": 440e6, "hledat": True},
        {"t": "povel", "akce": "vrat", "hz": 145.5e6},
    ]
    await krabicka.posli(t="nelze", duvod="vyber")
    await _az(lambda: k._pro_stranku()["nelze"] == {"cislo": 1, "duvod": "vyber"})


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


async def test_stranka_v_klidu(hass: HomeAssistant, krabicka, zaznam, hass_ws_client) -> None:
    """I když se u krabičky nic neděje, stránka dostává stav dál — jinak by ji brala za odpojenou."""
    ws = await hass_ws_client(hass)
    await ws.send_json_auto_id({"type": "elcat/radio", "entry_id": zaznam.entry_id})
    assert (await ws.receive_json())["success"]
    await ws.receive_json()
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=3))
    async with asyncio.timeout(2):
        assert (await ws.receive_json())["event"]["cinnost"] == "skenuje"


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
    """Nejdřív ticho tempem hraní, pak náskok skutečného zvuku naráz, pak zvuk, jak přichází."""
    p = Proud(48_000, 2, 1.0)
    assert p.vydej(0.0) == bytes(7680)
    kus = Kus(struct.pack("<2400h", *([1000] * 2400)), 24_000, 1)    # 0,1 s
    for _ in range(9):
        p.dej(kus)
    assert not any(p.vydej(0.04))    # 0,9 s ještě nestačí
    p.dej(kus)
    vydano = p.vydej(0.08)
    assert vydano.count(struct.pack("<hh", 1000, 1000)) == 48_000 and len(vydano) == 192_000 + 7680    # krok ticha a celý náskok
    assert p.vydej(0.12) == b""      # zdroj mlčí krátce: přehrávač má z čeho hrát
    p.dej(kus)
    assert len(p.vydej(0.16)) == 19_200


def test_proud_po_davkach() -> None:
    """DAB+: dávky po 2,4 s, nepravidelně. Po náskoku už nejde žádné ticho a přehrávači zásoba nedojde."""
    nahoda = random.Random(1)
    p = Proud(48_000, 2, 6.0)
    davka = Kus(bytes([1, 0] * 230_400), 48_000, 2)    # 2,4 s
    prijde = {max(0, round((i * 2.4 + nahoda.uniform(-0.8, 0.8)) / 0.04)) for i in range(120)}
    ticho_po_startu, hraje = 0.0, False
    nejmin = 99.0
    for krok in range(7000):
        if krok in prijde:
            p.dej(davka)
        pred = p.ticha_s
        p.vydej(krok * 0.04)
        if hraje:
            ticho_po_startu += p.ticha_s - pred
            nejmin = min(nejmin, p._napred_s)
        hraje = hraje or not p._nabira
    assert ticho_po_startu == 0 and p.der == 0
    assert nejmin > 1.5    # tolik má přehrávač v nejhorší chvíli navíc


def test_proud_pri_zdrzeni() -> None:
    """Přehrávač odebírá po dávkách a zápis přitom stojí: nic se nesmí ztratit."""
    p = Proud(48_000, 2, 6.0)
    kus = Kus(bytes([1, 0] * 19_200), 48_000, 2)    # 0,2 s
    t = posledni = dodano = poslano = 0.0
    while t < 300:
        while dodano <= t:
            p.dej(kus)
            dodano += 0.2
        poslano += len(p.vydej(t)) / 192_000
        if t - posledni >= 4:
            t = posledni = t + 2.7
        else:
            t += 0.04
    assert p.zahozeno_s == 0 and p.der == 0
    assert abs(poslano - p.ticha_s - dodano) < 0.3


def test_proud_pri_mlceni() -> None:
    """Zdroj zmlkne (sken mezi hovory): ticho drží přehrávači čtvrtinu náskoku, spojení nevyhladoví."""
    p = Proud(48_000, 2, 2.0)
    p.dej(Kus(bytes([1, 0] * 192_000), 48_000, 2))    # 2 s
    assert len(p.vydej(0.0)) == 384_000 + 7680
    celkem = sum(len(p.vydej(0.04 * i)) for i in range(1, 251)) / 192_000    # 10 s mlčení
    assert 8.4 < celkem < 8.6 and p.der == 1


def test_proud_po_hledani_stanic() -> None:
    """Po minutách ticha (hledání DAB+) se náskok nabere znovu celý a zvuk pak jde bez děr."""
    nahoda = random.Random(1)
    p = Proud(48_000, 2, 6.0)
    davka = Kus(bytes([1, 0] * 230_400), 48_000, 2)    # 2,4 s
    casy = [i * 2.4 + nahoda.uniform(0, 1) for i in range(9)] + [262 + i * 2.4 + nahoda.uniform(0, 1) for i in range(60)]
    prijde = {round(c / 0.04) for c in casy}
    ticho_ve_zvuku, hraje = 0.0, False
    for krok in range(int(400 / 0.04)):
        if krok in prijde:
            p.dej(davka)
        pred = p.ticha_s
        out = p.vydej(krok * 0.04)
        if krok * 0.04 > 262:
            if hraje:
                ticho_ve_zvuku += p.ticha_s - pred
            hraje = hraje or any(out)
    assert hraje and ticho_ve_zvuku == 0 and p.der == 1 and p.zahozeno_s == 0


def test_adpcm() -> None:
    # Stereo: levý kanál stoupá, pravý klesá; hlavička = počet, počáteční hodnoty a indexy.
    d = struct.pack("<I", 4) + struct.pack("<hBB", 0, 40, 0) * 2 + bytes([0xF7] * 4)
    v = struct.unpack("<8h", rozbal_adpcm(d, 2))
    assert list(v[0::2]) == sorted(v[0::2]) and v[0] > 0
    assert list(v[1::2]) == [-x for x in v[0::2]]
    assert rozbal_adpcm(d[:-1], 2) == b""


async def test_music_assistant(hass: HomeAssistant, krabicka, zaznam, hass_ws_client, hass_client_no_auth) -> None:
    """Trvalá adresa hraje bez přihlášení a stanici sama naladí; s ELCATem jen hraje."""
    ws = await hass_ws_client(hass)
    await ws.send_json_auto_id({"type": "elcat/ma", "entry_id": zaznam.entry_id})
    cesta = (await ws.receive_json())["result"]["cesta"]
    klient = await hass_client_no_auth()
    assert (await klient.get(cesta.replace("/ma/", "/ma/x") + "zive.wav")).status == 404
    assert (await klient.get(cesta + "p_1_fm.wav")).status == 404

    r = await klient.get(cesta + "p_94600000_wfm.wav")
    assert (r.status, r.headers["icy-name"]) == (200, "94.600 MHz WFM")
    await _az(lambda: {"t": "povel", "akce": "poslech", "hz": 94_600_000, "druh": "wfm"} in krabicka.prijato)
    r.close()

    # DAB+: spustit blok, počkat na nabídku stanic, zvolit stanici.
    r = await klient.get(cesta + "dab_12D_232f.wav")
    await _az(lambda: {"t": "povel", "akce": "dab_spust", "blok": "12D"} in krabicka.prijato)
    await krabicka.zmen(cinnost="posloucha", dab={"blok": "12D", "nazev": "ČRo", "hraje": "1", "stanice": [
        {"sid": "1", "nazev": "Radiožurnál"}, {"sid": "232f", "nazev": "Vltava"}]})
    await _az(lambda: {"t": "povel", "akce": "dab_stanice", "sid": "232f"} in krabicka.prijato)
    r.close()
    # Stanice si integrace pamatuje: nabídne je stránce a adresa nese jejich jméno.
    assert {"id": "dab_12D_232f", "nazev": "Vltava · DAB+ 12D"} in zaznam.runtime_data._pro_stranku()["ma"]
    r = await klient.get(cesta + "dab_12D_232f.wav")
    assert r.headers["icy-name"] == "Vltava"
    r.close()

    # S ELCATem se neladí, zvuk ale hraje dál.
    await krabicka.zmen(elcatu=1)
    await _az(lambda: zaznam.runtime_data.elcatu == 1)
    pred = len(krabicka.prijato)
    r = await klient.get(cesta + "p_145500000_fmn.wav")
    assert r.status == 200
    await asyncio.sleep(0.2)
    assert [p for p in krabicka.prijato[pred:] if p["t"] == "povel"] == []
    r.close()

    # Nový klíč staré adresy zruší.
    await ws.send_json_auto_id({"type": "elcat/ma", "entry_id": zaznam.entry_id, "novy_klic": True})
    nova = (await ws.receive_json())["result"]["cesta"]
    assert nova != cesta
    assert (await klient.get(cesta + "zive.wav")).status == 404
    r = await klient.get(nova + "zive.wav")
    assert r.status == 200
    r.close()
