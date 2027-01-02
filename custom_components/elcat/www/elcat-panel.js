/*
 * Stránka ELCAT v postranním panelu Home Assistantu.
 *
 * Nahoře displej se stupnicí (co hraje), pod ním záložky s ovládáním:
 * rádio má Ladění, SSTV a APRS (stejná karta jako na dashboard, elcat-card.js),
 * skener DAB+, Ladění a Sken. Vedle přehrávač: hraje tady, nebo na reproduktoru.
 *
 * Všechno jde přes Home Assistant, na stanici se prohlížeč nepřipojuje.
 */

const KMITOCET_ZVUKU = 16000;
const KROKY = [10, 100, 1000, 5000, 12500, 25000, 100000];
const KROKY_SKENERU = [1000, 5000, 6250, 8333.333, 12500, 25000, 100000];
const BLOKY_DAB = ["5A", "5B", "5C", "5D", "6A", "6B", "6C", "6D", "7A", "7B", "7C", "7D", "8A", "8B", "8C", "8D", "9A", "9B", "9C", "9D",
  "10A", "10B", "10C", "10D", "11A", "11B", "11C", "11D", "12A", "12B", "12C", "12D", "13A", "13B", "13C", "13D", "13E", "13F"];
const UMI_PREHRAT = 512;                 // MediaPlayerEntityFeature.PLAY_MEDIA

// Středy bloků DAB (Hz).
const HZ_DAB = Object.fromEntries(BLOKY_DAB.map((b, i) => [b, [174.928, 176.64, 178.352, 180.064, 181.936, 183.648, 185.36, 187.072, 188.928, 190.64, 192.352, 194.064,
  195.936, 197.648, 199.36, 201.072, 202.928, 204.64, 206.352, 208.064, 209.936, 211.648, 213.36, 215.072, 216.928, 218.64, 220.352, 222.064,
  223.936, 225.648, 227.36, 229.072, 230.784, 232.496, 234.208, 235.776, 237.488, 239.2][i] * 1e6]));
// Radioamatérská pásma pro stupnici rádia (Hz).
const PASMA = [[1.81, 2], [3.5, 3.8], [5.25, 5.45], [7, 7.2], [10.1, 10.15], [14, 14.35], [18.068, 18.168], [21, 21.45], [24.89, 24.99], [28, 29.7],
  [50, 52], [70, 70.5], [144, 146], [430, 440]].map((p) => p.map((x) => x * 1e6));

const TEXTY = {
  cs: {
    nacitam: "Načítám…", zadna: "Žádné zařízení ELCAT není připojené.", zarizeniPopis: "Zařízení",
    zamek: {
      nedostupna: "Zařízení neodpovídá", radio: "Rádio není připojené", vypnuto: "Ovládání je vypnuté v nastavení stanice",
      elcat: "Ovládá ELCAT, odtud jen poslech", vysila: "Při vysílání se neladí", spravce: "Ovládat smí jen správce HA",
    },
    volne: "Ovládání volné", vysilaTx: "Vysílá", signal: "Signál", krok: "krok", krokPo: "krok", dolu: "Ladit dolů o krok", nahoru: "Ladit nahoru o krok",
    kmitocet: "Kmitočet v MHz", naladit: "Naladit", mod: "Mód", vykon: "výkon ve wattech", nastavit: "Nastavit W",
    zalozky: { dab: "DAB+", ladeni: "Ladění", sken: "Sken", sstv: "SSTV", aprs: "APRS" },
    zarizeni: { stanice: "Rádio", skener: "Skener" }, poslech: "Poslech",
    tady: "Tady", naReproduktoru: "Na reproduktoru", ostatni: "Ostatní přehrávače", zadny: "Žádný reproduktor", hlasitost: "Hlasitost", hrat: "Hrát", stop: "Zastavit",
    spoustim: "Spouštím, zvuk začne za pár vteřin…", hrajeTam: "Hraje, pár vteřin za vysíláním", hrajeJine: "Hraje něco jiného: {n}",
    pripojuji: "Připojuji…", hraje: "Hraje bez výpadku", vypadky: "Hraje, výpadků {n}", ticho: "Připojeno, čeká se na provoz",
    ceka: "Připojeno, ale zvuk nepřichází", preruseno: "Spojení se přerušilo, zkouším znovu…", nejde: "Prohlížeč neumí přehrát zvuk ze sítě",
    hlasit: "Pípnout při rozpadu spojení", spatny: "Zadej kmitočet v MHz, třeba 14,074", mimo: "Kmitočet mimo rozsah", spatnyVykon: "Zadej výkon ve wattech",
    kolecko: "Kolečkem myši nad číslicí kmitočtu ladíš tu číslici. Naladit jde i klepnutím na stupnici.",
    stupnicePopis: "Naladit jde i klepnutím na stupnici. Modré tečky jsou kanály, kde byl naposledy provoz.",
    cinnost: { skenuje: "Skenuje", posloucha: "Poslouchá", dekoduje: "Dekóduje", klid: "V klidu" }, nadSumem: "{n} dB nad šumem",
    skenovat: "Skenovat", zastavitSken: "Zastavit sken", podrzet: "Podržet", pustit: "Pustit", preskocit: "Přeskočit", vyradit: "Vyřadit",
    samostatne: "Příjem bez ELCATu", nenisken: "Skenování zatím žádný ELCAT nezadal. Spusť ho jednou z ELCATu, pak půjde i odsud.",
    vyraditPopis: "Kanál se ve skenu dál vynechává", kanalu: "{n} kanálů", kolo: "kolo {s} s", praveHraje: "právě hraje", poslouchej: "Poslouchat",
    coSken: "Co skenovat", jakoElcat: "Jako naposledy z ELCATu", vlastniRozsah: "Vlastní rozsah v MHz", od: "od", doo: "do", hledatNove: "Hledat ve výběru i nové kanály",
    vyberPopis: "Číslo u pásma říká, kolik v něm krabička zná kanálů s nadějí na hovor. Práh, dozvuk a ostatní nastavení zůstává podle ELCATu.",
    nicVyber: "Ve výběru není žádný známý kanál. Zapni hledání nových kanálů.", nelzeSken: "ELCAT zatím žádný sken nezadal, vyber pásmo.", nelzePovel: "Krabička povel odmítla",
    vyrazene: "Vyřazené kanály ({n})", vratit: "Vrátit",
    vstup: "Co sken zachytí, pustit do hrajícího rádia", vstoupil: "Ze skenu: {k}",
    blok: "Vyber multiplex", hledat: "Najít stanice", hledam: "Hledám {h}/{c}, {b}", stanic: "stanic: {n}", vseBloky: "Ostatní bloky", nalezene: "Nalezené",
    zadneStanice: "V tomhle multiplexu zatím žádné stanice neznám. Vyber jiný, nebo dej Najít stanice.",
    slyseno: "Naposledy slyšeno", nicSlyseno: "Zatím nic.", zpravy: "Zprávy", nicZpravy: "Zatím žádná. Objeví se tu zprávy z pagerů a CW.",
    podrobnosti: "Podrobnosti o zvuku", dodavka: "Zvuk z krabičky {p} %", teplota: "teplota Pi {c} °C", verze: "program {v}", zasoba: "Zásoba v prohlížeči {ms} ms",
    odberBezi: "běží", odber: "Posláno {z} s, z toho ticho {t} s, děr {d}, zahozeno {x} s, zdržení {p} s",
    ma: "Adresy pro Music Assistant", maPopis: "Trvalé adresy do knihovny Music Assistantu (Rádia, přidat z adresy). Stanici si skener po spuštění sám naladí, pokud ho neovládá ELCAT. Adresa funguje bez přihlášení, chrání ji jen klíč v ní.",
    maZive: { stanice: "Rádio živě", skener: "Skener živě (co zrovna běží)" }, maKopirovat: "Kopírovat", maHotovo: "Zkopírováno: {n}", maRucne: "Zkopíruj ručně:",
    maNovy: "Nový klíč", maDotaz: "Všechny dosavadní adresy přestanou platit a v Music Assistantu je bude třeba přidat znovu. Pokračovat?",
  },
  en: {
    nacitam: "Loading…", zadna: "No ELCAT device is connected.", zarizeniPopis: "Devices",
    zamek: {
      nedostupna: "Device is not responding", radio: "Radio is not connected", vypnuto: "Control is disabled in station settings",
      elcat: "Controlled by ELCAT, listening only", vysila: "No tuning while transmitting", spravce: "Only HA administrators can control",
    },
    volne: "Control available", vysilaTx: "Transmitting", signal: "Signal", krok: "step", krokPo: "step", dolu: "Tune down one step", nahoru: "Tune up one step",
    kmitocet: "Frequency in MHz", naladit: "Tune", mod: "Mode", vykon: "power in watts", nastavit: "Set W",
    zalozky: { dab: "DAB+", ladeni: "Tuning", sken: "Scan", sstv: "SSTV", aprs: "APRS" },
    zarizeni: { stanice: "Radio", skener: "Scanner" }, poslech: "Listening",
    tady: "Here", naReproduktoru: "On a speaker", ostatni: "Other players", zadny: "No speaker", hlasitost: "Volume", hrat: "Play", stop: "Stop",
    spoustim: "Starting, audio begins in a few seconds…", hrajeTam: "Playing, a few seconds behind live", hrajeJine: "Playing something else: {n}",
    pripojuji: "Connecting…", hraje: "Playing without dropouts", vypadky: "Playing, dropouts: {n}", ticho: "Connected, waiting for traffic",
    ceka: "Connected, but no audio arrives", preruseno: "Connection lost, retrying…", nejde: "This browser cannot play network audio",
    hlasit: "Beep when the connection is lost", spatny: "Enter a frequency in MHz, e.g. 14.074", mimo: "Frequency out of range", spatnyVykon: "Enter power in watts",
    kolecko: "Scroll over a digit of the frequency to tune that digit. You can also click the scale to tune.",
    stupnicePopis: "You can also click the scale to tune. Blue dots are channels with recent traffic.",
    cinnost: { skenuje: "Scanning", posloucha: "Listening", dekoduje: "Decoding", klid: "Idle" }, nadSumem: "{n} dB above noise",
    skenovat: "Scan", zastavitSken: "Stop scan", podrzet: "Hold", pustit: "Release", preskocit: "Skip", vyradit: "Exclude",
    samostatne: "Reception without ELCAT", nenisken: "No ELCAT has set up a scan yet. Start it once from ELCAT, then it works from here too.",
    vyraditPopis: "The scan will skip this channel from now on", kanalu: "{n} channels", kolo: "cycle {s} s", praveHraje: "playing now", poslouchej: "Listen",
    coSken: "What to scan", jakoElcat: "As last set in ELCAT", vlastniRozsah: "Custom range in MHz", od: "from", doo: "to", hledatNove: "Also look for new channels in the selection",
    vyberPopis: "The number shows how many channels with a chance of speech the box knows in the band. Threshold, hang time and other settings stay as set in ELCAT.",
    nicVyber: "No known channel in the selection. Turn on looking for new channels.", nelzeSken: "ELCAT has not set up a scan yet, choose a band.", nelzePovel: "The box rejected the command",
    vyrazene: "Excluded channels ({n})", vratit: "Restore",
    vstup: "Let scan catches break into the playing radio", vstoupil: "From scan: {k}",
    blok: "Choose a multiplex", hledat: "Find stations", hledam: "Searching {h}/{c}, {b}", stanic: "stations: {n}", vseBloky: "Other blocks", nalezene: "Found",
    zadneStanice: "No stations known in this multiplex yet. Choose another one, or use Find stations.",
    slyseno: "Last heard", nicSlyseno: "Nothing yet.", zpravy: "Messages", nicZpravy: "None yet. Pager and CW messages appear here.",
    podrobnosti: "Audio details", dodavka: "Audio from the box {p} %", teplota: "Pi temperature {c} °C", verze: "software {v}", zasoba: "Browser buffer {ms} ms",
    odberBezi: "running", odber: "Sent {z} s, silence {t} s, gaps {d}, dropped {x} s, lag {p} s",
    ma: "Addresses for Music Assistant", maPopis: "Permanent addresses for the Music Assistant library (Radio, add from URL). The scanner tunes the station itself when played, unless ELCAT controls it. The address works without login and is protected only by the key in it.",
    maZive: { stanice: "Radio live", skener: "Scanner live (whatever is on)" }, maKopirovat: "Copy", maHotovo: "Copied: {n}", maRucne: "Copy manually:",
    maNovy: "New key", maDotaz: "All current addresses stop working and have to be added to Music Assistant again. Continue?",
  },
};

