"""Spojení se skenerem ELCAT (krabičkou) přes jeho rozhraní pro Home Assistant.

Rozhraní je na krabičce ve výchozím stavu vypnuté; zapíná se na Pi v nabídce
`elcat` → Skener. Kdo se připojí tudy, není pro krabičku ELCAT: dál jede podle
svého nastavení „bez ELCATu“ a ovládat ji jde, jen když žádný ELCAT připojený
není. Heslo po síti nejde — obě strany si jen prokážou, že ho znají.
"""

from __future__ import annotations

import asyncio
from base64 import b64decode, b64encode
import hashlib
import hmac
import json
import os
import struct
from typing import Any

import aiohttp

from .zvuk import Kus

_CAS_S = 10
_TICHO_S = 20


class KrabickaChyba(Exception):
    """Krabička nejde zastihnout nebo mluví nesmyslně."""


class KrabickaSpatneHeslo(KrabickaChyba):
    """Krabička heslo odmítla."""


def _dukaz(klic: bytes, strana: str, nonce_krabicky: bytes, nonce: bytes) -> bytes:
    return hmac.new(klic, f"elcat-web {strana}".encode() + nonce_krabicky + nonce, hashlib.sha256).digest()


class Spojeni:
    """Jedno přihlášené spojení."""

    def __init__(self, ws: aiohttp.ClientWebSocketResponse) -> None:
        self._ws = ws
        self._ticho = False

    async def dalsi(self) -> tuple[str, Any]:
        """Další zpráva: („stav“ | „zprava“ | „nelze“, obsah) nebo („zvuk“, Kus)."""
        while True:
            try:
                async with asyncio.timeout(_TICHO_S):
                    z = await self._ws.receive()
            except TimeoutError:
                # Krabička mluví jen při změně: po tichu se jí zeptá, jestli tam je.
                if self._ticho:
                    raise KrabickaChyba("krabička se odmlčela") from None
                self._ticho = True
                await self._pis(self._ws.ping())
                continue
            self._ticho = False
            if z.type is aiohttp.WSMsgType.PING:
                await self._pis(self._ws.pong(z.data))
            elif z.type is aiohttp.WSMsgType.BINARY:
                if len(z.data) > 8:
                    zhusteny, kanalu, _, kmitocet = struct.unpack_from("<BBHI", z.data)
                    kanalu = 2 if kanalu == 2 else 1
                    data = z.data[8:]
                    if kmitocet:
                        return "zvuk", Kus(rozbal_adpcm(data, kanalu) if zhusteny else data, kmitocet, kanalu)
            elif z.type is aiohttp.WSMsgType.TEXT:
                try:
                    d = json.loads(z.data)
                    return d["t"], d
                except (ValueError, KeyError, TypeError) as err:
                    raise KrabickaChyba("neplatná zpráva") from err
            elif z.type in (aiohttp.WSMsgType.CLOSE, aiohttp.WSMsgType.CLOSING, aiohttp.WSMsgType.CLOSED,
                            aiohttp.WSMsgType.ERROR):
                raise KrabickaChyba("spojení se přerušilo")

    async def posli(self, zprava: dict[str, Any]) -> None:
        await self._pis(self._ws.send_str(json.dumps(zprava)))

    async def _pis(self, co: Any) -> None:
        try:
            await co
        except (aiohttp.ClientError, ConnectionError, RuntimeError) as err:
            raise KrabickaChyba("spojení se přerušilo") from err

    async def zavri(self) -> None:
        await self._ws.close()


