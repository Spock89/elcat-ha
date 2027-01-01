"""Falešná stanice ELCAT po skutečné síti: přihlášení, stav, povely, zvuk.

Chová se podle stanice 1.12 (Web.swift, WebZvuk.swift). Používají ji testy
a jde pustit i samostatně (python tests/falesna_stanice.py 8073).
"""

from __future__ import annotations

import asyncio
import math
import struct
import sys

from aiohttp import WSMsgType, web

HESLO = "dlouhe-testovaci-heslo"


class FalesnaStanice:
    def __init__(self, data: dict | None = None) -> None:
        self.data = data or {}
        self.stav = {
            "radio": "ftx1", "stavRadia": "connected", "vysila": False, "ovladani": True,
            "kmitocetA": 14_074_000, "kmitocetB": 144_800_000, "vfo": "A", "mod": "USB",
            "sMetr": 7, "vykon": 50, "napeti": 13.8, "zvuk": {"zapnuto": True}, "klienti": [],
        }
        self.povely: list[dict] = []
        self.relace: dict[str, str] = {}
        self.prihlaseni = 0
        self.posluchacu = 0
        self.nejvic_posluchacu = 0
        self.hraje = True
        self.app = web.Application()
        self.app.add_routes([
            web.get("/api/stav", self._get_stav), web.get("/api/dekodery", self._dekodery),
            web.get("/api/aprs", self._aprs), web.get("/api/sstv", self._sstv),
            web.get("/ws/poslech", self._poslech),
            web.post("/api/prihlaseni", self._prihlaseni), web.post("/api/povel", self._povel),
        ])

    def _token(self, r: web.Request) -> None:
        if r.headers.get("Authorization") != f"Bearer {HESLO}":
            raise web.HTTPUnauthorized

    async def _get_stav(self, r):
        self._token(r)
        return web.json_response(self.stav)

    async def _dekodery(self, r):
        self._token(r)
        return web.json_response(self.data.get("dekodery", {"verze": "1.12.4", "stavRadia": "connected"}))

    async def _aprs(self, r):
        self._token(r)
        return web.json_response(self.data.get("aprs", {"stanice": [], "pakety": [], "zpravy": []}))

    async def _sstv(self, r):
        self._token(r)
        return web.json_response({"obrazky": self.data.get("sstv", [])})

    async def _prihlaseni(self, r):
        if (await r.json()).get("heslo") != HESLO:
            return web.json_response({"chyba": "Špatné heslo."}, status=403)
        self.prihlaseni += 1
        cookie, csrf = f"relace{self.prihlaseni}", f"csrf{self.prihlaseni}"
        self.relace[cookie] = csrf
        o = web.json_response({"ok": True, "csrf": csrf})
        o.headers["Set-Cookie"] = f"elcat={cookie}; Path=/; HttpOnly; SameSite=Strict; Max-Age=43200"
        return o

    async def _povel(self, r):
        # Token na povely nestačí, stejně jako u skutečné stanice.
        csrf = self.relace.get(r.cookies.get("elcat", ""))
        if csrf is None or r.headers.get("X-ELCAT-CSRF") != csrf:
            return web.json_response({"chyba": "nepřihlášen"}, status=401)
        p = await r.json()
        if p["povel"] == "kmitocet" and p["hz"] == 666_000:
            return web.json_response({"chyba": "neplatný kmitočet"}, status=400)
        self.povely.append(p)
        b = self.stav["vfo"] == "B"
        match p["povel"]:
            case "kmitocet":
                self.stav["kmitocetB" if b else "kmitocetA"] = p["hz"]
            case "mod":
                self.stav["mod"] = p["mod"]
            case "vfo":
                self.stav["vfo"] = p["vfo"]
            case "vykon":
                self.stav["vykon"] = p["w"]
        return web.json_response({"ok": True})

    async def _poslech(self, r):
        self._token(r)
        ws = web.WebSocketResponse()
        await ws.prepare(r)
        self.posluchacu += 1
        self.nejvic_posluchacu = max(self.nejvic_posluchacu, self.posluchacu)

        async def hraj():
            n = 0
            start = asyncio.get_running_loop().time()
            while True:
                if self.hraje:
                    await ws.send_bytes(struct.pack("<640h", *(
                        int(8000 * math.sin(2 * math.pi * 1000 * (n * 640 + i) / 16000)) for i in range(640))))
                n += 1
                await asyncio.sleep(max(0, start + n * 0.04 - asyncio.get_running_loop().time()))

        uloha = asyncio.create_task(hraj())
        try:
            async for z in ws:
                if z.type is WSMsgType.ERROR:
                    break
        finally:
            self.posluchacu -= 1
            uloha.cancel()
            await asyncio.gather(uloha, return_exceptions=True)
        return ws


if __name__ == "__main__":
    web.run_app(FalesnaStanice().app, port=int(sys.argv[1]) if len(sys.argv) > 1 else 8073)
