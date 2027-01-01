"""Generátor karet na dashboard (YAML ke zkopírování).

Entity se hledají v registru podle jedinečného ID, takže karta sedí
i po přejmenování entit.
"""

from __future__ import annotations

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from .const import ZDROJ_APRS


def _entity(hass: HomeAssistant, entry_id: str) -> dict[str, str]:
    """klíč entity (konec unique_id) → entity_id"""
    out: dict[str, str] = {}
    for e in er.async_entries_for_config_entry(er.async_get(hass), entry_id):
        if e.unique_id.startswith(entry_id + "_"):
            out[e.unique_id[len(entry_id) + 1:]] = e.entity_id
    return out


def _odsad(text: str, mezer: int) -> str:
    return "\n".join((" " * mezer + r) if r else r for r in text.splitlines())


def karta_elcat(hodin: int, entry_id: str | None = None) -> str:
    """Karta ELCAT; s entry_id ukazuje právě tuhle stanici (důležité u víc stanic)."""
    entry = f"entry: {entry_id}\n" if entry_id else ""
    return f"type: custom:elcat-card\n{entry}zobrazit: oba\nhodin: {hodin}\nobrazku: 12\nvyska: 380\n"


def karta_mapa(hodin: int) -> str:
    return (
        "type: map\n"
        f"hours_to_show: {hodin}\n"
        "geo_location_sources:\n"
        f"  - {ZDROJ_APRS}\n"
        "entities:\n"
        "  - zone.home\n"
    )


def karta_stav(e: dict[str, str]) -> str:
    radky = ["type: entities", "title: Stanice ELCAT", "entities:"]
    for k in ("radio", "elcat", "kmitocet", "mod", "napajeni", "vysila", "poslech", "dekoder_sstv", "sstv_kmitocty", "dekoder_aprs", "aprs_kmitocty",
              "posledni_sstv", "sstv_dnes", "posledni_aprs", "aprs_stanic", "teplota_pi", "vypadky_zvuku"):
        if k in e:
            radky.append(f"  - {e[k]}")
    return "\n".join(radky) + "\n"


def karta_obrazek(e: dict[str, str]) -> str:
    if "sstv_obrazek" not in e:
        return ""
    return f"type: picture-entity\nentity: {e['sstv_obrazek']}\nshow_state: false\nshow_name: true\n"


def vytvor(hass: HomeAssistant, entry_id: str, podoba: str, hodin: int) -> str:
    """podoba: karta (jen karta ELCAT) | stranka (celý pohled se sekcemi)."""
    elcat = karta_elcat(hodin, entry_id)
    if podoba == "karta":
        return elcat
    e = _entity(hass, entry_id)
    karty = [elcat, karta_mapa(hodin), karta_obrazek(e), karta_stav(e)]
    sekce = []
    for k in karty:
        if not k:
            continue
        sekce.append("  - type: grid\n    cards:\n" + _odsad("- " + _odsad(k, 2).lstrip(), 6))
    return "title: ELCAT\npath: elcat\ntype: sections\nmax_columns: 3\nsections:\n" + "\n".join(sekce) + "\n"
