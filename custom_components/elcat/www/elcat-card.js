/*
 * ELCAT karta pro Home Assistant: mapa APRS stanic a galerie SSTV obrázků.
 *
 *   type: custom:elcat-card
 *   zobrazit: oba        # oba | aprs | sstv
 *   hodin: 6             # jak staré APRS stanice ukazovat
 *   obrazku: 12          # kolik SSTV obrázků v galerii
 *   vyska: 380           # výška mapy v px
 *
 * Data jdou přes Home Assistant (integrace ELCAT), ne přímo ze stanice —
 * karta tak funguje i přes internet. Mapa: Leaflet + OpenStreetMap.
 */

const LEAFLET = "https://unpkg.com/leaflet@1.9.4/dist/";
let leafletSlib;
function nactiLeaflet() {
  if (window.L) return Promise.resolve();
  if (!leafletSlib) {
    leafletSlib = new Promise((ok, chyba) => {
      const s = document.createElement("script");
      s.src = LEAFLET + "leaflet.js";
      s.onload = ok;
      s.onerror = () => { leafletSlib = undefined; chyba(new Error("Leaflet nejde načíst")); };
      document.head.appendChild(s);
    });
  }
  return leafletSlib;
}

const esc = (t) => String(t ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const mhz = (hz) => (hz ? (hz / 1e6).toFixed(3) + " MHz" : "");

const TEXTY = {
  cs: { aprs: "APRS", sstv: "SSTV", nic: "Zatím nic.", nicAprs: "Za posledních {h} h žádná stanice s polohou.",
        chyba: "Stanice ELCAT neodpovídá.", mapaChyba: "Mapu nejde načíst (není internet?).", nedokonceno: "nedokončeno",
        stanic: "stanic", zavrit: "Zavřít" },
  en: { aprs: "APRS", sstv: "SSTV", nic: "Nothing yet.", nicAprs: "No station with position in the last {h} h.",
        chyba: "ELCAT station is not responding.", mapaChyba: "Map cannot be loaded (no internet?).", nedokonceno: "incomplete",
        stanic: "stations", zavrit: "Close" },
};

class ElcatCard extends HTMLElement {
  setConfig(config) {
    this._config = { zobrazit: "oba", hodin: 6, obrazku: 12, vyska: 380, ...config };
    if (!["oba", "aprs", "sstv"].includes(this._config.zobrazit)) throw new Error("zobrazit: oba | aprs | sstv");
    this._zalozka = this._config.zobrazit === "sstv" ? "sstv" : "aprs";
    this._postav();
  }

  set hass(hass) {
    const prvni = !this._hass;
    this._hass = hass;
    if (prvni) { this._obnov(); }
  }

  connectedCallback() {
    clearInterval(this._casovac);
    this._casovac = setInterval(() => this._obnov(), 30000);
    if (this._hass) this._obnov();
  }

  disconnectedCallback() { clearInterval(this._casovac); }

  getCardSize() { return Math.ceil((this._config?.vyska ?? 380) / 50) + 2; }

  static getStubConfig() { return { zobrazit: "oba", hodin: 6 }; }

  get _t() { return TEXTY[(this._hass?.language || "cs").startsWith("cs") ? "cs" : "en"]; }

  _entry() { return this._config.entry ? "&entry=" + encodeURIComponent(this._config.entry) : ""; }

  _postav() {
    if (!this.shadowRoot) this.attachShadow({ mode: "open" });
    const c = this._config, t = this._t;
    const zalozky = c.zobrazit === "oba"
      ? `<div class="zalozky"><button data-z="aprs">${t.aprs}</button><button data-z="sstv">${t.sstv}</button><span class="info" id="info"></span></div>`
      : `<div class="zalozky"><span class="nadpis">${c.zobrazit === "aprs" ? t.aprs : t.sstv}</span><span class="info" id="info"></span></div>`;
    this.shadowRoot.innerHTML = `
      <link rel="stylesheet" href="${LEAFLET}leaflet.css">
      <style>
        ha-card { overflow: hidden; }
        .zalozky { display: flex; gap: 4px; align-items: center; padding: 8px 12px; border-bottom: 1px solid var(--divider-color); }
        .zalozky button { background: none; border: 0; padding: 6px 10px; border-radius: 6px; cursor: pointer;
          color: var(--secondary-text-color); font: inherit; font-weight: 500; }
        .zalozky button.aktivni { color: var(--primary-color); background: color-mix(in srgb, var(--primary-color) 12%, transparent); }
        .nadpis { font-weight: 500; padding: 6px 4px; }
        .info { margin-left: auto; color: var(--secondary-text-color); font-size: 12px; }
        #mapa { height: ${Number(c.vyska) || 380}px; z-index: 0; }
        .zprava { padding: 16px; color: var(--secondary-text-color); }
        .galerie { display: grid; gap: 8px; padding: 12px; grid-template-columns: repeat(auto-fill, minmax(140px, 1fr)); }
        .galerie figure { margin: 0; cursor: pointer; }
        .galerie img { width: 100%; aspect-ratio: 4/3; object-fit: cover; border-radius: 6px; background: var(--secondary-background-color); display: block; }
        figcaption { font-size: 12px; color: var(--secondary-text-color); margin-top: 3px; line-height: 1.3; }
        figcaption b { color: var(--primary-text-color); }
        .velky { position: absolute; inset: 0; background: rgba(0,0,0,.85); display: flex; flex-direction: column;
          align-items: center; justify-content: center; z-index: 5; padding: 12px; cursor: pointer; color: #fff; font-size: 13px; }
        .velky img { max-width: 100%; max-height: calc(100% - 40px); border-radius: 6px; }
        ha-card { position: relative; }
        .leaflet-tooltip { font-size: 11px; padding: 1px 4px; }
      </style>
      <ha-card>
        ${zalozky}
        <div id="aprs"><div id="mapa"></div><div class="zprava" id="aprsZprava" hidden></div></div>
        <div id="sstv" hidden><div class="galerie" id="galerie"></div><div class="zprava" id="sstvZprava" hidden></div></div>
      </ha-card>`;
    this.shadowRoot.querySelectorAll("[data-z]").forEach((b) => (b.onclick = () => this._prepni(b.dataset.z)));
    this._mapa = undefined;
    this._prepni(this._zalozka);
  }

  _prepni(z) {
    this._zalozka = z;
    const r = this.shadowRoot;
    r.querySelectorAll("[data-z]").forEach((b) => b.classList.toggle("aktivni", b.dataset.z === z));
    r.getElementById("aprs").hidden = z !== "aprs";
    r.getElementById("sstv").hidden = z !== "sstv";
    if (z === "aprs" && this._mapa) setTimeout(() => this._mapa.invalidateSize(), 0);
    if (this._hass) this._obnov();
  }

  async _obnov() {
    if (!this._hass || !this.shadowRoot) return;
    try {
      if (this._zalozka === "aprs") await this._aprs(); else await this._sstv();
    } catch (e) {
      const id = this._zalozka === "aprs" ? "aprsZprava" : "sstvZprava";
      const el = this.shadowRoot.getElementById(id);
      el.hidden = false; el.textContent = this._t.chyba;
    }
  }

  async _aprs() {
    const c = this._config, t = this._t, r = this.shadowRoot;
    const d = await this._hass.callApi("GET", `elcat/aprs?hodin=${encodeURIComponent(c.hodin)}${this._entry()}`);
    const s = (d.stanice || []).filter((x) => x.lat != null && x.lon != null);
    r.getElementById("info").textContent = `${(d.stanice || []).length} ${t.stanic} · ${c.hodin} h`;
    const zprava = r.getElementById("aprsZprava");
    zprava.hidden = s.length > 0;
    zprava.textContent = t.nicAprs.replace("{h}", c.hodin);
    try { await nactiLeaflet(); } catch (e) { zprava.hidden = false; zprava.textContent = t.mapaChyba; return; }
    const L = window.L;
    if (!this._mapa) {
      this._mapa = L.map(r.getElementById("mapa"), { attributionControl: true });
      L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", { maxZoom: 18, attribution: "© OpenStreetMap", referrerPolicy: "strict-origin-when-cross-origin" }).addTo(this._mapa);
      this._vrstva = L.layerGroup().addTo(this._mapa);
      const domov = [this._hass.config.latitude, this._hass.config.longitude];
      if (s.length) this._mapa.fitBounds([...s.map((x) => [x.lat, x.lon]), domov], { padding: [30, 30], maxZoom: 11 });
      else this._mapa.setView(domov, 9);
      L.circleMarker(domov, { radius: 5, color: "#888", weight: 2, fillOpacity: 0.6 }).addTo(this._mapa);
    }
    this._vrstva.clearLayers();
    const barva = getComputedStyle(this).getPropertyValue("--primary-color").trim() || "#03a9f4";
    for (const x of s) {
      if (x.stopa && x.stopa.length > 1) L.polyline(x.stopa, { color: barva, weight: 2, opacity: 0.55 }).addTo(this._vrstva);
      L.circleMarker([x.lat, x.lon], { radius: 6, color: barva, weight: 2, fillOpacity: 0.7 })
        .bindPopup(`<b>${esc(x.znacka)}</b><br>${esc(x.komentar || x.paket)}${x.teplota != null ? "<br>" + x.teplota + " °C" : ""}` +
                   `<br><small>${new Date(x.naposledy).toLocaleString(this._hass.language)} · ${x.pocet}×</small>`)
        .bindTooltip(esc(x.znacka), { permanent: s.length <= 20, direction: "right", offset: [6, 0] })
        .addTo(this._vrstva);
    }
  }

  async _sstv() {
    const c = this._config, t = this._t, r = this.shadowRoot;
    const d = await this._hass.callApi("GET", `elcat/sstv?limit=${Number(c.obrazku) || 12}${this._entry()}`);
    const obr = d.obrazky || [];
    r.getElementById("info").textContent = obr.length ? new Date(obr[0].cas).toLocaleString(this._hass.language) : "";
    const zprava = r.getElementById("sstvZprava");
    zprava.hidden = obr.length > 0; zprava.textContent = t.nic;
    const klic = obr.map((o) => o.soubor).join();
    if (klic === this._sstvKlic) return;
    this._sstvKlic = klic;
    const podpisy = await Promise.all(obr.map((o) =>
      // Podpis kryje i parametry — entry musí být v adrese už při podpisu.
      this._hass.callWS({ type: "auth/sign_path", expires: 24 * 3600,
                          path: `/api/elcat/sstv/${encodeURIComponent(o.soubor)}` + (this._config.entry ? "?entry=" + encodeURIComponent(this._config.entry) : "") })
        .then((x) => x.path).catch(() => "")));
    const g = r.getElementById("galerie");
    g.innerHTML = obr.map((o, i) => `
      <figure data-i="${i}"><img loading="lazy" alt="" src="${esc(podpisy[i])}">
        <figcaption>${esc(o.mod)}${o.znacka ? " · <b>" + esc(o.znacka) + "</b>" : ""}<br>
          ${new Date(o.cas).toLocaleString(this._hass.language, { day: "numeric", month: "numeric", hour: "2-digit", minute: "2-digit" })}
          ${o.kmitocetHz ? " · " + mhz(o.kmitocetHz) : ""}${o.hotovo ? "" : " · " + t.nedokonceno}</figcaption></figure>`).join("");
    g.querySelectorAll("figure").forEach((f) => (f.onclick = () => {
      const o = obr[f.dataset.i];
      const v = document.createElement("div");
      v.className = "velky"; v.title = t.zavrit;
      v.innerHTML = `<img alt="" src="${esc(podpisy[f.dataset.i])}"><div>${esc(o.mod)}${o.znacka ? " · " + esc(o.znacka) : ""} · ${new Date(o.cas).toLocaleString(this._hass.language)}</div>`;
      v.onclick = () => v.remove();
      r.querySelector("ha-card").appendChild(v);
    }));
  }
}

if (!customElements.get("elcat-card")) {
  customElements.define("elcat-card", ElcatCard);
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: "elcat-card",
    name: "ELCAT",
    description: "Mapa APRS stanic a galerie SSTV obrázků ze stanice ELCAT.",
    preview: false,
  });
}
