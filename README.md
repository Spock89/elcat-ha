# ELCAT pro Home Assistant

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

Pro vlastní automatizace jsou události `elcat_novy_sstv`, `elcat_aprs_zprava`
a `elcat_aprs_hlidana` a akce `elcat.uloz_obrazek` (uloží obrázek do souboru).

## Karta na dashboard

*Konfigurovat → Karta na dashboard* vypíše hotový YAML — jednu kartu,
nebo celou stránku (karta ELCAT, mapa HA s APRS, obrázek, stav stanice).

## SSTV v Médiích

Všechny obrázky ze stanice jsou i v panelu *Média → ELCAT SSTV*.

## Instalace

1. HACS → tři tečky → *Vlastní repozitáře* → adresa tohoto repozitáře,
   kategorie *Integrace*.
2. Najdi **ELCAT**, stáhni a restartuj Home Assistant.
3. *Nastavení → Zařízení a služby → Přidat integraci → ELCAT*.
   Zadej adresu stanice (např. `dietpi.local`), port webu stanice (obvykle
   `8073`) a heslo stanice.

Stanice musí mít verzi 1.5.0 nebo novější (jinak HA ukáže opravu s návodem).

Ikony APRS stanic jsou ze sady [hessu/aprs-symbols](https://github.com/hessu/aprs-symbols)
(stejné jako v ELCAT); stahují se z internetu.

## Volby

- **Ukazovat APRS stanice na mapě HA** – zapne/vypne body na kartě Mapa.
- **Jak staré stanice ukazovat** – v hodinách.

Na kterých kmitočtech a módech dekodéry na stanici poslouchají, se nastavuje
na webové stránce stanice (pravidla `sstv_kmitocty` a `aprs_kmitocty`).
