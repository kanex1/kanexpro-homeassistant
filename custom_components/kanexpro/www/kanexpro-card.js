// KanexPro card and dashboard for Home Assistant.
//   type: custom:kanexpro-card          every KanexPro box (or entry_id: <one box's entry id>, area: <an area's name>)
// The sidebar's "KanexPro" dashboard is kanexpro-panel: filters (All, Video, Switchers, Audio, Control, Presets & walls,
// and one per Home Assistant area), as a menu down the side on a wide screen and chips on a phone; the last one picked is
// kept for each user. An encoder or decoder whose controller is in Home Assistant is not a card of its own: it is listed
// inside its controller's card.
// What a box has comes from the websocket command kanexpro/boxes; what it shows now is its entities' states.
const KX_VERSION = "1";
const MARK = "/kanexpro_brand/icon.png";

const CSS = `
:host{display:block}
.kx{--bg:#e8eef2;--card:#f7fafc;--card2:#dce7ee;--line:#c7d6e0;--line2:#a3bece;--ink:#0b2a39;--ink2:#1d3f50;--mut:#5a7889;
  --dim:#8ba4b2;--sel:#dcecf6;--onsel:#003C53;--or:#EB6313;--or2:#d4560f;--navy:#003C53;--ok:#178a4f;--warn:#a96f00;--bad:#c8362e;
  font:14px/1.45 -apple-system,BlinkMacSystemFont,"SF Pro Text",system-ui,sans-serif;color:var(--ink);background:var(--card);
  border:1px solid var(--line);border-radius:14px;overflow:hidden;position:relative;box-sizing:border-box}
.kx.dark{--bg:#0a2c3b;--card:#10384c;--card2:#174860;--line:#1d5571;--line2:#2b6789;--ink:#eaf3f7;--ink2:#cfe0e8;--mut:#8badbd;
  --dim:#5d8296;--sel:#1B4D70;--onsel:#fff;--or2:#F6821F;--ok:#2fbf71;--warn:#e0a526;--bad:#e5534b}
.kx *{box-sizing:border-box}
.hd{display:flex;align-items:center;gap:10px;padding:12px 14px;border-bottom:1px solid var(--line)}
.hd img{width:30px;height:30px;border-radius:7px;flex:none;background:#fff;padding:3px}
.hd .t{font-weight:700;font-size:16px;line-height:1.2;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.hd .m{font-size:12px;color:var(--mut)}
.hd .grow{flex:1;min-width:0}
.st{display:flex;align-items:center;gap:6px;font-size:12.5px;font-weight:650;color:var(--ok);white-space:nowrap}
.st.b{color:var(--bad)}.st.w{color:var(--warn)}.st.m{color:var(--mut)}
.dot{width:8px;height:8px;border-radius:50%;background:var(--ok);flex:none}
.dot.off{background:var(--dim)}.dot.w{background:var(--warn)}.dot.b{background:var(--bad)}
.sec{padding:10px 14px 4px}
.lab{font-size:12px;font-weight:650;text-transform:uppercase;letter-spacing:.04em;color:var(--mut);margin:0 0 8px}
.strip{display:flex;gap:8px;overflow-x:auto;padding-bottom:6px;-webkit-overflow-scrolling:touch}
.pchip{flex:none;background:var(--card);border:1px solid var(--line);border-radius:999px;padding:6px 12px;font-weight:600;
  font-size:13px;color:var(--ink);cursor:pointer;font-family:inherit}
.pchip:hover{border-color:var(--line2)}.pchip.on{background:var(--sel);border-color:var(--or);color:var(--onsel)}
.srcs{display:flex;gap:10px;overflow-x:auto;padding-bottom:8px;-webkit-overflow-scrolling:touch}
.src{flex:none;width:150px;background:var(--card2);border:1px solid var(--line);border-radius:12px;overflow:hidden}
.th{position:relative;aspect-ratio:16/7;background:#000;display:flex;align-items:center;justify-content:center;color:#9fb3bf;font-size:12px}
.lv{position:absolute;top:6px;left:6px;border-radius:6px;padding:2px 7px;font-size:11px;font-weight:700;letter-spacing:.03em;
  background:rgba(0,0,0,.6);color:#fff;max-width:calc(100% - 12px);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.lv.red::before{content:"";display:inline-block;width:7px;height:7px;border-radius:50%;background:#ff4d4d;margin-right:5px;vertical-align:1px}
.lv.idle{background:rgba(70,78,84,.88)}
.nm{font-weight:650;padding:7px 10px 0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.sl{display:flex;align-items:center;gap:6px;font-size:12.5px;font-weight:650;color:var(--ok);padding:2px 10px 9px;min-height:22px}
.sl.w{color:var(--warn)}.sl.b{color:var(--bad)}.sl.m{color:var(--mut)}
.sl{align-items:flex-start}.sl .dot{margin-top:5px}.sl span{overflow-wrap:anywhere}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(160px,1fr));gap:10px;padding-bottom:10px}
.dec{background:var(--card2);border:1px solid var(--line);border-radius:12px;overflow:hidden;display:flex;flex-direction:column}
.dec.na{opacity:.6}
.pick{display:flex;align-items:center;justify-content:space-between;gap:6px;margin:6px 10px 4px;padding:8px 10px;border-radius:8px;
  border:1px solid var(--line2);background:var(--card);color:var(--ink);font:inherit;font-weight:600;cursor:pointer;text-align:left;min-height:38px}
.pick:disabled{opacity:.5;cursor:default}
.pick .v{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.pick .c{color:var(--or);flex:none}
.row{display:flex;align-items:center;gap:8px;padding:0 10px 8px;flex-wrap:wrap}
.btn{border:1px solid var(--line2);background:var(--card);color:var(--ink);border-radius:9px;padding:6px 11px;font:inherit;font-weight:600;
  font-size:13px;cursor:pointer;min-height:34px}
.btn.p{background:var(--or);border-color:var(--or);color:#fff}
.btn.on{background:var(--sel);border-color:var(--or);color:var(--onsel)}
.btn:disabled{opacity:.5;cursor:default}
input[type=range]{flex:1;min-width:90px;accent-color:var(--or)}
.vol{font-size:12px;color:var(--mut);min-width:30px;text-align:right}
.walls{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:10px;padding-bottom:10px}
.wall{background:var(--card2);border:1px solid var(--line);border-radius:12px;padding:10px}
.wall .nm{padding:0 0 6px}
.chips{display:flex;gap:6px;flex-wrap:wrap}
.foot{display:flex;gap:8px;flex-wrap:wrap;align-items:center;padding:4px 14px 14px}
.empty{color:var(--mut);padding:6px 0 12px}
.sheet{position:absolute;inset:0;background:rgba(0,0,0,.45);display:flex;align-items:flex-end;justify-content:center;z-index:5}
.sheet .in{background:var(--card);width:100%;max-width:520px;max-height:85%;overflow:auto;border-radius:14px 14px 0 0;border:1px solid var(--line)}
.sheet .h{padding:14px 16px 6px;font-weight:700;font-size:16px}
.sheet .sub{padding:0 16px 10px;color:var(--mut);font-size:13px}
.opt{display:flex;align-items:center;gap:10px;width:100%;padding:11px 16px;border:0;border-top:1px solid var(--line);background:none;
  color:var(--ink);font:inherit;text-align:left;cursor:pointer;min-height:48px}
.opt.sel{background:var(--sel);color:var(--onsel)}
.opt .n{font-weight:650;flex:1}
.opt .d{font-size:12px;color:var(--mut)}
.opt .tick{color:var(--or);font-weight:800}
.sheet .x{display:block;margin:10px 16px 16px auto}
.more{border-top:1px solid var(--line);margin-top:4px}
.more>summary{list-style:none;cursor:pointer;padding:11px 14px;display:flex;align-items:center;gap:8px;font-size:13px;font-weight:650;color:var(--ink2);min-height:44px}
.more>summary::-webkit-details-marker{display:none}
.more>summary .c{margin-left:auto;color:var(--or);transition:transform .15s}
.more[open]>summary .c{transform:rotate(180deg)}
.more>summary .s{font-weight:500;color:var(--mut);overflow:hidden;text-overflow:ellipsis;white-space:nowrap;min-width:0}
.eps{display:flex;flex-direction:column;gap:6px;padding-bottom:10px}
.ep{display:flex;align-items:center;gap:8px;background:var(--card2);border:1px solid var(--line);border-radius:10px;padding:8px 10px;font-size:13px}
.ep .nm{padding:0;flex:1;min-width:0}
.ep .d{color:var(--mut);font-size:12px;white-space:nowrap}
.alist{display:flex;flex-direction:column;gap:8px;padding-bottom:10px}
.arow{background:var(--card2);border:1px solid var(--line);border-radius:12px;display:grid;grid-template-columns:minmax(0,1fr) minmax(130px,200px);
  align-items:center;gap:2px 8px;padding:8px 0 0}
.arow.na{opacity:.6}
.arow .nm{padding:0 0 0 10px}
.arow .sl{padding:0 10px 0 10px;min-height:0}
.arow .pick{margin:0 10px 0 0;grid-row:1/3;grid-column:2}
.arow .row{grid-column:1/-1;padding:6px 10px 8px}
@media (max-width:420px){.sec{padding:10px 10px 4px}.hd{padding:10px}.foot{padding:4px 10px 12px}.more>summary{padding:11px 10px}
  .arow{grid-template-columns:minmax(0,1fr) minmax(118px,150px)}
  .grid{grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:8px}.src{width:132px}}
`;

