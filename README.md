# ELCAT pro Home Assistant

**[Česky](#co-přidá) · [English](#english)**

Přijaté **SSTV obrázky** a **APRS stanice** ze stanice ELCAT (Raspberry Pi
u rádia) v Home Assistantu.

## Co přidá

- **SSTV obrázek** – poslední přijatý obrázek (entita `image`).
- **Senzory** – stav dekodérů SSTV a APRS (poslouchá / spí / vypnuto),
  čas posledního SSTV, poslední APRS stanice, počet slyšených stanic.
- **APRS na běžné mapě** (volitelné) – každá stanice s polohou jako dočasný
  bod na kartě *Mapa*. Body nejsou trvalé entity: nezapisují se do registru
  a po pár hodinách bez paketu samy zmizí. Na kartu je přidáš takto:

  ```yaml
  type: map
  geo_location_sources:
    - elcat_aprs
  ```

- **Karta ELCAT** – mapa APRS stanic se stopami a galerie SSTV obrázků.
  Načte se sama, stačí ji přidat na nástěnku:

  ```yaml
  type: custom:elcat-card
  zobrazit: oba      # oba | aprs | sstv
  hodin: 6           # jak staré APRS stanice ukazovat
  obrazku: 12        # kolik SSTV obrázků v galerii
  vyska: 380         # výška mapy v px
  ```

## Stránka ELCAT

V postranním panelu přibude **ELCAT**. Nahoře se přepíná mezi rádiem a skenerem:

- **Displej** – co hraje (název stanice a vysílaný text, jinak kmitočet), mód a stupnice.
  Klepnutím na stupnici se naladí kmitočet, u DAB+ multiplex.
- **Rádio** – ladění po krocích, zadáním kmitočtu nebo kolečkem myši nad číslicí; mód, VFO A/B
  a výkon. V dalších záložkách **SSTV a APRS** (stejná karta jako níže).
- **Skener, DAB+** – stanice jako dlaždice; známou stanici spustí jedno klepnutí.
- **Skener, Ladění** – kmitočet a druh (FM, AM, WFM, USB, LSB, CW).
- **Skener, Sken** – skenovat a zastavit, podržet, přeskočit a vyřadit kanál, naposledy slyšené
  kanály. Skenuje se buď naposledy zadaný sken z ELCATu,
  nebo vybraná pásma a vlastní rozsah (krabička od verze 0.4.6).
- **Přehrávač** – hraje v prohlížeči, i přes internet (zvuk jde přes Home Assistant), nebo na
  vybraném reproduktoru, třeba z Music Assistantu. Na reproduktoru zvuk začne po několika
  sekundách a zůstává zpožděný; na ladění podle sluchu je poslech v prohlížeči.
- **Zprávy** z pagerů a CW.

**Ovládat jde, jen když k zařízení není přihlášený žádný ELCAT** (a rádio nevysílá) – stránka
vždy píše, proč je ovládání zamčené. Povely smí posílat jen správce HA.

Co se na skeneru odsud naladí, na něm zůstane i po zavření stránky, dokud se nedá *Skenovat*.

Hlasem se z Home Assistantu zatím vysílat nedá.

## Automatizace

Entity rádia: **kmitočet**, **mód**, **napájení rádia**, **připojený ELCAT** a přehrávač **Poslech**
(zdroj = reproduktor, na kterém má rádio hrát). Čtou se každých 20 s.

Akce `elcat.naladit` přeladí rádio, třeba večer na SSTV:

```yaml
action: elcat.naladit
data:
  kmitocet: 14.230
  mod: USB
```

Když ke stanici je přihlášený ELCAT nebo rádio vysílá, akce skončí chybou a nic nezmění.

## Zprávy

*Nastavení → Zařízení a služby → ELCAT → Konfigurovat → Zprávy*:

- **Příjemci** – notify entity. Telegram dostane zprávu přímo do chatu,
  SSTV jako fotku. Ostatní (e-mail apod.) jen text.
- **Telefony s aplikací HA** – notifikace s obrázkem.
- **Co posílat** – nový SSTV obrázek, APRS zpráva pro mě, hlídaná stanice,
  nová stanice v okruhu, výpadek stanice nebo rádia.
- **Podmínky** – jen dokončené obrázky, jen se značkou, nejmenší rozestup,
  tichý čas. Co přijde v tichém čase, počká ve frontě a odejde po jeho konci
  (fronta přežije i restart HA).

*Hlídání APRS*: moje značka (zprávy pro ni), hlídané značky, okruh od domova
pro nové stanice.

Když zprávy nechodí: *Vývojářské nástroje → Akce → ELCAT: Zkušební zpráva* hned pošle zkoušku
všem příjemcům a vypíše, co se nepovedlo. Stažená diagnostika integrace ukazuje i to, proč se
poslední SSTV obrázek neposlal (např. podmínka „jen dokončené“ nebo „jen se značkou“).

Pro vlastní automatizace jsou události `elcat_novy_sstv`, `elcat_aprs_zprava`
a `elcat_aprs_hlidana` a akce `elcat.uloz_obrazek` (uloží obrázek do souboru).

## Karta na dashboard

*Konfigurovat → Karta na dashboard* vypíše hotový YAML — jednu kartu,
nebo celou stránku (karta ELCAT, mapa HA s APRS, obrázek, stav stanice).

## V Médiích

V panelu *Média → ELCAT* je živý poslech rádia a všechny SSTV obrázky ze stanice.

## Instalace

1. HACS → tři tečky → *Vlastní repozitáře* → adresa tohoto repozitáře,
   kategorie *Integrace*.
2. Najdi **ELCAT**, stáhni a restartuj Home Assistant.
3. *Nastavení → Zařízení a služby → Přidat integraci → ELCAT → Stanice*.
   Zadej adresu stanice (např. `dietpi.local`), port webu stanice (obvykle
   `8073`) a heslo stanice.

Skener se přidává zvlášť. Krabička musí mít verzi 0.4.5 nebo novější (aktualizuje se
z ELCATu) a zapnuté rozhraní pro Home Assistant — na Pi spusť `elcat` a zvol
*Skener → Rozhraní pro Home Assistant*. Potom *Přidat integraci → ELCAT → Skener*: adresa
krabičky, port `8074` a heslo skeneru. Heslo po síti nejde, stav, povely a zvuk ale šifrované
nejsou — rozhraní je určené pro domácí síť a Tailscale.

Stanice musí mít verzi 1.5.0 nebo novější (jinak HA ukáže opravu s návodem).
Jak stanici nainstalovat: [ELCAT stanice pro Raspberry Pi](https://github.com/Spock89/elcat-releases/releases/tag/stanice).

Ikony APRS stanic jsou ze sady [hessu/aprs-symbols](https://github.com/hessu/aprs-symbols)
(stejné jako v ELCAT); stahují se z internetu.

## Music Assistant

Na stránce ELCAT je (pro správce) oddíl *Music Assistant* s trvalými adresami. Klepnutím se
adresa zkopíruje; v Music Assistantu ji přidej mezi rádia (*Rádia → přidat z adresy*). Adresa se
stanicí (kmitočet, DAB+) skener při spuštění sama naladí, pokud ho zrovna neovládá ELCAT.
Adresy fungují bez přihlášení — chrání je jen dlouhý klíč, který je jejich součástí. Tlačítkem
*Nový klíč* se všechny dosavadní adresy zruší.

## Volby

- **Ukazovat APRS stanice na mapě HA** – zapne/vypne body na kartě Mapa.
- **Jak staré stanice ukazovat** – v hodinách.

Na kterých kmitočtech a módech dekodéry na stanici poslouchají, se nastavuje
na webové stránce stanice (pravidla `sstv_kmitocty` a `aprs_kmitocty`).

---

## English

**SSTV images** and **APRS stations** received by an ELCAT station
(a Raspberry Pi next to the radio) in Home Assistant. The integration's
user interface is in Czech.

### What it adds

- **Radio entities** – frequency, mode, supply voltage, ELCAT connected, and a *Listening*
  media player (its source is the speaker to play on). Action `elcat.naladit` tunes the radio.
- **Scanner** (SDR box, version 0.4.5 or newer) – scan control, manual listening, DAB+,
  last heard channels and pager messages on the ELCAT page; audio in the browser or on a media player.
- **ELCAT page** in the sidebar – radio state, tuning, mode, VFO and power, listening
  in the browser or on a media player (e.g. Music Assistant). Control works only while
  no ELCAT app is logged in to the station; otherwise the page is listen-only.
- **SSTV image** – the latest received picture (`image` entity).
- **Sensors** – SSTV and APRS decoder state (listening / idle / off),
  time of the last SSTV, last APRS station, number of stations heard.
- **APRS on the standard map** (optional) – every station with a position
  as a temporary point on the *Map* card. The points are not permanent
  entities: they are not written to the registry and disappear on their
  own a few hours after the last packet. Add them to the card like this:

  ```yaml
  type: map
  geo_location_sources:
    - elcat_aprs
  ```

- **ELCAT card** – APRS map with tracks and an SSTV gallery. It loads by
  itself, just add it to a dashboard:

  ```yaml
  type: custom:elcat-card
  zobrazit: oba      # oba (both) | aprs | sstv
  hodin: 6           # how old APRS stations to show (hours)
  obrazku: 12        # number of SSTV images in the gallery
  vyska: 380         # map height in px
  ```

### Notifications

*Settings → Devices & services → ELCAT → Configure → Zprávy*:

- **Recipients** – notify entities. Telegram gets the message straight in
  the chat, SSTV as a photo. Others (e-mail etc.) get text only.
- **Phones with the HA app** – notifications with the picture.
- **What to send** – new SSTV image, APRS message for me, watched station,
  new station within a radius, station or radio outage.
- **Conditions** – only finished images, only with a callsign, minimum gap,
  quiet hours. Anything that arrives during quiet hours waits in a queue
  and is sent when they end (the queue survives an HA restart).

*APRS watch*: my callsign (messages to it), watched callsigns, radius
around home for new stations.

If notifications don't arrive: *Developer tools → Actions → ELCAT: Zkušební zpráva* sends a test
to all recipients right away and reports what failed. The integration's downloaded diagnostics also
show why the latest SSTV image wasn't sent (e.g. the "only finished" or "only with callsign" condition).

For your own automations there are the events `elcat_novy_sstv`,
`elcat_aprs_zprava` and `elcat_aprs_hlidana`, and the action
`elcat.uloz_obrazek` (saves an image to a file).

### Dashboard card

*Configure → Karta na dashboard* prints ready-made YAML – a single card or
a whole view (ELCAT card, HA map with APRS, image, station status).

### SSTV in Media

*Media → ELCAT* holds live radio audio and all SSTV images from the station.

### Installation

1. HACS → three dots → *Custom repositories* → this repository's URL,
   category *Integration*.
2. Find **ELCAT**, download it and restart Home Assistant.
3. *Settings → Devices & services → Add integration → ELCAT*.
   Enter the station address (e.g. `dietpi.local`), the station web port
   (usually `8073`) and the station password.

The station must be version 1.5.0 or newer (otherwise HA shows a repair
with instructions). How to install the station:
[ELCAT station for Raspberry Pi](https://github.com/Spock89/elcat-releases/releases/tag/stanice).

APRS station icons come from [hessu/aprs-symbols](https://github.com/hessu/aprs-symbols)
(the same as in ELCAT) and are loaded from the internet.

### Options

- **Show APRS stations on the HA map** – turns the Map points on/off.
- **How old stations to show** – in hours.

Which frequencies and modes the decoders listen on is set on the station's
web page (rules `sstv_kmitocty` and `aprs_kmitocty`).
