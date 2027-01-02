# Změny

## 0.9.0

- **Výběr, co se má skenovat** (záložka Sken): pásma podle ELCATu, vlastní rozsah, nebo obojí dohromady, a zapnutí či vypnutí hledání nových kanálů. Běžící sken změnu převezme sám. Potřebuje krabičku 0.4.6; se starší stránka výběr neukáže.
- Vyřazené kanály jde vrátit zpět.

## 0.8.1

- Reproduktor a Music Assistant: po delším tichu (hledání stanic DAB+, přeladění) se náskok zvuku nabere znovu celý. Dosud se pokračovalo s poloviční zásobou a zvuk byl přerušovaný.

## 0.8.0

- **Nová podoba stránky ELCAT.** Nahoře displej s tím, co hraje (název stanice a vysílaný text, jinak kmitočet), pod ním stupnice; klepnutím na ni se naladí kmitočet, u DAB+ multiplex. Ovládání je v záložkách: skener má DAB+, Ladění a Sken, rádio Ladění, SSTV a APRS.
- **Stanice DAB+ jako dlaždice.** Známou stanici spustí jedno klepnutí, i když multiplex zrovna neběží.
- **Jeden přehrávač:** hraje buď tady v prohlížeči, nebo na zvoleném reproduktoru, s jedním tlačítkem a jednou hlasitostí. Změnou místa se zvuk přesune. Na mobilu zůstává přehrávač dole na obrazovce.
- Adresy pro Music Assistant a podrobnosti o zvuku jsou sbalené.
- Příprava na vstupování skenu do hrajícího rádia; volba se objeví, až to bude umět program krabičky.

## 0.7.4

- „Hrát na“ a adresy pro Music Assistant: když přehrávač odebíral zvuk po dávkách a přenos mezitím déle než vteřinu stál, integrace špatně počítala čas a asi po půl minutě začala kousky zvuku zahazovat. Opraveno.
- Přehled pod „Hrát na“ ukazuje i zahozený zvuk.

## 0.7.3

- „Hrát na“ a adresy pro Music Assistant: přehrávač dostane na začátku několik vteřin skutečného zvuku naráz (skener 6 s, rádio 3 s), jako u internetového rádia, a dál zvuk tak, jak přichází. Dosud šel zvuk jen tempem hraní, takže přehrávač neměl žádnou zásobu a každé zakolísání bylo slyšet jako výpadek. Zvuk začne o ten náskok později.

## 0.7.2

- Skener na reproduktoru: hrát se začne až s pětivteřinovou zásobou (DAB+ chodí po dlouhých dávkách), takže opožděná dávka už není slyšet jako díra. Zvuk je o to později.
- Skener: pod „Hrát na“ je přehled, kdo si zvuk pro reproduktor bere a jak (kolik se poslalo, kolik z toho bylo ticho, zdržení) — pro hledání, proč reproduktor nehraje. Je i ve stažené diagnostice.
- Měřič „zvuk z krabičky“ počítá správně i dávky.

## 0.7.1

- Skener v prohlížeči: DAB+ a FM rozhlas mají větší zásobu (dekodér DAB+ vydává zvuk po dávkách dlouhých i přes vteřinu), takže hrají bez děr, jen o pár vteřin později.
- Skener: stránka už se každých pár vteřin nepřekresluje, když se u krabičky nic nemění.
- Měřič „zvuk z krabičky“ už dávky nepočítá jako víc než 100 %.

## 0.7.0

- **Music Assistant:** na stránce ELCAT je oddíl s trvalými adresami, které jdou přidat do knihovny Music Assistantu jako rádia (Rádia → přidat z adresy): živý zvuk rádia a skeneru, právě naladěný kmitočet a stanice DAB+, které už skener jednou ukázal. Spuštěním se skener sám naladí, pokud ho neovládá ELCAT. Adresy fungují bez přihlášení, chrání je klíč, který jde na stránce vyměnit; oddíl vidí jen správce.
- Skener: při poslechu stránka ukazuje, kolik zvuku z krabičky dorazilo (100 % = plynule).
- „Hrát na“: přehrávač dostane na začátku tři vteřiny náskoku, takže kolísání sítě neslyší jako výpadky (hraje o to později); na stránce přibyla hlasitost zvoleného přehrávače.
- Skener v prohlížeči: rozhlas (DAB+, FM) se už nezahazuje, když zvuk přijde po větších dávkách.

## 0.6.0

