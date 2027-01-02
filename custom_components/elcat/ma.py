"""Trvalé adresy pro Music Assistant.

Music Assistant se k Home Assistantu nepřihlašuje, a tak adresa rádia v jeho
knihovně musí fungovat sama a natrvalo. Chrání ji dlouhý náhodný klíč, který je
její součástí; správce ho na stránce ELCAT může vyměnit a staré adresy tím zrušit.
"""

from __future__ import annotations

import hmac
import re
import secrets

from homeassistant.core import HomeAssistant
from homeassistant.helpers.network import NoURLAvailableError, get_url
from homeassistant.helpers.storage import Store

from .const import DOMAIN

# Co adresa hraje: „zive“ (co zrovna běží), stanice DAB+ nebo kmitočet s druhem poslechu.
POLOZKA = re.compile(
    r"^(?:zive|dab_(?P<blok>(?:1[0-3]|[5-9])[A-F])_(?P<sid>[0-9A-Za-z]{1,16})"
    r"|p_(?P<hz>[0-9]{6,10})_(?P<druh>fm|fmn|am|wfm|usb|lsb|cw))$"
)


def _sklad(hass: HomeAssistant) -> Store[dict[str, str]]:
    return Store(hass, 1, f"{DOMAIN}_ma")


async def async_klic(hass: HomeAssistant, novy: bool = False) -> str:
    """Klíč adres; poprvé (nebo na přání) se vylosuje a uloží."""
    data = hass.data.setdefault(DOMAIN, {})
    if not novy and (klic := data.get("ma_klic")):
        return klic
    ulozene = None if novy else await _sklad(hass).async_load()
    if not (ulozene and ulozene.get("klic")):
        ulozene = {"klic": secrets.token_urlsafe(24)}
        await _sklad(hass).async_save(ulozene)
    data["ma_klic"] = ulozene["klic"]
    return ulozene["klic"]


async def async_plati(hass: HomeAssistant, klic: str) -> bool:
    return hmac.compare_digest(klic.encode(), (await async_klic(hass)).encode())


async def async_zaklad(hass: HomeAssistant, entry_id: str, novy: bool = False) -> dict[str, str]:
    """Začátek adres jednoho zařízení; za něj patří položka a „.wav“."""
    try:
        server = get_url(hass, prefer_external=False, allow_cloud=False)
    except NoURLAvailableError:
        server = ""    # stránka doplní adresu, ze které je otevřená
    return {"server": server, "cesta": f"/api/elcat/ma/{await async_klic(hass, novy)}/{entry_id}/"}
