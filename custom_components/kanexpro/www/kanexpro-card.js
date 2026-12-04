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
    else if (!boxes.length) html += `<div class="kx${this._dark() ? " dark" : ""}"><div class="hd"><img src="${MARK}" alt=""><div class="grow"><div class="t">KanexPro</div><div class="m">No KanexPro box here yet: add one under Devices &amp; services.</div></div></div></div>`;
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
          inner += `<div class="src"><div class="th"><span class="lv ${bc}">${badge}</span></div><div class="nm">${esc(s.label || s.name)}</div>`;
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
      const s = srcBy[cur];
      badge = (s && s.label) || cur;
      const ss = s ? sourceState(h, s) : null;
      if (ss && ss[2] === "Offline") { line = `No picture: ${badge} is offline`; lc = "b"; }
      else if (ss && ss[2] === "No signal") { line = `No picture: ${badge} has no signal`; lc = "w"; }
      else { line = "Showing"; lc = ""; }
    }
    const show = !none && srcBy[cur] && srcBy[cur].label ? srcBy[cur].label : cur;
    return { sel, zone, na, cur, none, off, line, lc, badge, show };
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
    if (d.source) o += `<button class="pick" data-act="pick" data-box="${i}" data-d="${j}"${na ? " disabled" : ""}><span class="v">${esc(none ? "Nothing" : st.show)}</span><span class="c">▾</span></button>`;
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
      o += `<button class="opt${on ? " sel" : ""}" data-act="option" data-e="${esc(sh.e)}" data-v="${esc(x)}"><span class="n">${esc((s && s.label) || x)}</span><span class="d">${esc(desc)}</span>${on ? '<span class="tick">✓</span>' : ""}</button>`;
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
    // the KanexPro app-style page is the panel; panel config design: "cards" keeps a card per box with filters
    if (!(this._panel && this._panel.config && this._panel.config.design === "cards")) {
      this.shadowRoot.innerHTML = "<style>:host{display:block;min-height:100vh}</style>";
      const r = document.createElement("kanexpro-route");
      r.setConfig(this._panel.config);
      r._menu = !!this._narrow;
      r.boxes = this._all || [];
      r.hass = this._hass;
      this.shadowRoot.appendChild(r);
      this._cards = [r];
      this._root = null;
      return;
    }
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

// ---- the KanexPro app-style dashboard, the sidebar's KanexPro page: one page for every box, by room, like the KanexPro
// app's Route page. Rooms and displays in natural order; each display row shows the picture of what it shows and a
// source picker; a display opens a sheet with its power, mute, volume, the sources (live pictures) and, where its source
// has one, that source's remote; "Send every display to..."; presets and video walls; an amplifier's outputs.
// A source's live picture is the image or camera entity in its "preview" (its entity_picture); its remote is a Home
// Assistant remote entity in its "remote" ({kind: appletv|roku|firetv|remote, entity}) or the card config's remotes map;
// both come from the box's options (Configure: a remote and a picture per source). Its "label" is the name to show
// (a person's name for it in Home Assistant, else "Source N"); "name" stays the choice the Picture from lists send.
const kxNat = new Intl.Collator(undefined, { numeric: true, sensitivity: "base" });
const kxSort = (a, b) => kxNat.compare(a, b);
const REMOTE_KEYS = {
  appletv: { label: "Apple TV", keys: { up: "up", down: "down", left: "left", right: "right", ok: "select", back: "menu", home: "home", play: "play_pause" }, back: "Menu", home: "TV" },
  roku: { label: "Roku", keys: { up: "up", down: "down", left: "left", right: "right", ok: "select", back: "back", home: "home", play: "play" }, back: "Back", home: "Home" },
  firetv: { label: "Fire TV", keys: { up: "DPAD_UP", down: "DPAD_DOWN", left: "DPAD_LEFT", right: "DPAD_RIGHT", ok: "DPAD_CENTER", back: "BACK", home: "HOME", play: "MEDIA_PLAY_PAUSE" }, back: "Back", home: "Home" },
  remote: { label: "Remote", keys: { up: "up", down: "down", left: "left", right: "right", ok: "select", back: "back", home: "home", play: "play_pause" }, back: "Back", home: "Home" },
};

