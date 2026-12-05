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

## SSTV obrázek jako zpráva

Při každém novém obrázku vznikne událost `elcat_novy_sstv` (mód, značka,
čas, kmitočet, jméno souboru). Hotový plán automatizace pro notifikaci do
telefonu s obrázkem:

[![Importovat plán](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2FSpock89%2Felcat-ha%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Felcat%2Fsstv_zprava.yaml)

Pro Telegram, e-mail a jiné služby, které chtějí soubor, je akce
`elcat.uloz_obrazek` — uloží obrázek (poslední nebo zadaný) do souboru:

```yaml
- action: elcat.uloz_obrazek
  data:
    cesta: /config/www/elcat/posledni.png
- action: telegram_bot.send_photo
  data:
    file: /config/www/elcat/posledni.png
    caption: "SSTV {{ trigger.event.data.mod }}"
```

## Instalace

1. HACS → tři tečky → *Vlastní repozitáře* → adresa tohoto repozitáře,
   kategorie *Integrace*.
2. Najdi **ELCAT**, stáhni a restartuj Home Assistant.
3. *Nastavení → Zařízení a služby → Přidat integraci → ELCAT*.
   Zadej adresu stanice (např. `dietpi.local`), port webu stanice (obvykle
   `8073`) a heslo stanice.

Stanice musí mít verzi 1.3.0 nebo novější.

Ikony APRS stanic jsou ze sady [hessu/aprs-symbols](https://github.com/hessu/aprs-symbols)
(stejné jako v ELCAT); stahují se z internetu.

## Volby

- **Ukazovat APRS stanice na mapě HA** – zapne/vypne body na kartě Mapa.
- **Jak staré stanice ukazovat** – v hodinách.

Na kterých kmitočtech a módech dekodéry na stanici poslouchají, se nastavuje
na webové stránce stanice (pravidla `sstv_kmitocty` a `aprs_kmitocty`).
