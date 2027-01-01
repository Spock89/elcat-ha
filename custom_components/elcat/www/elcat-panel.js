/*
 * Stránka ELCAT v postranním panelu Home Assistantu.
 *
 * Rádio u stanice: stav, ladění, mód, VFO, výkon, poslech v prohlížeči
 * a poslání zvuku na přehrávače (Music Assistant a jiné). Pod tím APRS a SSTV
 * — stejná karta, jakou jde dát na dashboard (elcat-card.js).
 *
 * Všechno jde přes Home Assistant, na stanici se prohlížeč nepřipojuje.
 */

const KMITOCET_ZVUKU = 16000;
const KROKY = [10, 100, 1000, 5000, 12500, 25000, 100000];
const UMI_PREHRAT = 512;                 // MediaPlayerEntityFeature.PLAY_MEDIA

const TEXTY = {
  cs: {
    nacitam: "Načítám…", zadna: "Žádná stanice ELCAT není připojená.",
    zamek: {
      nedostupna: "stanice neodpovídá", radio: "rádio není připojené", vypnuto: "ovládání je vypnuté v nastavení stanice",
      elcat: "ovládá ELCAT — odtud jen poslech", vysila: "při vysílání se neladí", spravce: "ovládat smí jen správce HA",
    },
    volne: "ovládání volné", vysilaTx: "vysílá", sila: "síla signálu", krok: "krok", dolu: "Ladit dolů o krok", nahoru: "Ladit nahoru o krok",
    kmitocet: "kmitočet v MHz", naladit: "Naladit", mod: "mód", prepni: "VFO A/B", vykon: "výkon W", nastavit: "Výkon W",
    poslouchat: "▶ Poslouchat zde", zastavit: "■ Zastavit", hlasitost: "hlasitost",
    hratNa: "Hrát na", vyber: "vyber přehrávač", hrat: "Hrát", stop: "Stop", ostatni: "Ostatní přehrávače",
    zpozdeni: "na přehrávači zní se zpožděním", spoustim: "spouštím…", zadny: "žádný přehrávač",
    pripojuji: "připojuji…", hraje: "hraje · zásoba {ms} ms", vypadky: " · výpadky {n}",
    ceka: "připojeno, ale zvuk nepřichází", preruseno: "spojení se přerušilo, zkouším znovu…", nejde: "prohlížeč neumí přehrát zvuk ze sítě",
    hlasit: "pípnout při rozpadu spojení", spatny: "zadej kmitočet v MHz, třeba 14,074", mimo: "kmitočet mimo rozsah", spatnyVykon: "zadej výkon ve wattech",
    ladeni: "Ladění", poslech: "Poslech", kolecko: "Kolečkem myši nad číslicí ladíš tu číslici.",
  },
  en: {
    nacitam: "Loading…", zadna: "No ELCAT station is connected.",
    zamek: {
      nedostupna: "station is not responding", radio: "radio is not connected", vypnuto: "control is disabled in station settings",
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
    ws.onmessage = (e) => { if (e.data instanceof ArrayBuffer && this._ctx && ws === this._ws) this._prehraj(e.data); };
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
    if (this._ws && this._ws.readyState === 1 && ted - Math.max(this._posledniRamec, this._otevreno || 0) > 2000) this._hlas("ceka");
    if (!this._posledniRamec) return;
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
    const v = new Int16Array(data), c = this._ctx;
    let buf;
    if (!this._maly) {
      try {
        buf = c.createBuffer(1, v.length, KMITOCET_ZVUKU);
        const k = buf.getChannelData(0);
        for (let i = 0; i < v.length; i++) k[i] = v[i] / 32768;
      } catch (e) { this._maly = true; }
    }
    if (this._maly) {                    // starší prohlížeč neumí 16 kHz: roztáhnout na 48 kHz
      buf = c.createBuffer(1, v.length * 3, KMITOCET_ZVUKU * 3);
      const k = buf.getChannelData(0);
      for (let i = 0; i < v.length; i++) {
        const a = v[i] / 32768, d = ((i + 1 < v.length ? v[i + 1] : v[i]) / 32768 - a) / 3;
        k[3 * i] = a; k[3 * i + 1] = a + d; k[3 * i + 2] = a + 2 * d;
      }
    }
    // Zásoba se řídí sama: po výpadku povyroste, po minutě klidu zase klesá.
    const t = c.currentTime;
    if (this._dalsi < t + 0.02) {
      if (this._prislo > 5) { this._der++; this._zasoba = Math.min(0.6, this._zasoba + 0.1); this._posledniDera = t; }
      this._dalsi = t + this._zasoba;
    } else if (this._zasoba > 0.15 && t - this._posledniDera > 60) {
      this._zasoba = Math.max(0.15, this._zasoba - 0.05); this._posledniDera = t;
    }
    if (this._dalsi > t + this._zasoba + 0.6) return;    // síť vychrlila moc naráz → zahodit, ať neroste zpoždění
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
    this._stanice = d.stanice; this._mody = d.mody;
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

  _ukaz(s) {
    this._stav = s;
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
    const z = this._zamek;
    this.shadowRoot.querySelectorAll(".ovl").forEach((e) => { e.disabled = !!z; });
    const st = this._("zamek");
    st.textContent = z ? t.zamek[z] || z : t.volne;
    st.className = "zamek " + (z === "elcat" || z === "vysila" || z === "spravce" ? "drzi" : z ? "chyba" : "volne");
    if (Date.now() > this._chybaDo) this._("ladStav").textContent = "";
    const mod = this._("volbaModu");
    if (this.shadowRoot.activeElement !== mod) mod.value = this._mody.includes(s.mod) ? s.mod : "";
    const v = this._("vykon");
    if (this.shadowRoot.activeElement !== v) v.value = s.vykon ?? "";
  }

  get _carka() { return (1.1).toLocaleString(this._hass.language)[1]; }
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

  async _povel(p) {
    try {
      await this._hass.callWS({ type: "elcat/povel", entry_id: this._entry, ...p });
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
        header select { margin-left: auto; color: inherit; background: transparent; max-width: 50%; }
        header option { color: var(--primary-text-color); background: var(--card-background-color); }
        main { display: grid; gap: 12px; padding: 12px; align-items: start; grid-template-columns: minmax(0, 1fr); }
        @media (min-width: 820px) { main { grid-template-columns: 380px minmax(0, 1fr); } }
        @media (min-width: 1300px) { main { grid-template-columns: 380px minmax(0, 1fr) minmax(0, 1fr); } }
        .sloupec { display: grid; gap: 12px; min-width: 0; }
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
        .roste { flex: 1; min-width: 0; } .krokTl { width: 64px; font-size: 20px; } .tl { width: 92px; }
        #poslech { width: 100%; }
        input[type=range] { width: 100%; margin: 4px 0; accent-color: var(--primary-color); }
        .stav { font-size: 12px; color: var(--secondary-text-color); min-height: 17px; margin-top: 6px; overflow-wrap: anywhere; }
        .stav.chyba { color: var(--error-color); }
        .volba { display: flex; gap: 6px; align-items: center; font-size: 12px; color: var(--secondary-text-color); margin-top: 4px; cursor: pointer; }
        #prazdno { padding: 24px; color: var(--secondary-text-color); }
      </style>
      <header><ha-menu-button></ha-menu-button><h1>ELCAT</h1><select id="stanice" hidden aria-label="ELCAT"></select></header>
      <div id="prazdno">${this._t.nacitam}</div><main hidden></main>`;
    const m = this.shadowRoot.querySelector("ha-menu-button");
    m.hass = this._hass; m.narrow = this._narrow;
  }

  _obsah() {
    const t = this._t, r = this.shadowRoot, jazyk = this._hass.language;
    const krok = (k) => (k < 1000 ? k + " Hz" : (k / 1000).toLocaleString(jazyk) + " kHz");
    this._("prazdno").hidden = true;
    const main = r.querySelector("main");
    main.hidden = false;
    main.innerHTML = `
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
        <section>
          <h2>${t.poslech}</h2>
          <button class="hl" id="poslech">${t.poslouchat}</button>
          <label class="radek" for="hlasitost" style="margin-top:8px"><span>${t.hlasitost}</span><span id="hlasitostText" class="mono"></span></label>
          <input type="range" id="hlasitost" min="0" max="100">
          <label class="volba"><input type="checkbox" id="pipat"> ${t.hlasit}</label>
          <div id="zvukStav" class="stav" role="status"></div>
          <div class="rada">
            <select class="roste" id="prehravac" aria-label="${t.hratNa}"></select>
            <button id="hrat" disabled>${t.hrat}</button><button id="stop" disabled>${t.stop}</button>
          </div>
          <div id="prehravacStav" class="stav" role="status"></div>
        </section>
      </div>
      <div class="sloupec" id="aprs"></div><div class="sloupec" id="sstv"></div>`;

    const sel = this._("stanice");
    sel.hidden = this._stanice.length < 2;
    sel.innerHTML = this._stanice.map((s) => `<option value="${esc(s.entry_id)}">${esc(s.nazev)}</option>`).join("");
    sel.value = this._entry;
    sel.onchange = () => {
      if (this._poslech.chce) this._poslech.zastav();
      this._entry = sel.value; uloz("stanice", sel.value);
      this._cil = null; this._kresleny = undefined;
      this._vlozKarty(); this._odebirej();
    };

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
    this._klicPrehravacu = undefined;
    this._prehravace();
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
      this._(z).replaceChildren(k);
      return k;
    });
  }
}

if (!customElements.get("elcat-panel")) customElements.define("elcat-panel", ElcatPanel);
