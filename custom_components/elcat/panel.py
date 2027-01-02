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
from .const import CONF_DRUH, DOMAIN, MODY, PANEL_CESTA, PANEL_PRVEK, PANEL_URL, STANICE
from .coordinator import ElcatKoordinator
from .ma import async_zaklad
from .radio import RadioZamceno
from .skener import POSLECH, POVELY, SkenerKoordinator


async def async_pridej_panel(hass: HomeAssistant) -> None:
    """Panel je jeden pro všechny stanice; druhá stanice ho nepřidává znovu."""
    data = hass.data.setdefault(DOMAIN, {})
    if not data.get("panel_soubor"):
        soubor = Path(__file__).parent / "www" / "elcat-panel.js"
        await hass.http.async_register_static_paths(
            [StaticPathConfig(PANEL_URL, str(soubor), cache_headers=False)]
        )
        for povel in (ws_stanice, ws_radio, ws_povel, ws_skener_povel, ws_ma):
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


def _koordinator[K: ElcatKoordinator | SkenerKoordinator](
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any], druh: type[K]
) -> K | None:
    entry = hass.config_entries.async_get_entry(msg["entry_id"])
    if entry is None or entry.domain != DOMAIN or entry.state is not ConfigEntryState.LOADED or (
        not isinstance(entry.runtime_data, druh)
    ):
        connection.send_error(msg["id"], "nedostupna", "Zařízení ELCAT není připojené")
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
                {"entry_id": e.entry_id, "nazev": e.title, "pripojena": e.state is ConfigEntryState.LOADED,
                 "druh": e.data.get(CONF_DRUH, STANICE)}
                for e in hass.config_entries.async_entries(DOMAIN)
                if e.disabled_by is None
            ],
            "mody": MODY,
            "poslech": POSLECH,
        },
    )


@websocket_api.websocket_command({vol.Required("type"): "elcat/radio", vol.Required("entry_id"): str})
@callback
def ws_radio(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Odběr stavu rádia nebo skeneru."""
    if (k := _koordinator(hass, connection, msg, ElcatKoordinator | SkenerKoordinator)) is None:
        return

    @callback
    def posli(stav: dict[str, Any]) -> None:
        connection.send_message(websocket_api.event_message(msg["id"], stav))

    connection.send_result(msg["id"])
    connection.subscriptions[msg["id"]] = (k if isinstance(k, SkenerKoordinator) else k.radio).odebirej(posli)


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
    if (k := _koordinator(hass, connection, msg, ElcatKoordinator)) is None:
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


@websocket_api.websocket_command(
    {
        vol.Required("type"): "elcat/skener/povel",
        vol.Required("entry_id"): str,
        vol.Required("akce"): vol.In([*POVELY, "dab_nalad"]),
        vol.Optional("hz"): vol.All(vol.Coerce(float), vol.Range(min=100_000, max=6_000_000_000)),
        vol.Optional("druh"): vol.In(POSLECH),
        vol.Optional("blok"): vol.Match(r"^(1[0-3]|[5-9])[A-F]$"),
        vol.Optional("sid"): vol.All(str, vol.Length(min=1, max=16)),
        vol.Optional("zapnuto"): bool,
        vol.Optional("pasma"): vol.All([vol.All(str, vol.Length(min=1, max=200))], vol.Length(max=100)),
        vol.Optional("od"): vol.All(vol.Coerce(float), vol.Range(min=100_000, max=6_000_000_000)),
        vol.Optional("do"): vol.All(vol.Coerce(float), vol.Range(min=100_000, max=6_000_000_000)),
        vol.Optional("hledat"): bool,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_skener_povel(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Skenování, ruční poslech a DAB+."""
    if (k := _koordinator(hass, connection, msg, SkenerKoordinator)) is None:
        return
    akce = msg["akce"]
    potreba = {"poslech": ("hz", "druh"), "dab_spust": ("blok",), "dab_stanice": ("sid",),
               "dab_nalad": ("blok", "sid"), "vstup": ("zapnuto",), "vrat": ("hz",), "sken_vyber": ("pasma", "hledat")}.get(akce, ())
    if any(p not in msg for p in potreba):
        connection.send_error(msg["id"], websocket_api.ERR_INVALID_FORMAT, "Neúplný povel")
        return
    # „vyrad“ bere kmitočet kanálu, který právě hraje; vlastní rozsah skenu je navíc k pásmům.
    navic = {"vyrad": ("hz",), "sken_vyber": ("od", "do")}.get(akce, ())
    udaje = {p: msg[p] for p in (*potreba, *navic) if p in msg}
    try:
        if akce == "dab_nalad":
            k.nalad_dab(**udaje)
        else:
            await k.povel(akce, **udaje)
    except RadioZamceno as err:
        connection.send_error(msg["id"], f"zamek_{err.duvod}", err.duvod)
    else:
        connection.send_result(msg["id"])


@websocket_api.websocket_command(
    {vol.Required("type"): "elcat/ma", vol.Required("entry_id"): str, vol.Optional("novy_klic", default=False): bool}
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_ma(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Začátek trvalých adres pro Music Assistant; na přání s novým klíčem (staré adresy tím přestanou platit)."""
    if _koordinator(hass, connection, msg, ElcatKoordinator | SkenerKoordinator) is None:
        return
    connection.send_result(msg["id"], await async_zaklad(hass, msg["entry_id"], msg["novy_klic"]))