const RCSS = `
:host{display:block}
.rv{--bg:#eef2f5;--card:#fff;--card2:#f3f6f8;--line:#d5e0e7;--line2:#b4c7d3;--ink:#0b2a39;--ink2:#1d3f50;--mut:#5a7889;--dim:#9bb0bd;
  --sel:#fdf0e7;--onsel:#0b2a39;--or:#EB6313;--navy:#003C53;--ok:#178a4f;--warn:#a96f00;--bad:#c8362e;--thumb:#0d2633;
  font:14px/1.4 -apple-system,BlinkMacSystemFont,"SF Pro Text",system-ui,sans-serif;color:var(--ink);background:var(--bg);
  min-height:100%;position:relative;container-type:inline-size;-webkit-text-size-adjust:100%}
.rv.dark{--bg:#0a2c3b;--card:#10384c;--card2:#174860;--line:#1d5571;--line2:#2b6789;--ink:#eaf3f7;--ink2:#cfe0e8;--mut:#8badbd;
  --dim:#5d8296;--sel:#1B4D70;--onsel:#fff;--ok:#2fbf71;--warn:#e0a526;--bad:#e5534b;--thumb:#061a24}
.rv *{box-sizing:border-box}
.rv button{font:inherit;color:inherit}
.top{display:flex;align-items:center;gap:10px;padding:12px 16px 10px;position:sticky;top:0;z-index:3;background:var(--bg)}
.top img{width:30px;height:30px;border-radius:8px;background:#fff;padding:3px;flex:none;box-shadow:0 0 0 1px var(--line)}
.top .t{font-weight:750;font-size:19px;line-height:1.15}
.top .m{font-size:12.5px;color:var(--mut);display:flex;align-items:center;gap:6px}
.top .grow{flex:1;min-width:0}
.menu{background:none;border:0;font-size:22px;cursor:pointer;padding:2px 6px;line-height:1}
.dot{width:8px;height:8px;border-radius:50%;background:var(--ok);flex:none;display:inline-block}
.dot.off{background:var(--dim)}.dot.w{background:var(--warn)}.dot.b{background:var(--bad)}
.tabs{display:flex;gap:4px;margin:0 16px 4px;padding:4px;border-radius:14px;background:var(--card);border:1px solid var(--line)}
.tab{flex:1;border:1.5px solid transparent;background:none;border-radius:10px;padding:8px 6px;font-weight:650;font-size:14px;cursor:pointer;color:var(--mut);white-space:nowrap}
.tab.on{border-color:var(--or);color:var(--ink);background:var(--sel)}
.lay{padding:6px 16px 28px}
.pane{display:none}.pane.on{display:block}
.lab{font-size:12px;font-weight:700;text-transform:uppercase;letter-spacing:.06em;color:var(--mut);margin:14px 0 8px;display:flex;align-items:center;gap:10px}
.lab .sp{flex:1}
.lab .btn{text-transform:none;letter-spacing:0}
.srcs{display:flex;gap:10px;overflow-x:auto;padding:2px 0 8px;-webkit-overflow-scrolling:touch;scrollbar-width:none}
.srcs::-webkit-scrollbar{display:none}
.src{flex:none;width:148px;background:var(--card);border:1px solid var(--line);border-radius:14px;overflow:hidden}
.pic{position:relative;aspect-ratio:16/9;background:var(--thumb);overflow:hidden;display:flex;align-items:center;justify-content:center;color:#8fa9b7;font-size:12px;font-weight:600}
.pic img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}
.pic .pn{padding:0 8px;text-align:center;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;max-width:100%}
.pic .lv{position:absolute;top:6px;left:6px;z-index:1;border-radius:6px;padding:2px 7px;font-size:10.5px;font-weight:750;letter-spacing:.04em;background:rgba(0,0,0,.6);color:#fff;
  max-width:calc(100% - 12px);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.pic .lv.red::before{content:"";display:inline-block;width:7px;height:7px;border-radius:50%;background:#ff4d4d;margin-right:5px;vertical-align:0}
.src .nm{font-weight:650;padding:7px 10px 0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.src .sl{font-size:12.5px;color:var(--mut);padding:1px 10px 9px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.btn{border:1px solid var(--line2);background:var(--card);border-radius:10px;padding:7px 12px;font-weight:650;font-size:13.5px;cursor:pointer;min-height:36px;white-space:nowrap}
.btn.p{background:var(--or);border-color:var(--or);color:#fff}
.btn.on{background:var(--sel);border-color:var(--or)}
.btn:disabled{opacity:.5;cursor:default}
.room{margin:0 0 6px}
.rh{display:flex;align-items:baseline;gap:8px;margin:14px 2px 8px}
.rh b{font-size:16px;font-weight:750}
.rh span{font-size:12.5px;color:var(--mut)}
.rows{display:grid;gap:8px}
.drow{display:grid;grid-template-columns:104px minmax(0,1fr) auto;align-items:center;gap:12px;background:var(--card);border:1px solid var(--line);border-radius:16px;padding:10px;cursor:pointer}
.drow:hover{border-color:var(--line2)}
.drow .pic{border-radius:10px}
.drow .nm{font-weight:700;font-size:15px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.st{display:flex;align-items:center;gap:6px;font-size:13px;color:var(--ok);font-weight:600;margin-top:2px;overflow:hidden;white-space:nowrap}
.st span:last-child{overflow:hidden;text-overflow:ellipsis}
.st.m{color:var(--mut)}.st.w{color:var(--warn)}.st.b{color:var(--bad)}
.pick{display:flex;align-items:center;gap:6px;max-width:150px;border:1px solid var(--line2);background:var(--card2);border-radius:12px;padding:9px 12px;font-weight:650;cursor:pointer;min-height:42px}
.pick .v{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.pick .c{color:var(--or);flex:none;font-size:12px}
.pick:disabled{opacity:.5}
.chips{display:flex;flex-wrap:wrap;gap:8px}
.chip{border:1px solid var(--line2);background:var(--card);border-radius:999px;padding:7px 14px;font-weight:650;font-size:13.5px;cursor:pointer;min-height:36px}
.chip.on{background:var(--sel);border-color:var(--or)}
.chip.more{color:var(--or);border-style:dashed}
.grp{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:12px;margin:0 0 10px}
.gh{display:flex;align-items:baseline;gap:8px;margin:0 0 10px;min-width:0}
.gh b{font-size:15px;font-weight:750;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.gh span{font-size:12.5px;color:var(--mut);white-space:nowrap}
.wall{display:grid;grid-template-columns:64px minmax(0,1fr);gap:12px;align-items:start;margin:10px 0 0;padding:10px 0 0;border-top:1px solid var(--line)}
.wgrid{display:grid;grid-template-columns:1fr 1fr;gap:3px;aspect-ratio:16/9;padding:3px;border-radius:7px;background:var(--thumb)}
.wgrid i{background:#2b6789;border-radius:2px}
.wall .nm{font-weight:700}
.wall .sub{font-size:12.5px;color:var(--mut);margin:0 0 8px}
.out{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:6px 10px;align-items:center;padding:10px 0;border-top:1px solid var(--line)}
.out:first-of-type{border-top:0}
.out .nm{font-weight:700;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.out .ctl{grid-column:1/-1}
.ctl{display:flex;align-items:center;gap:10px}
.rv input[type=range]{flex:1;min-width:80px;height:28px;margin:0;-webkit-appearance:none;appearance:none;background:transparent;cursor:pointer}
.rv input[type=range]::-webkit-slider-runnable-track{height:6px;border-radius:3px;background:linear-gradient(var(--or),var(--or)) 0/var(--p,50%) 100% no-repeat,var(--line2)}
.rv input[type=range]::-moz-range-track{height:6px;border-radius:3px;background:linear-gradient(var(--or),var(--or)) 0/var(--p,50%) 100% no-repeat,var(--line2)}
.rv input[type=range]::-webkit-slider-thumb{-webkit-appearance:none;width:22px;height:22px;margin-top:-8px;border-radius:50%;background:#fff;border:2px solid var(--or);box-shadow:0 1px 3px rgba(0,0,0,.25)}
.rv input[type=range]::-moz-range-thumb{width:18px;height:18px;border-radius:50%;background:#fff;border:2px solid var(--or)}
.vol{font-size:13px;color:var(--mut);min-width:28px;text-align:right;font-variant-numeric:tabular-nums}
.side{display:none}
@container (min-width:900px){
  .tabs{display:none}
  .lay{display:grid;grid-template-columns:minmax(0,1fr) minmax(340px,400px);gap:20px;align-items:start;max-width:1400px}
  .pane{display:block}
  .pane.rt{grid-row:1/4}
  .rooms{display:grid;grid-template-columns:repeat(auto-fill,minmax(380px,1fr));gap:0 16px}
  .pw .lab:first-child,.au .lab:first-child{margin-top:14px}
}
.sheet{position:fixed;inset:0;z-index:10;background:rgba(3,16,22,.5);display:flex;align-items:flex-end;justify-content:center}
.sheet .in{background:var(--bg);width:100%;max-width:560px;max-height:92%;overflow:auto;border-radius:20px 20px 0 0;padding:6px 16px 20px;-webkit-overflow-scrolling:touch}
@container (min-width:900px){.sheet{align-items:center}.sheet .in{border-radius:20px;max-height:88%}}
.grab{width:40px;height:5px;border-radius:3px;background:var(--line2);margin:4px auto 10px}
.sh{display:flex;align-items:center;gap:10px;margin:0 0 12px}
.sh .grow{flex:1;min-width:0}
.sh b{display:block;font-size:18px;font-weight:750;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.sh span{font-size:13px;color:var(--mut)}
.big{border-radius:14px}
.big .lv{font-size:12px;top:10px;left:10px}
.row{display:flex;gap:8px;align-items:center;margin:12px 0 0}
.row .btn{flex:none}
.sgrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:10px}
.so{border:1.5px solid var(--line);background:var(--card);border-radius:14px;overflow:hidden;padding:0;cursor:pointer;text-align:left}
.so.on{border-color:var(--or);box-shadow:0 0 0 2px rgba(235,99,19,.18)}
.so .nm{display:block;font-weight:650;padding:7px 10px 0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.so .sl{display:block;font-size:12.5px;color:var(--mut);padding:0 10px 9px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.so .pic.none{background:repeating-linear-gradient(135deg,var(--card2) 0 8px,var(--card) 8px 16px);color:var(--mut)}
.opt{display:flex;align-items:center;gap:10px;width:100%;padding:12px 4px;border:0;border-top:1px solid var(--line);background:none;text-align:left;cursor:pointer;min-height:48px;font-weight:650}
.opt .tk{margin-left:auto;color:var(--or);font-weight:800}
.opt .d{font-weight:500;font-size:13px;color:var(--mut)}
.opt.blank{margin-top:10px;border:1px solid var(--line);border-radius:12px;background:var(--card);padding:10px 14px}
.rmt{margin:16px auto 0;max-width:300px;background:linear-gradient(180deg,#2a2f36,#16191d);border-radius:34px;padding:16px 18px 18px;color:#eef2f5;box-shadow:0 14px 30px rgba(0,0,0,.28)}
.rmt .rt{text-align:center;font-size:10.5px;letter-spacing:.2em;font-weight:700;color:#8a94a0;text-transform:uppercase;margin:0 0 12px}
.dpad{display:grid;grid-template-columns:repeat(3,58px);grid-template-rows:repeat(3,52px);gap:6px;justify-content:center}
.rk{border:0;border-radius:18px;background:linear-gradient(180deg,#4a515b,#3a4048);color:#f2f5f8;font-weight:700;font-size:15px;cursor:pointer;box-shadow:0 3px 0 #1c1f24;min-height:44px}
.rk:active{transform:translateY(2px);box-shadow:0 1px 0 #1c1f24}
.rk.ok{background:linear-gradient(180deg,#f58a43,#e2600f);border-radius:50%;grid-area:2/2}
.rk.u{grid-area:1/2}.rk.l{grid-area:2/1}.rk.r{grid-area:2/3}.rk.d{grid-area:3/2}
.rkeys{display:grid;grid-template-columns:repeat(3,1fr);gap:10px;margin:14px 0 0}
.rkeys .rk{font-size:13px}
.toast{position:fixed;left:50%;bottom:22px;transform:translateX(-50%);z-index:20;background:#0b2a39;color:#fff;border-radius:12px;padding:9px 16px;font-weight:650;font-size:13.5px;
  box-shadow:0 8px 24px rgba(0,0,0,.25);max-width:calc(100% - 32px);overflow:hidden;text-overflow:ellipsis;white-space:nowrap;pointer-events:none}
@container (max-width:420px){
  .top{padding:10px 12px 8px}.tabs{margin:0 12px 2px}.lay{padding:4px 12px 24px}
  .drow{grid-template-columns:88px minmax(0,1fr) auto;gap:10px;padding:8px}
  .pick{max-width:118px;padding:8px 10px}
  .src{width:132px}
  .sheet .in{padding:6px 12px 18px}
  .sgrid{grid-template-columns:1fr 1fr;gap:8px}
}
`;

