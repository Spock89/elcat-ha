"""Zprávy: odolnost odesílání (chyby příjemců, opakování), skoro hotové SSTV, priorita fronty, zkušební zpráva."""

from __future__ import annotations

from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError

from pytest_homeassistant_custom_component.common import async_mock_service

from custom_components.elcat.zpravy import MAX_FRONTA, Zprava, je_hotovy

from .conftest import DEKODERY, ZAKLAD
from .test_zpravy2 import NOVY, _krok, _odpovedi, _telegram


async def _start(hass, aioclient_mock, entry, options):
    entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(entry, options=options)
    _odpovedi(aioclient_mock)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry.runtime_data


def test_skoro_hotovy_obrazek() -> None:
    assert je_hotovy({"hotovo": True})
    assert je_hotovy({"hotovo": False, "radku": 240, "vyska": 256})       # chybí pár řádků na konci
    assert not je_hotovy({"hotovo": False, "radku": 120, "vyska": 256})


async def test_prerusene_ale_skoro_cele_sstv_se_posle(hass: HomeAssistant, aioclient_mock, entry) -> None:
    text = async_mock_service(hass, "notify", "send_message")
    hass.states.async_set("notify.nekdo", "unknown")
    await _start(hass, aioclient_mock, entry, {"prijemci": ["notify.nekdo"], "druhy": ["sstv"]})
    skoro = {**NOVY, "posledniSSTV": {**NOVY["posledniSSTV"], "hotovo": False, "radku": 250, "vyska": 256}}
    _odpovedi(aioclient_mock, dekodery=skoro)
    await _krok(hass)
    assert len(text) == 1
    assert "nedokončený" not in text[0].data["message"]


async def test_nepovedene_odeslani_zustane_ve_fronte(hass: HomeAssistant, aioclient_mock, entry) -> None:
    hass.states.async_set("notify.nekdo", "unknown")
    volani = []

    async def rozbite(call: ServiceCall) -> None:
        volani.append(call)
        raise HomeAssistantError("notify ještě není připravené")

    hass.services.async_register("notify", "send_message", rozbite)
    k = await _start(hass, aioclient_mock, entry, {"prijemci": ["notify.nekdo"], "druhy": ["stanice"]})
    await k.posilac.pridej(Zprava("stanice", "test"))
    assert len(volani) == 1
    assert len(k.posilac.fronta) == 1 and k.posilac.fronta[0].pokusu == 1
    assert "notify ještě není připravené" in k.posilac.posledni_chyba["chyba"]

    hass.services.async_remove("notify", "send_message")
    ok = async_mock_service(hass, "notify", "send_message")
    await k.posilac.async_odesli_frontu()
    assert len(ok) == 1 and k.posilac.fronta == []


async def test_telegram_bez_obrazku_posle_aspon_text(hass: HomeAssistant, aioclient_mock, entry) -> None:
    tg = _telegram(hass)

    async def foto(call: ServiceCall) -> None:
        raise HomeAssistantError("File path has not been configured in allowlist_external_dirs.")

    hass.services.async_register("telegram_bot", "send_photo", foto)
    zpravy = async_mock_service(hass, "telegram_bot", "send_message")
    await _start(hass, aioclient_mock, entry, {"prijemci": [tg], "druhy": ["sstv"]})
    _odpovedi(aioclient_mock, dekodery=NOVY)
    await _krok(hass)
    assert len(zpravy) == 1 and "SSTV" in zpravy[0].data["message"]


async def test_plna_fronta_zahodi_nejdriv_mene_dulezite(hass: HomeAssistant, aioclient_mock, entry) -> None:
    hass.states.async_set("notify.nekdo", "unknown")
    k = await _start(hass, aioclient_mock, entry,
                     {"prijemci": ["notify.nekdo"], "druhy": ["aprs_zprava", "aprs_okruh"], "ticho": True,
                      "ticho_od": "00:00:00", "ticho_do": "23:59:59"})
    await k.posilac.pridej(Zprava("aprs_zprava", "pro mě"))
    for i in range(MAX_FRONTA):
        await k.posilac.pridej(Zprava("aprs_okruh", f"okruh {i}"))
    assert len(k.posilac.fronta) == MAX_FRONTA
    assert any(z.text == "pro mě" for z in k.posilac.fronta)


async def test_zkusebni_zprava(hass: HomeAssistant, aioclient_mock, entry) -> None:
    text = async_mock_service(hass, "notify", "send_message")
    hass.states.async_set("notify.nekdo", "unknown")
    await _start(hass, aioclient_mock, entry, {"prijemci": ["notify.nekdo"], "druhy": []})
    aioclient_mock.get(f"{ZAKLAD}/sstv/{DEKODERY['posledniSSTV']['soubor']}", content=b"\x89PNG")
    odpoved = await hass.services.async_call("elcat", "zkusebni_zprava", {}, blocking=True, return_response=True)
    assert odpoved["odeslano"] is True
    assert len(text) == 1 and "Zkouška" in text[0].data["message"]


async def test_telegram_starsi_ha_s_target(hass: HomeAssistant, aioclient_mock, entry) -> None:
    """Starší HA nezná entity_id u telegram_bot → použije se config_entry_id + chat_id/target."""
    import voluptuous as vol

    tg = _telegram(hass)
    prijato = []

    async def stara(call: ServiceCall) -> None:
        if "entity_id" in call.data or "chat_id" in call.data:
            raise vol.Invalid("extra keys not allowed")
        prijato.append(call)

    hass.services.async_register("telegram_bot", "send_photo", stara)
    await _start(hass, aioclient_mock, entry, {"prijemci": [tg], "druhy": ["sstv"]})
    _odpovedi(aioclient_mock, dekodery=NOVY)
    await _krok(hass)
    assert len(prijato) == 1 and prijato[0].data["target"] == [12345]
