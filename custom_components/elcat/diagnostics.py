"""Diagnostika: stav koordinátoru bez hesla a adresy."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_HOST, CONF_PASSWORD
from homeassistant.core import HomeAssistant

from .coordinator import ElcatConfigEntry
from .skener import SkenerKoordinator

SKRYT = {CONF_HOST, CONF_PASSWORD, "lat", "lon", "stopa"}


async def async_get_config_entry_diagnostics(hass: HomeAssistant, entry: ElcatConfigEntry) -> dict[str, Any]:
    k = entry.runtime_data
    if isinstance(k, SkenerKoordinator):
        return {
            "entry": async_redact_data(dict(entry.data), SKRYT),
            "pripojeno": k.dostupny,
            "elcatu": k.elcatu,
            "dodavka_zvuku": k.zvuk.dodavka,
            "odbery": [o.prehled() for o in k.zvuk.odbery],
            "stav": {x: k.stav[x] for x in k.stav if x not in ("dab", "dabHledani", "rds", "hlaska")},
        }
    return {
        "entry": async_redact_data(dict(entry.data), SKRYT),
        "options": dict(entry.options),
        "dekodery": k.data.dekodery,
        "aprs_stanic": len(k.data.aprs.get("stanice", [])),
        "aprs_ukazka": async_redact_data(k.data.aprs.get("stanice", [])[:3], SKRYT),
        "zpravy": {
            "fronta": len(k.posilac.fronta),
            "posledni_odeslana": k.posilac.posledni_odeslana,
            "posledni_chyba": k.posilac.posledni_chyba,
            "posledni_vynechany_sstv": k.posilac.vynechane,
        },
    }