// every box's displays, sources, outputs, presets and walls, as one site (rooms and names in natural order)
function kxSite(all, hass, cfg) {
  const tops = kxTops(all || []);
  const remotes = (cfg && cfg.remotes) || {};
  const video = [], audio = [], groups = [], srcs = [];
  for (const b of tops) {
    const by = {};
    for (const s of b.sources || []) {
      const r = s.remote || (remotes[s.name] ? { kind: remotes[s.name].kind || "appletv", entity: remotes[s.name].entity || remotes[s.name] } : null);
      by[s.name] = { ...s, show: s.label || s.name, remote: r, box: b };
    }
    if (b.kind === "audio") audio.push(b);
    else {
      for (const d of b.displays || []) {
        const room = d.area || b.area || b.title;
        video.push({ ...d, room, box: b, srcBy: by });
      }
      for (const s of Object.values(by)) if (s.state || s.preview) srcs.push(s);
    }
    if (b.kind !== "audio" && ((b.presets || []).length || (b.walls || []).length)) groups.push(b);
  }
  const rooms = {};
  for (const d of video) (rooms[d.room] = rooms[d.room] || []).push(d);
  const roomList = Object.keys(rooms).sort(kxSort).map((r) => ({ name: r, displays: rooms[r].sort((a, b) => kxSort(a.name, b.name)) }));
  // two boxes' sources with one name (each controller's "Source 1"): each says which box it is on
  const seen = {};
  for (const s of srcs) seen[s.show] = (seen[s.show] || 0) + 1;
  for (const s of srcs) s.where = seen[s.show] > 1 ? s.box.area || s.box.title : "";
  srcs.sort((a, b) => kxSort(a.show, b.show) || kxSort(a.where, b.where));
  groups.sort((a, b) => kxSort(a.title, b.title));
  audio.sort((a, b) => kxSort(a.title, b.title));
  return { tops, rooms: roomList, video, srcs, groups, audio };
}

