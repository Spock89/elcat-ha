"""Klient pro HTTP rozhraní ELCAT stanice (jen čtení)."""

from __future__ import annotations

import asyncio
from typing import Any

import aiohttp


class ElcatChyba(Exception):
    """Stanice nejde zastihnout nebo odpověděla nesmyslně."""


class ElcatSpatneHeslo(ElcatChyba):
    """Stanice odmítla heslo."""


class ElcatKlient:
    """Čte stav dekodérů, APRS stanice a SSTV obrázky ze stanice."""

    def __init__(self, session: aiohttp.ClientSession, host: str, port: int, heslo: str) -> None:
        self._session = session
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

    async def obrazek(self, soubor: str) -> bytes:
        """PNG obrázku SSTV."""
        odpoved = await self._get(f"/sstv/{soubor}")
        try:
            return await odpoved.read()
        except aiohttp.ClientError as err:
            raise ElcatChyba(str(err)) from err
