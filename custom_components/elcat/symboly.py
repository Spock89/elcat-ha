"""Ikony APRS stanic — stejná sada jako v ELCAT (github.com/hessu/aprs-symbols).

Sady se stáhnou jednou a ikona se vyřízne podle dvojznaku symbolu
(tabulka + kód); u překryvných symbolů se přes ikonu dá znak.
"""

from __future__ import annotations

import asyncio
import io
import logging

from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

ADRESA = "https://cdn.jsdelivr.net/gh/hessu/aprs-symbols@master/png/aprs-symbols-24-{}@2x.png"
BUNKA = 48
SLOUPCU = 16


def kod_symbolu(symbol: str | None) -> str | None:
    """Dvojznak symbolu → kód pro adresu ikony (hex), nebo None."""
    if not symbol or len(symbol) < 2:
        return None
    a, b = symbol[0], symbol[1]
    if not (0x21 <= ord(a) <= 0x7E and 0x21 <= ord(b) <= 0x7E):
        return None
    return f"{ord(a):02x}{ord(b):02x}"


def url_symbolu(symbol: str | None) -> str | None:
    kod = kod_symbolu(symbol)
    return f"/api/elcat/symbol/{kod}.png" if kod else None


async def _sady(hass: HomeAssistant) -> list[bytes] | None:
    data = hass.data.setdefault(DOMAIN, {})
    if "sady" in data:
        return data["sady"]
    zamek: asyncio.Lock = data.setdefault("sady_zamek", asyncio.Lock())
    async with zamek:
        if "sady" in data:
            return data["sady"]
        session = async_get_clientsession(hass)
        try:
            sady = []
            for i in range(3):
                async with session.get(ADRESA.format(i), timeout=20) as r:
                    r.raise_for_status()
                    sady.append(await r.read())
        except Exception as err:  # noqa: BLE001 — bez internetu prostě bez ikon
            _LOGGER.debug("Ikony APRS nejde stáhnout: %s", err)
            return None
        data["sady"] = sady
        return sady


def _vyrizni(sady: list[bytes], tab: int, znak: int) -> bytes:
    from PIL import Image  # Pillow je součástí Home Assistantu

    def bunka(sada: int, k: int) -> Image.Image:
        obr = Image.open(io.BytesIO(sady[sada])).convert("RGBA")
        x, y = (k % SLOUPCU) * BUNKA, (k // SLOUPCU) * BUNKA
        return obr.crop((x, y, x + BUNKA, y + BUNKA))

    zaklad = bunka(0 if tab == ord("/") else 1, znak - 0x21)
    if tab not in (ord("/"), ord("\\")):
        zaklad.alpha_composite(bunka(2, tab - 0x21))
    vystup = io.BytesIO()
    zaklad.save(vystup, "PNG")
    return vystup.getvalue()


async def async_ikona(hass: HomeAssistant, kod: str) -> bytes | None:
    """PNG ikony podle kódu z url_symbolu()."""
    if len(kod) != 4:
        return None
    try:
        tab, znak = int(kod[:2], 16), int(kod[2:], 16)
    except ValueError:
        return None
    if not (0x21 <= tab <= 0x7E and 0x21 <= znak <= 0x7E):
        return None
    cache: dict[str, bytes] = hass.data.setdefault(DOMAIN, {}).setdefault("ikony", {})
    if kod in cache:
        return cache[kod]
    sady = await _sady(hass)
    if sady is None:
        return None
    try:
        png = await hass.async_add_executor_job(_vyrizni, sady, tab, znak)
    except Exception:  # noqa: BLE001
        _LOGGER.debug("Ikonu %s nejde vyříznout", kod, exc_info=True)
        return None
    cache[kod] = png
    return png