class KanexProRoute extends HTMLElement {
  setConfig(c) { this._config = c || {}; }
  set boxes(b) { this._all = b; this._sig = null; this._render(); }
  set hass(h) { this._hass = h; this._render(); }
  _dark() { const t = (this._config || {}).theme; return t === "dark" ? true : t === "light" ? false : !!(this._hass && this._hass.themes && this._hass.themes.darkMode); }
  _s(id) { return id ? this._hass.states[id] : null; }

  _srcState(s) {
    // [badge, badge class, words, dot class]
    const st = this._s(s && s.state);
    if (!s || !s.state) return ["", "", "Ready", "off"];
    if (dead(st) || st.state === "Offline") return ["OFFLINE", "", "Offline", "b"];
    if (st.state === "Live" || st.state === "on") return ["LIVE", "red", "Live", ""];
    if (st.state === "No signal" || st.state === "off") return ["NO SIGNAL", "", "No signal", "w"];
    return ["", "", "Ready", "off"];
  }
  // a camera's picture is a still: asked again every 10 s while the page is open (an image entity changes its own url)
  _fresh(url, s) {
    if (!/^camera\./.test(s.preview || "")) return url;
    return url + (url.includes("?") ? "&" : "?") + "kx=" + Math.floor(Date.now() / 10000);
  }
  _lab(d, x) { const s = d.srcBy[x]; return s ? s.show : x; }
  _picUrl(s) {
    const st = this._s(s && s.preview);
    return st && !dead(st) && st.attributes.entity_picture ? st.attributes.entity_picture : "";
  }
  _pic(s, cls, badge, empty) {
    const url = s ? this._picUrl(s) : "";
    const [b, bc] = s ? this._srcState(s) : ["", ""];
    const live = b === "LIVE";
    const lab = badge != null ? badge : b;
    const shown = url && (live || !s.state);
    // no picture linked: the source's name, never a made-up picture
    return `<div class="pic ${cls || ""}">${shown ? `<img src="${esc(this._fresh(url, s))}" alt="">` : `<span class="pn">${esc(empty || (s ? (live ? s.show : this._srcState(s)[2]) : ""))}</span>`}${lab ? `<span class="lv ${badge != null && live ? "red" : bc}">${esc(lab)}</span>` : ""}</div>`;
  }
  _dec(d) {
    const sel = this._s(d.source), zone = this._s(d.zone), pw = this._s(d.power);
    const na = d.source ? dead(sel) : dead(zone);
    const cur = sel && !na ? sel.state : null;
    const none = !cur || cur === "unknown" || NOTHING.has(String(cur).toLowerCase());
    const off = (zone && zone.state === "off") || (!zone && pw && pw.state === "off");
    const src = !none ? d.srcBy[cur] : null;
    const ss = src ? this._srcState(src) : null;
    let line, lc;
    if (na) { line = "Not answering"; lc = "b"; }
    else if (off) { line = "Off"; lc = "m"; }
    else if (none) { line = "Nothing on"; lc = "m"; }
    else if (ss && ss[2] === "Offline") { line = `${cur} is offline`; lc = "b"; }
    else if (ss && ss[2] === "No signal") { line = `No signal from ${cur}`; lc = "w"; }
    else { line = "Showing"; lc = ""; }
    return { na, cur, none, off, src, line, lc };
  }
  _watching(s) { return this._site.video.filter((d) => d.box === s.box && !this._dec(d).off && this._dec(d).cur === s.name).length; }