- **Skener** (krabička s SDR) jako další zařízení: *Přidat integraci → ELCAT → Skener*. Potřebuje krabičku 0.4.5 nebo novější a na ní zapnuté rozhraní pro Home Assistant (na Pi `elcat` → Skener). Home Assistant se pro krabičku nepočítá jako ELCAT.
- Na stránce ELCAT přibyl přepínač zařízení a u skeneru: co právě hraje, skenovat / zastavit, podržet, přeskočit, vyřadit, ruční poslech (FM, AM, WFM, SSB, CW), DAB+, naposledy slyšené kanály a zprávy (pagery, CW).
- Skener jde poslouchat v prohlížeči i na přehrávačích stejně jako rádio. Ovládat jde, jen když k němu není přihlášený žádný ELCAT.
- Entity skeneru: činnost, připojený ELCAT, teplota Pi a přehrávač „Poslech“.
- Zvuk pro přehrávače jde plynule podle hodin, krátké výpadky sítě ho nerozházejí.

## 0.5.0

- Nové entity: kmitočet a mód aktivního VFO, napájení rádia ve voltech a „Připojený ELCAT“ (dokud je zapnuto, z HA rádio ovládat nejde).
- Rádio jako přehrávač („Poslech“): jako zdroj se zvolí reproduktor a tlačítkem se na něm poslech zapne nebo vypne, i z automatizace.
- Nová akce „Naladit“ (`elcat.naladit`): kmitočet, mód a VFO. Platí stejné pravidlo jako na stránce — jen když není přihlášený žádný ELCAT a rádio nevysílá.

## 0.4.0

- Nová stránka **ELCAT** v postranním panelu: kmitočet, druhý VFO, mód, S-metr, napájení a vysílání rádia u stanice; pod tím APRS a SSTV.
- Ovládání rádia z HA: ladění (kroky, zadání kmitočtu, kolečko myši nad číslicí), mód, VFO A/B, výkon. Jde jen tehdy, když ke stanici není přihlášený žádný ELCAT a rádio zrovna nevysílá; ovládat smí správce HA, poslouchat každý přihlášený.
- Poslech rádia v prohlížeči přes Home Assistant a tlačítko „Hrát“ pro přehrávače (Music Assistant i jiné). Na stanici jde vždy jedno spojení, ať poslouchá kdokoli.
- V Médiích je vedle SSTV i položka „Rádio živě“.

## 0.3.2

- Telegram v novějších Home Assistantech: příjemce se předává jako notify entita (`entity_id`) — parametr `target` HA odstranil, a proto zprávy do Telegramu vůbec neodcházely. Starší HA dál fungují (záložní tvar `chat_id` / `target`).

## 0.3.1

- Zprávy po SSTV: obrázek, kterému chybí jen pár řádků na konci (dekodér ho ohlásí jako přerušený), se bere jako hotový — dřív ho volba „jen dokončené“ tiše zahodila.
- Každý příjemce zvlášť: jeden neexistující nebo rozbitý příjemce už nezastaví ostatní; chyby se píšou do logu.
- Telegram: když nejde poslat obrázek, pošle se aspoň text.
- Neodeslaná zpráva zůstane ve frontě a zkusí se znovu (až 5×) — dřív se ztratila.
- Plná noční fronta zahazuje nejdřív méně důležité zprávy (stanice v okruhu), ne zprávy pro mě.
- APRS zprávy se nehlásí dvakrát, když je odesílatel opakuje.
- Nová akce „Zkušební zpráva“ (`elcat.zkusebni_zprava`) — hned pošle zkoušku s posledním SSTV všem příjemcům a vrátí, co se povedlo. Diagnostika ukazuje poslední odeslanou zprávu, poslední chybu a proč se poslední SSTV neposlalo.
- Média: plné SSTV obrázky se zase načítají; karta z generátoru míří na správnou stanici; IPv6 adresa stanice; obrázky v kartě po 24 h nezmizí; galerie jde ovládat klávesnicí.

## 0.3.0

- Zprávy přímo z integrace (Volby → Zprávy): Telegram (SSTV jako fotka do chatu), telefon s aplikací HA (s obrázkem), ostatní notify entity (text).
- Podmínky: jen dokončené / jen se značkou, nejmenší rozestup, tichý čas s frontou — co přijde v noci, odejde ráno.
- Hlídání APRS: zprávy pro mou značku, hlídané značky, nové stanice v okruhu (události `elcat_aprs_zprava`, `elcat_aprs_hlidana`).
- Stav stanice: rádio připojeno, vysílá, teplota Pi, výpadky zvuku, SSTV dnes; zpráva při výpadku stanice nebo rádia.
- Pravidla dekodérů (kmitočty SSTV a APRS) jako textové entity — dají se měnit i automatizací.
- SSTV obrázky v panelu Média.
- Karta na dashboard (Volby → Karta na dashboard): jedna karta nebo celá stránka jako YAML.
- Oprava v Opravách, když je stanice zastaralá. Potřebuje stanici 1.5.0.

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