const NOTHING = new Set(["nothing", "off", "none"]);
const esc = (s) => String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const dead = (st) => !st || st.state === "unavailable";

// the boxes, from the integration (cached for a few seconds: a dashboard may hold several cards)
let _boxes = null, _at = 0, _pending = null;
function kxBoxes(hass, fresh) {
  if (!fresh && _boxes && Date.now() - _at < 20000) return Promise.resolve(_boxes);
  if (_pending) return _pending;
  _pending = hass.callWS({ type: "kanexpro/boxes" }).then((r) => { _boxes = r.boxes || []; _at = Date.now(); _pending = null; return _boxes; },
    (e) => { _pending = null; throw e; });
  return _pending;
}

// a box's card has something on it (a box that would draw an empty card is left out);
// only "pw": just its presets and walls
function kxShown(b, only) {
  if (only === "pw") return !!((b.presets || []).length || (b.walls || []).length);
  const bx = b.box || {};
  return !!((b.displays || []).length || (b.sources || []).some((s) => s.state) || (b.presets || []).length || (b.walls || []).length ||
    (b.endpoints || []).length || bx.volume || bx.mute || bx.on || bx.standby);
}

// the boxes that get a card: an encoder or decoder whose controller is here is listed on the controller's card instead
function kxTops(all) {
  const ids = new Set((all || []).map((b) => b.entry_id));
  return (all || []).filter((b) => !(b.parent && ids.has(b.parent)));
}

