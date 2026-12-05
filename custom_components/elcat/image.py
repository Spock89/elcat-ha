"""Poslední přijatý SSTV obrázek."""

from __future__ import annotations

from datetime import datetime

from homeassistant.components.image import ImageEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .api import ElcatChyba
from .coordinator import ElcatConfigEntry, ElcatKoordinator
from .entity import ElcatEntita


async def async_setup_entry(
    hass: HomeAssistant, entry: ElcatConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    async_add_entities([ElcatSSTVObrazek(hass, entry.runtime_data)])


class ElcatSSTVObrazek(ElcatEntita, ImageEntity):
    """Poslední SSTV obrázek ze stanice."""

    _attr_content_type = "image/png"

    def __init__(self, hass: HomeAssistant, koordinator: ElcatKoordinator) -> None:
        ElcatEntita.__init__(self, koordinator, "sstv_obrazek")
        ImageEntity.__init__(self, hass)
        self._soubor: str | None = None
        self._nacti_posledni()

    def _nacti_posledni(self) -> None:
        p = self.coordinator.data.dekodery.get("posledniSSTV") or {}
        soubor = p.get("soubor")
        if soubor != self._soubor:
            self._soubor = soubor
            cas: datetime | None = dt_util.parse_datetime(p["cas"]) if p.get("cas") else None
            self._attr_image_last_updated = cas or dt_util.utcnow()
            self._cached_image = None

    @property
    def available(self) -> bool:
        # Bez obrázku není co ukázat.
        return super().available and self._soubor is not None

    @callback
    def _handle_coordinator_update(self) -> None:
        self._nacti_posledni()
        super()._handle_coordinator_update()

    async def async_image(self) -> bytes | None:
        if self._soubor is None:
            return None
        try:
            return await self.coordinator.klient.obrazek(self._soubor)
        except ElcatChyba:
            return None
