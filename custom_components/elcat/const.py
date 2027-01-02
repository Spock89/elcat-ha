"""Konstanty integrace ELCAT."""

from datetime import timedelta

DOMAIN = "elcat"

CONF_NA_MAPE = "na_mape"
CONF_HODIN = "hodin"

VYCHOZI_PORT = 8073
VYCHOZI_PORT_SKENERU = 8074

# Druh zařízení v config entry; starší záznamy ho nemají (= stanice).
CONF_DRUH = "druh"
STANICE = "stanice"
SKENER = "skener"
VYCHOZI_NA_MAPE = True
VYCHOZI_HODIN = 3

INTERVAL = timedelta(seconds=20)

# Zdroj bodů na kartě Mapa (geo_location_sources).
ZDROJ_APRS = "elcat_aprs"

KARTA_URL = "/elcat/elcat-card.js"

# Stránka v postranním panelu.
PANEL_URL = "/elcat/elcat-panel.js"
PANEL_CESTA = "elcat"
PANEL_PRVEK = "elcat-panel"

# Jak často číst stav rádia, když se na něj někdo dívá.
INTERVAL_RADIA = 1.0

# Druhy provozu, které stanice umí nastavit.
MODY = ["LSB", "USB", "CW", "CW-R", "AM", "FM", "FM-N", "DATA-L", "DATA-U", "RTTY"]

# Zvuk z rádia, jak ho posílá stanice.
ZVUK_KMITOCET = 16000

# Událost při novém SSTV obrázku.
UDALOST_SSTV = "elcat_novy_sstv"
SLUZBA_ULOZ = "uloz_obrazek"
SLUZBA_NALADIT = "naladit"
SLUZBA_TEST = "zkusebni_zprava"

# Zprávy
CONF_TELEFONY = "telefony"
CONF_PRIJEMCI = "prijemci"
CONF_DRUHY = "druhy"
CONF_JEN_HOTOVE = "jen_hotove"
CONF_JEN_ZNACKA = "jen_znacka"
CONF_ROZESTUP = "rozestup"
CONF_TICHO = "ticho"
CONF_TICHO_OD = "ticho_od"
CONF_TICHO_DO = "ticho_do"

DRUHY_ZPRAV = ["sstv", "aprs_zprava", "aprs_hlidana", "aprs_okruh", "stanice"]
VYCHOZI_DRUHY = ["sstv", "aprs_zprava", "stanice"]

# Hlídání APRS
CONF_ZNACKA = "znacka"
CONF_HLIDANE = "hlidane"
CONF_OKRUH = "okruh"
CONF_KLID = "klid"
VYCHOZI_KLID = 2

UDALOST_APRS_ZPRAVA = "elcat_aprs_zprava"
UDALOST_APRS_HLIDANA = "elcat_aprs_hlidana"

# Nejstarší stanice, se kterou integrace umí všechno.
MIN_VERZE_STANICE = "1.5.0"