function sourceState(hass, s) {
  // [badge, badge class, status line, line class]
  const st = s.state ? hass.states[s.state] : null;
  if (!s.state) return ["READY", "idle", "Ready", "m"];
  if (dead(st)) return ["OFFLINE", "idle", "Offline", "b"];
  const v = st.state;
  if (v === "Live" || v === "on") return ["LIVE", "red", "Live", ""];
  if (v === "No signal" || v === "off") return ["NO SIGNAL", "idle", "No signal", "w"];
  if (v === "Offline") return ["OFFLINE", "idle", "Offline", "b"];
  return ["READY", "idle", "Ready", "m"];
}

class KanexProCard extends HTMLElement {
  setConfig(config) { this._config = config || {}; this._sig = null; if (this._hass) this._load(); }
  static getStubConfig() { return {}; }
  getCardSize() { return 8; }

  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    if (first || !this._boxes) { this._load(); return; }
    this._render();
  }

  set boxes(b) { this._given = b; this._boxes = this._pick(b); this._render(); }

  _pick(all) {
    const c = this._config || {};
    let b = all || [];
    if (c.entry_id) b = b.filter((x) => x.entry_id === c.entry_id);
    if (c.area) b = b.filter((x) => (x.area || "") === c.area);
    return kxTops(b);
  }

  _load(fresh) {
    if (this._given) { this._render(); return; }
    if (!this._hass || this._loading) return;
    this._loading = true;
    kxBoxes(this._hass, fresh).then((all) => { this._loading = false; if (this._given) return; this._boxes = this._pick(all); this._sig = null; this._render(); },
      (e) => { this._loading = false; this._err = (e && e.message) || "KanexPro is not set up"; this._render(); });
  }

  _dark() {
    const c = this._config || {};
    if (c.theme === "dark") return true;
    if (c.theme === "light") return false;
    return !!(this._hass && this._hass.themes && this._hass.themes.darkMode);
  }

  _ids() {
    const out = [];
    const add = (v) => { if (typeof v === "string" && v.includes(".")) out.push(v); };
    for (const b of this._boxes || []) {
      for (const k of ["displays", "sources", "presets", "walls"]) for (const d of b[k] || []) Object.values(d).forEach(add);
      for (const e of b.endpoints || []) out.push("~" + e.entry_id + e.online);
      Object.values(b.box || {}).forEach((v) => (Array.isArray(v) ? v.forEach(add) : add(v)));
      out.push("~" + b.online);
    }
    return out;
  }

  _render() {
    if (!this.shadowRoot) this.attachShadow({ mode: "open" });
    const h = this._hass;
    if (!h) return;
    const ids = this._ids();
    const sig = [this._dark(), this._sheet ? JSON.stringify(this._sheet) : "", this._err || "", ...ids.map((i) => {
      const s = h.states[i]; return s ? i + "=" + s.state + "|" + JSON.stringify(s.attributes.options || "") + (s.attributes.volume_level ?? "") + (s.attributes.value ?? "") : i;
    })].join(";");
    if (sig === this._sig) return;
    this._sig = sig;
    const boxes = this._boxes || [];
    let html = `<style>${CSS}</style>`;
    if (this._err) html += `<div class="kx${this._dark() ? " dark" : ""}"><div class="sec empty">${esc(this._err)}</div></div>`;
    else if (!boxes.length) html += `<div class="kx${this._dark() ? " dark" : ""}"><div class="hd"><img src="${MARK}" alt=""><div class="grow"><div class="t">KanexPro</div><div class="m">No KanexPro box here yet: add one in Settings &gt; Devices &amp; services.</div></div></div></div>`;
    else html += boxes.map((b, i) => (kxShown(b, (this._config || {}).only) ? this._box(b, i) : "")).filter(Boolean).join('<div style="height:12px"></div>');
    this.shadowRoot.innerHTML = html;
    this.shadowRoot.querySelectorAll("details[data-k]").forEach((el) => el.addEventListener("toggle", () => {
      this._open = this._open || new Set();
      if (el.open) this._open.add(el.dataset.k); else this._open.delete(el.dataset.k);
    }));
    this.shadowRoot.querySelectorAll("[data-act]").forEach((el) => {
      const ev = el.tagName === "INPUT" ? "change" : "click";
      el.addEventListener(ev, (e) => this._act(el.dataset, e, el));
    });
  }

  _box(b, i) {
    const h = this._hass;
    const dark = this._dark();
    // a source with nothing to say (no reading) is only a choice in the picker
    const srcs = (b.sources || []).filter((s) => s.state);
    const srcBy = {};
    for (const s of srcs) srcBy[s.name] = s;
    let o = `<div class="kx${dark ? " dark" : ""}" data-box="${i}">`;
    o += `<div class="hd"><img src="${MARK}" alt="KanexPro"><div class="grow"><div class="t">${esc(b.title)}</div><div class="m">${esc(b.model)}${b.area ? " · " + esc(b.area) : ""}</div></div>`;
    o += b.online ? `<span class="st"><span class="dot"></span>Online</span>` : `<span class="st b"><span class="dot b"></span>Not answering</span>`;
    o += `</div>`;
    const only = (this._config || {}).only;
    const decs = only === "pw" ? [] : b.displays || [];
    // displays first, each with its picker (an amplifier's outputs as compact rows: no picture to show)
    if (decs.length) {
      const audio = b.kind === "audio";
      o += `<div class="sec"><div class="lab">${audio ? "Outputs" : "Displays"}</div>`;
      o += audio ? `<div class="alist">${decs.map((d, j) => this._arow(b, i, d, j, srcBy)).join("")}</div>`
        : `<div class="grid">${decs.map((d, j) => this._dec(b, i, d, j, srcBy)).join("")}</div>`;
      o += `</div>`;
    }
    // presets
    if ((b.presets || []).length) {
      o += `<div class="sec"><div class="lab">Presets</div><div class="strip">`;
      o += b.presets.map((p) => `<button class="pchip" data-act="press" data-e="${esc(p.button)}"${dead(h.states[p.button]) ? " disabled" : ""}>${esc(p.name)}</button>`).join("");
      o += `</div></div>`;
    }
    // walls: one chip each; its presets open as a sheet
    if ((b.walls || []).length) {
      o += `<div class="sec"><div class="lab">Video walls</div><div class="strip">`;
      for (const w of b.walls) {
        const st = h.states[w.control];
        const now = dead(st) ? "" : st.entity_id.startsWith("number.") ? `Preset ${st.state}` : st.state;
        const known = now && !/unknown/.test(now);
        o += `<button class="pchip" data-act="wall" data-box="${i}" data-e="${esc(w.control)}" data-n="${esc(w.name)}"${dead(st) ? " disabled" : ""}>${esc(w.name)}${known ? ` · ${esc(now)}` : ""}</button>`;
      }
      o += `</div></div>`;
    }
    if (only === "pw") {
      if (this._sheet && this._sheet.box === i) o += this._sheetHTML(b, srcBy);
      return o + `</div>`;
    }
    // sources, and the encoders and decoders on a controller: folded away under the displays (open when there is no display)
    const eps = b.endpoints || [];
    if (srcs.length || eps.length) {
      let inner = "";
      if (srcs.length) {
        inner += `<div class="srcs">`;
        for (const s of srcs) {
          const [badge, bc, line, lc] = sourceState(h, s);
          const watching = (b.displays || []).filter((d) => d.source && h.states[d.source] && h.states[d.source].state === s.name).length;
          const say = line === "Live" ? (watching ? `Live · on ${watching} display${watching > 1 ? "s" : ""}` : "Live · nothing watching") : line;
          inner += `<div class="src"><div class="th"><span class="lv ${bc}">${badge}</span></div><div class="nm">${esc(s.name)}</div>`;
          inner += `<div class="sl ${lc}"><span class="dot${lc === "b" ? " b" : lc === "w" ? " w" : lc === "m" ? " off" : ""}"></span><span>${esc(say)}</span></div></div>`;
        }
        inner += `</div>`;
      }
      if (eps.length) {
        inner += `<div class="lab">Boxes on this controller</div><div class="eps">`;
        for (const e of eps) {
          const what = (e.role === "enc" ? "Encoder " : "Decoder ") + e.number;
          inner += `<div class="ep"><span class="dot${e.online ? "" : " b"}"></span><span class="nm">${esc(e.title)}</span><span class="d">${esc(what)}${e.area ? " · " + esc(e.area) : ""}</span></div>`;
        }
        inner += `</div>`;
      }
      if (!decs.length) o += `<div class="sec"><div class="lab">Sources</div>${inner}</div>`;
      else {
        const live = srcs.filter((s) => sourceState(h, s)[2] === "Live").length;
        const bits = [];
        if (srcs.length) bits.push(`${srcs.length} source${srcs.length > 1 ? "s" : ""}${live ? `, ${live} live` : ""}`);
        if (eps.length) bits.push(`${eps.length} box${eps.length > 1 ? "es" : ""}`);
        const k = b.entry_id || String(i);
        const open = this._open && this._open.has(k);
        o += `<details class="more" data-k="${esc(k)}"${open ? " open" : ""}><summary>Sources<span class="s">${esc(bits.join(" · "))}</span><span class="c">▾</span></summary><div class="sec" style="padding-top:0">${inner}</div></details>`;
      }
    }
    // the box itself
    const bx = b.box || {};
    const foot = [];
    if (bx.volume && h.states[bx.volume]) {
      const st = h.states[bx.volume], a = st.attributes;
      foot.push(`<span class="lab" style="margin:0">Everything</span><input type="range" min="${a.min}" max="${a.max}" step="${a.step || 1}" value="${esc(st.state)}" data-act="number" data-e="${esc(bx.volume)}"${dead(st) ? " disabled" : ""}><span class="vol">${esc(st.state)}</span>`);
    }
    if (bx.mute && h.states[bx.mute]) {
      const on = h.states[bx.mute].state === "on";
      foot.push(`<button class="btn${on ? " on" : ""}" data-act="toggle" data-e="${esc(bx.mute)}">${on ? "Muted" : "Mute"}</button>`);
    }
    if (bx.on && h.states[bx.on]) foot.push(`<button class="btn" data-act="press" data-e="${esc(bx.on)}">Power on</button>`);
    if (bx.standby && h.states[bx.standby]) foot.push(`<button class="btn" data-act="press" data-e="${esc(bx.standby)}">Standby</button>`);
    if (bx.all && h.states[bx.all]) foot.push(`<button class="btn" data-act="pickall" data-box="${i}" data-e="${esc(bx.all)}">Send every ${b.kind === "audio" ? "output" : "display"} to…</button>`);
    if (foot.length) o += `<div class="foot">${foot.join("")}</div>`;
    if (this._sheet && this._sheet.box === i) o += this._sheetHTML(b, srcBy);
    o += `</div>`;
    return o;
  }

  _decState(d, srcBy) {
    const h = this._hass;
    const sel = d.source ? h.states[d.source] : null;
    const zone = d.zone ? h.states[d.zone] : null;
    const na = d.source ? dead(sel) : dead(zone);
    const cur = sel && !na ? sel.state : null;
    const none = !cur || cur === "unknown" || NOTHING.has(String(cur).toLowerCase());
    const off = zone && zone.state === "off";
    let line, lc, badge;
    if (na) { line = "Offline"; lc = "b"; badge = ""; }
    else if (off) { line = d.screen ? "Display off or unplugged" : "Off"; lc = "m"; badge = ""; }
    else if (none) { line = cur === "unknown" || !cur ? "On · not read yet" : "On · showing nothing"; lc = "m"; badge = ""; }
    else {
      badge = cur;
      const s = srcBy[cur];
      const ss = s ? sourceState(h, s) : null;
      if (ss && ss[2] === "Offline") { line = `No picture: ${cur} is offline`; lc = "b"; }
      else if (ss && ss[2] === "No signal") { line = `No picture: ${cur} has no signal`; lc = "w"; }
      else { line = "Showing"; lc = ""; }
    }
    return { sel, zone, na, cur, none, off, line, lc, badge };
  }

  _controls(d, st) {
    const h = this._hass;
    const { zone, na, off } = st;
    const row = [];
    if (d.zone && zone && !na && (d.power || (zone.attributes.supported_features & 128))) {
      row.push(`<button class="btn${off ? "" : " on"}" data-act="power" data-e="${esc(d.zone)}" data-on="${off ? 1 : 0}">${off ? "Turn on" : "On"}</button>`);
    } else if (d.power && h.states[d.power] && !na) {
      const on = h.states[d.power].state === "on";
      row.push(`<button class="btn${on ? " on" : ""}" data-act="toggle" data-e="${esc(d.power)}">${on ? "On" : "Turn on"}</button>`);
    }
    if (d.mute && h.states[d.mute] && !na) {
      const m = h.states[d.mute].state === "on";
      row.push(`<button class="btn${m ? " on" : ""}" data-act="toggle" data-e="${esc(d.mute)}">${m ? "Muted" : "Mute"}</button>`);
    }
    if (d.volume && h.states[d.volume] && !na) {
      const s = h.states[d.volume], a = s.attributes;
      row.push(`<input type="range" min="${a.min}" max="${a.max}" step="${a.step || 1}" value="${esc(s.state)}" data-act="number" data-e="${esc(d.volume)}" aria-label="Volume"><span class="vol">${esc(s.state)}</span>`);
    }
    return row.length ? `<div class="row">${row.join("")}</div>` : "";
  }

  // an amplifier's output: one compact row (name and state, its source picker, on, mute, volume), no picture box
  _arow(b, i, d, j, srcBy) {
    const st = this._decState(d, srcBy);
    const { na, none, cur, off } = st;
    const line = na ? "Offline" : off ? "Off" : none ? "On · nothing playing" : `Playing ${cur}`;
    const lc = na ? "b" : off || none ? "m" : "";
    let o = `<div class="arow${na ? " na" : ""}"><div class="nm">${esc(d.name)}</div>`;
    if (d.source) o += `<button class="pick" data-act="pick" data-box="${i}" data-d="${j}"${na ? " disabled" : ""}><span class="v">${esc(none ? "Nothing" : cur)}</span><span class="c">▾</span></button>`;
    o += `<div class="sl ${lc}"><span class="dot${lc === "b" ? " b" : lc === "m" ? " off" : ""}"></span><span>${esc(line)}</span></div>`;
    return o + this._controls(d, st) + `</div>`;
  }

  _dec(b, i, d, j, srcBy) {
    const st = this._decState(d, srcBy);
    const { na, cur, none, off, line, lc, badge } = st;
    const thumb = na ? "Offline" : off ? "Off" : none ? "Nothing showing" : "";
    let o = `<div class="dec${na ? " na" : ""}"><div class="th">${badge ? `<span class="lv">${esc(badge)}</span>` : ""}${esc(thumb)}</div>`;
    o += `<div class="nm">${esc(d.name)}</div>`;
    if (d.source) o += `<button class="pick" data-act="pick" data-box="${i}" data-d="${j}"${na ? " disabled" : ""}><span class="v">${esc(none ? "Nothing" : cur)}</span><span class="c">▾</span></button>`;
    o += `<div class="sl ${lc}"><span class="dot${lc === "b" ? " b" : lc === "w" ? " w" : lc === "m" ? " off" : ""}"></span><span>${esc(line)}</span></div>`;
    o += this._controls(d, st);
    return o + `</div>`;
  }

  _sheetHTML(b, srcBy) {
    const h = this._hass;
    const sh = this._sheet;
    const ent = h.states[sh.e];
    if (!ent) return "";
    if (sh.wall) {
      let w = `<div class="sheet" data-act="close"><div class="in" data-act="stay"><div class="h">${esc(sh.name)}</div><div class="sub">Pick a layout for this wall</div>`;
      if (ent.entity_id.startsWith("select.")) {
        for (const x of ent.attributes.options || []) w += `<button class="opt${ent.state === x ? " sel" : ""}" data-act="option" data-e="${esc(sh.e)}" data-v="${esc(x)}"><span class="n">${esc(x)}</span>${ent.state === x ? '<span class="tick">✓</span>' : ""}</button>`;
      } else {
        const a = ent.attributes;
        for (let n = a.min; n <= Math.min(a.max, a.min + 31); n++) w += `<button class="opt${Number(ent.state) === n ? " sel" : ""}" data-act="number" data-e="${esc(sh.e)}" data-v="${n}"><span class="n">Preset ${n}</span>${Number(ent.state) === n ? '<span class="tick">✓</span>' : ""}</button>`;
      }
      return w + `<button class="btn x" data-act="close">Done</button></div></div>`;
    }
    const opts = ent.attributes.options || [];
    const nothing = opts.filter((x) => NOTHING.has(String(x).toLowerCase()));
    const real = opts.filter((x) => !NOTHING.has(String(x).toLowerCase()));
    const title = sh.all ? `Every ${b.kind === "audio" ? "output" : "display"}` : sh.name;
    let o = `<div class="sheet" data-act="close"><div class="in" data-act="stay"><div class="h">${esc(title)}</div><div class="sub">Pick what ${sh.all ? "they all show" : "this display shows"}</div>`;
    for (const x of real) {
      const s = srcBy[x];
      const desc = s ? sourceState(h, s)[2] : "";
      const on = !sh.all && ent.state === x;
      o += `<button class="opt${on ? " sel" : ""}" data-act="option" data-e="${esc(sh.e)}" data-v="${esc(x)}"><span class="n">${esc(x)}</span><span class="d">${esc(desc)}</span>${on ? '<span class="tick">✓</span>' : ""}</button>`;
    }
    for (const x of nothing) {
      const on = !sh.all && ent.state === x;
      o += `<button class="opt${on ? " sel" : ""}" data-act="option" data-e="${esc(sh.e)}" data-v="${esc(x)}"><span class="n">Nothing<br><span class="d">Blank the screen</span></span>${on ? '<span class="tick">✓</span>' : ""}</button>`;
    }
    return o + `<button class="btn x" data-act="close">Done</button></div></div>`;
  }

  _act(ds, e, el) {
    const h = this._hass;
    const a = ds.act;
    if (a === "stay") { e.stopPropagation(); return; }
    if (a === "close") { if (e.target === e.currentTarget) { this._sheet = null; this._render(); } return; }
    e.stopPropagation();
    if (a === "pick") {
      const b = this._boxes[+ds.box], d = b.displays[+ds.d];
      this._sheet = { box: +ds.box, e: d.source, name: d.name };
      this._render();
      return;
    }
    if (a === "wall") { this._sheet = { box: +ds.box, e: ds.e, name: ds.n, wall: true }; this._render(); return; }
    if (a === "pickall") { this._sheet = { box: +ds.box, e: ds.e, all: true }; this._render(); return; }
    const call = (dom, svc, data) => h.callService(dom, svc, data).catch((err) => { this._err = null; console.warn("KanexPro:", err && err.message); });
    if (a === "option") { this._sheet = null; call("select", "select_option", { entity_id: ds.e, option: ds.v }); this._render(); }
    else if (a === "press") call("button", "press", { entity_id: ds.e });
    else if (a === "toggle") call(ds.e.split(".")[0], "toggle", { entity_id: ds.e });
    else if (a === "power") call("media_player", +ds.on ? "turn_on" : "turn_off", { entity_id: ds.e });
    else if (a === "number") { if (this._sheet) { this._sheet = null; this._render(); } call("number", "set_value", { entity_id: ds.e, value: Number(el.value != null && el.tagName === "INPUT" ? el.value : ds.v) }); }
  }
}