  connectedCallback() {
    // a camera picture is a still: drawn again every 10 s while the page is open
    this._tick = setInterval(() => { if (this._cams) { this._sig = null; this._render(); } }, 10000);
  }
  disconnectedCallback() { clearInterval(this._tick); }

  // Home Assistant sets hass on every state change in the house: draw again only when something this page shows changed
  _sigOf(h) {
    const ids = [];
    const add = (v) => { if (typeof v === "string" && v.includes(".")) ids.push(v); };
    for (const b of this._all || []) {
      for (const k of ["displays", "sources", "presets", "walls"]) for (const d of b[k] || []) { Object.values(d).forEach(add); if (d.remote) add(d.remote.entity); }
      Object.values(b.box || {}).forEach((v) => (Array.isArray(v) ? v.forEach(add) : add(v)));
    }
    this._cams = ids.some((i) => i.startsWith("camera."));
    return [this._dark(), this._tab, JSON.stringify(this._sheet || ""), this._toast || "", [...(this._more || [])].join(","),
      ...ids.map((i) => { const x = h.states[i]; return x ? i + "=" + x.state + "|" + (x.attributes.entity_picture || "") + "|" + JSON.stringify(x.attributes.options || "") : i; })].join(";");
  }

  _render() {
    const h = this._hass;
    if (!h || !this._all) return;
    if (!this.shadowRoot) this.attachShadow({ mode: "open" });
    const sig = this._sigOf(h);
    if (sig === this._sig) return;
    this._sig = sig;
    const site = this._site = kxSite(this._all, h, this._config);
    // a tab only for what there is (an amplifier alone: its Audio page, no empty Route)
    const has = { route: !!(site.video.length || site.srcs.length), pw: !!site.groups.length, audio: !!site.audio.length };
    const tab = (this._tab && has[this._tab]) ? this._tab : ["route", "audio", "pw"].find((k) => has[k]) || "route";
    const online = site.tops.filter((b) => b.online).length;
    let o = `<style>${RCSS}</style><div class="rv${this._dark() ? " dark" : ""}">`;
    o += `<div class="top">${this._menu ? `<button class="menu" data-act="menu" aria-label="Menu">☰</button>` : ""}<img src="${MARK}" alt="KanexPro"><div class="grow"><div class="t">KanexPro</div><div class="m"><span class="dot${online === site.tops.length ? "" : " w"}"></span>${site.tops.length} box${site.tops.length === 1 ? "" : "es"} · ${online === site.tops.length ? "all online" : `${online} online`}</div></div></div>`;
    const tabs = [["route", "Route"], ["pw", "Presets & walls"], ["audio", "Audio"]].filter(([k]) => has[k] || (k === "route" && !has.pw && !has.audio));
    if (tabs.length > 1) o += `<div class="tabs">${tabs.map(([k, l]) => `<button class="tab${k === tab ? " on" : ""}" data-act="tab" data-v="${k}">${l}</button>`).join("")}</div>`;
    o += `<div class="lay">`;
    // Route: the sources with their live pictures, then each room's displays
    o += `<div class="pane rt${tab === "route" ? " on" : ""}">`;
    if (site.srcs.length) {
      o += `<div class="lab">Sources</div><div class="srcs">`;
      for (const s of site.srcs) {
        const [, , w] = this._srcState(s), n = this._watching(s);
        o += `<div class="src">${this._pic(s)}<div class="nm">${esc(s.show)}</div><div class="sl">${s.where ? esc(s.where) + " · " : ""}${w === "Live" ? (n ? `On ${n} display${n > 1 ? "s" : ""}` : "Live") : esc(w)}</div></div>`;
      }
      o += `</div>`;
    }
    if (!site.video.length && !site.srcs.length) o += `<div class="st m" style="margin:18px 2px;white-space:normal">${site.tops.length ? "No display or source on these boxes." : "No KanexPro box here yet: add one under Devices &amp; services."}</div>`;
    if (site.video.length) {
      o += `<div class="lab">Displays<span class="sp"></span>${site.video.filter((d) => d.source && this._s(d.source)).length > 1 ? `<button class="btn" data-act="every">Send every display to…</button>` : ""}</div><div class="rooms">`;
      site.video.forEach((d, i) => { d.i = i; });
      for (const r of site.rooms) {
        o += `<div class="room"><div class="rh"><b>${esc(r.name)}</b><span>${r.displays.length} display${r.displays.length > 1 ? "s" : ""}</span></div><div class="rows">`;
        for (const d of r.displays) {
          const st = this._dec(d);
          const pic = st.off ? `<div class="pic">Off</div>` : st.none ? `<div class="pic"></div>` : this._pic(st.src, "", "");
          o += `<div class="drow" data-act="open" data-d="${d.i}">${pic}<div style="min-width:0"><div class="nm">${esc(d.name)}</div><div class="st ${st.lc}"><span class="dot${st.lc === "m" ? " off" : st.lc ? " " + st.lc : ""}"></span><span>${esc(st.line)}</span></div></div>`;
          o += d.source ? `<button class="pick" data-act="pick" data-d="${d.i}"${st.na ? " disabled" : ""}><span class="v">${esc(st.none ? "Pick a source" : this._lab(d, st.cur))}</span><span class="c">▾</span></button>` : "<span></span>";
          o += `</div>`;
        }
        o += `</div></div>`;
      }
      o += `</div>`;
    }
    o += `</div>`;
    // Presets & walls, by box
    if (site.groups.length) {
      o += `<div class="pane pw${tab === "pw" ? " on" : ""}"><div class="lab">Presets &amp; walls</div>`;
      site.groups.forEach((b) => {
        const k = b.entry_id || b.title;
        o += `<div class="grp"><div class="gh"><b>${esc(b.title)}</b><span>${esc(b.area || b.model)}</span></div>`;
        const ps = (b.presets || []).slice().sort((x, y) => kxSort(x.name, y.name));
        if (ps.length) {
          const open = this._more && this._more.has(k), show = open ? ps : ps.slice(0, 8);
          o += `<div class="chips">${show.map((p) => `<button class="chip" data-act="press" data-e="${esc(p.button)}" data-n="${esc(p.name)}"${dead(this._s(p.button)) ? " disabled" : ""}>${esc(p.name)}</button>`).join("")}${ps.length > 8 ? `<button class="chip more" data-act="more" data-v="${esc(k)}">${open ? "Fewer" : `All ${ps.length}`}</button>` : ""}</div>`;
        }
        for (const w of (b.walls || []).slice().sort((x, y) => kxSort(x.name, y.name))) {
          const st = this._s(w.control);
          const now = dead(st) ? "" : st.entity_id.startsWith("number.") ? `Preset ${st.state}` : st.state;
          const opts = st && st.entity_id.startsWith("select.") ? st.attributes.options || [] : [];
          o += `<div class="wall"><div class="wgrid"><i></i><i></i><i></i><i></i></div><div style="min-width:0"><div class="nm">${esc(w.name)}</div><div class="sub">${now && !/unknown/.test(now) ? `Now: ${esc(now)}` : "Pick a layout"}</div>`;
          o += `<div class="chips">${opts.map((x) => `<button class="chip${x === now ? " on" : ""}" data-act="option" data-e="${esc(w.control)}" data-v="${esc(x)}" data-n="${esc(w.name + ": " + x)}">${esc(x)}</button>`).join("")}</div></div></div>`;
        }
        o += `</div>`;
      });
      o += `</div>`;
    }
    // Audio: an amplifier's outputs, each with its source, mute and volume
    if (site.audio.length) {
      o += `<div class="pane au${tab === "audio" ? " on" : ""}"><div class="lab">Audio</div>`;
      site.audio.forEach((b) => {
        const bx = b.box || {};
        o += `<div class="grp"><div class="gh"><b>${esc(b.title)}</b><span>${esc(b.area || b.model)}</span></div>`;
        const ev = [];
        if (bx.volume && this._s(bx.volume)) ev.push(this._slider(bx.volume, "Everything"));
        if (bx.mute && this._s(bx.mute)) ev.push(this._mute(bx.mute));
        if (ev.length) o += `<div class="ctl" style="margin:0 0 6px"><span class="lab" style="margin:0">All</span>${ev.join("")}</div>`;
        const pw = [];
        if (bx.on && this._s(bx.on)) pw.push(`<button class="btn" data-act="press" data-e="${esc(bx.on)}" data-n="${esc(b.title)} on">Power on</button>`);
        if (bx.standby && this._s(bx.standby)) pw.push(`<button class="btn" data-act="press" data-e="${esc(bx.standby)}" data-n="${esc(b.title)} to standby">Standby</button>`);
        if (pw.length) o += `<div class="row" style="margin:0 0 6px">${pw.join("")}</div>`;
        const outs = (b.displays || []).map((d, j) => ({ d, j })).sort((x, y) => kxSort(x.d.name, y.d.name));
        for (const { d, j } of outs) {
          const sel = this._s(d.source), zone = this._s(d.zone);
          const off = zone && zone.state === "off";
          o += `<div class="out"><div style="min-width:0"><div class="nm">${esc(d.name)}</div><div class="st ${off ? "m" : ""}"><span class="dot${off ? " off" : ""}"></span><span>${off ? "Off" : sel ? `Playing ${esc(sel.state)}` : "On"}</span></div></div>`;
          if (d.source && sel) o += `<button class="pick" data-act="apick" data-b="${site.audio.indexOf(b)}" data-d="${j}"><span class="v">${esc(sel.state)}</span><span class="c">▾</span></button>`;
          const c = [];
          if (d.zone && zone && (zone.attributes.supported_features & 128)) c.push(`<button class="btn${off ? "" : " on"}" data-act="power" data-e="${esc(d.zone)}" data-on="${off ? 1 : 0}" data-n="${esc(d.name)} ${off ? "on" : "off"}">${off ? "Turn on" : "On"}</button>`);
          if (d.mute && this._s(d.mute)) c.push(this._mute(d.mute));
          if (d.volume && this._s(d.volume)) c.push(this._slider(d.volume, d.name + " volume"));
          if (c.length) o += `<div class="ctl">${c.join("")}</div>`;
          o += `</div>`;
        }
        const ps = (b.presets || []);
        if (ps.length) o += `<div class="lab">Presets</div><div class="chips">${ps.map((p) => `<button class="chip" data-act="press" data-e="${esc(p.button)}" data-n="${esc(p.name)}">${esc(p.name)}</button>`).join("")}</div>`;
        o += `</div>`;
      });
      o += `</div>`;
    }
    o += `</div>`;
    o += this._sheetHTML();
    if (this._toast) o += `<div class="toast">${esc(this._toast)}</div>`;
    o += `</div>`;
    const keep = this.shadowRoot.querySelector(".sheet .in");
    const top = keep ? keep.scrollTop : 0;
    this.shadowRoot.innerHTML = o;
    const nin = this.shadowRoot.querySelector(".sheet .in");
    if (nin && top) nin.scrollTop = top;
    this.shadowRoot.querySelectorAll("[data-act]").forEach((el) => {
      el.addEventListener(el.tagName === "INPUT" ? "change" : "click", (e) => this._act(el.dataset, e, el));
      if (el.tagName === "INPUT") el.addEventListener("input", () => { const v = el.nextElementSibling; if (v) v.textContent = el.value; el.style.setProperty("--p", ((el.value - el.min) / ((el.max - el.min) || 1)) * 100 + "%"); });
    });
  }

