"""Rádio jako přehrávač: pustí živý zvuk z rádia na zvoleném reproduktoru.

Sám nehraje — zapíná a vypíná jiný přehrávač v HA (Music Assistant aj.),
který si zvuk bere z adresy živého poslechu.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from homeassistant.components.media_player import (
    ATTR_MEDIA_CONTENT_ID,
    ATTR_MEDIA_CONTENT_TYPE,
    ATTR_MEDIA_VOLUME_LEVEL,
    DOMAIN as MEDIA_PLAYER,
    SERVICE_PLAY_MEDIA,
    MediaPlayerDeviceClass,
    MediaPlayerEntity,
    MediaPlayerEntityFeature,
    MediaPlayerState,
    MediaType,
)
from homeassistant.const import (
    ATTR_ENTITY_ID,
    ATTR_SUPPORTED_FEATURES,
    SERVICE_MEDIA_STOP,
    SERVICE_VOLUME_SET,
    STATE_UNAVAILABLE,
)
from homeassistant.core import CALLBACK_TYPE, Event, EventStateChangedData, HomeAssistant, State, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.event import async_call_later, async_track_state_change_event
from homeassistant.helpers.restore_state import RestoreEntity

from .const import DOMAIN
from .coordinator import ElcatConfigEntry, ElcatKoordinator
from .entity import ElcatEntita
from .radio import kmitocet

ATTR_REPRODUKTOR = "reproduktor"
_HRAJE = (MediaPlayerState.PLAYING, MediaPlayerState.BUFFERING)
# Jak dlouho smí reproduktoru trvat, než začne hrát (Music Assistant zvuk nejdřív zkoumá).
_ROZBEH = timedelta(seconds=45)
# Krátká pauza (přepnutí skladby, načtení znovu) ještě není konec.
_PAUZA = timedelta(seconds=8)


async def async_setup_entry(
    hass: HomeAssistant, entry: ElcatConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    async_add_entities([ElcatPrehravac(entry.runtime_data)])


class ElcatPrehravac(ElcatEntita, MediaPlayerEntity, RestoreEntity):
    """Zapnutí a vypnutí poslechu na zvoleném reproduktoru."""

    _attr_device_class = MediaPlayerDeviceClass.RECEIVER
    _attr_media_content_type = MediaType.MUSIC

    def __init__(self, koordinator: ElcatKoordinator) -> None:
        super().__init__(koordinator, "poslech")
        self._reproduktor: str | None = None
        self._zapnuto = False        # poslech jsme pustili my
        self._rozehrano = False      # a reproduktor už opravdu hrál
        self._obsah: str | None = None    # co po rozběhu hraje; jiný obsah = už ne my
        self._zrus_pauzu: CALLBACK_TYPE | None = None
        self._odhlas: CALLBACK_TYPE | None = None
        self._zrus_rozbeh: CALLBACK_TYPE | None = None

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if minule := await self.async_get_last_state():
            self._reproduktor = minule.attributes.get(ATTR_REPRODUKTOR)
        self._sleduj()

    async def async_will_remove_from_hass(self) -> None:
        self._konec()
        if self._odhlas:
            self._odhlas()
            self._odhlas = None
        await super().async_will_remove_from_hass()

    # ——— Reproduktory ———

    def _zdroje(self) -> dict[str, str]:
        """Název → entity_id přehrávačů, kterým jde poslat zvuk."""
        stavy = [
            s
            for s in self.hass.states.async_all(MEDIA_PLAYER)
            if s.entity_id != self.entity_id
            and s.state != STATE_UNAVAILABLE
            and s.attributes.get(ATTR_SUPPORTED_FEATURES, 0) & MediaPlayerEntityFeature.PLAY_MEDIA
        ]
        nazvy = [s.name for s in stavy]
        return {
            (s.name if nazvy.count(s.name) == 1 else f"{s.name} ({s.entity_id})"): s.entity_id
            for s in sorted(stavy, key=lambda s: s.name.casefold())
        }

    @property
    def _stav_reproduktoru(self) -> State | None:
        return self.hass.states.get(self._reproduktor) if self._reproduktor else None

    @callback
    def _sleduj(self) -> None:
        if self._odhlas:
            self._odhlas()
            self._odhlas = None
        if self._reproduktor:
            self._odhlas = async_track_state_change_event(self.hass, self._reproduktor, self._zmena)

    @callback
    def _zmena(self, event: Event[EventStateChangedData]) -> None:
        """Reproduktor někdo zastavil nebo na něm pustil něco jiného → poslech skončil."""
        novy = event.data["new_state"]
        if self._zapnuto:
            if novy is None or novy.state == STATE_UNAVAILABLE:
                self._konec()
            elif novy.state in _HRAJE:
                self._rozehrano = True
                self._zrus("_zrus_pauzu")
                obsah = novy.attributes.get(ATTR_MEDIA_CONTENT_ID)
                if self._obsah and obsah and obsah != self._obsah:
                    self._konec()
            elif self._rozehrano and self._zrus_pauzu is None:
                self._zrus_pauzu = async_call_later(self.hass, _PAUZA, self._po_pauze)
        self.async_write_ha_state()

    @callback
    def _konec(self) -> None:
        self._zapnuto = self._rozehrano = False
        self._obsah = None
        self._zrus("_zrus_rozbeh")
        self._zrus("_zrus_pauzu")

    @callback
    def _zrus(self, casovac: str) -> None:
        if zrus := getattr(self, casovac):
            zrus()
            setattr(self, casovac, None)

    @callback
    def _po_pauze(self, _: datetime) -> None:
        self._zrus_pauzu = None
        self._konec()
        self.async_write_ha_state()

    @callback
    def _po_rozbehu(self, _: datetime) -> None:
        self._zrus_rozbeh = None
        s = self._stav_reproduktoru
        if not self._rozehrano or s is None:
            self._konec()
            self.async_write_ha_state()
        elif s.state in _HRAJE:
            self._obsah = s.attributes.get(ATTR_MEDIA_CONTENT_ID)

    # ——— Stav ———

    @property
    def supported_features(self) -> MediaPlayerEntityFeature:
        umi = (
            MediaPlayerEntityFeature.PLAY
            | MediaPlayerEntityFeature.STOP
            | MediaPlayerEntityFeature.SELECT_SOURCE
        )
        if (s := self._stav_reproduktoru) is not None:
            umi |= MediaPlayerEntityFeature.VOLUME_SET & s.attributes.get(ATTR_SUPPORTED_FEATURES, 0)
        return umi

    @property
    def state(self) -> MediaPlayerState:
        if not self._zapnuto:
            return MediaPlayerState.IDLE
        return MediaPlayerState.PLAYING if self._rozehrano else MediaPlayerState.BUFFERING

    @property
    def source_list(self) -> list[str]:
        return list(self._zdroje())

    @property
    def source(self) -> str | None:
        return next((n for n, e in self._zdroje().items() if e == self._reproduktor), None)

    @property
    def volume_level(self) -> float | None:
        s = self._stav_reproduktoru
        return s.attributes.get(ATTR_MEDIA_VOLUME_LEVEL) if s else None

    @property
    def media_title(self) -> str | None:
        stav = self.coordinator.data.stav
        if (hz := kmitocet(stav)) is None:
            return None
        return f"{hz / 1e6:.3f} MHz {stav.get('mod') or ''}".strip()

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {ATTR_REPRODUKTOR: self._reproduktor}

    # ——— Ovládání ———

    async def _zavolej(self, sluzba: str, data: dict[str, Any] | None = None) -> None:
        await self.hass.services.async_call(
            MEDIA_PLAYER, sluzba, {ATTR_ENTITY_ID: self._reproduktor, **(data or {})},
            blocking=True, context=self._context,
        )

    async def async_select_source(self, source: str) -> None:
        zdroje = self._zdroje()
        # Automatizace může dát i entity_id — název se časem může změnit.
        cil = zdroje.get(source) or (source if source in zdroje.values() else None)
        if cil is None:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="neznamy_reproduktor", translation_placeholders={"nazev": source}
            )
        if cil == self._reproduktor:
            return
        hralo = self._zapnuto
        if hralo:
            await self.async_media_stop()
        self._reproduktor = cil
        self._sleduj()
        self.async_write_ha_state()
        if hralo:
            await self.async_media_play()

    async def async_media_play(self) -> None:
        if self._stav_reproduktoru is None:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="neni_reproduktor")
        self._konec()
        self._zapnuto = True
        self._zrus_rozbeh = async_call_later(self.hass, _ROZBEH, self._po_rozbehu)
        self.async_write_ha_state()
        try:
            await self._zavolej(
                SERVICE_PLAY_MEDIA,
                {
                    ATTR_MEDIA_CONTENT_ID: f"media-source://{DOMAIN}/{self.coordinator.config_entry.entry_id}/radio",
                    ATTR_MEDIA_CONTENT_TYPE: MediaType.MUSIC,
                },
            )
        except Exception:
            self._konec()
            self.async_write_ha_state()
            raise

    async def async_media_stop(self) -> None:
        # Cizí hudbu na reproduktoru nezastavovat.
        if not self._zapnuto:
            return
        self._konec()
        self.async_write_ha_state()
        await self._zavolej(SERVICE_MEDIA_STOP)

    async def async_set_volume_level(self, volume: float) -> None:
        if self._stav_reproduktoru is not None:
            await self._zavolej(SERVICE_VOLUME_SET, {ATTR_MEDIA_VOLUME_LEVEL: volume})
