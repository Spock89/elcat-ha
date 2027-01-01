"""Klient pro HTTP rozhraní ELCAT stanice.

Čtení jde s heslem jako tokenem. Povely rádiu (ladění, mód, VFO, výkon) stanice
s tokenem nepustí — chtějí přihlášení jako na její webové stránce.
"""

from __future__ import annotations

import asyncio
from typing import Any

import aiohttp


class ElcatChyba(Exception):
    """Stanice nejde zastihnout nebo odpověděla nesmyslně."""


class ElcatSpatneHeslo(ElcatChyba):
    """Stanice odmítla heslo."""


class ElcatOdmitnuto(ElcatChyba):
    """Stanice povel odmítla; text chyby je od ní."""


class ElcatKlient:
    """Čte stav a data stanice, posílá povely rádiu a otevírá poslech."""

    def __init__(self, session: aiohttp.ClientSession, host: str, port: int, heslo: str) -> None:
        self._session = session
        self._heslo = heslo
        # Přihlášení pro povely: (cookie, kontrolní token).
        self._relace: tuple[str, str] | None = None
        # IPv6 adresa musí být v URL v hranatých závorkách.
        if ":" in host and not host.startswith("["):
            host = f"[{host}]"
        self._zaklad = f"http://{host}:{port}"
        self._hlavicky = {"Authorization": f"Bearer {heslo}"}

    async def _get(self, cesta: str, params: dict[str, Any] | None = None) -> aiohttp.ClientResponse:
        try:
            odpoved = await self._session.get(
                self._zaklad + cesta,
                params=params,
                headers=self._hlavicky,
                timeout=aiohttp.ClientTimeout(total=10),
            )
        except (aiohttp.ClientError, asyncio.TimeoutError) as err:
            raise ElcatChyba(str(err)) from err
        if odpoved.status in (401, 403):
            odpoved.release()
            raise ElcatSpatneHeslo
        if odpoved.status == 429:
            odpoved.release()
            raise ElcatChyba("příliš mnoho pokusů")
        if odpoved.status != 200:
            odpoved.release()
            raise ElcatChyba(f"HTTP {odpoved.status}")
        return odpoved

    async def _json(self, cesta: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        odpoved = await self._get(cesta, params)
        try:
            data = await odpoved.json(content_type=None)
        except (aiohttp.ClientError, ValueError) as err:
            raise ElcatChyba("neplatná odpověď") from err
        if not isinstance(data, dict):
            raise ElcatChyba("neplatná odpověď")
        return data

    async def dekodery(self) -> dict[str, Any]:
        """Stav dekodérů, verze stanice, poslední SSTV a APRS."""
        return await self._json("/api/dekodery")

    async def aprs(self, hodin: float) -> dict[str, Any]:
        """APRS stanice (poloha, stopa) a poslední pakety."""
        return await self._json("/api/aprs", {"hodin": hodin})

    async def sstv(self, limit: int) -> dict[str, Any]:
        """Seznam SSTV obrázků, nejnovější první."""
        return await self._json("/api/sstv", {"limit": limit})

    async def nastav(self, zmeny: dict[str, str]) -> None:
        """Změní pravidla dekodérů nebo lokátor (jen to stanice s tokenem dovolí)."""
        try:
            odpoved = await self._session.post(
                self._zaklad + "/api/nastaveni",
                json=zmeny,
                headers=self._hlavicky,
                timeout=aiohttp.ClientTimeout(total=10),
            )
        except (aiohttp.ClientError, asyncio.TimeoutError) as err:
            raise ElcatChyba(str(err)) from err
        async with odpoved:
            if odpoved.status in (401, 403):
                raise ElcatSpatneHeslo
            if odpoved.status != 200:
                try:
                    chyba = (await odpoved.json(content_type=None)).get("chyba")
                except (aiohttp.ClientError, ValueError, AttributeError):
                    chyba = None
                raise ElcatChyba(chyba or f"HTTP {odpoved.status}")

    async def stav(self) -> dict[str, Any]:
        """Stav rádia (kmitočet, mód, S-metr) a kdo je ke stanici připojený."""
        return await self._json("/api/stav")

    async def _post(
        self, cesta: str, telo: dict[str, Any], hlavicky: dict[str, str]
    ) -> tuple[int, dict[str, Any], str | None]:
        try:
            async with self._session.post(
                self._zaklad + cesta,
                json=telo,
                headers=hlavicky,
                timeout=aiohttp.ClientTimeout(total=10),
            ) as odpoved:
                try:
                    data = await odpoved.json(content_type=None)
                except ValueError:
                    data = None
                cookie = odpoved.cookies.get("elcat")
                return odpoved.status, data if isinstance(data, dict) else {}, cookie.value if cookie else None
        except (aiohttp.ClientError, asyncio.TimeoutError) as err:
            raise ElcatChyba(str(err)) from err

    async def _prihlas(self) -> tuple[str, str]:
        kod, data, cookie = await self._post("/api/prihlaseni", {"heslo": self._heslo}, {})
        if kod == 403:
            raise ElcatSpatneHeslo
        if kod != 200 or not cookie or not data.get("csrf"):
            raise ElcatChyba(data.get("chyba") or f"HTTP {kod}")
        return cookie, data["csrf"]

    async def povel(self, povel: dict[str, Any]) -> None:
        """Povel rádiu. Vypršelé přihlášení (12 h, restart stanice) se jednou obnoví."""
        for pokus in (1, 2):
            if self._relace is None:
                self._relace = await self._prihlas()
            cookie, csrf = self._relace
            kod, data, _ = await self._post(
                "/api/povel", povel, {"Cookie": f"elcat={cookie}", "X-ELCAT-CSRF": csrf}
            )
            if kod == 200:
                return
            if kod == 401 and pokus == 1:
                self._relace = None
                continue
            raise ElcatOdmitnuto(data.get("chyba") or f"HTTP {kod}")

    async def poslech(self) -> aiohttp.ClientWebSocketResponse:
        """Živý zvuk z rádia: 16 kHz, mono, 16 bitů, kousky po 40 ms."""
        try:
            return await self._session.ws_connect(
                self._zaklad + "/ws/poslech",
                headers=self._hlavicky,
                heartbeat=15,
                timeout=aiohttp.ClientWSTimeout(ws_close=2),
            )
        except aiohttp.WSServerHandshakeError as err:
            if err.status in (401, 403):
                raise ElcatSpatneHeslo from err
            raise ElcatChyba(f"HTTP {err.status}") from err
        except (aiohttp.ClientError, asyncio.TimeoutError) as err:
            raise ElcatChyba(str(err)) from err

    async def obrazek(self, soubor: str) -> bytes:
        """PNG obrázku SSTV."""
        odpoved = await self._get(f"/sstv/{soubor}")
        try:
            return await odpoved.read()
        except aiohttp.ClientError as err:
            raise ElcatChyba(str(err)) from err
