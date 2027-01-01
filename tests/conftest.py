"""Společné přípravky: falešná stanice ELCAT (aioclient_mock)."""

from __future__ import annotations

import pytest

from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_PORT

from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.elcat.const import DOMAIN

ZAKLAD = "http://stanice.test:8073"
HESLO = "dlouhe-testovaci-heslo"

DEKODERY = {
    "verze": "1.5.0",
    "radio": "ftx1", "stavRadia": "connected", "vysila": False, "bezi": 100,
    "zvuk": {"zapnuto": True, "preteceni": 2, "zahozeno": 0, "dekoderyVynechaly": 0, "chyba": ""},
    "teplota": 47.2, "sstvDnes": 3,
    "sstv": {"zapnuto": True, "posloucha": True, "kanal": "main", "kmitocetHz": 14230000, "pravidla": "14.230 USB"},
    "aprs": {"zapnuto": True, "posloucha": False, "pravidla": "144.800 FM"},
    "aprsStanic": 2,
    "posledniSSTV": {"cas": "2026-12-05T08:00:00Z", "mod": "Scottie 1", "radku": 256, "vyska": 256,
                     "hotovo": True, "soubor": "20261205-080000_Scottie1.png", "znacka": "OK1ABC"},
    "posledniAPRS": {"od": "OK1XYZ-9", "info": "!5005.00N/01425.00E>test", "cas": "2026-12-05T08:05:00Z"},
}

APRS = {
    "stanice": [
        {"znacka": "OK1XYZ-9", "naposledy": "2026-12-05T08:05:00Z", "pocet": 3, "lat": 50.08, "lon": 14.42,
         "stopa": [[50.07, 14.41], [50.08, 14.42]], "paket": "test", "cesta": ["WIDE1-1"], "komentar": "mobil"},
        {"znacka": "OK2BEZ", "naposledy": "2026-12-05T07:55:00Z", "pocet": 1, "stopa": [], "paket": ">status", "cesta": []},
    ],
    "pakety": [],
    "zpravy": [],
}


STAV = {"radio": "ftx1", "stavRadia": "connected", "vysila": False, "ovladani": True, "klienti": [],
        "kmitocetA": 14230000, "kmitocetB": 144800000, "vfo": "A", "mod": "USB", "napeti": 13.8}


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Povolit custom_components v testech."""
    return


@pytest.fixture
def stanice(aioclient_mock):
    """Falešná stanice, která odpovídá jako skutečná."""
    aioclient_mock.get(f"{ZAKLAD}/api/dekodery", json=DEKODERY)
    aioclient_mock.get(f"{ZAKLAD}/api/stav", json=STAV)
    aioclient_mock.get(f"{ZAKLAD}/api/aprs", json=APRS)
    aioclient_mock.get(f"{ZAKLAD}/api/sstv", json={"obrazky": [DEKODERY["posledniSSTV"]]})
    aioclient_mock.get(f"{ZAKLAD}/sstv/20261205-080000_Scottie1.png", content=b"\x89PNG-test")
    return aioclient_mock


@pytest.fixture
def entry() -> MockConfigEntry:
    return MockConfigEntry(
        domain=DOMAIN,
        title="ELCAT stanice.test",
        unique_id="stanice.test:8073",
        data={CONF_HOST: "stanice.test", CONF_PORT: 8073, CONF_PASSWORD: HESLO},
    )