const uloz = (k, v) => { try { localStorage.setItem("elcat." + k, v); } catch (e) { /* soukromé okno */ } };
const nacti = (k, v) => { try { return localStorage.getItem("elcat." + k) ?? v; } catch (e) { return v; } };
const esc = (t) => String(t ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

/* ——— Poslech v prohlížeči ———
 * Spojení je obousměrné a zprávy má stejné jako stanice (ptt1/ptt0, tx1/tx0),
 * aby se sem dal později přidat mikrofon. Teď se jen poslouchá. */
class Poslech {
  constructor(adresa, hlas) {
    this._adresa = adresa;               // async () => wss://…
    this._hlas = hlas;                   // (stav, údaje)
    this.chce = false;
    this.pipat = true;
    this.napred = 0.6;                   // kolik sekund zvuku navíc smí čekat (sken posílá začátek hovoru naráz)
    this.nejvicZasoba = 0.6;             // kam až smí zásoba po výpadcích vyrůst
    this.zakladZasoba = 0.15;            // s čím se začíná a kam se po klidu vrací
    this.prerusovany = false;            // skener: mezi zastávkami je ticho a pak přijde víc zvuku naráz
  }

  set hlasitost(v) { this._hlasitost = v; if (this._zesil) this._zesil.gain.value = this._zisk(); }
  _zisk() { return Math.pow(this._hlasitost / 100, 2) * 2; }

  spust() {
    const AC = window.AudioContext || window.webkitAudioContext;
    if (!AC) { this._hlas("nejde"); return; }
    this.chce = true;
    this._ctx = new AC();
    this._zesil = this._ctx.createGain();
    this._zesil.gain.value = this._zisk();
    this._zesil.connect(this._ctx.destination);
    this._ctx.resume();
    this._dalsi = 0; this._prislo = 0; this._der = 0; this._zasoba = 0.15; this._posledniDera = 0;
    this._posledniRamec = 0; this._ok = true;
    this._hlidac = setInterval(() => this._hlidej(), 500);
    this._probuzeni = () => { if (!document.hidden && this._ctx && this._ctx.state !== "running") this._ctx.resume(); };
    document.addEventListener("visibilitychange", this._probuzeni);
    this._pripoj();
  }

  zastav() {
    this.chce = false;
    clearTimeout(this._znovu); clearInterval(this._hlidac);
    document.removeEventListener("visibilitychange", this._probuzeni);
    const ws = this._ws; this._ws = null;
    if (ws) ws.close();
    if (this._ctx) this._ctx.close();
    this._ctx = null; this._zesil = null;
    this._hlas("stop");
  }

  async _pripoj() {
    clearTimeout(this._znovu);
    if (!this.chce) return;
    this._hlas("pripojuji");
    let adresa;
    try { adresa = await this._adresa(); } catch (e) { this._zkusZnovu(); return; }
    if (!this.chce || this._ws) return;
    const ws = new WebSocket(adresa);
    this._ws = ws;
    ws.binaryType = "arraybuffer";
    ws.onopen = () => { this._otevreno = Date.now(); };
    ws.onmessage = (e) => {
      if (ws !== this._ws || !this._ctx) return;
      if (e.data instanceof ArrayBuffer) this._prehraj(e.data);
      else if (e.data.startsWith("fmt ")) [this._kmitocet, this._kanalu] = e.data.slice(4).split(" ").map(Number);
    };
    ws.onclose = () => { if (ws !== this._ws) return; this._ws = null; this._zkusZnovu(); };
  }

  _zkusZnovu() {
    if (!this.chce) return;
    this._hlas("preruseno");
    clearTimeout(this._znovu);
    this._znovu = setTimeout(() => this._pripoj(), 2000);
  }

  _hlidej() {
    const ted = Date.now();
    if (this._ws && this._ws.readyState === 1 && ted - Math.max(this._posledniRamec, this._otevreno || 0) > 2000) this._hlas(this.prerusovany ? "ticho" : "ceka");
    if (!this._posledniRamec || this.prerusovany) return;
    const ok = ted - this._posledniRamec < 2000;
    if (ok === this._ok) return;
    this._ok = ok;
    if (this.pipat) this._pipni(ok ? [440, 660] : [660, 440]);
  }

  _pipni(tony) {
    const c = this._ctx;
    if (!c || c.state !== "running" || !this._hlasitost) return;
    tony.forEach((f, i) => {
      const o = c.createOscillator(), g = c.createGain(), t = c.currentTime + i * 0.15;
      o.frequency.value = f;
      g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(0.05, t + 0.02); g.gain.linearRampToValueAtTime(0, t + 0.12);
      o.connect(g); g.connect(c.destination); o.start(t); o.stop(t + 0.13);
    });
  }

  _prehraj(data) {
    this._posledniRamec = Date.now();
    const v = new Int16Array(data), c = this._ctx, kan = this._kanalu || 1, hz = this._kmitocet || KMITOCET_ZVUKU, n = v.length / kan;
    let buf;
    if (!this._maly) {
      try {
        buf = c.createBuffer(kan, n, hz);
        for (let k = 0; k < kan; k++) { const d = buf.getChannelData(k); for (let i = 0; i < n; i++) d[i] = v[i * kan + k] / 32768; }
      } catch (e) { this._maly = true; }
    }
    if (this._maly) {                    // starší prohlížeč neumí nízké vzorkování: roztáhnout na trojnásobek
      buf = c.createBuffer(kan, n * 3, hz * 3);
      for (let k = 0; k < kan; k++) {
        const d = buf.getChannelData(k);
        for (let i = 0; i < n; i++) {
          const x = v[i * kan + k] / 32768, y = ((i + 1 < n ? v[(i + 1) * kan + k] : v[i * kan + k]) / 32768 - x) / 3;
          d[3 * i] = x; d[3 * i + 1] = x + y; d[3 * i + 2] = x + 2 * y;
        }
      }
    }
    // Zásoba se řídí sama: po výpadku povyroste, po minutě klidu zase klesá.
    const t = c.currentTime;
    if (this._dalsi < t + 0.02) {
      if (this._prislo > 5 && (!this.prerusovany || this.nejvicZasoba > 1)) { this._der++; this._zasoba = Math.min(this.nejvicZasoba, Math.max(this._zasoba, this.zakladZasoba) + (this.nejvicZasoba > 1 ? 0.5 : 0.1)); this._posledniDera = t; }
      this._zasoba = Math.min(this.nejvicZasoba, Math.max(this._zasoba, this.zakladZasoba));
      this._dalsi = t + this._zasoba;
    } else if (this._zasoba > this.zakladZasoba && t - this._posledniDera > 60) {
      this._zasoba = Math.max(this.zakladZasoba, this._zasoba - 0.05); this._posledniDera = t;
    }
    if (this._dalsi > t + this._zasoba + this.napred) return;    // síť vychrlila moc naráz → zahodit, ať neroste zpoždění
    const z = c.createBufferSource();
    z.buffer = buf; z.connect(this._zesil); z.start(this._dalsi);
    this._dalsi += buf.duration;
    this._prislo++;
    if (this._prislo % 25 === 1) this._hlas("hraje", { ms: Math.round((this._dalsi - t) * 1000), n: this._der });
  }
}

class ElcatPanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._stav = null;
    this._chybaDo = 0;
    this._spousteno = {};                // přehrávač → do kdy se čeká, že začne hrát
  }

  set hass(h) {
    const prvni = !this._hass;
    this._hass = h;
    if (prvni) this._start();
    const m = this.shadowRoot.querySelector("ha-menu-button");
    if (m) m.hass = h;
    if (this._karty) Object.values(this._karty).forEach((k) => { k.hass = h; });
    this._prehravace();
  }

  set narrow(n) { this._narrow = n; const m = this.shadowRoot.querySelector("ha-menu-button"); if (m) m.narrow = n; }

  get _t() { return TEXTY[(this._hass?.language || "cs").startsWith("cs") ? "cs" : "en"]; }
  _(id) { return this.shadowRoot.getElementById(id); }

  connectedCallback() {
    this._rozmer ??= new ResizeObserver(() => this._sirka());
    this._rozmer.observe(this);
    if (this._hass && this._entry) this._odebirej();
  }

  disconnectedCallback() {
    this._rozmer?.disconnect();
    this._poslech?.chce && this._poslech.zastav();
    this._odhlas();
  }

  // Rozvržení podle skutečného místa (postranní lišta HA bere různě), ne podle okna.
  _sirka() {
    const uzka = this.clientWidth < 860;
    this.classList.toggle("uzka", uzka);
    if (this._stav) this._kresliStupnici();
  }

  async _start() {
    this._kostra();
    this._poslech = new Poslech(() => this._adresaPoslechu(), (s, u) => this._zvukStav(s, u));
    this._poslech.hlasitost = +nacti("hlasitost", "80");
    this._poslech.pipat = nacti("pipat", "1") === "1";
    let d;
    try { d = await this._hass.callWS({ type: "elcat/stanice" }); } catch (e) { this._("prazdno").textContent = this._t.zadna; return; }
    this._stanice = d.stanice; this._mody = d.mody; this._druhy = d.poslech;
    if (!d.stanice.length) { this._("prazdno").textContent = this._t.zadna; return; }
    const minula = nacti("stanice", "");
    this._entry = (d.stanice.find((s) => s.entry_id === minula) || d.stanice.find((s) => s.pripojena) || d.stanice[0]).entry_id;
    this._obsah();
    this._odebirej();
  }

  // ——— Stav ———
  async _odebirej() {
    this._odhlas();
    const entry = this._entry, cislo = (this._cisloOdberu = (this._cisloOdberu || 0) + 1);
    this._posledni = Date.now();
    // Po obnovení integrace v HA odběr zmlkne — po 6 s ticha se přihlásit znovu.
    this._dohled = setInterval(() => {
      if (Date.now() - this._posledni > 6000) { this._ukaz({ dostupna: false, zamek: "nedostupna" }); this._odebirej(); }
    }, 2000);
    try {
      const konec = await this._hass.connection.subscribeMessage(
        (s) => { if (cislo === this._cisloOdberu) { this._posledni = Date.now(); this._ukaz(s); } },
        { type: "elcat/radio", entry_id: entry });
      if (cislo !== this._cisloOdberu || !this.isConnected) konec(); else this._konecOdberu = konec;
    } catch (e) { this._ukaz({ dostupna: false, zamek: "nedostupna" }); }
  }

  _odhlas() {
    clearInterval(this._dohled);
    this._cisloOdberu = (this._cisloOdberu || 0) + 1;
    const k = this._konecOdberu; this._konecOdberu = null;
    if (k) Promise.resolve(k()).catch(() => {});
  }

  get _zamek() {
    if (!this._stav) return "nedostupna";
    return this._stav.zamek || (this._hass.user?.is_admin ? null : "spravce");
  }

  get _zarizeni() { return this._stanice.find((s) => s.entry_id === this._entry); }
  get _skener() { return this._zarizeni?.druh === "skener"; }
  get _carka() { return (1.1).toLocaleString(this._hass.language)[1]; }
  _mhz(hz, mist = 4) { return (hz / 1e6).toFixed(mist).replace(".", this._carka); }
  _des(x) { return Number(x).toFixed(1).replace(".", this._carka); }
  _krokText(k) { return k < 1000 ? k + " Hz" : (k / 1000).toLocaleString(this._hass.language, { maximumFractionDigits: 2 }) + " kHz"; }
  _cas(c) { return new Date(c).toLocaleTimeString(this._hass.language, { hour: "2-digit", minute: "2-digit", second: "2-digit" }); }

  // Text se přepisuje, jen když se změnil (jinak by mizel výběr a zbytečně se překreslovalo).
  _text(id, text) { const el = this._(id); if (el && el.textContent !== text) el.textContent = text; }

  _seznam(jmeno, data, kresli) {
    const klic = JSON.stringify(data ?? null);
    if (this._klice[jmeno] === klic) return;
    this._klice[jmeno] = klic;
    kresli();
  }

  _ukaz(s) {
    const prvni = !this._stav || (!this._stav.dostupna && s.dostupna);
    this._stav = s;
    if (this._skener) this._ukazSkener(s, prvni); else this._ukazRadio(s);
    this._ukazZamek();
    this._kresliStupnici();
  }

  _ukazZamek() {
    const z = this._zamek, t = this._t, el = this._("zamek"), chyba = Date.now() < this._chybaDo;
    const text = chyba ? this._chybaText : z ? t.zamek[z] : t.volne;
    if (el.textContent !== text) { el.textContent = text; el.title = text; }
    el.className = "stavZamku " + (chyba || z === "nedostupna" ? "chyba" : z ? "drzi" : "volne");
    const zavreno = !!z;
    this.shadowRoot.querySelectorAll(".ovl").forEach((e) => { if (e.disabled !== zavreno) e.disabled = zavreno; });
    this._("prijimac").classList.toggle("lze", !zavreno);
  }

  _ukazRadio(s) {
    const t = this._t, b = s.vfo === "B";
    const f = b ? s.kmitocetB : s.kmitocetA, druhy = b ? s.kmitocetA : s.kmitocetB;
    // Po naladění chvíli držet cíl: stanice ještě může poslat starý kmitočet.
    if (this._cil != null && (f === this._cil || Date.now() - this._cilKdy > 2500) && !this._ladim) this._cil = null;
    this._kresliKmitocet(this._cil ?? f);
    this._text("vpravo", s.mod || "—");
    this._text("vpravo2", druhy == null ? "" : `VFO ${b ? "A" : "B"} ${this._mhz(druhy, 5)}`);
    const pct = (x) => Math.round(x * 100) + " %", r = this._("radek2");
    this._text("radek2", (s.vysila
      ? [t.vysilaTx, s.vykonMetr != null && "PWR " + pct(s.vykonMetr), s.psv != null && "SWR " + this._des(s.psv)]
      : [s.vfo && "VFO " + s.vfo, s.vykon != null && s.vykon + " W", s.napeti != null && this._des(s.napeti) + " V", s.radio]).filter(Boolean).join(", "));
    r.classList.toggle("vysila", !!s.vysila);
    const m = s.sMetr;
    this._text("smetr", m == null ? "—" : m <= 9 ? "S" + m : "S9+" + (m - 9) * 10);
    this._("smetrPruh").style.width = (m == null ? 0 : Math.min(100, (m / 15) * 100)) + "%";
    const mod = this._("volbaModu"), v = this._("vykon"), ma = this.shadowRoot.activeElement;
    if (ma !== mod) mod.value = this._mody.includes(s.mod) ? s.mod : "";
    if (ma !== v) v.value = s.vykon ?? "";
  }

  _ukazSkener(s, prvni) {
    const t = this._t, hz = s.hz, dab = s.dab, hraje = dab?.stanice.find((x) => x.sid === dab.hraje);
    if (prvni && s.dostupna) this._zalozka(dab ? "dab" : s.cinnost === "skenuje" ? "sken" : s.cinnost === "posloucha" ? "ladeni" : nacti("zalozka", "dab"));
    if (hz) this._posledniHz = hz;
    // Velkým písmem to, co hraje: název stanice, a když ho nikdo nevysílá, kmitočet.
    const jmeno = dab ? hraje?.nazev.trim() || dab.nazev || "DAB+" : s.rds?.nazev?.trim();
    const nazev = this._("nazev"), html = jmeno ? esc(jmeno) : hz ? `${this._mhz(hz)} <small>MHz</small>` : esc(t.cinnost[s.cinnost] || "—");
    if (nazev.dataset.h !== html) { nazev.dataset.h = html; nazev.innerHTML = html; nazev.title = nazev.textContent; }
    this._text("vpravo", dab ? "DAB+ " + dab.blok : s.druh || "");
    this._text("vpravo2", jmeno && hz ? this._mhz(hz, 3) + " MHz" : !dab && s.nad_sumem != null && hz ? t.nadSumem.replace("{n}", s.nad_sumem) : "");
    // Sken na druhém přijímači vstoupil do zvuku rádia (umí-li to krabička).
    const vstup = s.vstup?.hz ? t.vstoupil.replace("{k}", this._mhz(s.vstup.hz) + " " + (s.vstup.druh || "").toUpperCase()) : "";
    this._text("radek2", vstup || (dab ? hraje?.text || dab.hlaska || "" : [s.rds?.text, s.ctcss && "CTCSS " + this._des(s.ctcss) + " Hz", !hz && s.hlaska].filter(Boolean)[0] || ""));
    this._("radek2").classList.toggle("vstup", !!vstup);

    // Rozhlas (DAB+, FM) chodí po větších kusech a na zpoždění u něj nesejde; úzké módy se ladí sluchem.
    // DAB+ dekodér vydává zvuk po dávkách dlouhých i přes vteřinu: zásoba musí dávku i mezeru po ní pokrýt.
    const rozhlas = !!dab || s.druh === "WFM";
    this._poslech.napred = s.cinnost === "skenuje" ? 8 : rozhlas ? 6 : 0.35;
    this._poslech.nejvicZasoba = rozhlas ? 4 : 0.6;
    this._poslech.zakladZasoba = rozhlas ? 1 : 0.15;

    if (s.nelze && s.nelze.cislo !== this._nelze) {
      if (s.nelze.duvod === "vyber") { clearTimeout(this._vyberCas); this._vyberMuj = true; }    // rozdělaná volba zůstane k opravě
      if (this._nelze != null && s.nelze.duvod !== "elcat") this._chyba({ vyber: t.nicVyber, sken: t.nelzeSken }[s.nelze.duvod] || t.nelzePovel);
      this._nelze = s.nelze.cislo;
    }
    this._ukazDab(s);
    this._ukazSken(s);
    if (this.shadowRoot.activeElement !== this._("novy") && hz && s.cinnost === "posloucha" && !dab) this._("novy").value = this._mhz(hz);

    this._seznam("zpravy", s.zpravy, () => {
      this._("zpravy").innerHTML = (s.zpravy || []).map((x) =>
        `<div class="zprava"><small>${esc([this._cas(x.cas), x.druh, x.komu, x.hz && this._mhz(x.hz)].filter(Boolean).join(", "))}</small>${esc(x.text)}</div>`).join("")
        || `<div class="nic">${t.nicZpravy}</div>`;
    });
    this._seznam("ma", [s.ma, !!this._ma], () => this._kresliMA(s.ma || []));
    this._text("podrStav", [
      s.dodavka != null ? t.dodavka.replace("{p}", s.dodavka) : "", s.teplota != null ? t.teplota.replace("{c}", Math.round(s.teplota)) : "",
      s.verze ? t.verze.replace("{v}", s.verze) : "", s.zdroj || "",
    ].filter(Boolean).join(", "));
    this._seznam("odbery", s.odbery, () => {
      this._("odbery").innerHTML = (s.odbery || []).slice().reverse().map((o) =>
        `<div class="zprava"><small>${this._cas(o.od * 1000)}${o.do ? "–" + this._cas(o.do * 1000) : " " + t.odberBezi}, ${esc(o.kdo)}, ${esc(o.adresa)}</small>${
          t.odber.replace("{z}", this._des(o.zvuku_s)).replace("{t}", this._des(o.ticha_s)).replace("{d}", o.der).replace("{x}", this._des(o.zahozeno_s)).replace("{p}", this._des(o.zdrzeni_s))}</div>`).join("");
    });
  }

  _ukazDab(s) {
    const t = this._t, h = s.dab_hledani, znam = s.dab_znam || {}, sel = this._("blok");
    if (s.dab && s.dab.blok !== this._blokHral) { this._blok = s.dab.blok; uloz("blok", this._blok); }
    this._blokHral = s.dab?.blok;
    this._blok ??= nacti("blok", "") || Object.keys(znam)[0] || "";
    const jmena = Object.fromEntries((s.multiplexy || []).map((m) => [m.blok, m.nazev]));
    if (s.dab?.nazev) jmena[s.dab.blok] = s.dab.nazev;
    for (const b of Object.keys(znam)) jmena[b] ??= "";
    this._seznam("bloky", [jmena, this._blok], () => {
      const nalezene = BLOKY_DAB.filter((b) => b in jmena);
      const volba = (b) => `<option value="${b}">${esc(jmena[b] ? b + ", " + jmena[b].trim() : b)}</option>`;
      sel.innerHTML = (this._blok ? "" : `<option value="">${t.blok}</option>`) +
        (nalezene.length ? `<optgroup label="${t.nalezene}">${nalezene.map(volba).join("")}</optgroup>` : "") +
        `<optgroup label="${t.vseBloky}">${BLOKY_DAB.filter((b) => !(b in jmena)).map(volba).join("")}</optgroup>`;
      sel.value = this._blok;
    });
    const tady = s.dab?.blok === this._blok, stanice = tady && s.dab.stanice.length ? s.dab.stanice : znam[this._blok] || [];
    if (this._cekaSid && (Date.now() > this._cekaDo || (tady && s.dab.hraje === this._cekaSid))) this._cekaSid = null;
    this._text("dabStav", h?.bezi ? t.hledam.replace("{h}", h.hotovo).replace("{c}", h.celkem).replace("{b}", h.prave || "") : stanice.length ? t.stanic.replace("{n}", stanice.length) : "");
    this._seznam("dlazdice", [stanice.map((x) => [x.sid, x.nazev]), tady && s.dab.hraje, this._cekaSid, !!h?.bezi, this._blok], () => {
      const ma = tady ? s.dab.hraje : null;
      this._("dlazdice").innerHTML = stanice.map((x) => {
        const ceka = x.sid === this._cekaSid, on = !this._cekaSid && x.sid === ma;
        return `<button class="ovl dlazdice${on ? " vybrana" : ""}${ceka ? " ceka" : ""}" aria-pressed="${on}" data-sid="${esc(x.sid)}" title="${esc(x.nazev.trim())}"><span>${esc(x.nazev.trim())}</span>${on ? '<i class="vlny" aria-hidden="true"></i>' : ""}</button>`;
      }).join("") || `<div class="nic">${h?.bezi ? "" : t.zadneStanice}</div>`;
    });
  }

  _ukazSken(s) {
    const t = this._t, bezi = s.cinnost === "skenuje";
    this._ukazVyber(s, bezi);
    const maCo = s.ma_sken || this._maVyber();
    this._seznam("skenTl", [bezi, s.podrzeno, maCo, !!s.sken, !!s.hz, s.samostatne, this._zamek, s.vstup?.zapnuto], () => {
      const b = this._("skenovat");
      b.textContent = bezi ? t.zastavitSken : t.skenovat;
      b.disabled = !!this._zamek || (!bezi && !maCo);
      this._("podrz").textContent = s.podrzeno ? t.pustit : t.podrzet;
      for (const id of ["podrz", "preskoc", "vyrad"]) this._(id).disabled = !!this._zamek || !bezi || !s.hz;
      this._("samostatne").hidden = !s.samostatne?.length;
      this._("neniSken").hidden = maCo || !!s.sken || !s.dostupna;
      this._("vstupRadek").hidden = s.vstup == null;
      this._("vstup").checked = !!s.vstup?.zapnuto;
    });
    this._text("skenStav", bezi ? [s.kanalu && t.kanalu.replace("{n}", s.kanalu), s.kolo_ms && t.kolo.replace("{s}", this._des(s.kolo_ms / 1000))].filter(Boolean).join(", ") : "");
    const hraje = bezi ? s.hz : null;
    this._seznam("slyseno", [s.slyseno, hraje], () => {
      this._("slyseno").innerHTML = (s.slyseno || []).map((x) =>
        `<button class="ovl radka" data-hz="${Number(x.hz)}" data-am="${x.am ? 1 : ""}"><b>${this._mhz(x.hz)}</b><span>${x.am ? "AM" : "FM"}</span><span>${x.hz === hraje ? t.praveHraje : this._cas(x.cas)}</span><em>${t.poslouchej}</em></button>`).join("")
        || `<div class="nic">${t.nicSlyseno}</div>`;
    });
  }

  // ——— Co skenovat ———
  _maVyber() { const v = this._vyber; return !!v && (v.pasma.length > 0 || !!this._vlastniRozsah()); }
  _vlastniRozsah() { const v = this._vyber; return v?.od > 0 && v?.do > v?.od ? [v.od, v.do] : null; }

  _ukazVyber(s, bezi) {
    const t = this._t, sk = s.sken;
    this._("vyberSekce").hidden = !sk;
    this._("vyrazeneSekce").hidden = !sk?.vyrazene?.length;
    if (!sk) { this._vyber = null; return; }
    // Platí, co hlásí krabička; rozdělaná volba uživatele se ale nepřepisuje.
    if (!this._vyber || !this._vyberMuj) {
      const v = sk.vyber;
      this._vyber = { pasma: [...(v?.pasma || [])], od: v?.odHz || null, do: v?.doHz || null, hledat: v?.hledat ?? true };
    }
    const v = this._vyber, r = this._vlastniRozsah(), nazvy = sk.pasma.filter((p) => v.pasma.includes(p.id)).map((p) => p.nazev);
    if (r) nazvy.push(`${this._des(r[0] / 1e6)}–${this._des(r[1] / 1e6)} MHz`);
    this._text("vyberNazev", nazvy.length ? nazvy.join(", ") : t.jakoElcat);
    this._seznam("pasma", [sk.pasma, v.pasma, !!r, s.ma_sken], () => {
      this._("pasma").innerHTML = `<button class="ovl cip${nazvy.length ? "" : " vybrana"}" aria-pressed="${!nazvy.length}" data-pasmo="">${t.jakoElcat}</button>` +
        sk.pasma.map((p) => {
          const on = v.pasma.includes(p.id);
          return `<button class="ovl cip${on ? " vybrana" : ""}" aria-pressed="${on}" data-pasmo="${esc(p.id)}">${esc(p.nazev)}${p.kanalu ? `<small>${p.kanalu}</small>` : ""}</button>`;
        }).join("");
    });
    const ma = this.shadowRoot.activeElement;
    for (const k of ["od", "do"]) {
      const el = this._("rozsah_" + k);
      if (ma !== el && !this._vyberMuj) el.value = v[k] ? String(v[k] / 1e6).replace(".", this._carka) : "";
    }
    this._("hledatNove").checked = v.hledat;
    this._("hledatNove").disabled = !!this._zamek || !nazvy.length;
    this._seznam("vyrazene", sk.vyrazene, () => {
      this._text("vyrazeneNadpis", t.vyrazene.replace("{n}", sk.vyrazene.length));
      this._("vyrazene").innerHTML = sk.vyrazene.map((hz) => `<button class="ovl radka" data-hz="${Number(hz)}"><b>${this._mhz(hz)}</b><span></span><span></span><em>${t.vratit}</em></button>`).join("");
    });
  }

  // Změna výběru: běžící sken ji po chvíli převezme sám, jinak platí od příštího spuštění.
  _zmenVyber(zmena) {
    Object.assign(this._vyber, zmena);
    this._vyberMuj = true;
    this._ukazSken(this._stav);
    clearTimeout(this._vyberCas);
    if (this._stav.cinnost === "skenuje") this._vyberCas = setTimeout(() => { if (this._stav?.cinnost === "skenuje") this._spustSken(); }, 1500);
  }

  async _spustSken() {
    const v = this._vyber, r = v && this._vlastniRozsah();
    clearTimeout(this._vyberCas);
    const ok = this._maVyber()
      ? await this._povelSkeneru("sken_vyber", { pasma: v.pasma, hledat: v.hledat, ...(r ? { od: r[0], do: r[1] } : {}) })
      : await this._povelSkeneru("pokracuj");
    // Krabička potvrdí výběr zprávou; do té doby se drží rozdělaná volba, ať nepřeskočí zpět.
    if (ok) this._vyberCas = setTimeout(() => { this._vyberMuj = false; }, 2000);
  }

  // ——— Stupnice ———
  // Co a v jakém rozsahu stupnice ukazuje: {od, do, popisky, carky, body, jehla, nalad(hz)}.
  _rozsah() {
    const s = this._stav;
    if (!this._skener) {
      const f = this._kmitocetTed;
      if (!f) return null;
      const p = PASMA.find(([a, b]) => f >= a && f <= b) || (f < 30e6 ? [Math.floor(f / 1e6) * 1e6, Math.floor(f / 1e6) * 1e6 + 1e6] : [Math.floor(f / 2e6) * 2e6, Math.floor(f / 2e6) * 2e6 + 2e6]);
      return { od: p[0], do: p[1], body: [], jehla: f, nalad: (hz) => { const k = +this._("krok").value; this._nalad(Math.round(hz / k) * k); } };
    }
    if (s.dab || (!s.hz && this._aktivni === "dab")) {
      const znam = new Set([...(s.multiplexy || []).map((m) => m.blok), ...Object.keys(s.dab_znam || {})]);
      return {
        od: 174e6, do: 240.2e6, carky: BLOKY_DAB.map((b) => [HZ_DAB[b], b.endsWith("A")]), popisky: BLOKY_DAB.filter((b) => b.endsWith("A")).map((b) => [HZ_DAB[b], b]),
        body: [...znam].map((b) => HZ_DAB[b]).filter(Boolean), jehla: s.dab ? HZ_DAB[s.dab.blok] : null,
        nalad: (hz, presnost) => {
          const blizko = (l) => l.reduce((a, b) => (Math.abs(HZ_DAB[b] - hz) < Math.abs(HZ_DAB[a] - hz) ? b : a));
          const zn = znam.size ? blizko([...znam].filter((b) => HZ_DAB[b])) : null;
          this._vyberBlok(zn && Math.abs(HZ_DAB[zn] - hz) < presnost * 2 ? zn : blizko(BLOKY_DAB), true);
        },
      };
    }
    const hz = s.hz || this._posledniHz || s.slyseno?.[0]?.hz;
    if (!hz) return null;
    const druh = s.druh || (this._("druh").value);
    // Při skenu vybraného pásma ukazuje stupnice celé pásmo, pokud se do ní rozumně vejde.
    const vyb = s.cinnost === "skenuje" && s.sken?.vyber;
    const usek = vyb && [...s.sken.pasma.filter((p) => vyb.pasma.includes(p.id)).flatMap((p) => p.useky), ...(vyb.odHz && vyb.doHz ? [[vyb.odHz, vyb.doHz]] : [])]
      .filter(([a, b]) => hz >= a && hz <= b && b - a <= 80e6).sort((a, b) => a[1] - a[0] - (b[1] - b[0]))[0];
    const fm = hz >= 87.5e6 && hz <= 108e6, od = fm ? 87.5e6 : Math.floor(hz / 2e6) * 2e6;
    return {
      od: usek ? usek[0] : od, do: usek ? usek[1] : fm ? 108e6 : od + 2e6, body: (s.slyseno || []).map((x) => x.hz), jehla: s.hz,
      nalad: (f) => { const k = fm ? 100e3 : +this._("krokS").value; this._poslouchej(Math.round(Math.round(f / k) * k), fm ? "WFM" : druh); },
    };
  }

  _kresliStupnici() {
    const el = this._("stupnice"), W = el?.clientWidth;
    if (!W) return;
    const r = this._rozsah(), klic = JSON.stringify([W, r, this.classList.contains("uzka")]);
    if (klic === this._klicStupnice) return;
    this._klicStupnice = klic; this._r = r;
    if (!r) { el.innerHTML = ""; return; }
    const OKR = 20, X = (hz) => (OKR + ((hz - r.od) / (r.do - r.od)) * (W - 2 * OKR)).toFixed(1);
    let carky = r.carky, popisky = r.popisky;
    if (!carky) {
      const delka = r.do - r.od, nejvic = Math.max(3, Math.floor(W / 90));
      const krok = [5e3, 1e4, 2e4, 5e4, 1e5, 2e5, 5e5, 1e6, 2e6, 5e6, 1e7].find((k) => delka / k <= nejvic) || delka;
      const mist = krok >= 1e6 ? 0 : krok >= 1e5 ? 1 : krok >= 1e4 ? 2 : 3;
      carky = []; popisky = [];
      for (let i = Math.ceil(r.od / (krok / 5) - 1e-6); i * (krok / 5) <= r.do + 1; i++) {
        const hz = i * (krok / 5), hlavni = i % 5 === 0;
        carky.push([hz, hlavni]);
        if (hlavni) popisky.push([hz, this._mhz(hz, mist)]);
      }
    } else if (W < 560) popisky = popisky.filter((_, i) => i % 2 === 0);
    el.innerHTML = `<svg width="${W}" height="66" viewBox="0 0 ${W} 66" aria-hidden="true">${
      carky.map(([hz, h]) => `<line class="ryska" x1="${X(hz)}" x2="${X(hz)}" y1="30" y2="${h ? 44 : 37}"/>`).join("")}${
      popisky.map(([hz, p]) => `<text x="${X(hz)}" y="59" text-anchor="middle">${esc(p)}</text>`).join("")}${
      r.body.filter((hz) => hz >= r.od && hz <= r.do).map((hz) => `<circle cx="${X(hz)}" cy="17" r="4"/>`).join("")}${
      r.jehla ? `<line class="jehla" x1="${X(r.jehla)}" x2="${X(r.jehla)}" y1="6" y2="46"/>` : ""}</svg>`;
    el.onclick = (e) => {
      if (this._zamek) return;
      const b = el.getBoundingClientRect(), naPx = (r.do - r.od) / (W - 2 * OKR);
      let hz = r.od + (e.clientX - b.left - OKR) * naPx;
      if (hz < r.od || hz > r.do) return;
      // Klepnutí u tečky naladí přesně ten kanál.
      const bod = r.carky ? null : r.body.find((x) => Math.abs(x - hz) < 8 * naPx);
      if (bod) { const x = this._stav.slyseno.find((y) => y.hz === bod); this._poslouchej(bod, x?.am ? "AM" : "FM"); } else r.nalad(hz, 8 * naPx);
    };
  }

  // ——— Povely ———
  _chyba(text) {
    this._chybaText = text; this._chybaDo = Date.now() + 4000;
    this._ukazZamek();
    clearTimeout(this._chybaCas);
    this._chybaCas = setTimeout(() => this._ukazZamek(), 4100);
  }

  _povel(p) { return this._posli({ type: "elcat/povel", entry_id: this._entry, ...p }); }
  _povelSkeneru(akce, p = {}) { return this._posli({ type: "elcat/skener/povel", entry_id: this._entry, akce, ...p }); }

  async _posli(zprava) {
    try {
      await this._hass.callWS(zprava);
      return true;
    } catch (e) {
      const k = String(e.code || "");
      this._chyba(k.startsWith("zamek_") ? this._t.zamek[k.slice(6)] : k === "unauthorized" ? this._t.zamek.spravce : e.message || k);
      return false;
    }
  }

  _poslouchej(hz, druh) {
    if (!(hz >= 1e5 && hz <= 6e9)) { this._chyba(this._t.mimo); return; }
    this._("novy").value = this._mhz(hz);
    this._("druh").value = druh; uloz("druh", druh);
    this._povelSkeneru("poslech", { hz, druh });
  }

  // Známý multiplex se jen ukáže (hraje se až klepnutím na stanici), neznámý se musí nejdřív načíst.
  _vyberBlok(blok, hned) {
    if (!blok) return;
    this._blok = blok; uloz("blok", blok);
    if (this._stav.dab?.blok !== blok && (hned || !this._stav.dab_znam?.[blok]?.length)) this._povelSkeneru("dab_spust", { blok });
    this._zalozka("dab");
    this._ukazDab(this._stav);
  }

  get _kmitocetTed() { const s = this._stav; return this._cil ?? (s?.vfo === "B" ? s.kmitocetB : s?.kmitocetA); }

  // Při rychlém otáčení kolečkem se posílá vždy jen poslední cíl, ne každý krok.
  async _nalad(hz) {
    if (this._zamek) return;
    if (!(hz > 30000 && hz < 2e9)) { this._chyba(this._t.mimo); return; }
    this._cil = hz; this._cilKdy = Date.now();
    this._kresliKmitocet(hz); this._kresliStupnici();
    if (this._ladim) return;
    this._ladim = true;
    try {
      let poslano;
      do {
        poslano = this._cil;
        if (!(await this._povel({ kmitocet: poslano }))) { this._cil = null; break; }
        this._cilKdy = Date.now();
      } while (this._cil != null && this._cil !== poslano);
    } finally { this._ladim = false; }
  }

  _krok(smer) {
    const f = this._kmitocetTed, k = +this._("krok").value;
    if (f == null) return;
    // První krok srovná na násobek kroku, další už jdou po celých krocích.
    this._nalad(smer > 0 ? Math.floor(f / k) * k + k : Math.ceil(f / k) * k - k);
  }

  _kresliKmitocet(hz) {
    const el = this._("nazev");
    if (this._kresleny === hz) return;
    this._kresleny = hz;
    if (hz == null) { el.textContent = "—"; return; }
    const text = String(hz).padStart(7, "0"), n = text.length;
    let html = "";
    for (let i = 0; i < n; i++) {
      const rad = n - 1 - i;
      html += `<span data-rad="${rad}">${text[i]}</span>`;
      if (rad === 6) html += this._carka; else if (rad === 3) html += '<i class="mezera"></i>';
    }
    el.innerHTML = html + " <small>MHz</small>";
  }

  // ——— Přehrávač: hraje buď tady, nebo na zvoleném reproduktoru ———
  async _adresaPoslechu() {
    const { path } = await this._hass.callWS({ type: "auth/sign_path", path: `/api/elcat/poslech/${this._entry}`, expires: 30 });
    return new URL(path, location.origin).href.replace(/^http/, "ws");
  }

  _prehravace() {
    const sel = this._("reproduktor");
    if (!sel) return;
    const h = this._hass, t = this._t;
    const vse = Object.values(h.states)
      .filter((s) => s.entity_id.startsWith("media_player.") && s.state !== "unavailable" && (s.attributes.supported_features & UMI_PREHRAT) && h.entities?.[s.entity_id]?.platform !== "elcat")
      .map((s) => ({ id: s.entity_id, nazev: s.attributes.friendly_name || s.entity_id, ma: h.entities?.[s.entity_id]?.platform === "music_assistant" }))
      .sort((a, b) => a.nazev.localeCompare(b.nazev));
    const klic = JSON.stringify(vse);
    if (klic !== this._klicPrehravacu) {
      this._klicPrehravacu = klic;
      const volby = (l) => l.map((p) => `<option value="${esc(p.id)}">${esc(p.nazev)}</option>`).join("");
      const ma = vse.filter((p) => p.ma), jine = vse.filter((p) => !p.ma);
      sel.innerHTML = `<option value="">${vse.length ? t.naReproduktoru : t.zadny}</option>` +
        (ma.length && jine.length ? `<optgroup label="Music Assistant">${volby(ma)}</optgroup><optgroup label="${t.ostatni}">${volby(jine)}</optgroup>` : volby(vse));
      if (this._kde && !vse.some((p) => p.id === this._kde)) this._kde = "";
      sel.value = this._kde || "";
    }
    this._ukazPrehravac();
  }

  // Hraje reproduktor zvuk z tohoto zařízení? (Cizí hudba se za naši nevydává a nezastavuje.)
  _nas(s) {
    if (!s || !["playing", "buffering"].includes(s.state)) return false;
    return String(s.attributes.media_content_id || "").includes(this._entry) || s.attributes.media_title === this._zarizeni?.nazev;
  }

  _ukazPrehravac() {
    const t = this._t, id = this._kde, s = id ? this._hass.states[id] : null;
    const nas = this._nas(s);
    if (nas) this._spousteno[id] = 0;
    const spousti = id && Date.now() < (this._spousteno[id] || 0), hraje = id ? nas || spousti : !!this._poslech?.chce;
    this._("tady").classList.toggle("vybrana", !id); this._("tady").setAttribute("aria-pressed", String(!id));
    this._("reproduktor").classList.toggle("vybrana", !!id);
    const b = this._("hrat");
    b.classList.toggle("hraje", hraje);
    b.setAttribute("aria-label", hraje ? t.stop : t.hrat); b.title = hraje ? t.stop : t.hrat;
    const hl = this._("hlasitost"), v = id ? s?.attributes.volume_level : this._poslech ? this._poslech._hlasitost / 100 : null;
    hl.disabled = v == null;
    if (Date.now() > (this._hlasDo || 0)) { hl.value = Math.round((v ?? 0) * 100); this._text("hlasitostText", v == null ? "—" : hl.value + " %"); }
    if (!id || Date.now() < (this._hlaskaDo || 0)) return;
    this._("zvukStav").className = "stav";
    const cizi = s && !nas && s.state === "playing";
    this._text("zvukStav", spousti && !nas ? t.spoustim : nas ? t.hrajeTam : cizi ? t.hrajeJine.replace("{n}", s.attributes.media_title || s.state) : "");
  }

  _zvukStav(s, u) {
    const t = this._t;
    if (s === "hraje") this._text("zasoba", t.zasoba.replace("{ms}", u.ms));
    else if (s === "stop") this._text("zasoba", "");
    if (!this._kde) {
      const el = this._("zvukStav");
      el.className = "stav" + (["preruseno", "ceka", "nejde"].includes(s) ? " chyba" : "");
      this._text("zvukStav", s === "stop" ? "" : s === "hraje" ? (u.n ? t.vypadky.replace("{n}", u.n) : t.hraje) : t[s]);
    }
    this._ukazPrehravac();
  }

  async _hraj(zapnout) {
    const id = this._kde, t = this._t;
    if (!id) { if (zapnout && !this._poslech.chce) this._poslech.spust(); else if (!zapnout) this._poslech.zastav(); return; }
    this._spousteno[id] = zapnout ? Date.now() + 45000 : 0;
    this._hlaskaDo = 0;
    this._ukazPrehravac();
    try {
      await this._hass.callService("media_player", zapnout ? "play_media" : "media_stop", zapnout
        ? { entity_id: id, media_content_id: `media-source://elcat/${this._entry}/radio`, media_content_type: "music" } : { entity_id: id });
    } catch (e) {
      this._spousteno[id] = 0; this._ukazPrehravac();
      this._("zvukStav").className = "stav chyba"; this._text("zvukStav", e.message || t.zadny); this._hlaskaDo = Date.now() + 8000;
    }
  }

  // Změna místa zvuk přesune: kde hrál dosud, tam se zastaví.
  _prepniKam(id) {
    if (id === this._kde) return;
    const stare = this._kde, hralo = stare ? this._nas(this._hass.states[stare]) || Date.now() < (this._spousteno[stare] || 0) : this._poslech.chce;
    if (hralo) this._hraj(false);
    this._kde = id; uloz("kde", id);
    this._("reproduktor").value = id;
    this._hlasDo = 0; this._hlaskaDo = 0; this._text("zvukStav", "");
    if (hralo) this._hraj(true);
    this._ukazPrehravac();
  }

  // ——— Kreslení ———
  _kostra() {
    this.shadowRoot.innerHTML = `
      <style>
        :host { display: block; min-height: 100%; background: var(--primary-background-color); color: var(--primary-text-color);
          --plocha: var(--ha-card-background, var(--card-background-color)); --tlum: var(--secondary-text-color); --cara: var(--divider-color);
          --zvys: color-mix(in srgb, var(--primary-text-color) 8%, var(--plocha)); --zvys2: color-mix(in srgb, var(--primary-text-color) 14%, var(--plocha));
          --dno: color-mix(in srgb, var(--primary-background-color) 70%, var(--plocha)); --jehla: var(--warning-color, #ffa600);
          font-variant-numeric: tabular-nums; }
        * { box-sizing: border-box; }
        [hidden] { display: none !important; }
        header { display: flex; align-items: center; gap: 8px; height: var(--header-height, 56px); padding: 0 12px;
          background: var(--app-header-background-color, var(--primary-color)); color: var(--app-header-text-color, #fff);
          border-bottom: var(--app-header-border-bottom, none); position: sticky; top: 0; z-index: 4; }
        header h1 { font-size: 20px; font-weight: 400; margin: 0; }
        button, select, input { font: inherit; color: inherit; }
        button { cursor: pointer; border: 0; background: none; touch-action: manipulation; }
        :focus-visible { outline: 2px solid var(--primary-color); outline-offset: 2px; }
        #zarizeni { display: flex; gap: 4px; margin-left: auto; min-width: 0; overflow-x: auto; }
        #zarizeni button { min-height: 38px; padding: 0 14px; border-radius: 19px; opacity: .7; white-space: nowrap; }
        #zarizeni .vybrana { background: color-mix(in srgb, currentColor 16%, transparent); opacity: 1; }
        main { display: grid; gap: 12px; padding: 12px; align-items: start; grid-template-columns: minmax(0, 1fr) 340px; max-width: 1500px; }
        .vedle { display: grid; gap: 12px; min-width: 0; }
        section, details { background: var(--plocha); border-radius: var(--ha-card-border-radius, 12px); min-width: 0; }
        .vedle section { padding: 16px; }
        h2 { font-size: 14px; font-weight: 500; color: var(--tlum); margin: 0 0 8px; }

        #prijimac { overflow: hidden; }
        .displej { padding: 20px 20px 12px; display: grid; grid-template-columns: minmax(0, 1fr) auto; gap: 2px 20px; align-items: baseline; }
        #nazev { font-size: 36px; line-height: 44px; font-weight: 500; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
        #nazev small { font-size: 18px; font-weight: 400; color: var(--tlum); } #nazev .mezera { display: inline-block; width: .18em; }
        .lze #nazev [data-rad] { cursor: ns-resize; border-radius: 3px; } .lze #nazev [data-rad]:hover { background: color-mix(in srgb, var(--primary-color) 30%, transparent); }
        #radek2 { font-size: 17px; line-height: 25px; min-height: 25px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
        #radek2.vysila { color: var(--error-color); font-weight: 500; } #radek2.vstup { color: var(--jehla); font-weight: 500; }
        #vpravo { font-size: 20px; font-weight: 500; text-align: right; white-space: nowrap; } #vpravo2 { font-size: 14px; color: var(--tlum); text-align: right; white-space: nowrap; }
        #stupnice { height: 66px; background: var(--dno); overflow: hidden; } .lze #stupnice { cursor: pointer; } #stupnice svg { display: block; }
        #stupnice text { fill: var(--tlum); font-size: 12px; } .ryska { stroke: var(--tlum); opacity: .55; } .jehla { stroke: var(--jehla); stroke-width: 2.5; } circle { fill: var(--primary-color); }

        .prouzek { display: flex; align-items: center; gap: 2px; padding: 8px 12px 0; border-bottom: 1px solid var(--cara); }
        .prouzek button { min-height: 44px; padding: 0 14px; color: var(--tlum); border-bottom: 3px solid transparent; white-space: nowrap; }
        .prouzek .vybrana { color: var(--primary-text-color); border-color: var(--primary-color); }
        .stavZamku { margin-left: auto; padding: 0 8px; font-size: 14px; text-align: right; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
        .volne { color: var(--success-color, #43a047); } .drzi { color: var(--jehla); } .stavZamku.chyba, .stav.chyba { color: var(--error-color); }
        .obsah { padding: 16px; }
        .rada { display: flex; gap: 8px; align-items: center; } .rada + .rada { margin-top: 8px; } .roste { flex: 1 1 0; min-width: 0; }
        .obsah button:not(.dlazdice):not(.radka), .obsah select, .obsah input:not([type=checkbox]), .tl { min-height: 44px; padding: 0 14px; border-radius: 9px; border: 1px solid transparent; background: var(--zvys); white-space: nowrap; }
        .obsah button:not(:disabled):hover, .tl:hover { background: var(--zvys2); }
        .obsah select { max-width: 100%; text-overflow: ellipsis; }
        .obsah option, .obsah optgroup, .kde option, .kde optgroup { background: var(--plocha); color: var(--primary-text-color); }
        .obsah button.hl:not(.dlazdice) { background: var(--primary-color); color: var(--text-primary-color, #fff); font-weight: 500; }
        .obsah button.hl:not(:disabled):hover { background: color-mix(in srgb, var(--primary-color) 88%, var(--primary-text-color)); }
        button:disabled, select:disabled, input:disabled { opacity: .45; cursor: default; }
        #skenovat { min-width: 138px; } #podrz { min-width: 92px; } .krokTl { width: 56px; font-size: 20px; }
        .vpravoText { margin-left: auto; font-size: 14px; color: var(--tlum); text-align: right; }
        .popis { font-size: 14px; color: var(--tlum); margin: 12px 0 0; max-width: 70ch; }
        .nic { font-size: 14px; color: var(--tlum); }

        #dlazdice { display: grid; grid-template-columns: repeat(auto-fill, minmax(164px, 1fr)); gap: 8px; margin-top: 12px; }
        .dlazdice { height: 56px; padding: 0 14px; border-radius: 9px; background: var(--zvys); font-weight: 500; display: flex; align-items: center; gap: 8px; text-align: left; min-width: 0; }
        .dlazdice span { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; flex: 1; }
        .dlazdice.vybrana { background: color-mix(in srgb, var(--primary-color) 22%, var(--plocha)); box-shadow: inset 0 0 0 2px var(--primary-color); opacity: 1; }
        .dlazdice.ceka { box-shadow: inset 0 0 0 2px color-mix(in srgb, var(--primary-color) 55%, transparent); }
        #dlazdice .nic { grid-column: 1 / -1; padding: 8px 0; }
        .vlny { width: 15px; height: 16px; flex: none; background: linear-gradient(var(--primary-color), var(--primary-color)) 0 100% / 3px 50% no-repeat,
          linear-gradient(var(--primary-color), var(--primary-color)) 50% 100% / 3px 95% no-repeat, linear-gradient(var(--primary-color), var(--primary-color)) 100% 100% / 3px 70% no-repeat; }

        #slyseno { margin-top: 4px; max-height: 440px; overflow-y: auto; }
        .radka { width: 100%; min-height: 44px; padding: 0 4px; display: grid; grid-template-columns: auto auto 1fr auto; gap: 12px; align-items: center; text-align: left; border-top: 1px solid var(--cara); }
        .radka:first-child { border-top: 0; } .radka b { font-weight: 500; font-size: 16px; } .radka span { color: var(--tlum); font-size: 14px; } .radka em { font-style: normal; color: var(--primary-color); font-size: 14px; }
        .obsah details.vyber { background: var(--dno); border-radius: 9px; margin-top: 12px; } .vyber summary { min-height: 44px; padding: 8px 14px; } .vyber summary span { min-width: 0; overflow-wrap: anywhere; } .vyber summary b { color: var(--primary-text-color); font-weight: 500; }
        .vyber .uvnitr { padding: 0 14px 14px; } .cipy { display: flex; flex-wrap: wrap; gap: 8px; max-height: 300px; overflow-y: auto; padding: 2px; }
        .obsah button.cip:not(.dlazdice) { min-height: 40px; padding: 0 12px; display: flex; align-items: center; gap: 8px; } .cip small { color: var(--tlum); font-size: 13px; }
        .obsah button.cip.vybrana:not(.dlazdice) { background: color-mix(in srgb, var(--primary-color) 22%, var(--plocha)); box-shadow: inset 0 0 0 2px var(--primary-color); font-weight: 500; }
        .rozsah { margin-top: 12px; color: var(--tlum); flex-wrap: wrap; } .rozsah input { width: 104px; color: var(--primary-text-color); } .obsah #vyrazene .radka { padding: 0 4px; }
        .podnadpis { margin: 18px 0 4px; } .volba { display: flex; gap: 10px; align-items: center; min-height: 44px; margin-top: 8px; cursor: pointer; }
        input[type=checkbox] { width: 18px; height: 18px; accent-color: var(--primary-color); flex: none; }
        .signal { display: grid; grid-template-columns: auto minmax(0, 1fr) 62px; gap: 12px; align-items: center; margin-bottom: 14px; color: var(--tlum); font-size: 14px; }
        .signal b { color: var(--primary-text-color); font-weight: 500; text-align: right; font-size: 16px; }
        .pruh { height: 8px; border-radius: 4px; background: var(--zvys2); overflow: hidden; } .pruh div { height: 100%; width: 0; background: var(--success-color, #43a047); transition: width .2s; }

        .kde { display: grid; grid-template-columns: 1fr 1.4fr; background: var(--dno); border-radius: 10px; padding: 4px; }
        .kde button, .kde select { min-height: 40px; width: 100%; min-width: 0; border: 0; border-radius: 7px; background: transparent; color: var(--tlum); padding: 0 10px; text-overflow: ellipsis; text-align: center; text-align-last: center; cursor: pointer; }
        .kde .vybrana { background: var(--zvys2); color: var(--primary-text-color); font-weight: 500; }
        .hraj { display: flex; gap: 14px; align-items: center; margin-top: 12px; }
        #hrat { width: 54px; height: 54px; border-radius: 50%; background: var(--primary-color); flex: none; display: grid; place-items: center; padding: 0; }
        #hrat svg { fill: var(--text-primary-color, #fff); } #hrat .ikStop, #hrat.hraje .ikHraj { display: none; } #hrat.hraje .ikStop { display: block; }
        .hlas { flex: 1; min-width: 0; } .hlas label { display: flex; justify-content: space-between; font-size: 14px; color: var(--tlum); }
        input[type=range] { width: 100%; margin: 8px 0 0; height: 24px; accent-color: var(--primary-color); display: block; }
        .stav { font-size: 14px; color: var(--tlum); min-height: 20px; line-height: 20px; margin-top: 10px; overflow-wrap: anywhere; }

        .zprava { font-size: 15px; padding: 8px 0; border-top: 1px solid var(--cara); overflow-wrap: anywhere; } .zprava:first-child { border-top: 0; padding-top: 0; }
        .zprava small { display: block; font-size: 13px; color: var(--tlum); } #zpravy { max-height: 380px; overflow-y: auto; }
        details { overflow: hidden; } summary { min-height: 48px; padding: 0 16px; display: flex; align-items: center; justify-content: space-between; cursor: pointer; color: var(--tlum); list-style: none; }
        summary::-webkit-details-marker { display: none; } summary::after { content: ""; width: 8px; height: 8px; border: solid currentColor; border-width: 0 2px 2px 0; transform: rotate(-45deg); flex: none; } details[open] summary::after { transform: rotate(45deg); }
        .uvnitr { padding: 0 16px 16px; font-size: 14px; } .uvnitr .tl { margin-top: 10px; } .uvnitr .nic { margin-bottom: 8px; }
        #ma .radka { grid-template-columns: minmax(0, 1fr) auto; } #ma .radka span { color: var(--primary-text-color); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
        #maAdresa { width: 100%; min-height: 40px; margin-top: 8px; padding: 0 10px; border-radius: 9px; border: 1px solid var(--cara); background: var(--dno); }
        #odbery { margin-top: 10px; } #prazdno { padding: 24px; color: var(--tlum); }

        :host(.uzka) main { display: flex; flex-direction: column; align-items: stretch; padding: 8px 8px 0; gap: 8px; }
        :host(.uzka) .vedle { display: contents; }
        :host(.uzka) .prehravac { order: 9; position: sticky; bottom: 0; z-index: 3; margin: 0 -8px; padding: 10px 14px calc(10px + env(safe-area-inset-bottom)); border-radius: 16px 16px 0 0; background: var(--zvys); box-shadow: 0 -1px 0 var(--cara); }
        :host(.uzka) .prehravac .kde { background: var(--dno); } :host(.uzka) .prehravac .hraj { margin-top: 8px; } :host(.uzka) .prehravac .stav { margin-top: 4px; }
        :host(.uzka) .displej { padding: 14px 14px 10px; column-gap: 12px; } :host(.uzka) #nazev { font-size: 25px; line-height: 34px; } :host(.uzka) #nazev small { font-size: 15px; }
        :host(.uzka) #radek2 { font-size: 15px; } :host(.uzka) #vpravo { font-size: 17px; } :host(.uzka) .obsah { padding: 12px; }
        :host(.uzka) .prouzek { flex-wrap: wrap; padding: 4px 6px 0; } :host(.uzka) .stavZamku { order: -1; flex: 0 0 100%; text-align: left; padding: 6px 10px 0; }
        :host(.uzka) #dlazdice { grid-template-columns: repeat(auto-fill, minmax(140px, 1fr)); } :host(.uzka) .dlazdice { padding: 0 11px; font-size: 14px; }
        :host(.uzka) .rada { flex-wrap: wrap; } :host(.uzka) #skenovat { flex: 1 0 100%; } :host(.uzka) .tri { flex: 1 1 0; } :host(.uzka) h1 { display: none; } :host(.uzka) #zarizeni { flex: 1; margin: 0; } :host(.uzka) #zarizeni button { flex: 1; }
        :host(.uzka) .rozsah span { flex: 1 0 100%; } :host(.uzka) .rozsah input { flex: 1; min-width: 0; }
        :host(.uzka) #formKmit { flex: 1 0 100%; flex-wrap: nowrap; }
        @media (prefers-reduced-motion: reduce) { * { transition: none !important; } }
      </style>
      <header><ha-menu-button></ha-menu-button><h1>ELCAT</h1><div id="zarizeni" role="group" aria-label="${this._t.zarizeniPopis}"></div></header>
      <div id="prazdno">${this._t.nacitam}</div><main hidden></main>`;
    const m = this.shadowRoot.querySelector("ha-menu-button");
    m.hass = this._hass; m.narrow = this._narrow;
  }

  _obsah() {
    const t = this._t, sk = this._skener;
    this._("prazdno").hidden = true;
    this._cil = null; this._kresleny = undefined; this._klice = {}; this._karty = {}; this._stav = null; this._klicStupnice = null; this._posledniHz = null;
    clearTimeout(this._vyberCas); this._vyber = null; this._vyberMuj = false; this._nelze = null;
    this._blok = undefined; this._blokHral = undefined; this._cekaSid = null; this._aktivni = null;
    this._poslech.prerusovany = sk; this._poslech.napred = 0.6;
    const main = this.shadowRoot.querySelector("main"), zal = sk ? ["dab", "ladeni", "sken"] : ["ladeni", "sstv", "aprs"];
    main.hidden = false;
    main.innerHTML = `
      <section id="prijimac">
        <div class="displej"><div id="nazev">—</div><div id="vpravo"></div><div id="radek2"></div><div id="vpravo2"></div></div>
        <div id="stupnice"></div>
        <div class="prouzek"><div role="tablist" style="display:flex;gap:2px">${zal.map((z) => `<button role="tab" data-zal="${z}" aria-controls="o_${z}">${t.zalozky[z]}</button>`).join("")}</div>
          <div id="zamek" class="stavZamku" role="status">${t.nacitam}</div></div>
        ${zal.map((z) => `<div class="obsah" role="tabpanel" id="o_${z}" hidden></div>`).join("")}
      </section>
      <div class="vedle">
        <section class="prehravac" aria-label="${t.poslech}">
          <div class="kde"><button id="tady">${t.tady}</button><select id="reproduktor" aria-label="${t.naReproduktoru}"></select></div>
          <div class="hraj">
            <button id="hrat"><svg class="ikHraj" width="22" height="22" viewBox="0 0 22 22"><path d="M5 2.5v17L20 11z"/></svg><svg class="ikStop" width="22" height="22" viewBox="0 0 22 22"><rect x="3" y="3" width="16" height="16" rx="2"/></svg></button>
            <div class="hlas"><label for="hlasitost"><span>${t.hlasitost}</span><span id="hlasitostText"></span></label><input type="range" id="hlasitost" min="0" max="100"></div>
          </div>
          <div id="zvukStav" class="stav" role="status"></div>
        </section>
        ${sk ? `<section><h2>${t.zpravy}</h2><div id="zpravy"></div></section>` : ""}
        <details id="maSekce" hidden><summary>${t.ma}</summary><div class="uvnitr">
          <div class="nic">${t.maPopis}</div><div id="ma"></div><div id="maStav" class="stav" role="status"></div>
          <input id="maAdresa" readonly hidden aria-label="${t.maRucne}"><button id="maKlic" class="tl">${t.maNovy}</button>
        </div></details>
        <details><summary>${t.podrobnosti}</summary><div class="uvnitr">
          <div id="podrStav"></div><div id="zasoba"></div>
          ${sk ? '<div id="odbery"></div>' : `<label class="volba"><input type="checkbox" id="pipat"> ${t.hlasit}</label>`}
        </div></details>
      </div>`;
    if (sk) this._obsahSkeneru(); else this._obsahRadia();
    main.querySelector("[role=tablist]").onclick = (e) => { const z = e.target.closest("[data-zal]")?.dataset.zal; if (z) { this._zalozka(z); if (sk) uloz("zalozka", z); } };
    this._zalozka(sk ? nacti("zalozka", "dab") : "ladeni");
    this._spolecne();
    this._zarizeniNahore();
  }

  // Přepnutí záložky nic nespouští ani nezastavuje, jen ukáže jiné ovládání.
  _zalozka(z) {
    if (!this._("o_" + z)) return;
    this._aktivni = z;
    this.shadowRoot.querySelectorAll("[data-zal]").forEach((b) => { const je = b.dataset.zal === z; b.classList.toggle("vybrana", je); b.setAttribute("aria-selected", String(je)); });
    this.shadowRoot.querySelectorAll(".obsah").forEach((o) => { o.hidden = o.id !== "o_" + z; });
    if (!this._skener && z !== "ladeni") this._vlozKartu(z);
    if (this._stav) this._kresliStupnici();
  }

  // Přepínač zařízení nahoře (jen když je z čeho vybírat).
  _zarizeniNahore() {
    const t = this._t, el = this._("zarizeni"), vic = (d) => this._stanice.filter((s) => s.druh === d).length > 1;
    el.hidden = this._stanice.length < 2;
    el.innerHTML = this._stanice.map((s) =>
      `<button aria-pressed="${s.entry_id === this._entry}" class="${s.entry_id === this._entry ? "vybrana" : ""}" data-id="${esc(s.entry_id)}" title="${esc(s.nazev)}">${esc(vic(s.druh) ? s.nazev.replace(/^ELCAT /, "") : t.zarizeni[s.druh])}</button>`).join("");
    el.onclick = (e) => {
      const id = e.target.closest("[data-id]")?.dataset.id;
      if (!id || id === this._entry) return;
      if (this._poslech.chce) this._poslech.zastav();
      this._entry = id; uloz("stanice", id);
      this._obsah(); this._odebirej();
    };
  }

  // Přehrávač a adresy — stejné u rádia i skeneru.
  _spolecne() {
    this._kde = nacti("kde", "");
    this._("tady").onclick = () => this._prepniKam("");
    this._("reproduktor").onchange = () => this._prepniKam(this._("reproduktor").value);
    this._("hrat").onclick = () => this._hraj(!this._("hrat").classList.contains("hraje"));
    const hl = this._("hlasitost");
    hl.oninput = () => {
      this._text("hlasitostText", hl.value + " %");
      this._hlasDo = Date.now() + (this._kde ? 3000 : 0);
      if (!this._kde) { this._poslech.hlasitost = +hl.value; uloz("hlasitost", hl.value); }
    };
    hl.onchange = () => {
      if (!this._kde) return;
      this._hlasDo = Date.now() + 3000;
      this._hass.callService("media_player", "volume_set", { entity_id: this._kde, volume_level: hl.value / 100 }).catch((e) => this._chyba(e.message || String(e)));
    };
    const pip = this._("pipat");
    if (pip) { pip.checked = this._poslech.pipat; pip.onchange = () => { this._poslech.pipat = pip.checked; uloz("pipat", pip.checked ? "1" : "0"); }; }
    this._klicPrehravacu = undefined;
    this._prehravace();
    this._ma = undefined; this._maPolozky = [];
    this._nactiMA(false);
    this._("maKlic").onclick = () => { if (confirm(this._t.maDotaz)) this._nactiMA(true); };
    this._("ma").onclick = (e) => { const r = e.target.closest("[data-ma]"); if (r) this._kopirujMA(r.dataset.ma, r.dataset.nazev); };
  }

  // Adresy pro Music Assistant: klíč zná jen správce, ostatním se oddíl neukáže.
  async _nactiMA(novy) {
    const entry = this._entry;
    let d;
    try { d = await this._hass.callWS({ type: "elcat/ma", entry_id: entry, novy_klic: novy }); } catch (e) { return; }
    if (entry !== this._entry || !this._("maSekce")) return;
    this._ma = (d.server || location.origin) + d.cesta;
    this._("maSekce").hidden = false;
    this._("maAdresa").hidden = true; this._text("maStav", "");
    this._kresliMA();
  }

  _kresliMA(polozky) {
    if (polozky) this._maPolozky = polozky;
    if (!this._ma) return;
    const t = this._t;
    const vse = [{ id: "zive", nazev: t.maZive[this._skener ? "skener" : "stanice"] }, ...this._maPolozky];
    this._("ma").innerHTML = vse.map((x) =>
      `<button class="radka" data-ma="${esc(x.id)}" data-nazev="${esc(x.nazev)}"><span>${esc(x.nazev)}</span><em>${t.maKopirovat}</em></button>`).join("");
  }

  async _kopirujMA(id, nazev) {
    const adresa = this._ma + id + ".wav", pole = this._("maAdresa");
    let ok = false;
    try { await navigator.clipboard.writeText(adresa); ok = true; } catch (e) { /* bez https schránka nejde */ }
    pole.value = adresa; pole.hidden = ok;
    if (!ok) {
      pole.focus(); pole.select();
      try { ok = document.execCommand("copy"); } catch (e) { ok = false; }
    }
    this._text("maStav", ok ? this._t.maHotovo.replace("{n}", nazev) : this._t.maRucne);
  }

  _obsahSkeneru() {
    const t = this._t;
    this._("o_dab").innerHTML = `
      <div class="rada"><select class="ovl" id="blok" aria-label="${t.blok}"></select><button class="ovl" id="dabHledej">${t.hledat}</button><span id="dabStav" class="vpravoText" role="status"></span></div>
      <div id="dlazdice"></div>`;
    this._("o_ladeni").innerHTML = `
      <form class="rada" id="formKmit">
        <input class="ovl roste" id="novy" inputmode="decimal" autocomplete="off" placeholder="${t.kmitocet}" aria-label="${t.kmitocet}">
        <select class="ovl" id="druh" aria-label="${t.mod}">${this._druhy.map((d) => `<option>${esc(d)}</option>`).join("")}</select>
        <button class="ovl hl">${t.naladit}</button>
      </form>
      <div class="rada">
        <button class="ovl krokTl" id="dolu" aria-label="${t.dolu}">−</button>
        <select class="ovl roste" id="krokS" aria-label="${t.krok}">${KROKY_SKENERU.map((k) => `<option value="${k}">${t.krokPo} ${this._krokText(k)}</option>`).join("")}</select>
        <button class="ovl krokTl" id="nahoru" aria-label="${t.nahoru}">+</button>
      </div>
      <p class="popis">${t.stupnicePopis}</p>`;
    this._("o_sken").innerHTML = `
      <div class="rada"><button class="hl" id="skenovat" disabled>${t.skenovat}</button><button class="tri" id="podrz" disabled>${t.podrzet}</button><button class="tri" id="preskoc" disabled>${t.preskocit}</button><button class="tri" id="vyrad" title="${t.vyraditPopis}" disabled>${t.vyradit}</button>
        <span id="skenStav" class="vpravoText"></span></div>
      <details id="vyberSekce" class="vyber" hidden><summary><span>${t.coSken}: <b id="vyberNazev"></b></span></summary><div class="uvnitr">
        <div id="pasma" class="cipy"></div>
        <div class="rada rozsah"><span>${t.vlastniRozsah}</span><input class="ovl" id="rozsah_od" inputmode="decimal" autocomplete="off" placeholder="${t.od}" aria-label="${t.vlastniRozsah}, ${t.od}"><input class="ovl" id="rozsah_do" inputmode="decimal" autocomplete="off" placeholder="${t.doo}" aria-label="${t.vlastniRozsah}, ${t.doo}"></div>
        <label class="volba"><input type="checkbox" id="hledatNove"> ${t.hledatNove}</label>
        <p class="popis">${t.vyberPopis}</p>
      </div></details>
      <div class="rada"><button class="ovl" id="samostatne" hidden>${t.samostatne}</button></div>
      <p class="popis" id="neniSken" hidden>${t.nenisken}</p>
      <label class="volba" id="vstupRadek" hidden><input type="checkbox" class="ovl" id="vstup"> ${t.vstup}</label>
      <h2 class="podnadpis">${t.slyseno}</h2><div id="slyseno"></div>
      <details id="vyrazeneSekce" class="vyber" hidden><summary id="vyrazeneNadpis"></summary><div class="uvnitr"><div id="vyrazene"></div></div></details>`;

    this._("blok").onchange = () => this._vyberBlok(this._("blok").value, false);
    this._("dabHledej").onclick = () => this._povelSkeneru("dab_hledej");
    this._("dlazdice").onclick = async (e) => {
      const sid = e.target.closest("[data-sid]")?.dataset.sid;
      if (!sid) return;
      this._cekaSid = sid; this._cekaDo = Date.now() + 45000;
      this._ukazDab(this._stav);
      const hrajeTu = this._stav.dab?.blok === this._blok && this._stav.dab.stanice.some((x) => x.sid === sid);
      if (!(await (hrajeTu ? this._povelSkeneru("dab_stanice", { sid }) : this._povelSkeneru("dab_nalad", { blok: this._blok, sid })))) this._cekaSid = null;
    };

    this._("skenovat").onclick = () => { if (this._stav?.cinnost === "skenuje") { clearTimeout(this._vyberCas); this._povelSkeneru("zastav"); } else this._spustSken(); };
    this._("pasma").onclick = (e) => {
      const id = e.target.closest("[data-pasmo]")?.dataset.pasmo;
      if (id == null) return;
      if (!id) { this._("rozsah_od").value = this._("rozsah_do").value = ""; this._zmenVyber({ pasma: [], od: null, do: null }); return; }
      const p = this._vyber.pasma;
      this._zmenVyber({ pasma: p.includes(id) ? p.filter((x) => x !== id) : [...p, id] });
    };
    for (const k of ["od", "do"]) this._("rozsah_" + k).oninput = () => {
      const x = parseFloat(this._("rozsah_" + k).value.replace(/\s/g, "").replace(",", "."));
      this._zmenVyber({ [k]: isFinite(x) ? Math.round(x * 1e6) : null });
    };
    this._("hledatNove").onchange = () => this._zmenVyber({ hledat: this._("hledatNove").checked });
    this._("vyrazene").onclick = (e) => { const r = e.target.closest("[data-hz]"); if (r) this._povelSkeneru("vrat", { hz: +r.dataset.hz }); };
    this._("samostatne").onclick = () => this._povelSkeneru("samostatne");
    this._("podrz").onclick = () => this._povelSkeneru(this._stav?.podrzeno ? "pust" : "podrz");
    this._("preskoc").onclick = () => this._povelSkeneru("preskoc");
    this._("vyrad").onclick = () => this._povelSkeneru("vyrad", this._stav?.hz ? { hz: this._stav.hz } : {});
    this._("vstup").onchange = () => this._povelSkeneru("vstup", { zapnuto: this._("vstup").checked });
    this._("slyseno").onclick = (e) => {
      const r = e.target.closest("[data-hz]");
      if (r) { this._poslouchej(+r.dataset.hz, r.dataset.am ? "AM" : "FM"); this._zalozka("ladeni"); }
    };

    this._("druh").value = nacti("druh", "FM");
    this._("krokS").value = nacti("krokS", "12500");
    this._("krokS").onchange = () => uloz("krokS", this._("krokS").value);
    const zadany = () => parseFloat(this._("novy").value.replace(/\s/g, "").replace(",", ".")) * 1e6;
    this._("formKmit").onsubmit = (e) => {
      e.preventDefault();
      const hz = zadany();
      if (!isFinite(hz)) { this._chyba(this._t.spatny); return; }
      this._("novy").blur(); this._poslouchej(Math.round(hz), this._("druh").value);
    };
    this._("druh").onchange = () => {
      uloz("druh", this._("druh").value);
      if (this._stav?.cinnost === "posloucha" && !this._stav.dab && this._stav.hz) this._poslouchej(this._stav.hz, this._("druh").value);
    };
    const krok = (smer) => {
      const f = isFinite(zadany()) ? zadany() : this._stav?.hz;
      if (!f) { this._chyba(this._t.spatny); return; }
      this._poslouchej(Math.round(f + smer * this._("krokS").value), this._("druh").value);
    };
    this._("dolu").onclick = () => krok(-1);
    this._("nahoru").onclick = () => krok(1);
  }

  _obsahRadia() {
    const t = this._t;
    this._("o_ladeni").innerHTML = `
      <div class="signal"><span>${t.signal}</span><div class="pruh" aria-hidden="true"><div id="smetrPruh"></div></div><b id="smetr">—</b></div>
      <div class="rada">
        <button class="ovl krokTl" id="dolu" aria-label="${t.dolu}">−</button>
        <select class="ovl" id="krok" aria-label="${t.krok}">${KROKY.map((k) => `<option value="${k}">${t.krokPo} ${this._krokText(k)}</option>`).join("")}</select>
        <button class="ovl krokTl" id="nahoru" aria-label="${t.nahoru}">+</button>
        <form class="rada roste" id="formKmit"><input class="ovl roste" id="novy" inputmode="decimal" autocomplete="off" placeholder="${t.kmitocet}" aria-label="${t.kmitocet}"><button class="ovl hl">${t.naladit}</button></form>
      </div>
      <div class="rada">
        <select class="ovl" id="volbaModu" aria-label="${t.mod}"><option value="">${t.mod}</option>${this._mody.map((m) => `<option>${esc(m)}</option>`).join("")}</select>
        <button class="ovl" id="prepni">VFO A/B</button>
        <form class="rada" id="formVykon"><input class="ovl" id="vykon" style="width:84px" inputmode="decimal" autocomplete="off" aria-label="${t.vykon}"><button class="ovl">${t.nastavit}</button></form>
      </div>
      <p class="popis">${t.kolecko}</p>`;

    this._("krok").value = nacti("krok", "1000");
    this._("krok").onchange = () => uloz("krok", this._("krok").value);
    this._("dolu").onclick = () => this._krok(-1);
    this._("nahoru").onclick = () => this._krok(1);
    this._("nazev").addEventListener("wheel", (e) => {
      const s = e.target.closest?.("[data-rad]");
      if (!s || !e.deltaY || this._zamek) return;
      e.preventDefault();
      const f = this._kmitocetTed;
      if (f != null) this._nalad(f + (e.deltaY < 0 ? 1 : -1) * 10 ** +s.dataset.rad);
    }, { passive: false });
    const cislo = (el) => parseFloat(el.value.replace(/\s/g, "").replace(",", "."));
    this._("formKmit").onsubmit = (e) => {
      e.preventDefault();
      const x = cislo(this._("novy"));
      if (!isFinite(x)) { this._chyba(t.spatny); return; }
      this._nalad(Math.round(x * 1e6)); this._("novy").value = ""; this._("novy").blur();
    };
    this._("formVykon").onsubmit = (e) => {
      e.preventDefault();
      const w = cislo(this._("vykon"));
      if (!(w >= 0)) { this._chyba(t.spatnyVykon); return; }
      this._("vykon").blur(); this._povel({ vykon: w });
    };
    this._("volbaModu").onchange = () => { const m = this._("volbaModu"); m.blur(); if (m.value) this._povel({ mod: m.value }); };
    this._("prepni").onclick = () => { this._cil = null; this._povel({ vfo: this._stav?.vfo === "B" ? "A" : "B" }); };
  }

  // APRS a SSTV: stejná karta jako na dashboard. Vytvoří se až při prvním otevření (mapa potřebuje znát svou velikost).
  async _vlozKartu(z) {
    if (this._karty[z]) return;
    await customElements.whenDefined("elcat-card");
    if (this._karty[z] || this._skener) return;
    const k = document.createElement("elcat-card");
    this._karty[z] = k;
    k.setConfig({ zobrazit: z, entry: this._entry, hodin: 6, obrazku: 12, vyska: 480 });
    k.hass = this._hass;
    this._("o_" + z)?.replaceChildren(k);
  }
}

if (!customElements.get("elcat-panel")) customElements.define("elcat-panel", ElcatPanel);
