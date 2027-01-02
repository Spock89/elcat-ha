"""Živý poslech rádia a SSTV obrázky ze stanice v panelu Média."""

from __future__ import annotations

from datetime import timedelta

from homeassistant.components.http.auth import async_sign_path
from homeassistant.components.media_player import BrowseError, MediaClass
from homeassistant.components.media_source import (
    BrowseMediaSource,
    MediaSource,
    MediaSourceItem,
    PlayMedia,
    Unresolvable,
)
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from .api import ElcatChyba
from .const import DOMAIN
from .skener import SkenerKoordinator


async def async_get_media_source(hass: HomeAssistant) -> MediaSource:
    return ElcatMedia(hass)


def _adresa(entry_id: str, soubor: str) -> str:
    return f"/api/elcat/sstv/stanice/{entry_id}/{soubor}"


# Položka „živý poslech“ (jméno obrázku končí .png, splést se nemůžou).
RADIO = "radio"


class ElcatMedia(MediaSource):
    """Stanice → živý poslech a seznam obrázků."""

    name = "ELCAT"

    def __init__(self, hass: HomeAssistant) -> None:
        super().__init__(DOMAIN)
        self.hass = hass

    def _stanice(self):
        return [e for e in self.hass.config_entries.async_entries(DOMAIN) if e.state is ConfigEntryState.LOADED]

    async def async_resolve_media(self, item: MediaSourceItem) -> PlayMedia:
        entry_id, _, soubor = (item.identifier or "").partition("/")
        if not soubor:
            raise Unresolvable("Neznámý obrázek")
        if soubor == RADIO:
            return PlayMedia(f"/api/elcat/proud/{entry_id}/radio.wav", "audio/wav")
        return PlayMedia(_adresa(entry_id, soubor), "image/png")

    async def async_browse_media(self, item: MediaSourceItem) -> BrowseMediaSource:
        stanice = self._stanice()
        if not item.identifier:
            if len(stanice) == 1:
                return await self._obrazky(stanice[0])
            return BrowseMediaSource(
                domain=DOMAIN, identifier=None, media_class=MediaClass.DIRECTORY,
                media_content_type="", title=self.name, can_play=False, can_expand=True,
                children_media_class=MediaClass.DIRECTORY,
                children=[
                    BrowseMediaSource(domain=DOMAIN, identifier=e.entry_id, media_class=MediaClass.DIRECTORY,
                                      media_content_type="", title=e.title, can_play=False, can_expand=True)
                    for e in stanice
                ],
            )
        entry_id = item.identifier.partition("/")[0]
        for e in stanice:
            if e.entry_id == entry_id:
                return await self._obrazky(e)
        raise BrowseError("Stanice není připojená")

    def _zive(self, entry, nazev: str) -> BrowseMediaSource:
        return BrowseMediaSource(
            domain=DOMAIN, identifier=f"{entry.entry_id}/{RADIO}", media_class=MediaClass.MUSIC,
            media_content_type="audio/wav", title=nazev, can_play=True, can_expand=False,
        )

    async def _obrazky(self, entry) -> BrowseMediaSource:
        if isinstance(entry.runtime_data, SkenerKoordinator):
            return BrowseMediaSource(
                domain=DOMAIN, identifier=entry.entry_id, media_class=MediaClass.DIRECTORY, media_content_type="",
                title=entry.title, can_play=False, can_expand=True, children_media_class=MediaClass.MUSIC,
                children=[self._zive(entry, "Skener živě")],
            )
        try:
            obrazky = (await entry.runtime_data.klient.sstv(300)).get("obrazky", [])
        except ElcatChyba as err:
            raise BrowseError(f"Stanice neodpovídá: {err}") from err
        deti = [self._zive(entry, "Rádio živě")]
        for o in obrazky:
            cas = dt_util.parse_datetime(o.get("cas") or "")
            popis = " · ".join(
                c for c in (dt_util.as_local(cas).strftime("%-d. %-m. %Y %H:%M") if cas else "", o.get("mod"), o.get("znacka")) if c
            )
            try:
                nahled = async_sign_path(self.hass, _adresa(entry.entry_id, o["soubor"]), timedelta(hours=1))
            except Exception:  # noqa: BLE001 — bez přihlášeného spojení prostě bez náhledu
                nahled = None
            deti.append(
                BrowseMediaSource(
                    domain=DOMAIN, identifier=f"{entry.entry_id}/{o['soubor']}", media_class=MediaClass.IMAGE,
                    media_content_type="image/png", title=popis or o["soubor"], can_play=True, can_expand=False,
                    thumbnail=nahled,
                )
            )
        return BrowseMediaSource(
            domain=DOMAIN, identifier=entry.entry_id, media_class=MediaClass.DIRECTORY, media_content_type="",
            title=f"{self.name} — {entry.title}", can_play=False, can_expand=True,
            children_media_class=MediaClass.IMAGE, children=deti,
        )