class KrabickaKlient:
    """Adresa a heslo krabičky; otevírá spojení."""

    def __init__(self, session: aiohttp.ClientSession, host: str, port: int, heslo: str) -> None:
        host = host.strip("[]")
        self._adresa = f"http://{f'[{host}]' if ':' in host else host}:{port}/ha"
        self._session = session
        self._heslo = heslo.strip()
        # Pomalý výpočet klíče z hesla se pro stejnou sůl neopakuje.
        self._klic: tuple[bytes, int, bytes] | None = None

    async def _hlavni_klic(self, sul: bytes, iteraci: int) -> bytes:
        if self._klic is None or self._klic[:2] != (sul, iteraci):
            klic = await asyncio.get_running_loop().run_in_executor(
                None, hashlib.pbkdf2_hmac, "sha256", self._heslo.encode(), sul, iteraci
            )
            self._klic = (sul, iteraci, klic)
        return self._klic[2]

    async def pripoj(self) -> Spojeni:
        try:
            async with asyncio.timeout(_CAS_S):
                ws = await self._session.ws_connect(self._adresa, autoping=False, max_msg_size=1 << 20)
        except (aiohttp.ClientError, TimeoutError, OSError) as err:
            raise KrabickaChyba(str(err) or "krabička neodpovídá") from err
        spojeni = Spojeni(ws)
        try:
            async with asyncio.timeout(_CAS_S):
                await self._prihlas(spojeni)
        except TimeoutError as err:
            await ws.close()
            raise KrabickaChyba("krabička neodpovídá") from err
        except BaseException:
            await ws.close()
            raise
        return spojeni

    async def _prihlas(self, spojeni: Spojeni) -> None:
        _, v = await spojeni.dalsi()
        try:
            if v["t"] != "vyzva":
                raise KrabickaChyba("krabička přihlášení odmítla")
            nonce_krabicky, sul, iteraci = b64decode(v["nonce"]), b64decode(v["sul"]), int(v["iter"])
        except (KeyError, ValueError, TypeError) as err:
            raise KrabickaChyba("nesmyslné přihlášení") from err
        if not 1_000 <= iteraci <= 2_000_000:
            raise KrabickaChyba("nesmyslné přihlášení")
        klic = await self._hlavni_klic(sul, iteraci)
        nonce = os.urandom(16)
        await spojeni.posli({
            "t": "dukaz", "nonce": b64encode(nonce).decode(),
            "dukaz": b64encode(_dukaz(klic, "ha", nonce_krabicky, nonce)).decode(),
        })
        _, o = await spojeni.dalsi()
        if o["t"] == "odmitnuto":
            raise KrabickaSpatneHeslo("špatné heslo")
        try:
            prokazano = o["t"] == "vitej" and hmac.compare_digest(
                b64decode(o["dukaz"]), _dukaz(klic, "skener", nonce_krabicky, nonce)
            )
        except (KeyError, ValueError, TypeError):
            prokazano = False
        if not prokazano:
            raise KrabickaChyba("krabička neprokázala, že zná heslo")


# ——— Zhuštěný zvuk (IMA ADPCM, 4 bity na vzorek) ———

_KROKY = (
    7, 8, 9, 10, 11, 12, 13, 14, 16, 17, 19, 21, 23, 25, 28, 31, 34, 37, 41, 45, 50, 55, 60, 66, 73, 80, 88, 97,
    107, 118, 130, 143, 157, 173, 190, 209, 230, 253, 279, 307, 337, 371, 408, 449, 494, 544, 598, 658, 724,
    796, 876, 963, 1060, 1166, 1282, 1411, 1552, 1707, 1878, 2066, 2272, 2499, 2749, 3024, 3327, 3660, 4026,
    4428, 4871, 5358, 5894, 6484, 7132, 7845, 8630, 9493, 10442, 11487, 12635, 13899, 15289, 16818, 18500,
    20350, 22385, 24623, 27086, 29794, 32767,
)
_POSUN = (-1, -1, -1, -1, 2, 4, 6, 8)


def _tabulky() -> tuple[list[int], list[int]]:
    """Změna hodnoty a nový index pro každou dvojici (index, kód)."""
    zmeny, indexy = [], []
    for i, k in enumerate(_KROKY):
        for kod in range(16):
            d = (k >> 3) + (k if kod & 4 else 0) + (k >> 1 if kod & 2 else 0) + (k >> 2 if kod & 1 else 0)
            zmeny.append(-d if kod & 8 else d)
            indexy.append(max(0, min(88, i + _POSUN[kod & 7])) * 16)
    return zmeny, indexy


_ZMENY, _INDEXY = _tabulky()


def _rozbal_kanal(kody: bytes, hodnota: int, index: int) -> list[int]:
    zmeny, indexy, out = _ZMENY, _INDEXY, []
    pridej = out.append
    i = max(0, min(88, index)) * 16
    for kod in kody:
        j = i + kod
        hodnota += zmeny[j]
        if hodnota > 32767:
            hodnota = 32767
        elif hodnota < -32768:
            hodnota = -32768
        i = indexy[j]
        pridej(hodnota)
    return out


_DOLNI = bytes(b & 15 for b in range(256))
_HORNI = bytes(b >> 4 for b in range(256))


def rozbal_adpcm(data: bytes, kanalu: int) -> bytes:
    """Zhuštěný zvuk krabičky → PCM16 LE, u sterea prokládané kanály."""
    hlavicka = 4 + 4 * kanalu
    if len(data) < hlavicka:
        return b""
    n = struct.unpack_from("<I", data)[0]
    telo = data[hlavicka:]
    if not 0 < n <= 1_000_000 or len(telo) < (n if kanalu == 2 else (n + 1) // 2):
        return b""
    zacatky = [struct.unpack_from("<hB", data, 4 + 4 * c) for c in range(kanalu)]
    dolni, horni = telo.translate(_DOLNI), telo.translate(_HORNI)
    if kanalu == 2:
        vzorky = [0] * (2 * n)
        vzorky[0::2] = _rozbal_kanal(dolni[:n], *zacatky[0])
        vzorky[1::2] = _rozbal_kanal(horni[:n], *zacatky[1])
    else:
        kody = bytearray(2 * len(telo))
        kody[0::2], kody[1::2] = dolni, horni
        vzorky = _rozbal_kanal(bytes(kody[:n]), *zacatky[0])
    return struct.pack(f"<{len(vzorky)}h", *vzorky)
