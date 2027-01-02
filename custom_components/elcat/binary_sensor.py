"""Je rádio u stanice připojené, vysílá a ovládá ho ELCAT?"""

from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import ElcatConfigEntry, ElcatKoordinator
from .entity import ElcatEntita, SkenerEntita
from .radio import pocet_elcatu
from .skener import SkenerKoordinator


async def async_setup_entry(
    hass: HomeAssistant, entry: ElcatConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    if isinstance(entry.runtime_data, SkenerKoordinator):
        async_add_entities([SkenerElcat(entry.runtime_data)])
        return
    async_add_entities([ElcatRadio(entry.runtime_data), ElcatVysila(entry.runtime_data), ElcatPripojen(entry.runtime_data)])


class ElcatRadio(ElcatEntita, BinarySensorEntity):
    """Rádio připojené ke stanici (CAT)."""

    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY

    def __init__(self, koordinator: ElcatKoordinator) -> None:
        super().__init__(koordinator, "radio")

    @property
    def is_on(self) -> bool:
        return self.coordinator.data.dekodery.get("stavRadia") == "connected"

    @property
    def extra_state_attributes(self) -> dict[str, str | None]:
        d = self.coordinator.data.dekodery
        return {"radio": d.get("radio"), "stav": d.get("stavRadia")}


class ElcatVysila(ElcatEntita, BinarySensorEntity):
    """Stanice právě vysílá."""

    _attr_device_class = BinarySensorDeviceClass.RUNNING

    def __init__(self, koordinator: ElcatKoordinator) -> None:
        super().__init__(koordinator, "vysila")

    @property
    def is_on(self) -> bool:
        return bool(self.coordinator.data.dekodery.get("vysila"))


class ElcatPripojen(ElcatEntita, BinarySensorEntity):
    """Je ke stanici přihlášený ELCAT? Dokud je, z HA rádio ovládat nejde."""

    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY

    def __init__(self, koordinator: ElcatKoordinator) -> None:
        super().__init__(koordinator, "elcat")

    @property
    def is_on(self) -> bool | None:
        pocet = pocet_elcatu(self.coordinator.data.stav)
        return None if pocet is None else pocet > 0

    @property
    def extra_state_attributes(self) -> dict[str, int | None]:
        return {"pocet": pocet_elcatu(self.coordinator.data.stav)}


class SkenerElcat(SkenerEntita, BinarySensorEntity):
    """Je ke skeneru přihlášený ELCAT?"""

    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY

    def __init__(self, koordinator: SkenerKoordinator) -> None:
        super().__init__(koordinator, "elcat")

    @property
    def is_on(self) -> bool | None:
        pocet = self.coordinator.elcatu
        return None if pocet is None else pocet > 0

    @property
    def extra_state_attributes(self) -> dict[str, int | None]:
        return {"pocet": self.coordinator.elcatu}