  _slider(id, label) {
    const s = this._s(id), a = s.attributes;
    const pc = Math.round(((Number(s.state) - a.min) / ((a.max - a.min) || 1)) * 100);
    return `<input type="range" style="--p:${pc}%" min="${a.min}" max="${a.max}" step="${a.step || 1}" value="${esc(s.state)}" data-act="number" data-e="${esc(id)}" aria-label="${esc(label)}"${dead(s) ? " disabled" : ""}><span class="vol">${esc(s.state)}</span>`;
  }
  _mute(id) {
    const m = this._s(id).state === "on";
    return `<button class="btn${m ? " on" : ""}" data-act="toggle" data-e="${esc(id)}" data-n="${m ? "Sound on" : "Muted"}">${m ? "Muted" : "Mute"}</button>`;
  }

  _choices(d) {
    const sel = this._s(d.source);
    return (sel && sel.attributes.options || []).filter((x) => !NOTHING.has(String(x).toLowerCase())).sort((a, b) => kxSort(this._lab(d, a), this._lab(d, b)));
  }
  _srcTiles(d, cur, act) {
    let o = `<div class="sgrid">`;
    for (const x of this._choices(d)) {
      const s = d.srcBy[x] || { name: x };
      const w = s.state ? this._srcState(s)[2] : "";
      o += `<button class="so${cur === x ? " on" : ""}" data-act="${act}" data-e="${esc(d.source)}" data-v="${esc(x)}" data-n="${esc(d.name + ": " + this._lab(d, x))}">${this._pic(s.state || s.preview ? s : null, "", cur === x ? "SHOWING" : null)}<span class="nm">${esc(this._lab(d, x))}</span><span class="sl">${esc(w || "Source")}</span></button>`;
    }
    const nothing = (this._s(d.source).attributes.options || []).find((x) => NOTHING.has(String(x).toLowerCase()));
    o += `</div>`;
    if (nothing) o += `<button class="opt blank" data-act="${act}" data-e="${esc(d.source)}" data-v="${esc(nothing)}" data-n="${esc(d.name)}: blank">Nothing<span class="d">Blank the screen</span>${cur && NOTHING.has(String(cur).toLowerCase()) ? '<span class="tk">✓</span>' : ""}</button>`;
    return o;
  }

