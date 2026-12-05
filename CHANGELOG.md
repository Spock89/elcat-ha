# Změny

## 0.2.0

- Ikony APRS stanic stejné jako v ELCAT — na kartě ELCAT i na běžné mapě HA.
- Čitelné popisy stanic (u Mic-E bez komentáře se neukazují nečitelná data), teplota zaokrouhlená.
- Galerie SSTV v kartě: procházení šipkami, klávesami a přejetím prstem.
- Událost `elcat_novy_sstv` při každém novém obrázku a plán automatizace pro notifikaci do telefonu s obrázkem.
- Akce `elcat.uloz_obrazek` — uloží obrázek do souboru (Telegram, e-mail).
- Nesmyslné polohy filtruje stanice (od verze 1.4.0).

## 0.1.1

- Mapa v kartě: dlaždice OpenStreetMap se načítají (dřív je OSM blokoval).

## 0.1.0

- Poslední SSTV obrázek, senzory dekodérů SSTV a APRS, poslední APRS stanice a jejich počet.
- APRS stanice volitelně na běžné kartě Mapa jako dočasné body (bez trvalých entit).
- Karta `custom:elcat-card` s mapou APRS a galerií SSTV.
- Potřebuje stanici ELCAT 1.3.0 nebo novější.
