/*
 * Stránka ELCAT v postranním panelu Home Assistantu.
 *
 * Rádio u stanice: stav, ladění, mód, VFO, výkon; vedle APRS a SSTV — stejná
 * karta, jakou jde dát na dashboard (elcat-card.js).
 * Skener: co hraje, skenování, ruční poslech, DAB+, slyšené kanály a zprávy.
 * Obojí: poslech v prohlížeči a na přehrávačích (Music Assistant a jiné).
 *
 * Všechno jde přes Home Assistant, na stanici se prohlížeč nepřipojuje.
 */

const KMITOCET_ZVUKU = 16000;
const KROKY = [10, 100, 1000, 5000, 12500, 25000, 100000];
const KROKY_SKENERU = [1000, 5000, 6250, 8333.333, 12500, 25000, 100000];
const BLOKY_DAB = ["5A", "5B", "5C", "5D", "6A", "6B", "6C", "6D", "7A", "7B", "7C", "7D", "8A", "8B", "8C", "8D", "9A", "9B", "9C", "9D",
  "10A", "10B", "10C", "10D", "11A", "11B", "11C", "11D", "12A", "12B", "12C", "12D", "13A", "13B", "13C", "13D", "13E", "13F"];
const UMI_PREHRAT = 512;                 // MediaPlayerEntityFeature.PLAY_MEDIA

