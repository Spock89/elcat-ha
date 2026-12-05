"""Konstanty integrace ELCAT."""

from datetime import timedelta

DOMAIN = "elcat"

CONF_NA_MAPE = "na_mape"
CONF_HODIN = "hodin"

VYCHOZI_PORT = 8073
VYCHOZI_NA_MAPE = True
VYCHOZI_HODIN = 3

INTERVAL = timedelta(seconds=20)

# Zdroj bodů na kartě Mapa (geo_location_sources).
ZDROJ_APRS = "elcat_aprs"

KARTA_URL = "/elcat/elcat-card.js"

# Událost při novém SSTV obrázku.
UDALOST_SSTV = "elcat_novy_sstv"
SLUZBA_ULOZ = "uloz_obrazek"
