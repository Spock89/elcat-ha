"""APRS stanice jako dočasné body na běžné kartě Mapa.

Body nemají jedinečné ID, takže se nezapisují do registru entit — po
restartu HA ani po zmizení stanice po nich nic nezůstane.
Na kartu Mapa se přidají volbou geo_location_sources: elcat_aprs.
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.geo_location import GeolocationEvent
from homeassistant.const import UnitOfLength
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util.location import distance

from .const import CONF_NA_MAPE, VYCHOZI_NA_MAPE, ZDROJ_APRS
from .coordinator import ElcatConfigEntry
from .symboly import url_symbolu


async def async_setup_entry(
    hass: HomeAssistant, entry: ElcatConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    if not entry.options.get(CONF_NA_MAPE, VYCHOZI_NA_MAPE):
        return
    koordinator = entry.runtime_data
    body: dict[str, ElcatAPRSBod] = {}

    @callback
    def srovnej() -> None:
        videne: set[str] = set()
        nove: list[ElcatAPRSBod] = []
        for s in koordinator.data.aprs.get("stanice", []):
            if s.get("lat") is None or s.get("lon") is None:
                continue
            znacka = s["znacka"]
            videne.add(znacka)
            if znacka in body:
                body[znacka].aktualizuj(s)
            else:
                body[znacka] = ElcatAPRSBod(hass, s)
                nove.append(body[znacka])
        if nove:
            async_add_entities(nove)
        for znacka in list(body):
            if znacka not in videne:
                hass.async_create_task(body.pop(znacka).async_remove(force_remove=True))

    srovnej()
    entry.async_on_unload(koordinator.async_add_listener(srovnej))


def popis_stanice(s: dict[str, Any]) -> str:
    """Čitelný popis: komentář, jinak paket (kromě nečitelných dat Mic-E), teplota."""
    t = s.get("komentar") or ""
    paket = s.get("paket") or ""
    if not t and paket[:1] not in ("`", "'", "\x1c", "\x1d"):
        t = paket
    if s.get("teplota") is not None:
        t = f"{t} · {s['teplota']:.1f} °C" if t else f"{s['teplota']:.1f} °C"
    return t


class ElcatAPRSBod(GeolocationEvent):
    """Jedna APRS stanice s polohou."""

    _attr_should_poll = False
    _attr_source = ZDROJ_APRS
    _attr_unit_of_measurement = UnitOfLength.KILOMETERS
    _attr_icon = "mdi:radio-tower"

    def __init__(self, hass: HomeAssistant, s: dict[str, Any]) -> None:
        self._attr_name = s["znacka"]
        self._domov = (hass.config.latitude, hass.config.longitude)
        self._nastav(s)

    def _nastav(self, s: dict[str, Any]) -> None:
        # Stejná ikona jako v ELCAT; karta Mapa ji ukáže místo písmen.
        self._attr_entity_picture = url_symbolu(s.get("symbol"))
        self._attr_latitude = s["lat"]
        self._attr_longitude = s["lon"]
        metru = distance(self._domov[0], self._domov[1], s["lat"], s["lon"])
        self._attr_distance = round(metru / 1000, 1) if metru is not None else None
        self._attr_extra_state_attributes = {
            "komentar": popis_stanice(s),
            "paket": s.get("paket"),
            "naposledy": s.get("naposledy"),
            "pocet": s.get("pocet"),
            "symbol": s.get("symbol"),
        }

    @callback
    def aktualizuj(self, s: dict[str, Any]) -> None:
        self._nastav(s)
        if self.hass is not None:
            self.async_write_ha_state()
