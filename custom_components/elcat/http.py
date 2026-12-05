"""Rozhraní pro kartu ELCAT: APRS a SSTV přes Home Assistant.

Karta běží v prohlížeči a na stanici se často nedostane (HA přes internet,
https vs. http). Proto data jdou přes HA — s jeho přihlášením.
"""

from __future__ import annotations

from http import HTTPStatus
import re

from aiohttp import web

from homeassistant.components.http import HomeAssistantView
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, callback

from .api import ElcatChyba
from .const import DOMAIN
from .coordinator import ElcatKoordinator
from .symboly import async_ikona

_JMENO_OBRAZKU = re.compile(r"^[A-Za-z0-9_\-.]+\.png$")


def _koordinator(hass: HomeAssistant, entry_id: str | None) -> ElcatKoordinator | None:
    for entry in hass.config_entries.async_entries(DOMAIN):
        if entry.state is not ConfigEntryState.LOADED:
            continue
        if entry_id in (None, "", entry.entry_id):
            return entry.runtime_data
    return None


@callback
def async_registruj_pohledy(hass: HomeAssistant) -> None:
    """Zaregistruje pohledy jen jednou (sdílí je všechny stanice)."""
    data = hass.data.setdefault(DOMAIN, {})
    if data.get("pohledy"):
        return
    hass.http.register_view(ElcatAPRSView)
    hass.http.register_view(ElcatSSTVView)
    hass.http.register_view(ElcatSSTVObrazekView)
    hass.http.register_view(ElcatSSTVObrazekStaniceView)
    hass.http.register_view(ElcatSymbolView)
    data["pohledy"] = True


class ElcatAPRSView(HomeAssistantView):
    """APRS stanice s polohou a stopou."""

    url = "/api/elcat/aprs"
    name = "api:elcat:aprs"

    async def get(self, request: web.Request) -> web.Response:
        hass: HomeAssistant = request.app["hass"]
        k = _koordinator(hass, request.query.get("entry"))
        if k is None:
            return self.json_message("Stanice ELCAT není připojená", HTTPStatus.NOT_FOUND)
        try:
            hodin = min(48.0, max(0.1, float(request.query.get("hodin", k.hodin))))
        except ValueError:
            hodin = k.hodin
        try:
            return self.json(await k.klient.aprs(hodin))
        except ElcatChyba as err:
            return self.json_message(f"Stanice neodpovídá: {err}", HTTPStatus.BAD_GATEWAY)


class ElcatSSTVView(HomeAssistantView):
    """Seznam SSTV obrázků."""

    url = "/api/elcat/sstv"
    name = "api:elcat:sstv"

    async def get(self, request: web.Request) -> web.Response:
        hass: HomeAssistant = request.app["hass"]
        k = _koordinator(hass, request.query.get("entry"))
        if k is None:
            return self.json_message("Stanice ELCAT není připojená", HTTPStatus.NOT_FOUND)
        try:
            limit = min(300, max(1, int(request.query.get("limit", "24"))))
        except ValueError:
            limit = 24
        try:
            return self.json(await k.klient.sstv(limit))
        except ElcatChyba as err:
            return self.json_message(f"Stanice neodpovídá: {err}", HTTPStatus.BAD_GATEWAY)


class ElcatSSTVObrazekView(HomeAssistantView):
    """Jeden SSTV obrázek (karta ho načítá podepsanou adresou)."""

    url = "/api/elcat/sstv/{soubor}"
    name = "api:elcat:sstv:obrazek"

    async def get(self, request: web.Request, soubor: str) -> web.Response:
        if not _JMENO_OBRAZKU.match(soubor) or ".." in soubor:
            return web.Response(status=HTTPStatus.NOT_FOUND)
        hass: HomeAssistant = request.app["hass"]
        k = _koordinator(hass, request.query.get("entry"))
        if k is None:
            return web.Response(status=HTTPStatus.NOT_FOUND)
        try:
            data = await k.klient.obrazek(soubor)
        except ElcatChyba:
            return web.Response(status=HTTPStatus.BAD_GATEWAY)
        return web.Response(body=data, content_type="image/png",
                            headers={"Cache-Control": "private, max-age=86400"})


class ElcatSSTVObrazekStaniceView(ElcatSSTVObrazekView):
    """Obrázek konkrétní stanice — stanice je v cestě, ne v dotazu.

    Média HA podepisují jen adresy bez dotazu (?entry=…), proto tahle podoba.
    """

    url = "/api/elcat/sstv/stanice/{entry_id}/{soubor}"
    name = "api:elcat:sstv:obrazek:stanice"

    async def get(self, request: web.Request, entry_id: str, soubor: str) -> web.Response:  # type: ignore[override]
        if not _JMENO_OBRAZKU.match(soubor) or ".." in soubor:
            return web.Response(status=HTTPStatus.NOT_FOUND)
        k = _koordinator(request.app["hass"], entry_id)
        if k is None:
            return web.Response(status=HTTPStatus.NOT_FOUND)
        try:
            data = await k.klient.obrazek(soubor)
        except ElcatChyba:
            return web.Response(status=HTTPStatus.BAD_GATEWAY)
        return web.Response(body=data, content_type="image/png",
                            headers={"Cache-Control": "private, max-age=86400"})


class ElcatSymbolView(HomeAssistantView):
    """Ikona APRS stanice (pro mapu HA a kartu). Bez přihlášení — je to jen obrázek ze sady."""

    url = "/api/elcat/symbol/{kod}.png"
    name = "api:elcat:symbol"
    requires_auth = False

    async def get(self, request: web.Request, kod: str) -> web.Response:
        png = await async_ikona(request.app["hass"], kod)
        if png is None:
            return web.Response(status=HTTPStatus.NOT_FOUND)
        return web.Response(body=png, content_type="image/png",
                            headers={"Cache-Control": "public, max-age=604800"})