// the dashboard's filters: [key, label, which boxes (a room: only its displays), only presets and walls]
const GROUPS = [["video", "Video"], ["switchers", "Switchers"], ["audio", "Audio"], ["control", "Control"]];

function kxRoom(b, room) {
  // a box in the room, or a controller with a display in it (a decoder's own box put in that room): only those displays
  const decs = (b.displays || []).filter((d) => (d.area || b.area) === room);
  if (!(b.displays || []).length) return b.area === room ? b : null;
  if (!decs.length) return null;
  if (decs.length === b.displays.length) return b;
  return { ...b, displays: decs, presets: [], walls: [], endpoints: [], box: { ...(b.box || {}), all: undefined } };
}

function kxFilters(all) {
  const tops = kxTops(all);
  const f = [{ k: "all", label: "All", boxes: tops }];
  for (const [k, label] of GROUPS) f.push({ k, label, boxes: tops.filter((b) => (b.group || "control") === k) });
  f.push({ k: "pw", label: "Presets & walls", boxes: tops, only: "pw" });
  const rooms = [];
  for (const b of tops) for (const a of [b.area, ...(b.displays || []).map((d) => d.area)]) if (a && !rooms.includes(a)) rooms.push(a);
  rooms.sort((x, y) => x.localeCompare(y));
  for (const r of rooms) f.push({ k: "room:" + r, label: r, room: true, boxes: tops.map((b) => kxRoom(b, r)).filter(Boolean) });
  for (const x of f) x.count = x.boxes.filter((b) => kxShown(b, x.only)).length;
  return f.filter((x) => x.k === "all" || x.count);
}

