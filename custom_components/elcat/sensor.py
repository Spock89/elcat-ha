"""Senzory ELCAT: dekodéry, poslední SSTV a APRS."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import EntityCategory, UnitOfElectricPotential, UnitOfFrequency, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .coordinator import ElcatConfigEntry, ElcatData, ElcatKoordinator
from .entity import ElcatEntita, SkenerEntita
from .radio import kmitocet, pripojene
from .skener import STAVY, SkenerKoordinator

STAVY_DEKODERU = ["posloucha", "spi", "vypnuto"]


def _stav_dekoderu(d: dict[str, Any] | None) -> str | None:
    if d is None:
        return None
    if not d.get("zapnuto"):
        return "vypnuto"
    return "posloucha" if d.get("posloucha") else "spi"


def _atributy_dekoderu(d: dict[str, Any] | None) -> dict[str, Any]:
    if not d:
        return {}
    return {"kanal": d.get("kanal"), "kmitocet_hz": d.get("kmitocetHz"), "pravidla": d.get("pravidla")}


def _cas(text: str | None) -> datetime | None:
    return dt_util.parse_datetime(text) if text else None


def _mhz(hz: int | None) -> float | None:
    return None if hz is None else hz / 1_000_000


@dataclass(frozen=True, kw_only=True)
class ElcatSenzorPopis(SensorEntityDescription):
    """Popis senzoru: odkud hodnota a atributy."""

    hodnota: Callable[[ElcatData], Any]
    atributy: Callable[[ElcatData], dict[str, Any]] = lambda _: {}


SENZORY: tuple[ElcatSenzorPopis, ...] = (
    ElcatSenzorPopis(
        key="kmitocet",
        device_class=SensorDeviceClass.FREQUENCY,
        native_unit_of_measurement=UnitOfFrequency.MEGAHERTZ,
        suggested_display_precision=6,
        hodnota=lambda d: _mhz(kmitocet(d.stav)),
        atributy=lambda d: {"vfo": d.stav.get("vfo"), "druhy_vfo": _mhz(kmitocet(d.stav, druhy=True))},
    ),
    ElcatSenzorPopis(
        key="mod",
        hodnota=lambda d: d.stav.get("mod") if pripojene(d.stav) else None,
    ),
    ElcatSenzorPopis(
        key="napajeni",
        device_class=SensorDeviceClass.VOLTAGE,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        hodnota=lambda d: d.stav.get("napeti") if pripojene(d.stav) else None,
    ),
    ElcatSenzorPopis(
        key="dekoder_sstv",
        device_class=SensorDeviceClass.ENUM,
        options=STAVY_DEKODERU,
        hodnota=lambda d: _stav_dekoderu(d.dekodery.get("sstv")),
        atributy=lambda d: _atributy_dekoderu(d.dekodery.get("sstv")),
    ),
    ElcatSenzorPopis(
        key="dekoder_aprs",
        device_class=SensorDeviceClass.ENUM,
        options=STAVY_DEKODERU,
        hodnota=lambda d: _stav_dekoderu(d.dekodery.get("aprs")),
        atributy=lambda d: _atributy_dekoderu(d.dekodery.get("aprs")),
    ),
    ElcatSenzorPopis(
        key="posledni_sstv",
        device_class=SensorDeviceClass.TIMESTAMP,
        hodnota=lambda d: _cas((d.dekodery.get("posledniSSTV") or {}).get("cas")),
        atributy=lambda d: {
            k: (d.dekodery.get("posledniSSTV") or {}).get(z)
            for k, z in (("mod", "mod"), ("znacka", "znacka"), ("kmitocet_hz", "kmitocetHz"), ("hotovo", "hotovo"))
        },
    ),
    ElcatSenzorPopis(
        key="posledni_aprs",
        hodnota=lambda d: (d.dekodery.get("posledniAPRS") or {}).get("od"),
        atributy=lambda d: {
            "paket": (d.dekodery.get("posledniAPRS") or {}).get("info"),
            "cas": (d.dekodery.get("posledniAPRS") or {}).get("cas"),
        },
    ),
    ElcatSenzorPopis(
        key="sstv_dnes",
        # O půlnoci klesne na 0 — TOTAL_INCREASING to bere jako nový začátek.
        state_class=SensorStateClass.TOTAL_INCREASING,
        hodnota=lambda d: d.dekodery.get("sstvDnes"),
    ),
    ElcatSenzorPopis(
        key="teplota_pi",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        hodnota=lambda d: d.dekodery.get("teplota"),
    ),
    ElcatSenzorPopis(
        key="vypadky_zvuku",
        state_class=SensorStateClass.TOTAL_INCREASING,
        entity_category=EntityCategory.DIAGNOSTIC,
        hodnota=lambda d: (d.dekodery.get("zvuk") or {}).get("preteceni"),
        atributy=lambda d: {
            "zahozeno": (d.dekodery.get("zvuk") or {}).get("zahozeno"),
            "dekodery_vynechaly": (d.dekodery.get("zvuk") or {}).get("dekoderyVynechaly"),
            "chyba": (d.dekodery.get("zvuk") or {}).get("chyba") or None,
        },
    ),
    ElcatSenzorPopis(
        key="aprs_stanic",
        state_class=SensorStateClass.MEASUREMENT,
        hodnota=lambda d: len(d.aprs.get("stanice", [])),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: ElcatConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    if isinstance(entry.runtime_data, SkenerKoordinator):
        async_add_entities([SkenerCinnost(entry.runtime_data), SkenerTeplota(entry.runtime_data)])
        return
    async_add_entities(ElcatSenzor(entry.runtime_data, popis) for popis in SENZORY)


class ElcatSenzor(ElcatEntita, SensorEntity):
    """Senzor stanice ELCAT."""

    entity_description: ElcatSenzorPopis

    def __init__(self, koordinator: ElcatKoordinator, popis: ElcatSenzorPopis) -> None:
        super().__init__(koordinator, popis.key)
        self.entity_description = popis

    @property
    def native_value(self) -> Any:
        return self.entity_description.hodnota(self.coordinator.data)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return self.entity_description.atributy(self.coordinator.data)


class SkenerCinnost(SkenerEntita, SensorEntity):
    """Co skener dělá. Kmitočet tu schválně není: ve skenu by plnil historii."""

    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = STAVY

    def __init__(self, koordinator: SkenerKoordinator) -> None:
        super().__init__(koordinator, "cinnost")

    @property
    def native_value(self) -> str | None:
        return self.coordinator.cinnost


class SkenerTeplota(SkenerEntita, SensorEntity):
    """Teplota Pi krabičky."""

    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_suggested_display_precision = 0

    def __init__(self, koordinator: SkenerKoordinator) -> None:
        super().__init__(koordinator, "teplota_pi")

    @property
    def native_value(self) -> float | None:
        return self.coordinator.stav.get("teplota")