const TEXTY = {
  cs: {
    nacitam: "Načítám…", zadna: "Žádné zařízení ELCAT není připojené.",
    zamek: {
      nedostupna: "zařízení neodpovídá", radio: "rádio není připojené", vypnuto: "ovládání je vypnuté v nastavení stanice",
      elcat: "ovládá ELCAT — odtud jen poslech", vysila: "při vysílání se neladí", spravce: "ovládat smí jen správce HA",
    },
    volne: "ovládání volné", vysilaTx: "vysílá", sila: "síla signálu", krok: "krok", dolu: "Ladit dolů o krok", nahoru: "Ladit nahoru o krok",
    kmitocet: "kmitočet v MHz", naladit: "Naladit", mod: "mód", prepni: "VFO A/B", vykon: "výkon W", nastavit: "Výkon W",
    poslouchat: "▶ Poslouchat zde", zastavit: "■ Zastavit", hlasitost: "hlasitost zde",
    hratNa: "Hrát na", vyber: "vyber přehrávač", hrat: "Hrát", stop: "Stop", ostatni: "Ostatní přehrávače",
    zpozdeni: "na přehrávači zní se zpožděním", spoustim: "spouštím…", zadny: "žádný přehrávač",
    pripojuji: "připojuji…", hraje: "hraje · zásoba {ms} ms", vypadky: " · výpadky {n}",
    ceka: "připojeno, ale zvuk nepřichází", preruseno: "spojení se přerušilo, zkouším znovu…", nejde: "prohlížeč neumí přehrát zvuk ze sítě",
    hlasit: "pípnout při rozpadu spojení", spatny: "zadej kmitočet v MHz, třeba 14,074", mimo: "kmitočet mimo rozsah", spatnyVykon: "zadej výkon ve wattech",
    ladeni: "Ladění", poslech: "Poslech", kolecko: "Kolečkem myši nad číslicí ladíš tu číslici.",
    zarizeni: { stanice: "stanice", skener: "skener" },
    cinnost: { skenuje: "skenuje", posloucha: "poslouchá", dekoduje: "dekóduje", klid: "klid" },
    skenovat: "Skenovat", zastavitSken: "Zastavit", podrzet: "Podržet", pustit: "Pustit", preskocit: "Přeskočit", vyradit: "Vyřadit",
    samostatne: "Příjem bez ELCATu", nenisken: "Skenování zatím žádný ELCAT nezadal. Spusť ho jednou z ELCATu, pak půjde i odsud.",
    vyraditPopis: "Kanál se ve skenu dál vynechává", kanalu: "{n} kanálů", kolo: "kolo {s} s", rucne: "Ruční poslech", poslouchej: "Naladit",
    dab: "DAB+", blok: "multiplex", spustit: "Spustit", hledat: "Hledat", hledam: "hledám {h}/{c} · {b}", vseBloky: "Všechny bloky", nalezene: "Nalezené",
    slyseno: "Naposledy slyšeno", nicSlyseno: "Zatím nic.", zpravy: "Zprávy", nicZpravy: "Zatím žádné zprávy.", ticho: "připojeno · čeká se na provoz",
    dodavka: "zvuk z krabičky {p} %", hlasPrehravace: "hlasitost přehrávače", odberBezi: "běží", odber: "posláno {z} s, z toho ticho {t} s, děr {d}, zahozeno {x} s, zdržení {p} s",
    ma: "Music Assistant", maPopis: "Trvalé adresy do knihovny Music Assistantu (Rádia → přidat z adresy). Klepnutím se adresa zkopíruje. Stanici si skener po spuštění sám naladí, pokud ho neovládá ELCAT. Adresa funguje bez přihlášení, chrání ji jen klíč v ní.",
    maZive: { stanice: "Rádio živě", skener: "Skener živě (co zrovna běží)" }, maKopirovat: "kopírovat", maHotovo: "Zkopírováno: {n}", maRucne: "Zkopíruj ručně:",
    maNovy: "Nový klíč", maDotaz: "Všechny dosavadní adresy přestanou platit a v Music Assistantu je bude třeba přidat znovu. Pokračovat?",
  },
  en: {
    nacitam: "Loading…", zadna: "No ELCAT device is connected.",
    zamek: {
      nedostupna: "device is not responding", radio: "radio is not connected", vypnuto: "control is disabled in station settings",
      elcat: "controlled by ELCAT — listening only", vysila: "no tuning while transmitting", spravce: "only HA administrators can control",
    },
    volne: "control available", vysilaTx: "transmitting", sila: "signal strength", krok: "step", dolu: "Tune down one step", nahoru: "Tune up one step",
    kmitocet: "frequency in MHz", naladit: "Tune", mod: "mode", prepni: "VFO A/B", vykon: "power W", nastavit: "Power W",
    poslouchat: "▶ Listen here", zastavit: "■ Stop", hlasitost: "volume",
    hratNa: "Play on", vyber: "choose a player", hrat: "Play", stop: "Stop", ostatni: "Other players",
    zpozdeni: "players sound with a delay", spoustim: "starting…", zadny: "no players",
    pripojuji: "connecting…", hraje: "playing · buffer {ms} ms", vypadky: " · dropouts {n}",
    ceka: "connected, but no audio arrives", preruseno: "connection lost, retrying…", nejde: "this browser cannot play network audio",
    hlasit: "beep when the connection is lost", spatny: "enter a frequency in MHz, e.g. 14.074", mimo: "frequency out of range", spatnyVykon: "enter power in watts",
    ladeni: "Tuning", poslech: "Listening", kolecko: "Scroll over a digit to tune that digit.",
    zarizeni: { stanice: "station", skener: "scanner" },
    cinnost: { skenuje: "scanning", posloucha: "listening", dekoduje: "decoding", klid: "idle" },
    skenovat: "Scan", zastavitSken: "Stop", podrzet: "Hold", pustit: "Release", preskocit: "Skip", vyradit: "Exclude",
    samostatne: "Reception without ELCAT", nenisken: "No ELCAT has started a scan yet. Start it once from ELCAT, then it works from here too.",
    vyraditPopis: "The scan keeps leaving this channel out", kanalu: "{n} channels", kolo: "round {s} s", rucne: "Manual listening", poslouchej: "Tune",
    dab: "DAB+", blok: "multiplex", spustit: "Start", hledat: "Search", hledam: "searching {h}/{c} · {b}", vseBloky: "All blocks", nalezene: "Found",
    slyseno: "Last heard", nicSlyseno: "Nothing yet.", zpravy: "Messages", nicZpravy: "No messages yet.", ticho: "connected · waiting for traffic",
    dodavka: "audio from the box {p} %", hlasPrehravace: "player volume", odberBezi: "running", odber: "sent {z} s, silence {t} s, gaps {d}, dropped {x} s, lag {p} s",
    ma: "Music Assistant", maPopis: "Permanent addresses for the Music Assistant library (Radio → add from URL). Click to copy. The scanner tunes the station itself when played, unless ELCAT controls it. The address works without login and is protected only by the key in it.",
    maZive: { stanice: "Radio live", skener: "Scanner live (whatever is on)" }, maKopirovat: "copy", maHotovo: "Copied: {n}", maRucne: "Copy manually:",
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
  }

  set hass(h) {
    const prvni = !this._hass;
    this._hass = h;
    if (prvni) this._start();
    const m = this.shadowRoot.querySelector("ha-menu-button");
    if (m) m.hass = h;
    this._karty?.forEach((k) => { k.hass = h; });
    this._prehravace();
  }

  set narrow(n) { this._narrow = n; const m = this.shadowRoot.querySelector("ha-menu-button"); if (m) m.narrow = n; }

  get _t() { return TEXTY[(this._hass?.language || "cs").startsWith("cs") ? "cs" : "en"]; }
  _(id) { return this.shadowRoot.getElementById(id); }

  connectedCallback() { if (this._hass && this._entry) this._odebirej(); }
  disconnectedCallback() { this._poslech?.chce && this._poslech.zastav(); this._odhlas(); }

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

  get _skener() { return this._stanice.find((s) => s.entry_id === this._entry)?.druh === "skener"; }

  _ukaz(s) {
    this._stav = s;
    if (this._skener) { this._ukazSkener(s); return; }
    const t = this._t, b = s.vfo === "B";
    const f = b ? s.kmitocetB : s.kmitocetA, druhy = b ? s.kmitocetA : s.kmitocetB;
    // Po naladění chvíli držet cíl: stanice ještě může poslat starý kmitočet.
    if (this._cil != null && (f === this._cil || Date.now() - this._cilKdy > 2500) && !this._ladim) this._cil = null;
    this._kresliKmitocet(this._cil ?? f);
    this._("vfo").textContent = s.vfo || "";
    this._("druhy").textContent = druhy == null ? "" : (b ? "A " : "B ") + this._mhz(druhy);
    this._("mod").textContent = s.mod || "—";
    this._("tx").classList.toggle("sviti", !!s.vysila);
    const m = s.sMetr;
    this._("smetr").textContent = m == null ? "—" : m <= 9 ? "S" + m : "S9+" + (m - 9) * 10;
    this._("smetrPruh").style.width = (m == null ? 0 : Math.min(100, (m / 15) * 100)) + "%";
    const pct = (x) => Math.round(x * 100) + " %";
    this._("udaje").textContent = [
      s.radio, s.napeti != null && this._des(s.napeti) + " V",
      s.vysila && s.vykonMetr != null && "PWR " + pct(s.vykonMetr),
      s.vysila && s.psv != null && "SWR " + this._des(s.psv),
    ].filter(Boolean).join(" · ");
    this._ukazZamek();
    const mod = this._("volbaModu");
    if (this.shadowRoot.activeElement !== mod) mod.value = this._mody.includes(s.mod) ? s.mod : "";
    const v = this._("vykon");
    if (this.shadowRoot.activeElement !== v) v.value = s.vykon ?? "";
  }

  get _carka() { return (1.1).toLocaleString(this._hass.language)[1]; }
  _ukazZamek() {
    const t = this._t, z = this._zamek, st = this._("zamek");
    this.shadowRoot.querySelectorAll(".ovl").forEach((e) => { e.disabled = !!z; });
    st.textContent = z ? t.zamek[z] || z : t.volne;
    st.className = "zamek " + (z === "elcat" || z === "vysila" || z === "spravce" ? "drzi" : z ? "chyba" : "volne");
    if (Date.now() > this._chybaDo) this._("ladStav").textContent = "";
  }

  // ——— Skener ———
  _ukazSkener(s) {
    const t = this._t, jazyk = this._hass.language, hz = s.hz;
    this._("kmit").textContent = hz ? (hz / 1e6).toFixed(4).replace(".", this._carka) : "—";
    const dabSt = s.dab?.stanice.find((x) => x.sid === s.dab.hraje);
    this._("druhy").textContent = s.dab ? [s.dab.blok, s.dab.nazev].filter(Boolean).join(" · ") : s.rds?.nazev || "";
    this._("mod").textContent = s.dab ? "DAB+" : s.druh || "—";
    this._("cinnost").textContent = t.cinnost[s.cinnost] || "—";
    this._("udaje").textContent = [
      s.kanalu ? t.kanalu.replace("{n}", s.kanalu) : "", s.kolo_ms ? t.kolo.replace("{s}", this._des(s.kolo_ms / 1000)) : "",
      s.ctcss ? "CTCSS " + this._des(s.ctcss) : "", s.teplota != null ? Math.round(s.teplota) + " °C" : "",
      s.cinnost === "posloucha" && s.dodavka != null ? t.dodavka.replace("{p}", s.dodavka) : "",
    ].filter(Boolean).join(" · ");
    this._("hlaska").textContent = dabSt ? [dabSt.nazev, dabSt.text].filter(Boolean).join(" — ") : s.rds?.text || s.hlaska || "";
    // Rozhlas (DAB+, FM) chodí po větších kusech a na zpoždění u něj nesejde; úzké módy se ladí sluchem.
    const rozhlas = !!s.dab || s.druh === "WFM";
    // DAB+ dekodér vydává zvuk po dávkách dlouhých i přes vteřinu: zásoba musí dávku i mezeru po ní pokrýt.
    this._poslech.napred = s.cinnost === "skenuje" ? 8 : rozhlas ? 6 : 0.35;
    this._poslech.nejvicZasoba = rozhlas ? 4 : 0.6;
    this._poslech.zakladZasoba = rozhlas ? 1 : 0.15;
    this._ukazZamek();
    const z = !!this._zamek, hraje = s.cinnost === "skenuje" && !!hz;
    this._("skenovat").disabled = z || !s.ma_sken;
    this._("skenovat").classList.toggle("hl", s.cinnost !== "skenuje");
    this._("skenovat").title = s.dostupna && !s.ma_sken ? t.nenisken : "";
    this._("samostatne").hidden = !s.samostatne;
    this._("podrz").textContent = s.podrzeno ? t.pustit : t.podrzet;
    for (const id of ["podrz", "preskoc", "vyrad"]) this._(id).disabled = z || !hraje;
    if (!z && !s.ma_sken && !this._("ladStav").textContent) this._("ladStav").textContent = t.nenisken;

    // Seznamy překreslit jen při změně, ať neuteče rozkliknutá nabídka ani klepnutí.
    this._seznam("multiplexy", s.multiplexy, () => {
      const sel = this._("blok"), byl = sel.value || nacti("blok", "");
      const volby = (l) => l.map(([b, n]) => `<option value="${esc(b)}">${esc(n)}</option>`).join("");
      const zname = (s.multiplexy || []).map((m) => [m.blok, `${m.blok} · ${m.nazev}`]);
      sel.innerHTML = (zname.length ? `<optgroup label="${t.nalezene}">${volby(zname)}</optgroup>` : "") +
        `<optgroup label="${t.vseBloky}">${volby(BLOKY_DAB.filter((b) => !zname.some((m) => m[0] === b)).map((b) => [b, b]))}</optgroup>`;
      if (byl) sel.value = byl;
    });
    const h = s.dab_hledani;
    this._("dabStav").textContent = h?.bezi ? t.hledam.replace("{h}", h.hotovo).replace("{c}", h.celkem).replace("{b}", h.prave || "") : s.dab?.hlaska || h?.hlaska || "";
    this._seznam("dabStanice", s.dab && [s.dab.stanice.map((x) => [x.sid, x.nazev]), s.dab.hraje, z], () => {
      this._("dabStanice").innerHTML = (s.dab?.stanice || []).map((x) =>
        `<button class="radka${x.sid === s.dab.hraje ? " vybrana" : ""}" data-sid="${esc(x.sid)}" ${z ? "disabled" : ""}>${esc(x.nazev)}</button>`).join("");
    });
    const cas = (c) => new Date(c).toLocaleTimeString(jazyk, { hour: "2-digit", minute: "2-digit", second: "2-digit" });
    const mhz = (x) => (x / 1e6).toFixed(4).replace(".", this._carka);
    this._seznam("slyseno", [s.slyseno, z], () => {
      this._("slyseno").innerHTML = (s.slyseno || []).map((x) =>
        `<button class="radka" data-hz="${Number(x.hz)}" data-am="${x.am ? 1 : ""}" ${z ? "disabled" : ""}><span class="mono">${mhz(x.hz)}</span> ${x.am ? "AM" : "FM"}<small>${cas(x.cas)}</small></button>`).join("")
        || `<div class="nic">${t.nicSlyseno}</div>`;
    });
    // Kdo si bere zvuk pro reproduktor a jak mu to jde — když „Hrát na“ nehraje, je tu vidět proč.
    const kdy = (c) => new Date(c * 1000).toLocaleTimeString(jazyk, { hour: "2-digit", minute: "2-digit", second: "2-digit" });
    this._("odbery").innerHTML = (s.odbery || []).slice().reverse().map((o) =>
      `<div>${kdy(o.od)}${o.do ? "–" + kdy(o.do) : " " + t.odberBezi} · ${esc(o.kdo)} · ${esc(o.adresa)} · ${t.odber.replace("{z}", this._des(o.zvuku_s)).replace("{t}", this._des(o.ticha_s)).replace("{d}", o.der).replace("{x}", this._des(o.zahozeno_s)).replace("{p}", this._des(o.zdrzeni_s))}</div>`).join("");
    this._seznam("ma", [s.ma, !!this._ma], () => this._kresliMA(s.ma || []));
    this._seznam("zpravy", s.zpravy, () => {
      this._("zpravy").innerHTML = (s.zpravy || []).map((x) =>
        `<div class="zprava"><small>${cas(x.cas)} · ${esc(x.druh)} · ${esc(x.komu)}${x.hz ? " · " + mhz(x.hz) : ""}</small>${esc(x.text)}</div>`).join("")
        || `<div class="nic">${t.nicZpravy}</div>`;
    });
  }

  _seznam(jmeno, data, kresli) {
    const klic = JSON.stringify(data ?? null);
    this._klice ??= {};
    if (this._klice[jmeno] === klic) return;
    this._klice[jmeno] = klic;
    kresli();
  }

  _povelSkeneru(akce, p = {}) { return this._posli({ type: "elcat/skener/povel", entry_id: this._entry, akce, ...p }); }

  _poslouchej(hz, druh) {
    if (!(hz >= 1e5 && hz <= 6e9)) { this._chyba(this._t.mimo); return; }
    this._("novy").value = (hz / 1e6).toFixed(4).replace(".", this._carka);
    this._("druh").value = druh; uloz("druh", druh);
    this._povelSkeneru("poslech", { hz, druh });
  }

  _mhz(hz) { return (hz / 1e6).toFixed(6).replace(".", this._carka).replace(/(\d{3})$/, " $1"); }
  _des(x) { return Number(x).toFixed(1).replace(".", this._carka); }

  _kresliKmitocet(hz) {
    const el = this._("kmit");
    if (this._kresleny === hz) return;
    this._kresleny = hz;
    if (hz == null) { el.textContent = "—"; return; }
    const text = String(hz).padStart(7, "0"), n = text.length;
    let html = "";
    for (let i = 0; i < n; i++) {
      const rad = n - 1 - i;
      html += `<span data-rad="${rad}">${text[i]}</span>`;
      if (rad === 6) html += `<i>${this._carka}</i>`; else if (rad === 3) html += "<i> </i>";
    }
    el.innerHTML = html;
  }

  // ——— Povely ———
  _chyba(text) { this._("ladStav").textContent = text; this._chybaDo = Date.now() + 4000; }

  _povel(p) { return this._posli({ type: "elcat/povel", entry_id: this._entry, ...p }); }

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

  get _kmitocetTed() { const s = this._stav; return this._cil ?? (s?.vfo === "B" ? s.kmitocetB : s?.kmitocetA); }

  // Při rychlém otáčení kolečkem se posílá vždy jen poslední cíl, ne každý krok.
  async _nalad(hz) {
    if (this._zamek) return;
    if (!(hz > 30000 && hz < 2e9)) { this._chyba(this._t.mimo); return; }
    this._cil = hz; this._cilKdy = Date.now();
    this._kresliKmitocet(hz);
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

  // ——— Zvuk ———
  async _adresaPoslechu() {
    const { path } = await this._hass.callWS({ type: "auth/sign_path", path: `/api/elcat/poslech/${this._entry}`, expires: 30 });
    return new URL(path, location.origin).href.replace(/^http/, "ws");
  }

  _zvukStav(s, u) {
    const t = this._t, el = this._("zvukStav"), b = this._("poslech");
    b.textContent = this._poslech.chce ? t.zastavit : t.poslouchat;
    b.classList.toggle("hraje", this._poslech.chce);
    el.className = "stav" + (["preruseno", "ceka", "nejde"].includes(s) ? " chyba" : "");
    el.textContent = s === "stop" ? "" : s === "hraje" ? t.hraje.replace("{ms}", u.ms) + (u.n ? t.vypadky.replace("{n}", u.n) : "") : t[s];
  }

  // ——— Přehrávače ———
  _prehravace() {
    const sel = this.shadowRoot.getElementById("prehravac");
    if (!sel) return;
    const h = this._hass, t = this._t;
    const vse = Object.values(h.states)
      .filter((s) => s.entity_id.startsWith("media_player.") && s.state !== "unavailable" && (s.attributes.supported_features & UMI_PREHRAT))
      .map((s) => ({ id: s.entity_id, nazev: s.attributes.friendly_name || s.entity_id, ma: h.entities?.[s.entity_id]?.platform === "music_assistant" }))
      .sort((a, b) => a.nazev.localeCompare(b.nazev));
    const klic = JSON.stringify(vse);
    if (klic !== this._klicPrehravacu) {
      this._klicPrehravacu = klic;
      const volby = (l) => l.map((p) => `<option value="${esc(p.id)}">${esc(p.nazev)}</option>`).join("");
      const ma = vse.filter((p) => p.ma), jine = vse.filter((p) => !p.ma), zvolen = sel.value || nacti("prehravac", "");
      sel.innerHTML = `<option value="">${vse.length ? t.vyber : t.zadny}</option>` +
        (ma.length ? `<optgroup label="Music Assistant">${volby(ma)}</optgroup><optgroup label="${t.ostatni}">${volby(jine)}</optgroup>` : volby(jine));
      sel.value = vse.some((p) => p.id === zvolen) ? zvolen : "";
    }
    this._stavPrehravace();
  }

  _stavPrehravace() {
    const id = this._("prehravac").value, s = id && this._hass.states[id];
    this._("hrat").disabled = this._("stop").disabled = !s;
    // Hlasitost zvoleného přehrávače; při tažení se hodnotou z HA nepřepisuje.
    const hl = s ? s.attributes.volume_level : null, pos = this._("hlasPrehravace");
    this._("hlasPrehravaceRadek").hidden = hl == null;
    if (hl != null && Date.now() > (this._hlasDo || 0)) { pos.value = Math.round(hl * 100); this._("hlasPrehravaceText").textContent = pos.value + " %"; }
    if (Date.now() < (this._prehravacDo || 0)) return;
    this._("prehravacStav").textContent = !s ? "" : s.state === "playing" ? (s.attributes.media_title || s.state) : this._t.zpozdeni;
  }

  async _prehravac(sluzba, data) {
    const id = this._("prehravac").value, el = this._("prehravacStav");
    if (!id) return;
    el.className = "stav";
    el.textContent = sluzba === "play_media" ? this._t.spoustim : "";
    this._prehravacDo = Date.now() + 1500;
    try {
      await this._hass.callService("media_player", sluzba, { entity_id: id, ...data });
      this._prehravacDo = 0; this._stavPrehravace();
    } catch (e) { el.className = "stav chyba"; el.textContent = e.message || String(e); this._prehravacDo = Date.now() + 8000; }
  }

  // ——— Kreslení ———
  _kostra() {
    this.shadowRoot.innerHTML = `
      <style>
        :host { display: block; min-height: 100%; background: var(--primary-background-color); color: var(--primary-text-color); }
        * { box-sizing: border-box; }
        header { display: flex; align-items: center; gap: 8px; height: var(--header-height, 56px); padding: 0 12px;
          background: var(--app-header-background-color, var(--primary-color)); color: var(--app-header-text-color, #fff);
          border-bottom: var(--app-header-border-bottom, none); position: sticky; top: 0; z-index: 4; }
        header h1 { font-size: 20px; font-weight: 400; margin: 0; }
        main { display: grid; gap: 12px; padding: 12px; align-items: start; grid-template-columns: minmax(0, 1fr); }
        @media (min-width: 820px) { main { grid-template-columns: 380px minmax(0, 1fr); } }
        @media (min-width: 1300px) { main { grid-template-columns: 380px minmax(0, 1fr) minmax(0, 1fr); } }
        .sloupec { display: grid; gap: 12px; min-width: 0; grid-template-columns: minmax(0, 1fr); }
        section { background: var(--ha-card-background, var(--card-background-color)); padding: 12px;
          border: 1px solid var(--ha-card-border-color, var(--divider-color)); border-radius: var(--ha-card-border-radius, 12px); }
        h2 { font-size: 13px; font-weight: 500; color: var(--secondary-text-color); margin: 0 0 8px; }
        .mono { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; }
        .hlavni { display: flex; align-items: baseline; gap: 8px; white-space: nowrap; }
        #kmit { font-size: 30px; font-weight: 600; line-height: 1.2; }
        #kmit i { font-style: normal; } #kmit i:last-of-type { letter-spacing: -.3em; }
        .lze #kmit span { cursor: ns-resize; border-radius: 3px; }
        .lze #kmit span:hover { background: color-mix(in srgb, var(--primary-color) 25%, transparent); }
        #druhy { font-size: 13px; color: var(--secondary-text-color); min-height: 18px; }
        .stitky { display: flex; gap: 6px; align-items: center; margin-top: 6px; font-size: 13px; }
        .stitek { border: 1px solid var(--divider-color); border-radius: 6px; padding: 1px 8px; }
        #mod { min-width: 62px; text-align: center; } #vfo { min-width: 28px; text-align: center; }
        #tx { visibility: hidden; background: var(--error-color); border-color: var(--error-color); color: #fff; }
        #tx.sviti { visibility: visible; }
        #udaje { margin-left: auto; color: var(--secondary-text-color); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
        .pruh { height: 8px; border-radius: 4px; background: var(--divider-color); overflow: hidden; margin-top: 10px; }
        .pruh div { height: 100%; width: 0; background: var(--success-color, #43a047); transition: width .2s; }
        .radek { display: flex; justify-content: space-between; font-size: 12px; color: var(--secondary-text-color); margin-top: 3px; }
        .zamek { font-size: 13px; margin-top: 8px; padding: 5px 8px; border-radius: 6px; border: 1px solid var(--divider-color); color: var(--secondary-text-color); }
        .zamek.drzi { border-color: var(--warning-color); color: var(--primary-text-color); }
        .zamek.chyba { border-color: var(--error-color); color: var(--primary-text-color); }
        .rada { display: flex; gap: 6px; margin-top: 8px; } h2 + .rada { margin-top: 0; }
        button, select, input { font: inherit; color: inherit; }
        button, select, input:not([type=range]):not([type=checkbox]) { min-height: 40px; border-radius: 8px;
          border: 1px solid var(--divider-color); background: var(--primary-background-color); padding: 6px 10px; }
        button { cursor: pointer; white-space: nowrap; flex: none; touch-action: manipulation; }
        button.hl { background: var(--primary-color); border-color: var(--primary-color); color: var(--text-primary-color, #fff); font-weight: 500; }
        button.hl.hraje { background: transparent; color: var(--primary-text-color); border-color: var(--divider-color); }
        button:disabled, select:disabled, input:disabled { opacity: .45; cursor: default; }
        :focus-visible { outline: 2px solid var(--primary-color); outline-offset: 1px; }
        .roste { flex: 1 1 0; min-width: 0; } .krokTl { width: 64px; font-size: 20px; } .tl { width: 92px; }
        #poslech { width: 100%; }
        input[type=range] { width: 100%; margin: 4px 0; accent-color: var(--primary-color); }
        .stav { font-size: 12px; color: var(--secondary-text-color); min-height: 17px; margin-top: 6px; overflow-wrap: anywhere; }
        .stav.chyba { color: var(--error-color); }
        [hidden] { display: none !important; } .volba { display: flex; gap: 6px; align-items: center; font-size: 12px; color: var(--secondary-text-color); margin-top: 4px; cursor: pointer; }
        .zalozky { display: flex; gap: 4px; margin-left: auto; min-width: 0; overflow-x: auto; }
        .zalozky button { background: transparent; border-color: transparent; min-height: 36px; color: inherit; opacity: .75; }
        .zalozky button.vybrana { border-color: currentColor; opacity: 1; }
        .rada > button.roste { flex: 1; min-width: 0; padding: 6px 4px; }
        #cinnost { min-width: 78px; text-align: center; }
        #hlaska { font-size: 13px; color: var(--secondary-text-color); min-height: 36px; margin-top: 6px; line-height: 18px; overflow: hidden;
          display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow-wrap: anywhere; }
        .seznam { max-height: 420px; overflow-y: auto; display: grid; gap: 4px; }
        .radka { text-align: left; min-height: 36px; display: flex; gap: 8px; align-items: center; width: 100%; white-space: normal; }
        .radka small { margin-left: auto; color: var(--secondary-text-color); }
        .radka.vybrana { border-color: var(--primary-color); color: var(--primary-color); font-weight: 500; }
        .zprava { font-size: 13px; padding: 6px 0; border-top: 1px solid var(--divider-color); overflow-wrap: anywhere; }
        .zprava:first-child { border-top: 0; } .zprava small { display: block; color: var(--secondary-text-color); }
        .nic { font-size: 13px; color: var(--secondary-text-color); }
        #prazdno { padding: 24px; color: var(--secondary-text-color); }
      </style>
      <header><ha-menu-button></ha-menu-button><h1>ELCAT</h1><div class="zalozky" id="zarizeni" role="tablist"></div></header>
      <div id="prazdno">${this._t.nacitam}</div><main hidden></main>`;
    const m = this.shadowRoot.querySelector("ha-menu-button");
    m.hass = this._hass; m.narrow = this._narrow;
  }

  _obsah() {
    this._("prazdno").hidden = true;
    this.shadowRoot.querySelector("main").hidden = false;
    this._cil = null; this._kresleny = undefined; this._klice = {}; this._karty = null; this._stav = null;
    this._poslech.prerusovany = this._skener; this._poslech.napred = 0.6;
    if (this._skener) this._obsahSkeneru(); else this._obsahStanice();
    this._zalozky();
  }

  // Přepínač zařízení nahoře (jen když je z čeho vybírat).
  _zalozky() {
    const t = this._t;
    const el = this._("zarizeni");
    el.hidden = this._stanice.length < 2;
    el.innerHTML = this._stanice.map((s) =>
      `<button role="tab" aria-selected="${s.entry_id === this._entry}" class="${s.entry_id === this._entry ? "vybrana" : ""}" data-id="${esc(s.entry_id)}">${esc(/skener/i.test(s.nazev) || s.druh !== "skener" && /stanice/i.test(s.nazev) ? s.nazev.replace(/^ELCAT /, "") : t.zarizeni[s.druh] + " " + s.nazev.replace(/^ELCAT /, ""))}</button>`).join("");
    el.onclick = (e) => {
      const id = e.target.closest("[data-id]")?.dataset.id;
      if (!id || id === this._entry) return;
      if (this._poslech.chce) this._poslech.zastav();
      this._entry = id; uloz("stanice", id);
      this._obsah(); this._odebirej();
    };
  }

  _krokText(k) { return k < 1000 ? k + " Hz" : (k / 1000).toLocaleString(this._hass.language, { maximumFractionDigits: 2 }) + " kHz"; }

  _htmlPoslech() {
    const t = this._t;
    return `
        <section>
          <h2>${t.poslech}</h2>
          <button class="hl" id="poslech">${t.poslouchat}</button>
          <label class="radek" for="hlasitost" style="margin-top:8px"><span>${t.hlasitost}</span><span id="hlasitostText" class="mono"></span></label>
          <input type="range" id="hlasitost" min="0" max="100">
          <label class="volba" ${this._skener ? "hidden" : ""}><input type="checkbox" id="pipat"> ${t.hlasit}</label>
          <div id="zvukStav" class="stav" role="status"></div>
          <div class="rada">
            <select class="roste" id="prehravac" aria-label="${t.hratNa}"></select>
            <button id="hrat" disabled>${t.hrat}</button><button id="stop" disabled>${t.stop}</button>
          </div>
          <div id="hlasPrehravaceRadek" hidden>
            <label class="radek" for="hlasPrehravace" style="margin-top:8px"><span>${t.hlasPrehravace}</span><span id="hlasPrehravaceText" class="mono"></span></label>
            <input type="range" id="hlasPrehravace" min="0" max="100">
          </div>
          <div id="prehravacStav" class="stav" role="status"></div>
          <div id="odbery" class="nic"></div>
        </section>
        <section id="maSekce" hidden>
          <h2>${t.ma}</h2>
          <div class="nic">${t.maPopis}</div>
          <div id="ma" class="seznam" style="margin-top:8px"></div>
          <div id="maStav" class="stav" role="status"></div>
          <input id="maAdresa" class="mono" style="width:100%;box-sizing:border-box;margin-top:6px" readonly hidden aria-label="${t.maRucne}">
          <div class="rada"><button id="maKlic">${t.maNovy}</button></div>
        </section>`;
  }

  // Ovladače poslechu a přehrávačů — stejné u stanice i skeneru.
  _spolecne() {
    this._("poslech").onclick = () => { if (this._poslech.chce) this._poslech.zastav(); else this._poslech.spust(); };
    const hl = this._("hlasitost");
    hl.value = this._poslech._hlasitost;
    hl.oninput = () => { this._poslech.hlasitost = +hl.value; this._("hlasitostText").textContent = hl.value + " %"; uloz("hlasitost", hl.value); };
    hl.oninput();
    this._("pipat").checked = this._poslech.pipat;
    this._("pipat").onchange = () => { this._poslech.pipat = this._("pipat").checked; uloz("pipat", this._poslech.pipat ? "1" : "0"); };
    this._("prehravac").onchange = () => { uloz("prehravac", this._("prehravac").value); this._prehravacDo = 0; this._stavPrehravace(); };
    this._("hrat").onclick = () => this._prehravac("play_media", { media_content_id: `media-source://elcat/${this._entry}/radio`, media_content_type: "music" });
    this._("stop").onclick = () => this._prehravac("media_stop", {});
    const hp = this._("hlasPrehravace");
    hp.oninput = () => { this._hlasDo = Date.now() + 3000; this._("hlasPrehravaceText").textContent = hp.value + " %"; };
    hp.onchange = () => {
      const id = this._("prehravac").value;
      this._hlasDo = Date.now() + 3000;
      if (id) this._hass.callService("media_player", "volume_set", { entity_id: id, volume_level: hp.value / 100 }).catch((e) => this._chyba(e.message || String(e)));
    };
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
    this._("maAdresa").hidden = true; this._("maStav").textContent = "";
    this._kresliMA();
  }

  _kresliMA(polozky) {
    if (polozky) this._maPolozky = polozky;
    if (!this._ma) return;
    const t = this._t;
    const vse = [{ id: "zive", nazev: t.maZive[this._skener ? "skener" : "stanice"] }, ...this._maPolozky];
    this._("ma").innerHTML = vse.map((x) =>
      `<button class="radka" data-ma="${esc(x.id)}" data-nazev="${esc(x.nazev)}">${esc(x.nazev)}<small>${t.maKopirovat}</small></button>`).join("");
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
    this._("maStav").textContent = ok ? this._t.maHotovo.replace("{n}", nazev) : this._t.maRucne;
  }

  _obsahSkeneru() {
    const t = this._t;
    this.shadowRoot.querySelector("main").innerHTML = `
      <div class="sloupec">
        <section>
          <div class="hlavni mono"><span id="kmit">—</span><span>MHz</span></div>
          <div id="druhy"></div>
          <div class="stitky"><span class="stitek" id="cinnost">—</span><span class="stitek" id="mod">—</span><span id="udaje"></span></div>
          <div id="hlaska"></div>
          <div id="zamek" class="zamek" role="status">${t.nacitam}</div>
          <div class="rada"><button class="roste hl" id="skenovat" disabled>${t.skenovat}</button><button class="ovl roste" id="zastavit" disabled>${t.zastavitSken}</button></div>
          <div class="rada"><button class="roste" id="podrz" disabled>${t.podrzet}</button><button class="roste" id="preskoc" disabled>${t.preskocit}</button><button class="roste" id="vyrad" title="${t.vyraditPopis}" disabled>${t.vyradit}</button></div>
          <div class="rada"><button class="ovl roste" id="samostatne" hidden disabled>${t.samostatne}</button></div>
          <div id="ladStav" class="stav" role="status"></div>
        </section>
        <section>
          <h2>${t.rucne}</h2>
          <form class="rada" id="formKmit">
            <input class="ovl roste" id="novy" inputmode="decimal" autocomplete="off" placeholder="${t.kmitocet}" aria-label="${t.kmitocet}" disabled>
            <select class="ovl" id="druh" aria-label="${t.mod}" disabled>${this._druhy.map((d) => `<option>${esc(d)}</option>`).join("")}</select>
            <button class="ovl tl" disabled>${t.poslouchej}</button>
          </form>
          <div class="rada">
            <button class="ovl krokTl" id="dolu" aria-label="${t.dolu}" disabled>−</button>
            <select class="ovl roste" id="krokS" aria-label="${t.krok}" disabled>${KROKY_SKENERU.map((k) => `<option value="${k}">${this._krokText(k)}</option>`).join("")}</select>
            <button class="ovl krokTl" id="nahoru" aria-label="${t.nahoru}" disabled>+</button>
          </div>
        </section>
        ${this._htmlPoslech()}
      </div>
      <div class="sloupec">
        <section>
          <h2>${t.dab}</h2>
          <div class="rada">
            <select class="ovl roste" id="blok" aria-label="${t.blok}" disabled></select>
            <button class="ovl" id="dabSpust" disabled>${t.spustit}</button><button class="ovl" id="dabHledej" disabled>${t.hledat}</button>
          </div>
          <div id="dabStav" class="stav" role="status"></div>
          <div id="dabStanice" class="seznam"></div>
        </section>
        <section><h2>${t.slyseno}</h2><div id="slyseno" class="seznam"></div></section>
      </div>
      <div class="sloupec"><section><h2>${t.zpravy}</h2><div id="zpravy" class="seznam"></div></section></div>`;
    this._spolecne();

    this._("skenovat").onclick = () => this._povelSkeneru("pokracuj");
    this._("zastavit").onclick = () => this._povelSkeneru("zastav");
    this._("samostatne").onclick = () => this._povelSkeneru("samostatne");
    this._("podrz").onclick = () => this._povelSkeneru(this._stav?.podrzeno ? "pust" : "podrz");
    this._("preskoc").onclick = () => this._povelSkeneru("preskoc");
    this._("vyrad").onclick = () => this._povelSkeneru("vyrad", this._stav?.hz ? { hz: this._stav.hz } : {});

    this._("druh").value = nacti("druh", "FM");
    this._("krokS").value = nacti("krokS", "12500");
    this._("krokS").onchange = () => uloz("krokS", this._("krokS").value);
    const zadany = () => parseFloat(this._("novy").value.replace(/\s/g, "").replace(",", ".")) * 1e6;
    this._("formKmit").onsubmit = (e) => {
      e.preventDefault();
      const hz = zadany();
      if (!isFinite(hz)) { this._chyba(this._t.spatny); return; }
      this._("novy").blur(); this._poslouchej(hz, this._("druh").value);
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
    this._("slyseno").onclick = (e) => {
      const r = e.target.closest("[data-hz]");
      if (r) this._poslouchej(+r.dataset.hz, r.dataset.am ? "AM" : "FM");
    };
    this._("dabSpust").onclick = () => { const b = this._("blok").value; uloz("blok", b); this._povelSkeneru("dab_spust", { blok: b }); };
    this._("dabHledej").onclick = () => this._povelSkeneru("dab_hledej");
    this._("dabStanice").onclick = (e) => {
      const r = e.target.closest("[data-sid]");
      if (r) this._povelSkeneru("dab_stanice", { sid: r.dataset.sid });
    };
  }

  _obsahStanice() {
    const t = this._t, krok = (k) => this._krokText(k);
    this.shadowRoot.querySelector("main").innerHTML = `
      <div class="sloupec">
        <section id="radio">
          <div class="hlavni mono"><span id="kmit" title="${t.kolecko}">—</span><span>MHz</span></div>
          <div id="druhy" class="mono"></div>
          <div class="stitky"><span class="stitek" id="vfo"></span><span class="stitek" id="mod">—</span><span class="stitek" id="tx">${t.vysilaTx}</span><span id="udaje"></span></div>
          <div class="pruh" aria-hidden="true"><div id="smetrPruh"></div></div>
          <div class="radek"><span>${t.sila}</span><span id="smetr" class="mono">—</span></div>
          <div id="zamek" class="zamek" role="status">${t.nacitam}</div>
        </section>
        <section>
          <h2>${t.ladeni}</h2>
          <div class="rada">
            <button class="ovl krokTl" id="dolu" aria-label="${t.dolu}" disabled>−</button>
            <select class="ovl roste" id="krok" aria-label="${t.krok}" disabled>${KROKY.map((k) => `<option value="${k}">${krok(k)}</option>`).join("")}</select>
            <button class="ovl krokTl" id="nahoru" aria-label="${t.nahoru}" disabled>+</button>
          </div>
          <form class="rada" id="formKmit">
            <input class="ovl roste" id="novy" inputmode="decimal" autocomplete="off" placeholder="${t.kmitocet}" aria-label="${t.kmitocet}" disabled>
            <button class="ovl tl" disabled>${t.naladit}</button>
          </form>
          <div class="rada">
            <select class="ovl roste" id="volbaModu" aria-label="${t.mod}" disabled><option value="" hidden>${t.mod}</option>${this._mody.map((m) => `<option>${esc(m)}</option>`).join("")}</select>
            <button class="ovl tl" id="prepni" disabled>${t.prepni}</button>
          </div>
          <form class="rada" id="formVykon">
            <input class="ovl roste" id="vykon" inputmode="decimal" autocomplete="off" placeholder="${t.vykon}" aria-label="${t.vykon}" title="${t.vykon}" disabled>
            <button class="ovl tl" disabled>${t.nastavit}</button>
          </form>
          <div id="ladStav" class="stav chyba" role="status"></div>
        </section>
        ${this._htmlPoslech()}
      </div>
      <div class="sloupec" id="aprs"></div><div class="sloupec" id="sstv"></div>`;

    this._spolecne();

    this._("krok").value = nacti("krok", "1000");
    this._("krok").onchange = () => uloz("krok", this._("krok").value);
    this._("dolu").onclick = () => this._krok(-1);
    this._("nahoru").onclick = () => this._krok(1);
    this._("radio").addEventListener("wheel", (e) => {
      const s = e.target.closest?.("[data-rad]");
      if (!s || !e.deltaY) return;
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

    this._vlozKarty();
    new MutationObserver(() => this._("radio").classList.toggle("lze", !this._("krok").disabled)).observe(this._("krok"), { attributes: true });
  }

  // APRS a SSTV: stejná karta jako na dashboard.
  async _vlozKarty() {
    await customElements.whenDefined("elcat-card");
    this._karty = ["aprs", "sstv"].map((z) => {
      const k = document.createElement("elcat-card");
      k.setConfig({ zobrazit: z, entry: this._entry, hodin: 6, obrazku: 12, vyska: 420 });
      k.hass = this._hass;
      this._(z)?.replaceChildren(k);
      return k;
    });
  }
}

if (!customElements.get("elcat-panel")) customElements.define("elcat-panel", ElcatPanel);