  _sheetHTML() {
    const sh = this._sheet;
    if (!sh) return "";
    const site = this._site;
    let o = `<div class="sheet" data-act="close"><div class="in" data-act="stay"><div class="grab"></div>`;
    if (sh.kind === "open" || sh.kind === "pick") {
      const d = site.video[sh.d];
      if (!d) return "";
      const st = this._dec(d);
      o += `<div class="sh"><div class="grow"><b>${esc(d.name)}</b><span>${esc(d.room)} · ${esc(st.line)}</span></div><button class="btn" data-act="close">Done</button></div>`;
      if (sh.kind === "open") {
        o += st.off ? `<div class="pic big">Off</div>` : st.none ? `<div class="pic big">Nothing on</div>` : this._pic(st.src, "big", this._lab(d, st.cur));
        const row = [];
        const zone = this._s(d.zone), pw = this._s(d.power);
        if (zone && !st.na && (d.power || (zone.attributes.supported_features & 128))) row.push(`<button class="btn${st.off ? "" : " on"}" data-act="power" data-e="${esc(d.zone)}" data-on="${st.off ? 1 : 0}" data-n="${esc(d.name)} ${st.off ? "on" : "off"}">${st.off ? "Turn on" : "On"}</button>`);
        else if (pw && !st.na) row.push(`<button class="btn${pw.state === "on" ? " on" : ""}" data-act="toggle" data-e="${esc(d.power)}">${pw.state === "on" ? "On" : "Turn on"}</button>`);
        if (d.mute && this._s(d.mute) && !st.na) row.push(this._mute(d.mute));
        if (d.volume && this._s(d.volume) && !st.na) row.push(this._slider(d.volume, d.name + " volume"));
        if (row.length) o += `<div class="row">${row.join("")}</div>`;
      }
      const r = sh.kind === "open" && st.src && !st.off && st.src.remote;
      const rk = r && REMOTE_KEYS[r.kind];
      if (rk && this._s(r.entity)) {
        const k = (n, cls, lab) => `<button class="rk ${cls}" data-act="key" data-e="${esc(r.entity)}" data-v="${esc(rk.keys[n])}" data-n="${esc(lab)}" aria-label="${esc(n)}">${esc(lab)}</button>`;
        o += `<div class="rmt"><div class="rt">${esc(st.src.show)} remote</div><div class="dpad">${k("up", "u", "▲")}${k("left", "l", "◀")}${k("ok", "ok", "OK")}${k("right", "r", "▶")}${k("down", "d", "▼")}</div>`;
        o += `<div class="rkeys">${k("back", "", rk.back)}${k("home", "", rk.home)}${k("play", "", "▶︎ ❚❚")}</div></div>`;
      }
      o += `<div class="lab">Picture from</div>` + this._srcTiles(d, st.cur, "option");
    } else if (sh.kind === "every") {
      o += `<div class="sh"><div class="grow"><b>Every display</b><span>Pick what they all show</span></div><button class="btn" data-act="close">Done</button></div><div class="sgrid">`;
      for (const s of site.srcs) {
        const can = site.video.filter((d) => d.box === s.box && this._choices(d).includes(s.name)).length;
        if (!can) continue;
        o += `<button class="so" data-act="sendall" data-b="${site.tops.indexOf(s.box)}" data-v="${esc(s.name)}" data-n="${esc(s.show)}">${this._pic(s)}<span class="nm">${esc(s.show)}</span><span class="sl">${s.where ? esc(s.where) + " · " : ""}${can} of ${site.video.length} displays</span></button>`;
      }
      o += `</div>`;
    } else if (sh.kind === "apick") {
      const b = site.audio[sh.b], d = b && b.displays[sh.d];
      if (!d) return "";
      const sel = this._s(d.source);
      o += `<div class="sh"><div class="grow"><b>${esc(d.name)}</b><span>Pick what it plays</span></div><button class="btn" data-act="close">Done</button></div>`;
      for (const x of sel.attributes.options || []) o += `<button class="opt" data-act="option" data-e="${esc(d.source)}" data-v="${esc(x)}" data-n="${esc(d.name + ": " + x)}">${esc(x)}${sel.state === x ? '<span class="tk">✓</span>' : ""}</button>`;
    }
    return o + `</div></div>`;
  }

