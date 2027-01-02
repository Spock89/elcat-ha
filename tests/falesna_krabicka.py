"""Falešná krabička skeneru: rozhraní pro Home Assistant, jak ho krabička nabízí."""

from __future__ import annotations

from base64 import b64decode, b64encode
import hashlib
import hmac
import json
import os
import struct

from aiohttp import WSMsgType, web

HESLO = "dlouhe-testovaci-heslo"
_ITERACI = 1_000

STAV = {
    "t": "stav", "verze": "0.4.5", "teplota": 51.3, "zdroj": "rtl", "elcatu": 0, "maSken": True,
    "samostatne": ["sken"], "cinnost": "skenuje", "kanalu": 12, "podrzeno": False,
}


class FalesnaKrabicka:
    def __init__(self) -> None:
        self.stav = dict(STAV)
        self.prijato: list[dict] = []
        self.prihlaseni = 0
        self.poctiva = True
        self.pasma: dict | None = None    # umí výběr skenu (od 0.4.6)
        self._spojeni: set[web.WebSocketResponse] = set()
        self._sul = os.urandom(16)
        self._klic = hashlib.pbkdf2_hmac("sha256", HESLO.encode(), self._sul, _ITERACI)

    async def start(self) -> None:
        app = web.Application()
        app.router.add_get("/ha", self._ha)
        self._runner = web.AppRunner(app)
        await self._runner.setup()
        site = web.TCPSite(self._runner, "127.0.0.1", 0)
        await site.start()
        self.port = site._server.sockets[0].getsockname()[1]

    async def stop(self) -> None:
        await self._runner.cleanup()

    async def odpoj(self) -> None:
        for ws in list(self._spojeni):
            await ws.close()

    async def posli(self, **zprava) -> None:
        for ws in list(self._spojeni):
            await ws.send_str(json.dumps(zprava))

    async def zmen(self, **zmeny) -> None:
        self.stav.update(zmeny)
        await self.posli(**self.stav)

    async def zvuk(self, pcm: bytes, kmitocet: int, kanalu: int = 1, zhusteny: bool = False) -> None:
        for ws in list(self._spojeni):
            await ws.send_bytes(struct.pack("<BBHI", zhusteny, kanalu, 0, kmitocet) + pcm)

    def _dukaz(self, strana: str, a: bytes, b: bytes) -> str:
        return b64encode(hmac.new(self._klic, f"elcat-web {strana}".encode() + a + b, hashlib.sha256).digest()).decode()

    async def _ha(self, request: web.Request) -> web.WebSocketResponse:
        ws = web.WebSocketResponse()
        await ws.prepare(request)
        nonce = os.urandom(16)
        await ws.send_json({"t": "vyzva", "v": 1, "nonce": b64encode(nonce).decode(),
                            "sul": b64encode(self._sul).decode(), "iter": _ITERACI})
        d = await ws.receive_json()
        jeho = b64decode(d["nonce"])
        if d["dukaz"] != self._dukaz("ha", nonce, jeho):
            await ws.send_json({"t": "odmitnuto", "duvod": "heslo"})
            return ws
        self.prihlaseni += 1
        await ws.send_json({"t": "vitej", "dukaz": self._dukaz("skener" if self.poctiva else "nekdo", nonce, jeho)})
        await ws.send_json(self.stav)
        if self.pasma:
            await ws.send_json({"t": "pasma", **self.pasma})
        self._spojeni.add(ws)
        try:
            async for z in ws:
                if z.type is WSMsgType.TEXT:
                    self.prijato.append(json.loads(z.data))
        finally:
            self._spojeni.discard(ws)
        return ws