class KanexProPanel extends HTMLElement {
  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    if (first) this._load();
    for (const c of this._cards || []) c.hass = hass;
    this._paint();
  }
  set narrow(n) { this._narrow = n; if (this._root) this._root.classList.toggle("narrow", !!n); }
  set panel(p) { this._panel = p; }

  _key() { return "kanexpro.filter." + ((this._hass && this._hass.user && this._hass.user.id) || "me"); }

  _load() {
    try { this._filter = localStorage.getItem(this._key()) || null; } catch { this._filter = null; }
    // the last filter is kept for each user: in Home Assistant's own per-user store (every device), and this browser
    const mine = this._hass.callWS({ type: "frontend/get_user_data", key: "kanexpro_filter" })
      .then((r) => { if (r && typeof r.value === "string") this._filter = r.value; }, () => {});
    Promise.all([kxBoxes(this._hass, true), mine]).then(([all]) => { this._all = all; this._build(); },
      (e) => { this._err = (e && e.message) || String(e); this._build(); });
  }

  _pickFilter(k) {
    this._filter = k;
    try { localStorage.setItem(this._key(), k); } catch { /* private mode */ }
    if (this._hass) this._hass.callWS({ type: "frontend/set_user_data", key: "kanexpro_filter", value: k }).catch(() => {});
    this._build();
  }

  _dark() { return !!(this._hass && this._hass.themes && this._hass.themes.darkMode); }

  _paint() {
    if (!this._root) return;
    this._root.classList.toggle("dark", this._dark());
  }

  _build() {
    if (!this.shadowRoot) this.attachShadow({ mode: "open" });
    const all = this._all || [];
    const filters = kxFilters(all);
    let cur = filters.find((x) => x.k === this._filter) || filters[0];
    const item = (x, cls) => `<button class="${cls}${x.k === cur.k ? " on" : ""}" data-f="${esc(x.k)}">${esc(x.label)}${x.k === "all" && !x.count ? "" : ` <span class="n">${x.count}</span>`}</button>`;
    const rooms = filters.filter((x) => x.room), rest = filters.filter((x) => !x.room);
    let side = rest.filter((x) => x.k === "all").map((x) => item(x, "si")).join("");
    if (rooms.length) side += `<div class="sh">Rooms</div>` + rooms.map((x) => item(x, "si in")).join("");
    side += rest.filter((x) => x.k !== "all").map((x) => item(x, "si")).join("");
    const chips = filters.length > 1 ? rest.concat(rooms).map((x) => item(x, "chip")).join("") : "";
    this.shadowRoot.innerHTML = `<style>
      .pg{--bg:#e8eef2;--ink:#0b2a39;--mut:#5a7889;--line:#c7d6e0;--card:#f7fafc;--sel:#dcecf6;--onsel:#003C53;--or:#EB6313;min-height:100vh;background:var(--bg);color:var(--ink);
        font:14px/1.45 -apple-system,BlinkMacSystemFont,"SF Pro Text",system-ui,sans-serif;container-type:inline-size;
        background-image:linear-gradient(rgba(0,60,83,.03) 1px,transparent 1px),linear-gradient(90deg,rgba(0,60,83,.03) 1px,transparent 1px);background-size:20px 20px}
      .pg.dark{--bg:#0a2c3b;--ink:#eaf3f7;--mut:#8badbd;--line:#1d5571;--card:#10384c;--sel:#1B4D70;--onsel:#fff;
        background-image:linear-gradient(rgba(110,185,225,.03) 1px,transparent 1px),linear-gradient(90deg,rgba(110,185,225,.03) 1px,transparent 1px)}
      .top{display:flex;align-items:center;gap:10px;padding:10px 16px;border-bottom:1px solid var(--line);position:sticky;top:0;background:var(--bg);z-index:2}
      .top img{width:28px;height:28px;border-radius:7px;background:#fff;padding:3px;box-sizing:border-box}.top h1{font-size:20px;font-weight:700;margin:0;flex:1}
      .menu{background:none;border:0;color:var(--ink);font-size:22px;cursor:pointer;padding:4px 8px;display:none}
      .narrow .menu{display:block}
      .chips{display:flex;gap:6px;overflow-x:auto;padding:10px 16px 2px;-webkit-overflow-scrolling:touch;scrollbar-width:none}
      .chip{flex:none;border:1px solid var(--line);background:var(--card);color:var(--ink);border-radius:999px;padding:7px 13px;font:inherit;font-size:13.5px;font-weight:600;cursor:pointer;min-height:36px}
      .chip.on{background:var(--sel);border-color:var(--or);color:var(--onsel)}
      .n{font-weight:500;color:var(--mut);margin-left:2px}
      .on .n{color:inherit;opacity:.8}
      .wrap{display:block}
      .side{display:none}
      .body{padding:14px 16px 40px;max-width:1200px;margin:0 auto;min-width:0}
      .err{color:var(--mut);padding:20px}
      @container (min-width:700px){
        .chips{display:none}
        .wrap{display:flex;align-items:flex-start}
        .side{display:flex;flex-direction:column;gap:2px;flex:none;width:210px;padding:14px 8px 14px 14px;position:sticky;top:50px}
        .body{flex:1;margin:0}
      }
      .si{display:flex;align-items:center;justify-content:space-between;gap:8px;border:0;border-radius:9px;background:none;color:var(--ink);font:inherit;font-weight:600;
        text-align:left;padding:9px 12px;cursor:pointer;min-height:40px}
      .si:hover{background:var(--card)}
      .si.on{background:var(--sel);color:var(--onsel);box-shadow:inset 3px 0 0 var(--or)}
      .si.in{padding-left:22px;font-weight:550}
      .sh{font-size:11.5px;font-weight:700;text-transform:uppercase;letter-spacing:.05em;color:var(--mut);padding:12px 12px 4px}
      @media (max-width:420px){.body{padding:10px 8px 40px}.top{padding:8px 10px}.chips{padding:8px 10px 2px}}
    </style><div class="pg${this._narrow ? " narrow" : ""}"><div class="top"><button class="menu" aria-label="Menu">☰</button><img src="${MARK}" alt=""><h1>KanexPro</h1></div>
      ${chips ? `<div class="chips">${chips}</div>` : ""}
      <div class="wrap">${filters.length > 1 ? `<nav class="side">${side}</nav>` : ""}<div class="body">${this._err ? `<div class="err">${esc(this._err)}</div>` : ""}</div></div></div>`;
    this._root = this.shadowRoot.querySelector(".pg");
    this._paint();
    this.shadowRoot.querySelector(".menu").addEventListener("click", () => this.dispatchEvent(new Event("hass-toggle-menu", { bubbles: true, composed: true })));
    this.shadowRoot.querySelectorAll("[data-f]").forEach((t) => t.addEventListener("click", () => this._pickFilter(t.dataset.f)));
    const on = this.shadowRoot.querySelector(".chip.on");
    if (on && on.scrollIntoView) on.scrollIntoView({ block: "nearest", inline: "nearest" });
    const body = this.shadowRoot.querySelector(".body");
    this._cards = [];
    if (!this._err) {
      const card = document.createElement("kanexpro-card");
      card.setConfig(cur.only ? { only: cur.only } : {});
      card.boxes = cur.boxes;
      card.hass = this._hass;
      body.appendChild(card);
      this._cards.push(card);
    }
  }
}

if (!customElements.get("kanexpro-card")) customElements.define("kanexpro-card", KanexProCard);
if (!customElements.get("kanexpro-panel")) customElements.define("kanexpro-panel", KanexProPanel);
window.customCards = window.customCards || [];
if (!window.customCards.some((c) => c.type === "kanexpro-card")) {
  window.customCards.push({ type: "kanexpro-card", name: "KanexPro", description: "KanexPro boxes: displays with what each shows, sources, presets and video walls.", preview: false });
}
window.KANEXPRO_CARD = KX_VERSION;