  _say(t) {
    this._toast = t;
    clearTimeout(this._tt);
    this._tt = setTimeout(() => { this._toast = null; this._render(); }, 1800);
  }

  _act(ds, e, el) {
    const h = this._hass, a = ds.act;
    if (a === "stay") { e.stopPropagation(); return; }
    if (a === "close") { if (e.target === e.currentTarget || el.tagName === "BUTTON") { this._sheet = null; this._render(); } return; }
    e.stopPropagation();
    const call = (dom, svc, data) => Promise.resolve(h.callService(dom, svc, data)).catch((err) => console.warn("KanexPro:", err && err.message));
    if (a === "menu") { this.dispatchEvent(new Event("hass-toggle-menu", { bubbles: true, composed: true })); return; }
    if (a === "tab") { this._tab = ds.v; this._render(); return; }
    if (a === "more") { this._more = this._more || new Set(); this._more.has(ds.v) ? this._more.delete(ds.v) : this._more.add(ds.v); this._render(); return; }
    if (a === "open" || a === "pick") { this._sheet = { kind: a, d: +ds.d }; this._render(); return; }
    if (a === "every") { this._sheet = { kind: "every" }; this._render(); return; }
    if (a === "apick") { this._sheet = { kind: "apick", b: +ds.b, d: +ds.d }; this._render(); return; }
    if (a === "option") {
      if (this._sheet && this._sheet.kind !== "open") this._sheet = null;
      call("select", "select_option", { entity_id: ds.e, option: ds.v });
      this._say(ds.n || ds.v);
    } else if (a === "sendall") {
      // a controller's every-decoder select where it can show it, else each display one by one
      this._sheet = null;
      const done = new Set();
      const box = this._site.tops[+ds.b];
      for (const d of this._site.video) {
        if (d.box !== box || !this._choices(d).includes(ds.v)) continue;
        const all = (d.box.box || {}).all;
        if (all && this._s(all) && (this._s(all).attributes.options || []).includes(ds.v)) {
          if (!done.has(all)) { done.add(all); call("select", "select_option", { entity_id: all, option: ds.v }); }
        } else call("select", "select_option", { entity_id: d.source, option: ds.v });
      }
      this._say(`Every display: ${ds.n || ds.v}`);
    } else if (a === "press") { call("button", "press", { entity_id: ds.e }); this._say(ds.n ? `${ds.n}` : "Done"); }
    else if (a === "toggle") { call(ds.e.split(".")[0], "toggle", { entity_id: ds.e }); if (ds.n) this._say(ds.n); }
    else if (a === "power") { call("media_player", +ds.on ? "turn_on" : "turn_off", { entity_id: ds.e }); if (ds.n) this._say(ds.n); }
    else if (a === "number") call("number", "set_value", { entity_id: ds.e, value: Number(el.value) });
    else if (a === "key") { call("remote", "send_command", { entity_id: ds.e, command: ds.v }); this._say(ds.n); }
    this._render();
  }
}

if (!customElements.get("kanexpro-route")) customElements.define("kanexpro-route", KanexProRoute);
if (!customElements.get("kanexpro-card")) customElements.define("kanexpro-card", KanexProCard);
if (!customElements.get("kanexpro-panel")) customElements.define("kanexpro-panel", KanexProPanel);
window.customCards = window.customCards || [];
if (!window.customCards.some((c) => c.type === "kanexpro-card")) {
  window.customCards.push({ type: "kanexpro-card", name: "KanexPro", description: "KanexPro boxes: displays with what each shows, sources, presets and video walls.", preview: false });
}
window.KANEXPRO_CARD = KX_VERSION;
