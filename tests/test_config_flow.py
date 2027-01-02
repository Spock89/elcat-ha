"""Přidání stanice."""

from __future__ import annotations

from homeassistant import config_entries
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_PORT
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

from custom_components.elcat.const import CONF_HODIN, CONF_NA_MAPE, DOMAIN

from .conftest import HESLO, ZAKLAD

VSTUP = {CONF_HOST: " stanice.test ", CONF_PORT: 8073, CONF_PASSWORD: HESLO}


async def test_pridani(hass: HomeAssistant, stanice) -> None:
    r = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    assert r["type"] is FlowResultType.MENU
    r = await hass.config_entries.flow.async_configure(r["flow_id"], {"next_step_id": "stanice"})
    assert r["type"] is FlowResultType.FORM
    r = await hass.config_entries.flow.async_configure(r["flow_id"], VSTUP)
    assert r["type"] is FlowResultType.CREATE_ENTRY
    assert r["data"][CONF_HOST] == "stanice.test"
    hlavicky = stanice.mock_calls[0][3]
    assert hlavicky["Authorization"] == f"Bearer {HESLO}"


async def test_spatne_heslo(hass: HomeAssistant, aioclient_mock) -> None:
    aioclient_mock.get(f"{ZAKLAD}/api/dekodery", status=401)
    r = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    assert r["type"] is FlowResultType.MENU
    r = await hass.config_entries.flow.async_configure(r["flow_id"], {"next_step_id": "stanice"})
    r = await hass.config_entries.flow.async_configure(r["flow_id"], VSTUP)
    assert r["type"] is FlowResultType.FORM
    assert r["errors"] == {"base": "invalid_auth"}


async def test_nedostupna(hass: HomeAssistant, aioclient_mock) -> None:
    aioclient_mock.get(f"{ZAKLAD}/api/dekodery", exc=TimeoutError)
    r = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    assert r["type"] is FlowResultType.MENU
    r = await hass.config_entries.flow.async_configure(r["flow_id"], {"next_step_id": "stanice"})
    r = await hass.config_entries.flow.async_configure(r["flow_id"], VSTUP)
    assert r["errors"] == {"base": "cannot_connect"}


async def test_uz_pridana(hass: HomeAssistant, stanice, entry) -> None:
    entry.add_to_hass(hass)
    r = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    assert r["type"] is FlowResultType.MENU
    r = await hass.config_entries.flow.async_configure(r["flow_id"], {"next_step_id": "stanice"})
    r = await hass.config_entries.flow.async_configure(r["flow_id"], VSTUP)
    assert r["type"] is FlowResultType.ABORT
    assert r["reason"] == "already_configured"


async def test_volby(hass: HomeAssistant, stanice, entry) -> None:
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    r = await hass.config_entries.options.async_init(entry.entry_id)
    assert r["type"] is FlowResultType.MENU
    r = await hass.config_entries.options.async_configure(r["flow_id"], {"next_step_id": "mapa"})
    r = await hass.config_entries.options.async_configure(r["flow_id"], {CONF_NA_MAPE: False, CONF_HODIN: 6})
    assert r["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.options == {CONF_NA_MAPE: False, CONF_HODIN: 6}
    assert hass.states.async_entity_ids("geo_location") == []
