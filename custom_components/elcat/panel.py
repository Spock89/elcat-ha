"""Stránka ELCAT v postranním panelu: registrace a povely z prohlížeče."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import voluptuous as vol

from homeassistant.components import panel_custom, websocket_api
from homeassistant.components.frontend import async_remove_panel
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, callback
from homeassistant.loader import async_get_integration

from .api import ElcatChyba, ElcatOdmitnuto
from .const import DOMAIN, PANEL_CESTA, PANEL_PRVEK, PANEL_URL
from .coordinator import ElcatKoordinator
from .radio import RadioZamceno

MODY = ["LSB", "USB", "CW", "CW-R", "AM", "FM", "FM-N", "DATA-L", "DATA-U", "RTTY"]


async def async_pridej_panel(hass: HomeAssistant) -> None:
    """Panel je jeden pro všechny stanice; druhá stanice ho nepřidává znovu."""
    data = hass.data.setdefault(DOMAIN, {})
    if not data.get("panel_soubor"):
        soubor = Path(__file__).parent / "www" / "elcat-panel.js"
        await hass.http.async_register_static_paths(
            [StaticPathConfig(PANEL_URL, str(soubor), cache_headers=False)]
        )
        for povel in (ws_stanice, ws_radio, ws_povel):
            websocket_api.async_register_command(hass, povel)
        data["panel_soubor"] = True
    if data.get("panel"):
        return
    data["panel"] = True
    verze = (await async_get_integration(hass, DOMAIN)).version
    await panel_custom.async_register_panel(
        hass,
        frontend_url_path=PANEL_CESTA,
        webcomponent_name=PANEL_PRVEK,
        sidebar_title="ELCAT",
        sidebar_icon="mdi:radio-tower",
        module_url=f"{PANEL_URL}?v={verze}",
    )


@callback
def async_odeber_panel(hass: HomeAssistant, krome: str) -> None:
    """Odebere panel, když kromě `krome` není žádná zapnutá stanice."""
    if any(
        e.entry_id != krome and e.disabled_by is None
        for e in hass.config_entries.async_entries(DOMAIN)
    ):
        return
    if hass.data.get(DOMAIN, {}).pop("panel", None):
        async_remove_panel(hass, PANEL_CESTA)


def _koordinator(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> ElcatKoordinator | None:
    entry = hass.config_entries.async_get_entry(msg["entry_id"])
    if entry is None or entry.domain != DOMAIN or entry.state is not ConfigEntryState.LOADED:
        connection.send_error(msg["id"], "nedostupna", "Stanice ELCAT není připojená")
        return None
    return entry.runtime_data


@websocket_api.websocket_command({vol.Required("type"): "elcat/stanice"})
@callback
def ws_stanice(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Seznam stanic pro stránku."""
    connection.send_result(
        msg["id"],
        {
            "stanice": [
                {"entry_id": e.entry_id, "nazev": e.title, "pripojena": e.state is ConfigEntryState.LOADED}
                for e in hass.config_entries.async_entries(DOMAIN)
                if e.disabled_by is None
            ],
            "mody": MODY,
        },
    )


@websocket_api.websocket_command({vol.Required("type"): "elcat/radio", vol.Required("entry_id"): str})
@callback
def ws_radio(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Odběr stavu rádia."""
    if (k := _koordinator(hass, connection, msg)) is None:
        return

    @callback
    def posli(stav: dict[str, Any]) -> None:
        connection.send_message(websocket_api.event_message(msg["id"], stav))

    connection.send_result(msg["id"])
    connection.subscriptions[msg["id"]] = k.radio.odebirej(posli)


@websocket_api.websocket_command(
    {
        vol.Required("type"): "elcat/povel",
        vol.Required("entry_id"): str,
        vol.Exclusive("kmitocet", "povel"): vol.All(int, vol.Range(min=30_001, max=1_999_999_999)),
        vol.Exclusive("mod", "povel"): vol.In(MODY),
        vol.Exclusive("vfo", "povel"): vol.In(["A", "B"]),
        vol.Exclusive("vykon", "povel"): vol.All(vol.Coerce(float), vol.Range(min=0, max=1500)),
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_povel(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Ladění, mód, VFO nebo výkon."""
    if (k := _koordinator(hass, connection, msg)) is None:
        return
    if "kmitocet" in msg:
        povel: dict[str, Any] = {"povel": "kmitocet", "hz": msg["kmitocet"]}
    elif "mod" in msg:
        povel = {"povel": "mod", "mod": msg["mod"]}
    elif "vfo" in msg:
        povel = {"povel": "vfo", "vfo": msg["vfo"]}
    elif "vykon" in msg:
        povel = {"povel": "vykon", "w": msg["vykon"]}
    else:
        connection.send_error(msg["id"], websocket_api.ERR_INVALID_FORMAT, "Chybí povel")
        return
    try:
        await k.radio.povel(povel)
    except RadioZamceno as err:
        connection.send_error(msg["id"], f"zamek_{err.duvod}", err.duvod)
    except ElcatOdmitnuto as err:
        connection.send_error(msg["id"], "odmitnuto", str(err))
    except ElcatChyba:
        connection.send_error(msg["id"], "nedostupna", "Stanice neodpovídá")
    else:
        connection.send_result(msg["id"])
