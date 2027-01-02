"""Rozhraní pro kartu ELCAT: APRS a SSTV přes Home Assistant.

Karta běží v prohlížeči a na stanici se často nedostane (HA přes internet,
https vs. http). Proto data jdou přes HA — s jeho přihlášením.
"""

from __future__ import annotations

import asyncio
from http import HTTPStatus
import re

from aiohttp import WSMsgType, web

from homeassistant.components.http import HomeAssistantView
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, callback

from .api import ElcatChyba
from .const import DOMAIN, ZVUK_KMITOCET
from .coordinator import ElcatKoordinator
from .skener import SkenerKoordinator
from .symboly import async_ikona
from .zvuk import Proud, wav_hlavicka

_JMENO_OBRAZKU = re.compile(r"^[A-Za-z0-9_\-.]+\.png$")


def _zarizeni(hass: HomeAssistant, entry_id: str) -> ElcatKoordinator | SkenerKoordinator | None:
    """Stanice nebo skener — pro zvuk."""
    entry = hass.config_entries.async_get_entry(entry_id)
    if entry is None or entry.domain != DOMAIN or entry.state is not ConfigEntryState.LOADED:
        return None
    return entry.runtime_data


def _koordinator(hass: HomeAssistant, entry_id: str | None) -> ElcatKoordinator | None:
    """Stanice (bez určení první)."""
    for entry in hass.config_entries.async_entries(DOMAIN):
        if entry.state is not ConfigEntryState.LOADED or not isinstance(entry.runtime_data, ElcatKoordinator):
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
    hass.http.register_view(ElcatPoslechView)
    hass.http.register_view(ElcatProudView)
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


class ElcatPoslechView(HomeAssistantView):
    """Zvuk pro stránku ELCAT (WebSocket, otevírá se podepsanou adresou).

    Před zvukem a při každé změně přijde textem „fmt <vzorkování> <kanálů>“.
    Jinak jsou zprávy stejné jako u stanice: zvuk v datových rámcích, textem povely
    vysílání („ptt1“ / „ptt0“) a odpovědi („tx1“ / „tx0 důvod“). Vysílat z HA
    zatím nejde, proto se na „ptt1“ odpovídá odmítnutím; až půjde, přibude jen
    předání stanici a stránka se spojením nic nezmění.
    """

    url = "/api/elcat/poslech/{entry_id}"
    name = "api:elcat:poslech"

    async def get(self, request: web.Request, entry_id: str) -> web.StreamResponse:
        k = _zarizeni(request.app["hass"], entry_id)
        if k is None:
            return web.Response(status=HTTPStatus.NOT_FOUND)
        ws = web.WebSocketResponse(heartbeat=30, compress=False)
        await ws.prepare(request)
        p = k.zvuk.pridej()

        async def posilej() -> None:
            format_ = None
            while (kus := await p.dalsi()) is not None:
                if format_ != (kus.kmitocet, kus.kanalu):
                    format_ = (kus.kmitocet, kus.kanalu)
                    await ws.send_str(f"fmt {kus.kmitocet} {kus.kanalu}")
                await ws.send_bytes(kus.data)
            await ws.close()

        uloha = asyncio.create_task(posilej())
        try:
            async for zprava in ws:
                if zprava.type is WSMsgType.TEXT and zprava.data == "ptt1":
                    await ws.send_str("tx0 vysílání z Home Assistantu není zapnuté")
        finally:
            k.zvuk.odeber(p)
            uloha.cancel()
            await asyncio.gather(uloha, return_exceptions=True)
        return ws


class ElcatProudView(HomeAssistantView):
    """Živý zvuk jako nekonečný WAV pro přehrávače (Music Assistant aj.)."""

    url = "/api/elcat/proud/{entry_id}/radio.wav"
    name = "api:elcat:proud"

    async def get(self, request: web.Request, entry_id: str) -> web.StreamResponse:
        k = _zarizeni(request.app["hass"], entry_id)
        if k is None:
            return web.Response(status=HTTPStatus.NOT_FOUND)
        nazev = k.config_entry.title
        odpoved = web.StreamResponse(
            headers={
                "Content-Type": "audio/wav",
                "Cache-Control": "no-store",
                # Podle ní Music Assistant pozná živé vysílání (ne skladbu).
                "icy-name": nazev.encode("ascii", "ignore").decode(),
            }
        )
        await odpoved.prepare(request)
        # Skener střídá formáty (hlas ze skenu, rozhlas, DAB+), stanice má jeden.
        proud = Proud(48_000, 2) if k.zvuk.prerusovany else Proud(ZVUK_KMITOCET, 1)
        p = k.zvuk.pridej()
        smycka = asyncio.get_running_loop()
        try:
            await odpoved.write(wav_hlavicka(nazev, proud.kmitocet, proud.kanalu))
            dalsi = smycka.time()
            while True:
                for kus in p.hned():
                    if kus is None:
                        return odpoved
                    proud.dej(kus)
                await odpoved.write(proud.vydej())
                dalsi = max(dalsi + Proud.KROK_S, smycka.time() - 1)
                await asyncio.sleep(max(0, dalsi - smycka.time()))
        except ConnectionError:
            pass  # přehrávač skončil
        finally:
            k.zvuk.odeber(p)
        return odpoved
