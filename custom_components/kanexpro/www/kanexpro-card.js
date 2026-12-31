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
// a display's part-routes on its sheet (parity R6, R7): [the label over its chips, the short word in a toast]
const PART_WORDS = { audio: ["Sound from", "sound"], usb: ["Keyboard and mouse from", "keyboard and mouse"] };
const esc = (s) => String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const dead = (st) => !st || st.state === "unavailable";
// ---- no picture: the designed card. The camera says which (no_picture.py): the box's own
// gray card never shows.
// npcard-begin
function npSay(state,o){o=o||{};const f=o.format?o.format+' is':'A source is';
 return {off:['Not answering',(o.seen?`Last seen ${o.seen}. `:'')+'Check its power and network cable.'],
  none:['No source','Plug a source into HDMI in, or wake it.'],
  held:['Protected video','Try a laptop or a camera.'],
  away:['No preview here',o.away||'The preview shows on the box’s own network.'],
  wait:['Looking for the picture…',''],
  idle:['Not streaming','It starts when a display shows it.'],
  asleep:['Its source is off','Turn it on with its remote.'],
  unsent:['Not sending','A display is set to it, but nothing is arriving.'],
  blank:['No preview from this source',`${f} coming in, but the box gives no preview of it.`],
  empty:['Nothing showing','Pick a source for it.']}[state].map((w,i)=>[o.head,o.line][i]||w)}
// the headline where the card is no wider than a list's thumbnail
const NP_SHORT={off:'Offline',none:'No source',held:'Protected',away:'No preview',wait:'Loading…',idle:'Not streaming',asleep:'Source off',unsent:'Not sending',blank:'No preview',empty:'Nothing'};
const NP_MARK='<svg viewBox="0 0 595 472" aria-hidden="true"><path fill="currentColor" d="M8 156C42.2 22.7 179.3 0.4 296.5 0.5C411.9 0.8 550.7 24.1 583 156L521.6 156C483.8 64.1 380.3 60.1 295.5 58.5C214.2 59.4 102.1 65.4 69.4 156Z"/><path fill="currentColor" d="M8.4 314C39.6 447.7 179.7 471.8 296.5 472C414.9 471 551.2 448.7 584.7 314L524.5 314C482.3 407.1 384.8 410.6 296.5 413C210.6 411.2 106.1 407.8 68.6 314Z"/><path fill="#EB6313" d="M0.7 205L58.9 205C56.7 226.2 56.7 244.8 59 266L0.9 266C-0.5 245.8 -0.2 225.2 0.7 205Z"/><path fill="#EB6313" d="M534 204L593.1 204C595.1 224 594 244.9 593 265L534 265C536.3 243.7 536.3 225.3 534 204Z"/></svg>';
function npCard(state,o){o=o||{};const [h,l]=npSay(state,o);
 return `<div class="nopic${(o.both===undefined?state==='held':o.both)?' npboth':''}" data-state="${state}" role="img" aria-label="${esc([o.name,h,l].filter(Boolean).join('. '))}"><i class="npbig">${NP_MARK}</i><div class="nptop"><i>${NP_MARK}</i><span>${esc(o.name||'KanexPro')}</span></div><div class="npsay"><b data-s="${esc(o.short||NP_SHORT[state])}">${esc(h)}</b>${l?`<span>${esc(l)}</span>`:''}</div></div>`}
// npcard-end
// "7:31 AM" today, "Dec 20, 7:31 AM" before; "" when Home Assistant started with the box already away
function npSeen(st) {
  if (!st || !st.last_changed || (st.attributes || {}).restored) return "";
  const d = new Date(st.last_changed), t = { hour: "numeric", minute: "2-digit" };
  if (isNaN(d)) return "";
  try { return d.toDateString() === new Date().toDateString() ? d.toLocaleTimeString([], t) : d.toLocaleString([], { month: "short", day: "numeric", ...t }); } catch { return ""; }
}
// drawn, not typed: a phone's font draws the pencil and menu characters about 9 px wide in their 44 px buttons (app walk 12-23)
const kxIcon = (d, w) => `<svg viewBox="0 0 24 24" width="${w}" height="${w}" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" style="display:block">${d}</svg>`;
const KX_PENCIL = kxIcon('<path d="M4 20l1-4.5L16.5 4a2.1 2.1 0 0 1 3 0l.5.5a2.1 2.1 0 0 1 0 3L8.5 19z"/><path d="M14.5 6l3.5 3.5"/>', 18);
const KX_MENU = kxIcon('<path d="M4 6.5h16M4 12h16M4 17.5h16"/>', 22);
// a picture's last frame that loaded, by its entity (1.4.20): a page drawn again starts from it
// and a new frame takes its place only once it has loaded, so a preview never goes blank between frames
const _kxFrame = new Map(), _kxMiss = new Map();   // missed frames in a row, by entity: kept across re-draws
function kxNoPic(img) {
  const sp = document.createElement("span");
  sp.className = "pn np";
  sp.textContent = img.dataset.np || "No picture right now";
  if (img.dataset.k) _kxFrame.delete(img.dataset.k);
  img.replaceWith(sp);
}
// is the picture on the screen now (a little above or below counts)? Off screen it is not refreshed
function kxInView(el) {
  if (!el.getBoundingClientRect || typeof window === "undefined" || !window.innerHeight) return true;
  const r = el.getBoundingClientRect();
  if (!r.width && !r.height) return false;
  return r.bottom > -200 && r.top < window.innerHeight + 200;
}
// when a frame was asked for (ms), from its kx=: 13 digits, or the 10 s picture's count of tens of seconds
const kxAt = (u) => { const m = String(u || "").match(/[?&]kx=(\d+)$/); return m ? +m[1] * (m[1].length === 13 ? 1 : 10000) : 0; };
// keep a frame that loaded, unless a newer one is kept already (1.4.43): one asked for before a re-draw may load after
// a newer one, and the page would go back to it. False: it came too late, and is not shown either
function kxKeep(k, u) {
  if (kxAt(_kxFrame.get(k)) > kxAt(u)) return false;
  _kxFrame.set(k, u);
  return true;
}
// an H.265 encoder's still is often squeezed: a 16:9 picture in 240 x 240 or 352 x 288. No video is narrower than 5:4, so a frame
// that is gets 16:9 back. By entity: how high its frame is drawn, 1 = as it comes; kept across re-draws, so none starts squeezed
const _kxSquash = new Map();
const kxSquashCss = (k) => (_kxSquash.get(k) < 1 ? `--sq:${_kxSquash.get(k)}` : "");
function kxShape(img, w, h) {
  if (!("own" in img.dataset) || !w || !h) return;
  _kxSquash.set(img.dataset.k, w / h < 1.24 ? +((w / h) * (9 / 16)).toFixed(4) : 1);
  img.style.cssText = kxSquashCss(img.dataset.k);
}
// load the next frame off screen, then show it; three misses in a row (about 6 s) and the picture says so in words
function kxSwap(img, want) {
  const pre = new Image();
  img.dataset.busy = "1";
  const k = img.dataset.k || want;
  pre.onload = () => { if (kxKeep(k, want)) { kxShape(img, pre.naturalWidth, pre.naturalHeight); img.setAttribute("src", want); } _kxMiss.delete(k); delete img.dataset.busy; delete img.dataset.want; };
  pre.onerror = () => { delete img.dataset.busy; _kxMiss.set(k, (_kxMiss.get(k) || 0) + 1); if (_kxMiss.get(k) >= 3 && img.isConnected) kxNoPic(img); };
  pre.src = want;
}

// ---- the page covered, to be shown on a screen for others: ?walk=<until, ms> in its address, at most 20 minutes ahead, so it ends by
// itself. No live picture is asked for or drawn, names a person gave become plain ones, addresses go, and a frame of one colour goes
// round the page. The frame is the proof: it is drawn only when all of that holds, and whatever lies over the page breaks it
const kxWalk = () => {
  if (typeof location === "undefined") return false;
  const left = Number(new URLSearchParams(location.search).get("walk")) - Date.now();
  return left > 0 && left < 20 * 60000;
};
const KX_FRAME = "#ff00c8";   // on nothing else of the page
const KX_IP = /\b\d{1,3}(\.\d{1,3}){3}\b/g;
// a name that says only which box or kind of source it is: "B19 Google TV", "AVO-IP265HDK-DEC 2", "Source 3"
const KX_PLAIN = /\b(B\d+|[A-Z]{2,4}(-[A-Z0-9]+)+|\d+\w*|source|input|display|output|encoder|decoder|controller|streamer|preset|wall|home|google|apple|fire|android|roku|tv|kanexpro|avoip)\b/gi;
const kxPlain = (n) => !/\p{L}/u.test(n.replace(KX_IP, "").replace(KX_PLAIN, ""));
// [name, what to say instead] for every name a person gave, the longest first
function kxNames(hass, boxes, saved) {
  const out = new Map(), count = {};   // letters, not numbers: a box has a "Source 2" of its own
  const add = (kind, ...names) => { for (const n of names) if (n && !out.has(n) && !kxPlain(n)) out.set(n, `${kind} ${String.fromCharCode(65 + (count[kind] = (count[kind] ?? -1) + 1) % 26)}`); };
  add("Room", ...Object.values(hass.areas || {}).map((a) => a.name));
  add("Person", (hass.user || {}).name, ...Object.keys(hass.states).filter((i) => i.startsWith("person.")).map((i) => hass.states[i].attributes.friendly_name));
  add("Site", (hass.config || {}).location_name);
  for (const b of boxes) {
    add("Room", b.area, ...(b.displays || []).map((d) => d.area));
    add("Box", b.title, ...(b.endpoints || []).map((e) => e.title));
    add("Display", ...(b.displays || []).map((d) => d.name));
    add("Source", ...(b.sources || []).flatMap((x) => [x.label, x.name]));
    add("Preset", ...[...(b.presets || []), ...(b.walls || [])].map((x) => x.name));
  }
  add("Preset", ...(saved || []).map((x) => x.name));
  return [...out].sort((a, b) => b[0].length - a[0].length);
}
const kxTexts = (el) => {
  const w = document.createTreeWalker(el, NodeFilter.SHOW_TEXT, (n) => (n.data.trim() && !n.parentElement.closest("style") ? NodeFilter.FILTER_ACCEPT : NodeFilter.FILTER_REJECT)), out = [];
  while (w.nextNode()) out.push(w.currentNode);
  return out;
};
function kxCover(root, names) {
  const page = root.querySelector(".rv");
  page.style.paddingTop = "12px";   // the frame's upper side covers nothing
  // what a button is called stays as on the plain page: whoever drives the page finds it by that name
  for (const b of page.querySelectorAll("button:not([aria-label])")) b.setAttribute("aria-label", kxTexts(b).filter((t) => !t.parentElement.closest(".nopic")).map((t) => t.data.trim()).join(" "));
  for (const t of kxTexts(page)) {
    let v = t.data.replace(KX_IP, "");
    for (const [name, say] of names) v = v.split(name).join(say);
    if (v !== t.data) t.data = v;
  }
  // a picture, the Network tab (every device of the house), or a field with something in it: no frame, so nobody shows this one
  const field = [...page.querySelectorAll("select,input:not([type=range])")].some((f) => f.tagName === "SELECT" || f.value);
  if (field || page.querySelector(".pic img,video,iframe,canvas,.htab.on[data-v=network]")) return;
  const r = root.host.getBoundingClientRect(), f = document.createElement("div");
  f.setAttribute("aria-hidden", "true");
  // up from the lower edge: a phone draws its own line there
  f.style.cssText = `position:fixed;z-index:99;pointer-events:none;box-sizing:border-box;border:12px solid ${KX_FRAME};left:${r.left}px;width:${r.width}px;top:env(safe-area-inset-top,0px);bottom:24px`;
  page.appendChild(f);
}

// the boxes, from the integration (cached for a few seconds: a dashboard may hold several cards)
let _boxes = null, _at = 0, _pending = null;
// KanexPro boxes Home Assistant found on the network and offers under Discovered, not added yet (1.4.19)
let _found = [];
// 1.4.24: boxes set up but not loaded (Home Assistant is retrying one that does not answer), and which pages have boxes
let _down = [], _pages = { av: true, lan: true, patrol: false };
// another page of Home Assistant, the way its own links go (no reload)
function kxGo(path, replace) {
  try { history[replace ? "replaceState" : "pushState"](null, "", path); const ev = new Event("location-changed", { bubbles: true, composed: true }); ev.detail = { replace: !!replace }; window.dispatchEvent(ev); }
  catch { window.location.href = path; }
}
// AV over IP (controllers, encoders, decoders): the KanexPro AVOIP page; every other box: the KanexPro page
const kxIsAv = (b) => (b.av != null ? !!b.av : !!b.format || b.kind === "controller" || b.kind === "avoip");
function kxBoxes(hass, fresh) {
  if (!fresh && _boxes && Date.now() - _at < 20000) return Promise.resolve(_boxes);
  if (_pending) return _pending;
  _pending = hass.callWS({ type: "kanexpro/boxes" }).then((r) => { _boxes = r.boxes || []; _found = r.found || []; _down = r.down || []; _pages = { av: true, lan: true, patrol: false, ...(r.pages || {}) }; _at = Date.now(); _pending = null; return _boxes; },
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

// the screen's own power (CEC on / standby), apart from the picture: a switch, or its two
// buttons; the box reads no state back for it, so a switch says what was last sent
function tvButtons(h, d, na) {
  if (na) return [];
  if (d.tv && h.states[d.tv]) {
    const on = h.states[d.tv].state === "on";
    return [`<button class="btn${on ? " on" : ""}" data-act="toggle" data-e="${esc(d.tv)}" data-n="${esc(d.name)} screen ${on ? "off" : "on"}">${on ? "Screen on" : "Screen off"}</button>`];
  }
  if (d.tv_on && d.tv_off && h.states[d.tv_on] && h.states[d.tv_off]) {
    return [`<button class="btn" data-act="press" data-e="${esc(d.tv_on)}" data-n="${esc(d.name)} screen on">Screen on</button>`,
      `<button class="btn" data-act="press" data-e="${esc(d.tv_off)}" data-n="${esc(d.name)} screen off">Screen off</button>`];
  }
  return [];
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
    row.push(...tvButtons(h, d, na));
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
    // the one-page dashboard is the panel; panel config design: "cards" keeps a card per box with filters
    if (!(this._panel && this._panel.config && this._panel.config.design === "cards")) {
      this.shadowRoot.innerHTML = "<style>:host{display:block;min-height:100vh}</style>";
      // 1.4.24: the sidebar's two pages (panel config page: "avoip" | "lan"). /kanexpro, the address every saved link
      // has, opens KanexPro AVOIP on a site whose boxes are all AV over IP. With no page given: the home page of 1.4;
      // panel config design: "route" keeps the 1.2.2 page of one list by room
      const cfg = (this._panel && this._panel.config) || {};
      if (cfg.page === "lan" && _pages.av && !_pages.lan && (this._all || []).length) { kxGo("/kanexpro-avoip", true); return; }
      const r = document.createElement(cfg.design === "route" ? "kanexpro-route" : cfg.page === "avoip" ? "kanexpro-avoip-card" : cfg.page === "lan" ? "kanexpro-lan-card" : "kanexpro-home-card");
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
      .menu{background:none;border:0;color:var(--ink);font-size:22px;cursor:pointer;padding:0;width:44px;height:44px;margin:-8px -4px -8px -10px;flex:none;display:none;align-items:center;justify-content:center}
      .narrow .menu{display:flex}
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
    </style><div class="pg${this._narrow ? " narrow" : ""}"><div class="top"><button class="menu" aria-label="Menu">${KX_MENU}</button><img src="${MARK}" alt=""><h1>KanexPro</h1></div>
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

// ---- the dashboard, the sidebar's KanexPro page: one page for every box, by room.
// Rooms and displays in natural order; each display row shows the picture of what it shows and a
// source picker; a display opens a sheet with its power, mute, volume, the sources (live pictures) and, where its source
// has one, that source's remote; "Send every display to..."; presets and video walls; an amplifier's outputs.
// A source's live picture is the image or camera entity in its "preview" (its entity_picture); its remote is a Home
// Assistant remote entity in its "remote" ({kind: appletv|roku|firetv|remote, entity}) or the card config's remotes map;
// both come from the box's options (Configure: a remote and a picture per source). Its "label" is the name to show
// (a person's name for it in Home Assistant, else "Source N"); "name" stays the choice the Picture from lists send.
const kxNat = new Intl.Collator(undefined, { numeric: true, sensitivity: "base" });
const kxSort = (a, b) => kxNat.compare(a, b);
// a redraw keeps the page's place: WebKit (every iPhone and iPad) gave the page no height for a moment and went back to the top
function kxDraw(card, html) {
  const h = card.offsetHeight, st = card.style, was = [st.display, st.minHeight];
  st.display = "block"; st.minHeight = `${h}px`;
  card.shadowRoot.innerHTML = html;
  void card.offsetHeight;
  [st.display, st.minHeight] = was;
}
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
.menu{background:none;border:0;font-size:22px;cursor:pointer;padding:0;line-height:1;width:44px;height:44px;margin:-7px -6px -7px -12px;flex:none;display:flex;align-items:center;justify-content:center}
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
.pic img{position:absolute;inset:0;width:100%;height:calc(100% / var(--sq,1));transform:scaleY(var(--sq,1));transform-origin:top;object-fit:cover}
.nopic{position:absolute;inset:0;container-type:size;overflow:hidden;background:linear-gradient(135deg,#00506f,#003C53 45%,#002737);color:#fff;font-family:system-ui,-apple-system,"Segoe UI",sans-serif;text-align:left}
.nopic i{display:block;line-height:0;font-style:normal}.nopic svg{width:100%;height:auto;display:block}
.nopic .npbig{position:absolute;right:-16cqw;top:50%;width:58cqw;transform:translateY(-50%);color:rgba(255,255,255,.08)}.nopic .npbig path[fill^="#"]{display:none}
.nopic .nptop{position:absolute;left:5cqw;right:5cqw;top:7cqh;display:flex;align-items:center;gap:10px;font-weight:600;font-size:clamp(13px,3.2cqw,26px);line-height:1.2}
.nopic .nptop i{flex:none;width:clamp(26px,6.5cqw,52px)}.nopic .nptop span{min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.nopic .npsay{position:absolute;left:5cqw;right:5cqw;bottom:8cqh;border-left:4px solid #EB6313;padding-left:clamp(10px,2.4cqw,20px);display:flex;flex-direction:column;gap:4px}
.nopic .npsay b{font-size:clamp(17px,5.4cqw,42px);line-height:1.15;letter-spacing:-.01em}.nopic .npsay span{font-size:clamp(13px,3.1cqw,26px);line-height:1.35;color:#d5e4eb;max-width:34em}
/* on a small tile: the mark and what is wrong; the name is under the tile, what to do is in the big view and for a screen reader */
.pic .nopic+.lv{left:auto!important;right:6px}
@container (max-width:300px){.nopic .nptop span,.nopic .npsay span{display:none}.nopic .npsay{border-left-width:3px;padding-left:8px}.nopic .npsay b{font-size:14px;line-height:1.2}}
.pic .pn{padding:0 8px;text-align:center;overflow:hidden;overflow-wrap:anywhere;text-wrap:balance;max-width:100%}
.pic .np{position:absolute;left:0;right:0;bottom:4px;padding:0 6px;font-size:11px;font-weight:600;text-align:center;opacity:.85;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.bign .np{position:static;font-size:12px;opacity:.8}
.pic .pn.np{font-size:12px;line-height:1.3;white-space:normal;overflow-wrap:anywhere}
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
.sheet .in.zin{max-width:960px}
.pic.zoom{border-radius:14px;background:#000}.pic.zoom img{object-fit:contain}
.zsay{font-size:12.5px;color:var(--mut);margin:8px 2px 0}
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
  set boxes(b) { this._all = b; this._redraw(true); }
  set hass(h) { this._hass = h; this._redraw(); }
  _dark() { const t = (this._config || {}).theme; return t === "dark" ? true : t === "light" ? false : !!(this._hass && this._hass.themes && this._hass.themes.darkMode); }
  _s(id) { return id ? this._hass.states[id] : null; }

  _srcState(s) {
    // [badge, badge class, words, dot class]
    const st = this._s(s && s.state);
    if (s && !s.state && s.live && this._s(s.preview) && dead(this._s(s.preview))) return ["OFFLINE", "", "Offline", "b"];
    const why = s && !s.state && s.live && ((this._s(s.preview) || {}).attributes || {}).no_picture;
    if (why) return ["", "", why === "none" ? "No signal" : "No picture right now", "w"];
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
    if (kxWalk()) return "";
    const st = this._s(s && s.preview);
    return st && !dead(st) && st.attributes.entity_picture ? st.attributes.entity_picture : "";
  }
  // the card for a box of ours that gives no picture, "" while it gives one. The <img> stays under it and keeps asking, so a
  // picture takes the card's place by itself
  _noPic(s) {
    if (s && kxWalk()) return npCard("blank", { name: s.show, head: "No picture", line: "Not shown on this screen.", short: "No picture" });
    const st = s && s.live ? this._s(s.preview) : null;
    if (!st) return "";
    if (dead(st)) return s.state ? "" : npCard("off", { name: s.show, seen: npSeen(st) });
    const w = st.attributes.no_picture;
    return w === "none" || w === "held" || w === "wait" ? npCard(w, { name: s.show, format: st.attributes.no_picture_format || "" }) : "";
  }
  // the <img> of a source's picture: an encoder's own (s.live), and any in the big view, is asked again every ~2 s, the big one every second (_frames).
  // decoding="sync": a new frame is shown only once it can be drawn; async left the tile empty for an instant
  _img(url, s, big) {
    const own = !!(s && s.live);
    const k = (s && s.preview) || url, had = _kxFrame.get(k);
    // a live frame from these same 10 s stays: the 10 s picture (_fresh) may be older, and the next live frame is on its way
    const at = had && had.startsWith(url) ? +(had.match(/[?&]kx=(\d{13})$/) || [])[1] : 0;
    const want = at >= Math.floor(Date.now() / 10000) * 10000 ? had : this._fresh(url, s);
    return `<img src="${esc(had || want)}" alt="" decoding="sync" data-k="${esc(k)}"${had && had !== want ? ` data-want="${esc(want)}"` : ""}${own || big ? ` data-live="${esc(url)}"` : ""}${own ? ` data-own style="${kxSquashCss(k)}"` : ""} data-np="No picture right now">`;
  }
  _pic(s, cls, badge, empty) {
    const url = s ? this._picUrl(s) : "";
    const [b, bc] = s ? this._srcState(s) : ["", ""];
    const live = b === "LIVE";
    const lab = badge != null ? badge : b;
    const shown = url && (live || !s.state), np = live || (s && !s.state) ? this._noPic(s) : "";
    // the card says what the source's own badge would; a badge given (PICKED, SHOWING) stays
    if (np) return `<div class="pic ${cls || ""}">${url ? this._img(url, s) : ""}${np}${badge ? `<span class="lv">${esc(badge)}</span>` : ""}</div>`;
    // no picture: the source's name, or why there is none (s.nopic), never a made-up picture
    const why = !url && s && s.nopic ? `<span class="np">${esc(s.nopic)}</span>` : "";
    return `<div class="pic ${cls || ""}">${shown ? this._img(url, s) : `<span class="pn">${esc(empty || (s ? (live ? s.show : this._srcState(s)[2]) : ""))}</span>${why}`}${lab ? `<span class="lv ${badge != null && live ? "red" : bc}">${esc(lab)}</span>` : ""}</div>`;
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
    this._walk = kxWalk();
    // a camera picture is a still: drawn again every 10 s while the page is open
    this._tick = setInterval(() => { if (this._cams) { this._redraw(true); } }, 10000);
    // an encoder's own picture: a new frame about every 2 s while the page is in view, one at a time
    this._live = setInterval(() => this._liveTick(), 2000);
    // the one picture open big: about every second (kxSwap asks for one at a time)
    this._bigLive = setInterval(() => { if (this._sheet && this._sheet.kind === "big") this._frames(); }, 1000);
  }
  disconnectedCallback() { clearInterval(this._tick); clearInterval(this._live); clearInterval(this._bigLive); }
  _liveTick() {
    if (!this.shadowRoot || (typeof document !== "undefined" && document.hidden)) return;
    const walk = kxWalk();   // covered or not any more: drawn at once, also while a name is typed
    if (walk !== this._walk) { this._walk = walk; this._render(); } else this._redraw();
    if (this._htab === "network" && this._patLoad) this._patLoad();
    this._frames();
  }
  // a new frame for each live picture on the screen. With a sheet open only the sheet's: a controller makes one picture at a time,
  // and the ones for the page behind it came first
  _frames() {
    if (!this.shadowRoot || (typeof document !== "undefined" && document.hidden)) return;
    const sheet = this.shadowRoot.querySelector(".sheet");
    for (const img of (sheet || this.shadowRoot).querySelectorAll("img[data-live]")) {
      if (!img.complete || img.dataset.busy || !kxInView(img)) continue;   // a picture scrolled off the screen is not asked for (1.4.24)
      const u = img.dataset.live;
      kxSwap(img, u + (u.includes("?") ? "&" : "?") + "kx=" + Date.now());   // the frame on screen stays until this one loads
    }
  }
  // after each draw: a picture that does not come says so in words, never a broken image; a kept frame (_kxFrame) is
  // shown at once and the newer one asked for replaces it once loaded
  _wireImgs() {
    for (const img of this.shadowRoot.querySelectorAll(".pic img")) {
      img.addEventListener("load", () => { delete img.dataset.busy; kxShape(img, img.naturalWidth, img.naturalHeight); if (img.dataset.k && !img.dataset.want) kxKeep(img.dataset.k, img.getAttribute("src")); });
      img.addEventListener("error", () => {
        // the kept frame is gone (an expired picture address): ask for the new one, words only if that fails too
        if (img.dataset.want) { const w = img.dataset.want; delete img.dataset.want; if (img.dataset.k) _kxFrame.delete(img.dataset.k); img.setAttribute("src", w); return; }
        kxNoPic(img);
      });
      if (img.dataset.want && img.complete && img.naturalWidth) kxSwap(img, img.dataset.want);
      else if (img.dataset.want) img.addEventListener("load", () => { if (img.dataset.want && !img.dataset.busy) kxSwap(img, img.dataset.want); }, { once: true });
    }
  }

  // a redraw nobody asked for on this page (a change in the house, a new camera still). It waits while a name is typed: drawing makes a
  // new field, without the keyboard, and the letters after that are lost (iPhone, 12-30). all: also when no state it shows has changed
  _redraw(all) {
    if (all) this._sig = null;
    if (!this._typing()) this._render();
  }
  // the keyboard is in a field, and something was typed there within the last minute: a field left open doesn't stop the page
  _typing() {
    const a = this.shadowRoot && this.shadowRoot.activeElement;
    if (!a || a.tagName !== "INPUT" || a.type !== "text") return false;
    const was = this._field;
    if (!was || was.el !== a || was.value !== a.value) this._field = { el: a, value: a.value, at: Date.now() };
    return Date.now() - this._field.at < 60000;
  }

  // Home Assistant sets hass on every state change in the house: draw again only when something this page shows changed
  _sigOf(h) {
    const ids = [];
    const add = (v) => { if (typeof v === "string" && v.includes(".")) ids.push(v); };
    for (const b of this._all || []) {
      for (const k of ["displays", "sources", "presets", "walls"]) for (const d of b[k] || []) { Object.values(d).forEach(add); if (d.remote) add(d.remote.entity); }
      Object.values(b.box || {}).forEach((v) => (Array.isArray(v) ? v.forEach(add) : add(v)));
    }
    this._cams = ids.some((i) => i.startsWith("camera."));
    return [kxWalk(), this._dark(), this._tab, JSON.stringify(this._sheet || ""), this._toast || "", [...(this._more || [])].join(","),
      ...ids.map((i) => { const x = h.states[i]; return x ? i + "=" + x.state + "|" + (x.attributes.entity_picture || "") + "|" + (x.attributes.no_picture || "") + (x.attributes.no_picture_format || "") + "|" + JSON.stringify(x.attributes.options || "") : i; })].join(";");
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
    o += `<div class="top">${this._menu ? `<button class="menu" data-act="menu" aria-label="Menu">${KX_MENU}</button>` : ""}<img src="${MARK}" alt="KanexPro"><div class="grow"><div class="t">KanexPro</div><div class="m"><span class="dot${online === site.tops.length ? "" : " w"}"></span>${site.tops.length} box${site.tops.length === 1 ? "" : "es"} · ${online === site.tops.length ? "all online" : `${online} online`}</div></div></div>`;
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
    kxDraw(this, o);
    if (this._wireImgs) this._wireImgs();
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
    // an AV-over-IP display: only the encoders its own controller lists (each has its state), never a number it does
    // not list nor a source of another controller / format (1.4.20)
    const by = d.srcBy || {}, listed = d.box && d.box.format && Object.values(by).some((s) => s.state);
    const own = (x) => !listed || !/^Encoder \d+$/.test(x) || !!(by[x] && by[x].state);
    return (sel && sel.attributes.options || []).filter((x) => !NOTHING.has(String(x).toLowerCase()) && own(x)).sort((a, b) => kxSort(this._lab(d, a), this._lab(d, b)));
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
        o += this._sheetPic(d, st);
        const row = [], own = this._sheetPower(d, st);
        o += own;
        const zone = this._s(d.zone), pw = this._s(d.power);
        if (own) { /* said and set in its own line */ }
        else if (zone && !st.na && (d.power || (zone.attributes.supported_features & 128))) row.push(`<button class="btn${st.off ? "" : " on"}" data-act="power" data-e="${esc(d.zone)}" data-on="${st.off ? 1 : 0}" data-n="${esc(d.name)} ${st.off ? "on" : "off"}">${st.off ? "Turn on" : "On"}</button>`);
        else if (pw && !st.na) row.push(`<button class="btn${pw.state === "on" ? " on" : ""}" data-act="toggle" data-e="${esc(d.power)}">${pw.state === "on" ? "On" : "Turn on"}</button>`);
        row.push(...tvButtons(this._hass, d, st.na));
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
      o += `<div class="sh"><div class="grow"><b>Every display</b><span>Pick what they all show</span></div><button class="btn" data-act="close">Done</button></div>`;
      // by format (1.4.20): a source goes only to the displays on its own controller, so each format says how many
      const can = (s) => site.video.filter((d) => d.box === s.box && this._choices(d).includes(s.name)).length;
      const gs = kxByFormat(site.srcs.filter((s) => can(s)), (s) => s.box);
      for (const g of gs) {
        if (gs.length > 1 || g.fmt) o += kxFmtHead(g.fmt, g.items.map((s) => s.box), g.items.length, "source");
        o += `<div class="sgrid">`;
        for (const s of g.items) o += `<button class="so" data-act="sendall" data-b="${site.tops.indexOf(s.box)}" data-v="${esc(s.name)}" data-n="${esc(s.show)}">${this._pic(s)}<span class="nm">${esc(s.show)}</span><span class="sl">${s.where ? esc(s.where) + " · " : ""}${can(s)} of ${site.video.length} displays</span></button>`;
        o += `</div>`;
      }
    } else if (sh.kind === "apick") {
      const b = site.audio[sh.b], d = b && b.displays[sh.d];
      if (!d) return "";
      const sel = this._s(d.source);
      o += `<div class="sh"><div class="grow"><b>${esc(d.name)}</b><span>Pick what it plays</span></div><button class="btn" data-act="close">Done</button></div>`;
      for (const x of sel.attributes.options || []) o += `<button class="opt" data-act="option" data-e="${esc(d.source)}" data-v="${esc(x)}" data-n="${esc(d.name + ": " + x)}">${esc(x)}${sel.state === x ? '<span class="tk">✓</span>' : ""}</button>`;
    }
    return o + `</div></div>`;
  }

  _sheetPic(d, st) { return st.off ? `<div class="pic big">Off</div>` : st.none ? `<div class="pic big">Nothing on</div>` : this._pic(st.src, "big", this._lab(d, st.cur)); }
  _sheetPower() { return ""; }   // a page with a fuller picture on/off line than the "Turn on" button (KanexProHome)

  _say(t) {
    this._toast = t;
    clearTimeout(this._tt);
    this._tt = setTimeout(() => { this._toast = null; this._redraw(); }, 1800);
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

// ---- the routing card: tap a source, then a display, a room or every display.
//   type: custom:kanexpro-routing-card      (optional entry_id / area, theme: light|dark)
// Source tiles, then display tiles that each say what they show now; a room with two or more displays is a group, and
// "Every display" is one more. A tap routes through the kanexpro.route service (the same path an automation or a voice
// assistant uses) and asks for its answer: the source each display reads back after the switch. A display that reads
// back something else says so. Presets: the box's own, and the ones saved here (kanexpro.save_preset / recall_preset,
// listed by the websocket kanexpro/presets). Video walls: the layouts of each wall the controller has.
const GCSS = `
.armed{position:sticky;bottom:0;z-index:4;display:flex;align-items:center;gap:10px;margin:12px -16px -28px;padding:10px 16px;background:var(--navy);color:#fff}
.armed .grow{flex:1;min-width:0;font-weight:650;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.armed .btn{background:#fff;color:var(--navy);border-color:#fff}
.stp{display:inline-flex;align-items:center;justify-content:center;width:20px;height:20px;border-radius:50%;background:var(--or);color:#fff;font-size:11.5px;letter-spacing:0;flex:none}
.stp.dim{background:var(--line2)}
.sg{display:flex;gap:10px;overflow-x:auto;padding:2px 2px 8px;-webkit-overflow-scrolling:touch;scrollbar-width:none}
.sg::-webkit-scrollbar{display:none}
.sg .so{flex:none;width:140px}
.dg{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}
.dt{position:relative;border:1.5px solid var(--line);background:var(--card);border-radius:14px;overflow:hidden;padding:0;cursor:pointer;text-align:left;min-width:0}
.dt .nm{display:block;font-weight:700;padding:7px 10px 0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.dt .sl{display:block;font-size:12.5px;color:var(--mut);padding:0 10px 9px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.dt .fr{display:block;font-size:13px;font-weight:650;color:var(--ink2);padding:1px 10px 0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.dt .fr.w{color:var(--warn)}.dt .fr.b{color:var(--bad)}.dt .fr.m{color:var(--mut)}
.dt.can{border-color:var(--or);border-style:dashed}
.dt.on{border-color:var(--or);border-style:solid;box-shadow:0 0 0 2px rgba(235,99,19,.18)}
.dt.no{opacity:.45;cursor:default}
.dt .go{position:absolute;right:8px;top:8px;z-index:2;background:var(--or);color:#fff;border-radius:8px;padding:2px 8px;font-size:11px;font-weight:750}
.gc{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 4px}
.gc .chip .n{color:var(--mut);font-weight:600;margin-left:4px}
.gc .chip.can{border-color:var(--or);border-style:dashed}
.sv{display:flex;gap:8px;margin:10px 0 0}
.sv input{flex:1;min-width:0;font:inherit;border:1px solid var(--line2);border-radius:10px;padding:8px 10px;background:var(--card);color:var(--ink);min-height:40px}
.pedit{margin:10px 0 0;padding:10px 12px;border:1px solid var(--line2);border-radius:12px}
.pedit .sv{flex-wrap:wrap}
.pedit .sv .btn{flex:1 1 auto}
.chip .x{margin-left:8px;color:var(--mut);font-weight:700}
@container (min-width:900px){
  .rlay{display:grid;grid-template-columns:minmax(0,1fr) minmax(320px,380px);gap:20px;align-items:start}
  .sg{flex-wrap:wrap;overflow:visible}
  .sg .so{width:150px}
  .dg{grid-template-columns:repeat(auto-fill,minmax(200px,1fr))}
  .armed{margin:12px 0 0;border-radius:14px}
}
@container (max-width:420px){.sg .so{width:128px}.dg{gap:8px}}
`;

class KanexProRouting extends KanexProRoute {
  setConfig(c) { this._config = c || {}; this._sig = null; }
  static getStubConfig() { return {}; }
  getCardSize() { return 10; }
  set hass(h) {
    const first = !this._hass;
    this._hass = h;
    if (first) this._loadAll();
    this._redraw();
  }
  set presets(p) { this._saved = p || []; this._redraw(true); }
  _loadAll() {
    if (!this._all) kxBoxes(this._hass).then((all) => { this._all = this._pickBoxes(all); this._redraw(true); }, () => {});
    this._loadSaved();
  }
  _loadSaved() {
    if (!this._hass || !this._hass.callWS) return;
    this._hass.callWS({ type: "kanexpro/presets" }).then((r) => { this._saved = (r && r.presets) || []; this._redraw(true); }, () => {});
  }
  _pickBoxes(all) {
    const c = this._config || {};
    let b = all || [];
    if (c.entry_id) b = b.filter((x) => x.entry_id === c.entry_id || x.parent === c.entry_id);
    if (c.area) b = b.filter((x) => (x.area || "") === c.area);
    return b;
  }
  set boxes(b) { this._all = this._pickBoxes(b); this._redraw(true); }

  _sigOf(h) {
    return [super._sigOf(h), this._arm || "", JSON.stringify(this._saved || []), JSON.stringify(this._busy || {}), JSON.stringify(this._said || {}), this._saving ? 1 : 0].join("#");
  }
  _srcKey(s) { return (s.box.entry_id || s.box.title) + "|" + s.name; }
  _armed() { return this._arm ? this._site.srcs.find((s) => this._srcKey(s) === this._arm) || null : null; }
  // can display d take source s: same controller, and s is one of its choices
  _can(d, s) { return !!s && d.box === s.box && !!d.source && this._choices(d).includes(s.name); }

  _render() {
    const h = this._hass;
    if (!h || !this._all) return;
    if (!this.shadowRoot) this.attachShadow({ mode: "open" });
    const sig = this._sigOf(h);
    if (sig === this._sig) return;
    this._sig = sig;
    const site = this._site = kxSite(this._all, h, this._config);
    // every source that a display can take (a source with no state reading is still a choice)
    for (const b of site.tops) if (b.kind !== "audio") for (const s of b.sources || []) {
      if (!site.srcs.some((x) => x.box === b && x.name === s.name)) site.srcs.push({ ...s, show: s.label || s.name, box: b, where: "" });
    }
    const arm = this._armed();
    if (this._arm && !arm) this._arm = null;
    const online = site.tops.filter((b) => b.online).length;
    site.video.forEach((d, i) => { d.i = i; });
    let o = `<style>${RCSS}${GCSS}</style><div class="rv${this._dark() ? " dark" : ""}">`;
    o += `<div class="top"><img src="${MARK}" alt="KanexPro"><div class="grow"><div class="t">${esc((this._config || {}).title || "Route")}</div><div class="m"><span class="dot${online === site.tops.length ? "" : " w"}"></span>${site.tops.length} box${site.tops.length === 1 ? "" : "es"} · ${online === site.tops.length ? "all online" : `${online} online`}</div></div></div>`;
    o += `<div class="lay rlay"><div>`;
    if (!site.video.length) o += `<div class="st m" style="margin:18px 2px;white-space:normal">${site.tops.length ? "No display on these boxes." : "No KanexPro box here yet: add one under Devices &amp; services."}</div>`;
    // 1. sources
    o += `<div class="lab"><span class="stp">1</span>Pick a source</div><div class="sg">`;
    for (const s of site.srcs) {
      const [, , w] = this._srcState(s), n = this._watching(s), k = this._srcKey(s);
      o += `<button class="so${k === this._arm ? " on" : ""}" data-act="arm" data-v="${esc(k)}">${this._pic(s, "", k === this._arm ? "PICKED" : null)}<span class="nm">${esc(s.show)}</span><span class="sl">${s.where ? esc(s.where) + " · " : ""}${n ? `On ${n} display${n > 1 ? "s" : ""}` : esc(w)}</span></button>`;
    }
    o += `</div>`;
    // 2. groups and displays
    o += `<div class="lab"><span class="stp${arm ? "" : " dim"}">2</span>${arm ? `Tap where ${esc(arm.show)} goes` : "Then a display or a room"}</div>`;
    const groups = [];
    const every = site.video.filter((d) => d.source);
    if (every.length > 1) groups.push({ key: "*", name: "Every display", ds: every });
    for (const r of site.rooms) { const ds = r.displays.filter((d) => d.source); if (ds.length > 1) groups.push({ key: "r:" + r.name, name: r.name, ds }); }
    if (groups.length) {
      o += `<div class="gc">`;
      for (const g of groups) {
        const can = arm ? g.ds.filter((d) => this._can(d, arm)).length : 0;
        o += `<button class="chip${arm && can ? " can" : ""}" data-act="group" data-v="${esc(g.key)}"${arm && !can ? " disabled" : ""}>${esc(g.name)}<span class="n">${arm ? `${can}/${g.ds.length}` : g.ds.length}</span></button>`;
      }
      o += `</div>`;
    }
    for (const r of site.rooms) {
      o += `<div class="rh"><b>${esc(r.name)}</b><span>${r.displays.length} display${r.displays.length > 1 ? "s" : ""}</span></div><div class="dg">`;
      for (const d of r.displays) {
        const st = this._dec(d), busy = (this._busy || {})[d.zone], said = (this._said || {})[d.zone];
        const can = arm && this._can(d, arm), on = arm && d.box === arm.box && st.cur === arm.name && !st.off;   // the same box: another controller's "Encoder 1" is another source (1.4.20)
        const pic = st.off ? `<div class="pic">Off</div>` : st.none ? `<div class="pic"><span class="pn">Nothing on</span></div>` : this._pic(st.src, "", "");
        let fr, fc = "";
        if (busy) { fr = `Switching to ${this._lab(d, busy)}…`; }
        else if (said) { fr = said; fc = "b"; }
        else if (st.na) { fr = "Not answering"; fc = "b"; }
        else if (st.off) { fr = "Off"; fc = "m"; }
        else if (st.none) { fr = "Nothing on"; fc = "m"; }
        else { fr = `From ${this._lab(d, st.cur)}`; fc = st.lc === "w" ? "w" : st.lc === "b" ? "b" : ""; }
        const cls = arm ? (on ? " on" : can ? " can" : " no") : "";
        o += `<button class="dt${cls}" data-act="disp" data-d="${d.i}"${arm && !can && !on ? " disabled" : ""}>${on ? `<span class="go">✓</span>` : can ? `<span class="go">Show here</span>` : ""}${pic}<span class="nm">${esc(d.name)}</span><span class="fr ${fc}">${esc(fr)}</span><span class="sl">${esc(d.box.title)}</span></button>`;
      }
      o += `</div>`;
    }
    o += `</div><div>`;
    // presets: the box's own, then the saved ones
    const own = [];
    for (const b of site.groups) for (const p of b.presets || []) own.push({ b, p });
    o += `<div class="lab">Presets</div>`;
    const saved = (this._saved || []).slice().sort((a, b) => kxSort(a.name, b.name));
    if (saved.length || own.length) {
      o += `<div class="chips">${saved.map((p) => `<button class="chip" data-act="recall" data-v="${esc(p.name)}">${esc(p.name)}<span class="x" data-act="pedit" data-v="${esc(p.name)}" aria-label="Change ${esc(p.name)}" title="Rename, update or delete">⋯</span></button>`).join("")}`;
      const many = site.groups.length > 1;
      o += own.slice(0, this._allOwn ? own.length : 8).map(({ b, p }) => `<button class="chip" data-act="press" data-e="${esc(p.button)}" data-n="${esc(p.name)}"${dead(this._s(p.button)) ? " disabled" : ""}>${esc(many ? b.title + " · " + p.name : p.name)}</button>`).join("");
      if (own.length > 8) o += `<button class="chip more" data-act="allown">${this._allOwn ? "Fewer" : `All ${own.length}`}</button>`;
      o += `</div>` + this._peditHTML();
    } else o += `<div class="st m" style="white-space:normal">No presets yet.</div>`;
    o += this._saving
      ? `<div class="sv"><input data-act="noop" id="pname" maxlength="40" placeholder="Name, e.g. Game night" aria-label="Preset name"><button class="btn p" data-act="save">Save</button><button class="btn" data-act="unsave">Cancel</button></div>`
      : (every.length ? `<div class="sv"><button class="btn" data-act="saving">Save what every display shows…</button></div>` : "");
    // video walls
    const walls = [];
    for (const b of site.groups) for (const w of b.walls || []) walls.push({ b, w });
    if (walls.length) {
      o += `<div class="lab">Video walls</div>`;
      for (const { w } of walls) {
        const st = this._s(w.control);
        const now = dead(st) ? "" : st.entity_id.startsWith("number.") ? `Preset ${st.state}` : st.state;
        const opts = st && st.entity_id.startsWith("select.") ? st.attributes.options || [] : [];
        o += `<div class="wall"><div class="wgrid"><i></i><i></i><i></i><i></i></div><div style="min-width:0"><div class="nm">${esc(w.name)}</div><div class="sub">${now && !/unknown/.test(now) ? `Layout now: ${esc(now)}` : "Pick a layout"}</div>`;
        o += `<div class="chips">${opts.map((x) => `<button class="chip${x === now ? " on" : ""}" data-act="option" data-e="${esc(w.control)}" data-v="${esc(x)}" data-n="${esc(w.name + ": " + x)}">${esc(x)}</button>`).join("")}</div></div></div>`;
      }
    }
    o += `</div>`;
    if (arm) o += `<div class="armed"><span class="grow">${esc(arm.show)}: tap displays or a room</span><button class="btn" data-act="disarm">Done</button></div>`;
    o += `</div>`;
    o += this._sheetHTML();
    if (this._toast) o += `<div class="toast">${esc(this._toast)}</div>`;
    o += `</div>`;
    const name = this.shadowRoot.querySelector("#pname");
    const typed = name ? name.value : "";
    kxDraw(this, o);
    if (this._wireImgs) this._wireImgs();
    const n2 = this.shadowRoot.querySelector("#pname");
    if (n2) { n2.value = typed; if (this._saving === 1) { this._saving = 2; n2.focus(); } }
    this.shadowRoot.querySelectorAll("[data-act]").forEach((el) => {
      if (el.id === "pnew") { this._peditWire(el); return; }
      if (el.tagName === "INPUT" && el.type !== "range") { el.addEventListener("keydown", (e) => { if (e.key === "Enter") this._act({ act: "save" }, e, el); }); return; }
      el.addEventListener(el.tagName === "INPUT" ? "change" : "click", (e) => this._act(el.dataset, e, el));
    });
  }

  // route one or more displays to the picked source; the answer is what each reads back
  _route(ds, s) {
    const h = this._hass;
    const zones = ds.filter((d) => this._can(d, s)).map((d) => d.zone).filter(Boolean);
    if (!zones.length) return;
    this._busy = { ...(this._busy || {}) };
    this._said = { ...(this._said || {}) };
    for (const z of zones) { this._busy[z] = s.name; delete this._said[z]; }
    const done = (r) => {
      const res = (r && r.response && r.response.displays) || {};
      for (const z of zones) {
        delete this._busy[z];
        const x = res[z];
        if (x && x.ok === false) this._said[z] = x.now ? `Still on ${x.now}` : "Did not switch";
      }
      const bad = zones.filter((z) => this._said[z]).length;
      this._say(bad ? `${bad} of ${zones.length} did not switch` : zones.length > 1 ? `${s.show} on ${zones.length} displays` : `${s.show} on ${ds.find((d) => d.zone === zones[0]).name}`);
      this._sig = null; this._render();
    };
    const fail = (err) => { for (const z of zones) { delete this._busy[z]; this._said[z] = "Did not switch"; } this._say((err && err.message) || "Did not switch"); this._sig = null; this._render(); };
    Promise.resolve(h.callService("kanexpro", "route", { entity_id: zones, source: s.name }, undefined, false, true)).then(done, fail);
    this._sig = null; this._render();
  }

  // a saved preset's ⋯: a row under the chips to rename it, update it (save over with what its displays show now, the
  // same displays: kanexpro.save_preset same_displays) or delete it (parity R4)
  _peditHTML() {
    const pe = this._pedit;
    if (!pe || !(this._saved || []).some((p) => p.name === pe.name)) return "";
    const n = (this._saved.find((p) => p.name === pe.name) || {}).displays;
    return `<div class="pedit" role="group" aria-label="Change the preset ${esc(pe.name)}"><div class="sub">${esc(pe.name)}${n ? ` · ${n} display${n > 1 ? "s" : ""}` : ""}</div>`
      + `<div class="sv"><input data-act="noop" id="pnew" maxlength="40" aria-label="New name for ${esc(pe.name)}"><button class="btn p" data-act="pren">Rename</button></div>`
      + `<div class="sv"><button class="btn" data-act="pupd">Update to what ${n === 1 ? "its display shows" : "they show"} now</button><button class="btn" data-act="forget" data-v="${esc(pe.name)}">Delete</button><button class="btn" data-act="pcancel">Cancel</button></div></div>`;
  }

  _peditWire(el) {
    const pe = this._pedit;
    if (!pe) return;
    el.value = pe.typed;
    if (!pe.focused) { pe.focused = true; el.focus(); el.select(); }
    el.addEventListener("input", () => { pe.typed = el.value; });
    el.addEventListener("keydown", (e) => { if (e.key === "Enter") this._act({ act: "pren" }, e, el); else if (e.key === "Escape") this._act({ act: "pcancel" }, e, el); });
  }

  _act(ds, e, el) {
    const a = ds.act, h = this._hass;
    if (a === "noop") return;
    if (a === "forget") {
      e && e.stopPropagation && e.stopPropagation();
      if (!confirm(`Delete the preset "${ds.v}"?`)) return;
      Promise.resolve(h.callService("kanexpro", "delete_preset", { name: ds.v })).then(() => this._loadSaved(), () => {});
      this._pedit = null; this._sig = null; this._render();
      this._say(`Deleted ${ds.v}`); return;
    }
    if (["pedit", "pcancel", "pren", "pupd"].includes(a)) {
      e && e.stopPropagation && e.stopPropagation();
      const pe = this._pedit, fail = (err) => this._say((err && err.message) || "Did not change");
      if (a === "pedit") this._pedit = pe && pe.name === ds.v ? null : { name: ds.v, typed: ds.v };
      else if (a === "pcancel") this._pedit = null;
      else if (a === "pren" && pe) {
        const nw = String(pe.typed || "").replace(/\s+/g, " ").trim();
        if (!nw) { this._say("Give the preset a name"); this._sig = null; this._render(); return; }
        if (nw === pe.name) { this._pedit = null; }
        else if ((this._saved || []).some((p) => p.name !== pe.name && p.name.toLowerCase() === nw.toLowerCase())) { this._say(`There is already a preset called ${nw}`); this._sig = null; this._render(); return; }
        else {
          this._pedit = null;
          Promise.resolve(h.callService("kanexpro", "rename_preset", { name: pe.name, new_name: nw })).then(() => { this._say(`${pe.name} is now ${nw}`); this._loadSaved(); }, fail);
        }
      } else if (a === "pupd" && pe) {
        this._pedit = null;
        Promise.resolve(h.callService("kanexpro", "save_preset", { name: pe.name, same_displays: true })).then(() => { this._say(`Updated ${pe.name}`); this._loadSaved(); }, fail);
      }
      this._sig = null; this._render(); return;
    }
    if (["arm", "disarm", "group", "disp", "recall", "saving", "unsave", "save", "allown"].includes(a)) {
      e && e.stopPropagation && e.stopPropagation();
      const site = this._site;
      if (a === "arm") this._arm = this._arm === ds.v ? null : ds.v;
      else if (a === "disarm") this._arm = null;
      else if (a === "allown") this._allOwn = !this._allOwn;
      else if (a === "group") {
        const s = this._armed();
        if (!s) { this._say("Pick a source first"); }
        else {
          const r = ds.v === "*" ? site.video : (site.rooms.find((x) => "r:" + x.name === ds.v) || { displays: [] }).displays;
          this._route(r, s);
          return;
        }
      } else if (a === "disp") {
        const d = site.video[+ds.d], s = this._armed();
        if (!d) return;
        if (!s) { this._sheet = { kind: "open", d: d.i }; }
        else { this._route([d], s); return; }
      } else if (a === "recall") {
        Promise.resolve(h.callService("kanexpro", "recall_preset", { name: ds.v }, undefined, false, true)).then((r) => {
          const res = (r && r.response && r.response.displays) || {};
          const bad = Object.values(res).filter((x) => x.ok === false).length;
          this._say(bad ? `${ds.v}: ${bad} display${bad > 1 ? "s" : ""} did not switch` : `${ds.v}`);
        }, (err) => this._say((err && err.message) || "Did not recall"));
        this._say(ds.v);
      } else if (a === "saving") this._saving = 1;
      else if (a === "unsave") this._saving = 0;
      else if (a === "save") {
        const inp = this.shadowRoot.querySelector("#pname");
        const name = ((inp && inp.value) || "").trim();
        if (!name) { this._say("Give the preset a name"); return; }
        this._saving = 0;
        Promise.resolve(h.callService("kanexpro", "save_preset", { name })).then(() => { this._say(`Saved ${name}`); this._loadSaved(); }, (err) => this._say((err && err.message) || "Did not save"));
      }
      this._sig = null; this._render(); return;
    }
    super._act(ds, e, el);
  }
}

// ---- the KanexPro home page: the sidebar's KanexPro page, for the person who lives with it.
//   type: custom:kanexpro-home-card        (optional entry_id / area / title, theme: light|dark)
// Five tabs, room first: Rooms (tap a source, then a display, a room or every display; presets), Sources (each with
// what feeds it, the displays set to it, the ones not answering greyed apart), Displays (what each shows, big; its
// picture on/off apart; the screen and what the box reads back), Audio (an amplifier's outputs), Boxes (every box,
// grouped by its controller, each encoder and decoder with its own state; a controller with nothing paired says so).
// A source or display takes the name a person gave it; until then a source is named by the encoder that feeds it.
const HCSS = `
.hm .top{padding:14px 18px 10px}
.hm .top .t{font-size:20px}
.hm .top .m{font-size:14px;color:var(--ink2)}
.htabs{display:flex;gap:4px;margin:0 18px 6px;padding:4px;border-radius:14px;background:var(--card);border:1px solid var(--line);position:sticky;top:62px;z-index:3}
.htab{flex:1;border:1.5px solid transparent;background:none;border-radius:10px;padding:9px 4px;font-weight:650;font-size:14.5px;cursor:pointer;color:var(--ink2);white-space:nowrap;min-height:44px}
.htab.on{border-color:var(--or);color:var(--ink);background:var(--sel)}
.hl{padding:8px 18px 32px;max-width:1400px}
.hm .lab{font-size:13px;color:var(--ink2);margin:18px 0 10px}
.hm .lab:first-child{margin-top:8px}
.hm .rh{margin:20px 2px 10px}
.hm .rh b{font-size:17px}
.hm .rh span,.hint{font-size:14px;color:var(--mut)}
.hint{margin:-4px 2px 10px;line-height:1.4}
.fmh{display:flex;align-items:baseline;flex-wrap:wrap;gap:4px 10px;margin:16px 2px 8px;font-size:15px;color:var(--ink)}
.fmh:first-of-type{margin-top:6px}
.fmh b{font-weight:700}
.fmh span{font-size:13px;color:var(--mut)}
.dn .ft{font-size:12px;color:var(--mut);border:1px solid var(--line);border-radius:999px;padding:1px 7px;white-space:nowrap}
.qp{display:flex;flex-wrap:wrap;gap:6px;margin:8px 0 2px}
.qp .chip{min-width:0;max-width:100%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:13.5px;min-height:36px;padding:6px 12px}
.qpe .chip[disabled],.pts .chip[disabled]{opacity:.45;cursor:default}
.ptn{color:var(--mut);font-size:13px;line-height:1.35;margin:2px 0 0}.ptn.b{color:var(--bad,#c0392b)}
.qpe .chip .st{color:var(--or);margin-right:4px}
.hm .src,.hm .so{width:auto}
.hm .so .nm,.hm .dt .nm{font-size:15px}
.hm .so .sl{font-size:13.5px;color:var(--ink2)}
.hm .sg .so{width:168px}
.hm .so.dim{opacity:.5;cursor:default;filter:grayscale(.6)}
.hm .pic{color:#d4e2ea}
.hm .pic .pn{font-size:15px;font-weight:700}
.bign{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:2px;position:absolute;inset:0;padding:8px 10px;text-align:center}
.bign b{font-size:20px;font-weight:750;color:#fff;max-width:100%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.bign i{font-style:normal;font-size:13px;color:#a9c3d0;max-width:100%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.bign.none b{color:#a9c3d0;font-size:17px}
.hm .pic.dimp::after{content:"";position:absolute;inset:0;background:rgba(6,26,36,.45)}
.hm .pic .lv{font-size:12px;padding:3px 8px;top:8px;left:8px}
.hm .pic .lv.w{background:#a96f00}
.dg2{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:12px}
.dc{position:relative;border:1.5px solid var(--line);background:var(--card);border-radius:16px;overflow:hidden;min-width:0;display:flex;flex-direction:column}
.dc.can{border-color:var(--or);border-style:dashed}
.dc.on{border-color:var(--or);box-shadow:0 0 0 2px rgba(235,99,19,.18)}
.dc.no{opacity:.45}
.dc .pic{aspect-ratio:21/9}
.hm .so .pic.nop{aspect-ratio:auto;height:38px}
.hm .so .pic.nop.npw{height:auto;min-height:38px;flex-direction:column;align-items:stretch;justify-content:flex-end;padding-top:50px}
.hm .so .pic.nop.npw .pn{display:none}
.hm .so .pic.nop.npw .np{position:static;padding:0 8px 7px;font-size:12px;line-height:1.3;text-align:left;white-space:normal;overflow:visible;overflow-wrap:anywhere;opacity:.9}
.hm .so .sl{white-space:normal}
.hm .so{display:flex;flex-direction:column;justify-content:flex-start;align-items:stretch}
.card2.au2{max-width:820px}
.hrl>div:last-child{margin-top:20px}
.dc .tap{display:block;width:100%;border:0;padding:0;background:none;cursor:pointer;text-align:left}
.dc .tap:disabled{cursor:default}
.dc .go{position:absolute;right:10px;top:10px;z-index:2;background:var(--or);color:#fff;border-radius:8px;padding:3px 10px;font-size:13px;font-weight:750}
.dc .bd{padding:10px 14px 14px;display:grid;gap:8px}
.dc .dn{display:flex;align-items:center;gap:10px;min-width:0}
.dc .dn b{flex:1;min-width:0;font-size:16.5px;font-weight:750;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.dc .dn span{font-size:13.5px;color:var(--mut);white-space:nowrap}
.fx{display:grid;grid-template-columns:auto minmax(0,1fr);gap:4px 12px;font-size:14px;margin:0}
.fx dt{color:var(--mut)}
.fx dd{margin:0;font-weight:650;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.fx .w{color:var(--warn)}.fx .b{color:var(--bad)}.fx .ok{color:var(--ok)}
.seg{display:inline-flex;border:1px solid var(--line2);border-radius:11px;overflow:hidden;flex:none}
.seg button{border:0;background:var(--card);padding:8px 14px;font-weight:700;font-size:14px;cursor:pointer;min-height:40px;min-width:54px}
.seg button+button{border-left:1px solid var(--line2)}
.seg button.on{background:var(--or);color:#fff}
.seg button:disabled{opacity:.5;cursor:default}
.pw{display:flex;align-items:center;gap:10px;justify-content:space-between}
.pw .l{font-size:14px;color:var(--ink2);font-weight:650}
.rpw{margin:0 2px 12px}
.card2{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:14px 16px;margin:0 0 12px}
.card2 h3{margin:0 0 2px;font-size:17px;font-weight:750;display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.card2 h3 span{font-size:14px;font-weight:600;color:var(--mut)}
.card2 .sub{font-size:14px;color:var(--ink2);margin:0 0 10px}
.say{font-size:14.5px;line-height:1.45;color:var(--ink2);margin:6px 0 0}
.say.empty{padding:12px 14px;border:1.5px dashed var(--line2);border-radius:12px}
.bx{display:grid;grid-template-columns:38px minmax(0,1fr) auto;gap:4px 12px;align-items:center;padding:11px 0;border-top:1px solid var(--line)}
.bx .ic{width:38px;height:38px;border-radius:10px;display:flex;align-items:center;justify-content:center;font-size:12px;font-weight:800;background:var(--card2);color:var(--ink2);letter-spacing:.02em}
.bx .ic.dec{background:#1B4D70;color:#fff}.bx .ic.enc{background:#EB6313;color:#fff}
.bx b{display:block;font-size:15px;font-weight:700;overflow-wrap:anywhere}
.bx .d{display:block;font-size:13.5px;line-height:1.35;color:var(--mut);overflow-wrap:anywhere}
.bx .s{font-size:14px;font-weight:650;text-align:right;white-space:nowrap}
.bx .s.w{color:var(--warn)}.bx .s.b{color:var(--bad)}.bx .s.ok{color:var(--ok)}.bx .s.m{color:var(--mut)}
.bx.off b,.bx.off .d{opacity:.6}
.bx .note{grid-column:2/-1;font-size:13.5px;color:var(--warn);white-space:normal}
.bx.nx .note{color:var(--ink2)}.bx.nx .note.ok{color:var(--ok)}.bx.nx .note.w{color:var(--warn)}.bx.nx .note.b{color:var(--bad)}.bx.nx .note.m{color:var(--mut)}
.fd{border-left:3px solid var(--warn);padding:6px 10px;margin:8px 0;font-size:14px;line-height:1.4}.fd.crit{border-color:var(--bad)}.fd.advice{border-color:var(--line2)}
.fd b{display:block}.fd span{display:block;color:var(--ink2)}.fd .fx2{color:var(--mut)}
.card2 .og .d{font-weight:500;color:var(--mut)}.card2 .row{margin-top:10px}.say .bad{color:var(--bad)}
.prs{display:flex;flex-wrap:wrap;gap:8px}
.hm .chip{font-size:14.5px;min-height:40px;padding:8px 16px}
.hm .btn{font-size:14.5px;min-height:40px}
.hm .sv{margin:12px 0 0}
.hm .out{padding:12px 0}
.hm .out .nm{font-size:15.5px}
.hm .st{font-size:14px}
.hm .vol{font-size:14px;color:var(--ink2)}
.og{font-size:13px;font-weight:700;text-transform:uppercase;letter-spacing:.06em;color:var(--ink2);margin:14px 0 2px}
.offl{margin:16px 0 0}
.rg>summary{list-style:none;cursor:pointer}
.rg>summary::-webkit-details-marker{display:none}
.rg>summary b::before{content:"▾ ";color:var(--mut);font-size:14px}
.rg:not([open])>summary b::before{content:"▸ "}
.offl summary{cursor:pointer;font-size:14.5px;font-weight:650;color:var(--ink2);padding:6px 0;list-style:none}
.offl summary::-webkit-details-marker{display:none}
/* rename: a pencil on each tile, row and box; a small box to type the name in */
.ren{border:1px solid var(--line2);background:var(--card);color:var(--ink2);border-radius:10px;min-width:44px;min-height:44px;padding:0 10px;font-size:16px;line-height:1;cursor:pointer;flex:none;display:inline-flex;align-items:center;justify-content:center}
.bx{grid-template-columns:38px minmax(0,1fr) auto auto}
.card2 h3 .ren{margin-left:auto;font-size:15px}
.sow{position:relative;min-width:0;display:flex}
.sow .so{flex:1;min-width:0}
/* on a picture: 32 px to see, 44 px to tap, so it covers less of the picture */
.sow .ren{position:absolute;right:0;top:0;z-index:2;width:44px;height:44px;padding:0;border:6px solid transparent;border-radius:14px;background:rgba(255,255,255,.92);background-clip:padding-box;color:#0b2a39}
.rnd{position:fixed;inset:0;z-index:30;background:rgba(6,26,36,.5);display:flex;align-items:center;justify-content:center;padding:16px}
.rnb{background:var(--card);color:var(--ink);border-radius:16px;padding:16px 18px;width:100%;max-width:420px;box-sizing:border-box;box-shadow:0 10px 40px rgba(0,0,0,.3)}
.sheet .pic.big+.pw{margin:12px 0 0}
/* on a phone the box to type in stands at the top: in the middle, the keyboard lay over Save (app walk 12-23) */
@media (max-width:600px),(max-height:500px){.rnd{align-items:flex-start;padding-top:calc(16px + env(safe-area-inset-top,0px))}.rnb{max-height:100%;overflow:auto}}
.rnb h3{margin:0 0 4px;font-size:17px;font-weight:750}
.rnb .sub{font-size:14px;color:var(--ink2);margin:0 0 12px;line-height:1.4}
.rnb input{width:100%;box-sizing:border-box;font:inherit;font-size:16px;padding:10px 12px;border:1.5px solid var(--line2);border-radius:10px;background:var(--card);color:var(--ink);min-height:44px}
.rnb .rl{display:block;font-size:14px;font-weight:650;color:var(--ink2);margin:12px 0 4px}
.rnb select{width:100%;box-sizing:border-box;font:inherit;font-size:16px;padding:8px 10px;border:1.5px solid var(--line2);border-radius:10px;background:var(--card);color:var(--ink);min-height:44px}
.rnb #rnew{margin-top:8px}
.rnb .row{display:flex;gap:8px;flex-wrap:wrap;margin-top:12px}
.rnb .row .btn{min-height:42px;font-size:14.5px}
.rnb .row .sp{flex:1}
@container (min-width:900px){
  .htabs{justify-content:flex-start;margin:0 18px 8px;max-width:640px}
  .hrl>div:last-child{margin-top:0}
  .hrl{display:grid;grid-template-columns:minmax(0,1fr) minmax(320px,380px);gap:24px;align-items:start}
  .hm .sg{flex-wrap:wrap;overflow:visible}
  .hm .armed{margin:14px 0 0;border-radius:14px}
  .dg2{grid-template-columns:repeat(auto-fill,minmax(260px,340px))}
  .bxs{display:grid;grid-template-columns:repeat(auto-fill,minmax(420px,1fr));gap:0 16px;align-items:start}
}
@container (max-width:420px){
  .hm .top{padding:10px 12px 8px}
  .htabs{margin:0 10px 4px;top:56px;gap:2px;padding:3px}
  .htab{font-size:13.5px;padding:8px 2px}
  .hl{padding:6px 12px 28px}
  .hm .sg .so{width:150px}
  .dg2{grid-template-columns:1fr}
  .bx{grid-template-columns:34px minmax(0,1fr) auto;}
  .bx .ic{width:34px;height:34px}
  .bx .s{grid-column:2;text-align:left}
  .bx .ren{grid-column:3;grid-row:1}
  .dc.cmp{flex-direction:row;align-items:stretch}
  .dc.cmp .tap{width:124px;flex:none}
  .dc.cmp .pic{aspect-ratio:auto;height:100%;min-height:92px;border-radius:0}
  .dc.cmp .bign b{font-size:15px;white-space:normal;line-height:1.2}
  .dc.cmp .bign i{display:none}
  .dc.cmp .pic .lv{font-size:11px;padding:2px 6px;top:6px;left:6px}
  .dc.cmp .bd{padding:10px 12px;flex:1;min-width:0;gap:4px}
  .dc.cmp .dn b{font-size:15.5px}
  .dc.cmp .go{top:auto;bottom:8px;right:8px}
  .dg2{gap:8px}
}
`;

// an encoder or decoder entry's role by its model (an entry set up by hand may not say), else what it says
const kxRole = (e) => (/-ENC$/i.test(e.model || "") ? "enc" : /-DEC$/i.test(e.model || "") ? "dec" : e.role);
// a model in a person's words: AVO-IP265HDK-ENC -> 265HDK, AVO-IPSDV-4K -> SDV-4K, AVO-SDVLITE-DEC -> SDVLITE
const kxWord = (m) => String(m || "").replace(/^AVO-(IP(CTL-)?)?/i, "").replace(/-(ENC|DEC)$/i, "");
const kxNum = (name) => { const m = /(\d+)$/.exec(name || ""); return m ? +m[1] : null; };
// a box's name on its Boxes card: the one a person gave it, else its model (an entry title is the model and its address)
const kxBoxName = (b) => (b.title && b.title !== b.model && !/\d+\.\d+\.\d+\.\d+/.test(b.title) ? b.title : b.model);
// the AV-over-IP video formats in the page's order (1.4.20); a box's format is its controller's (panel.py)
const KX_FORMATS = ["H.265 1080p", "H.265 4K", "JPEG 2000", "SDVoE"];
function kxByFormat(items, boxOf) {
  const g = new Map();
  for (const x of items) { const f = (boxOf(x) || {}).format || null; if (!g.has(f)) g.set(f, []); g.get(f).push(x); }
  const rank = (f) => (f == null ? 99 : KX_FORMATS.includes(f) ? KX_FORMATS.indexOf(f) : 50);
  return [...g.keys()].sort((a, b) => rank(a) - rank(b) || kxSort(a || "", b || "")).map((fmt) => ({ fmt, items: g.get(fmt) }));
}
// a format's heading: its name, the controller(s) it is on, how many
function kxFmtHead(fmt, boxes, n, what) {
  const ms = [...new Set(boxes.map((b) => b.model))].sort(kxSort);
  return `<div class="fmh" data-fmt="${esc(fmt || "")}"><b>${esc(fmt || (what === "source" ? "Other sources" : "Other displays"))}</b><span>${esc(ms.join(", "))} · ${n} ${what}${n === 1 ? "" : "s"}</span></div>`;
}

class KanexProHome extends KanexProRouting {
  getCardSize() { return 12; }
  _loadAll() { super._loadAll(); this._loadPicks(); }
  // quick picks (parity R5a): up to 4 sources per display, kept by Home Assistant (websocket kanexpro/picks)
  _loadPicks() {
    if (!this._hass || !this._hass.callWS) return;
    Promise.resolve(this._hass.callWS({ type: "kanexpro/picks" })).then((r) => { this._picks = (r && r.picks) || {}; this._redraw(true); }, () => {});
  }
  _picksOf(d) { const ch = this._choices(d); return ((this._picks || {})[d.zone] || []).filter((x) => ch.includes(x)); }
  // a display's quick picks as chips on its card: one tap routes (kanexpro.route, read back like any route)
  _qpicks(d, st) {
    const ps = this._picksOf(d);
    if (!ps.length || st.na || this._armed()) return "";
    return `<div class="qp" role="group" aria-label="${esc(d.name)} quick picks">` + ps.map((x) => {
      const on = st.cur === x;   // what the box routes to it, screen or not
      return `<button class="chip${on ? " on" : ""}" data-act="qpick" data-d="${d.i}" data-v="${esc(x)}" aria-pressed="${on}">${esc(this._lab(d, x))}</button>`;
    }).join("") + `</div>`;
  }
  // in a display's sheet: star up to 4 of its sources as its quick picks
  _qpEdit(d) {
    const ch = this._choices(d);
    if (!d.zone || ch.length < 2) return "";
    const ps = this._picksOf(d), full = ps.length >= 4;
    let o = `<div class="lab">Quick picks on its card · ${ps.length} of 4</div><div class="qp qpe" role="group" aria-label="${esc(d.name)} quick picks">`;
    for (const x of ch) {
      const on = ps.includes(x);
      o += `<button class="chip${on ? " on" : ""}" data-act="qpedit" data-d="${d.i}" data-v="${esc(x)}" aria-pressed="${on}"${!on && full ? " disabled" : ""}><span class="st">${on ? "★" : "☆"}</span>${esc(this._lab(d, x))}</button>`;
    }
    return o + `</div>`;
  }
  // in a display's sheet: its sound and its keyboard and mouse from another source, apart from the picture (parity R6,
  // R7; kanexpro.route signals [audio] / [usb]). The box reads neither back, so the page says what it last sent here.
  _partsEdit(d) {
    const ps = (d.parts || []).filter((x) => PART_WORDS[x]), ch = this._choices(d);
    if (!d.zone || !ps.length || ch.length < 2 || this._dec(d).na) return "";
    let o = "";
    for (const sig of ps) {
      const [lab, short] = PART_WORDS[sig], sent = (this._partSent || {})[d.zone + "|" + sig];
      const said = !sent ? `Not sent from this page yet · the box does not say which it uses`
        : sent.ok === false ? `${this._lab(d, sent.v)} did not go: ${sent.err || "the box refused"}`
        : sent.busy ? `Sending ${this._lab(d, sent.v)}…`
        : `Sent ${this._lab(d, sent.v)} at ${sent.at} · the box does not say which it uses`;
      o += `<div class="lab">${esc(lab)}</div><div class="ptn${sent && sent.ok === false ? " b" : ""}">${esc(said)}</div>`;
      o += `<div class="qp pts" role="group" aria-label="${esc(d.name)} ${esc(short)}">`;
      for (const x of ch) {
        const on = !!sent && !sent.busy && sent.ok !== false && sent.v === x;
        o += `<button class="chip${on ? " on" : ""}" data-act="part" data-d="${d.i}" data-sig="${sig}" data-v="${esc(x)}" aria-pressed="${on}"${sent && sent.busy ? " disabled" : ""}>${esc(this._lab(d, x))}</button>`;
      }
      o += `</div>`;
    }
    return o;
  }
  _sheetHTML() {
    if (this._sheet && this._sheet.kind === "big") return this._bigHTML(this._sheet);
    const o = super._sheetHTML(), sh = this._sheet;
    if (!o || !sh || sh.kind !== "open") return o;
    const d = this._site.video[sh.d];
    return d ? o.slice(0, -12) + this._qpEdit(d) + this._partsEdit(d) + o.slice(-12) : o;
  }
  _sigOf(h) { return [super._sigOf(h), JSON.stringify(this._picks || {}), JSON.stringify(this._partSent || {}), this._htab || "", (h.config && h.config.location_name) || "", this._ren ? JSON.stringify(this._ren) : "", this._htab === "network" ? `${this._patAt || ""}|${this._patErr || ""}` : ""].join("^"); }

  // a display whose controller reads no screen on its output is "off" to Home Assistant: say which it is
  _dec(d) {
    const st = super._dec(d);
    const sc = this._s(d.screen);
    st.screen = sc && !dead(sc) && sc.state !== "unknown" ? sc.state === "on" : null;
    st.noscreen = !st.na && st.off && st.screen === false;
    if (st.noscreen) { st.line = "No screen connected"; st.lc = "w"; }
    return st;
  }

  // every controller with the encoders and decoders it lists, each with its Home Assistant entry if it has one
  _system() {
    const all = this._all || [], site = this._site, kids = {};
    for (const b of all) if (b.parent) (kids[b.parent] = kids[b.parent] || []).push(b);
    const ctls = [], other = [];
    for (const b of site.tops) {
      if (b.kind !== "controller") { other.push(b); continue; }
      const ks = kids[b.entry_id] || [];
      const entry = (role, n) => ks.find((k) => kxRole(k) === role && k.number === n) || null;
      const encs = (b.sources || []).filter((s) => s.state).map((s) => ({ role: "enc", n: kxNum(s.name), s, k: entry("enc", kxNum(s.name)) }));
      const decs = (b.displays || []).filter((d) => d.n != null).map((d) => ({ role: "dec", n: d.n, d: site.video.find((v) => v.box === b && v.zone === d.zone) || { ...d, srcBy: {} }, k: entry("dec", d.n) }));
      const rows = encs.concat(decs);
      const extra = ks.filter((k) => !rows.some((r) => r.k === k));
      const c = this._s((b.box || {}).count);
      const count = c && !dead(c) && !isNaN(+c.state) ? +c.state : null;
      // sources but no decoder at all: nothing they could be shown on (1.4.19: B21's AVO-IPSDV-4K, an encoder with no decoder)
      const noDisplay = encs.length > 0 && !decs.length && !extra.some((k) => kxRole(k) === "dec");
      ctls.push({ b, rows, extra, count, noDisplay, empty: !rows.length && !extra.length && !count });
    }
    // a controller with something paired first, one with nothing last
    ctls.sort((x, y) => (x.empty - y.empty) || kxSort(x.b.model, y.b.model));
    return { ctls, other };
  }

  // a source's name: a person's, else the encoder that feeds it (265HD encoder), else Source N
  _name(s, sys) {
    if (s.label && !/^Source \d+$/.test(s.label)) return s.label;
    const c = sys.ctls.find((x) => x.b === s.box);
    const r = c && c.rows.find((x) => x.role === "enc" && x.s && x.s.name === s.name);
    if (r && r.k) return `${kxWord(r.k.model)} encoder`;
    return s.label || s.name;
  }
  _feeds(s, sys) {
    const c = sys.ctls.find((x) => x.b === s.box);
    const r = c && c.rows.find((x) => x.role === "enc" && x.s && x.s.name === s.name);
    if (r && r.k) return `${r.k.model} · input ${r.n}`;
    // an encoder on its own address: its own picture (its name is its entry's, model + address: no input number in it)
    if (s.live && s.box.kind === "avoip") return `${s.box.model} · its own picture`;
    return `Input ${kxNum(s.name) || ""} on ${kxWord(s.box.model)}`;
  }
  // sources or displays under one heading per video format (1.4.20); no heading when none has a format
  _fmtGroups(items, boxOf, draw, what) {
    const gs = kxByFormat(items, boxOf);
    if (gs.length === 1 && !gs[0].fmt) return draw(gs[0].items);
    return gs.map((g) => kxFmtHead(g.fmt, g.items.map(boxOf), g.items.length, what) + draw(g.items)).join("");
  }
  _setTo(s) { return this._site.video.filter((d) => d.box === s.box && this._dec(d).cur === s.name); }
  _online(s) { const w = this._srcState(s)[2]; return w !== "Offline"; }

  // a source's picture, big: the whole frame (not cropped), a new one about every second while open, one at a time, the
  // frame on screen kept until the next has loaded (_frames); a source gone or without a picture since: no sheet
  _bigHTML(sh) {
    const s = this._site && this._site.srcs.find((x) => this._srcKey(x) === sh.v);
    const url = s && this._online(s) ? this._picUrl(s) : "";
    if (!url) return "";
    const [b, bc, w] = this._srcState(s), set = this._setTo(s), np = this._noPic(s);
    const sub = [s.where, s.feeds, set.length ? `On ${set.map((d) => d.name).join(", ")}` : w].filter(Boolean).join(" · ");
    return `<div class="sheet" data-act="close"><div class="in zin" data-act="stay"><div class="grab"></div>`
      + `<div class="sh"><div class="grow"><b>${esc(s.show)}</b><span>${esc(sub)}</span></div><button class="btn" data-act="close">Done</button></div>`
      + `<div class="pic zoom">${this._img(url, s, true)}${np || (b ? `<span class="lv ${bc}">${esc(b)}</span>` : "")}</div>`
      + `<div class="zsay">${np ? "The picture shows here by itself when it comes." : "A new picture about every second while this is open."}</div></div></div>`;
  }

  // a display's sheet says what its tile says: one with no screen connected is not "Off" (its controller still sends the
  // picture), and a box that never reports its picture on/off gets On | Off with those words, not "Turn on" (app walk 12-23)
  _sheetPic(d, st) { return st.noscreen && st.src ? this._picBig(d, st).replace('<div class="pic', '<div class="pic big') : super._sheetPic(d, st); }
  _sheetPower(d, st) {
    const pw = this._s(d.power);
    return pw && pw.attributes && pw.attributes.assumed_state ? this._power(d, st) : "";
  }

  _picBig(d, st) {
    const s = st.src;
    const url = s && (!st.off || this._picOff(st)) ? this._picUrl(s) : "";
    let badge = "", bc = "";
    if (st.na) { badge = "NOT ANSWERING"; bc = "w"; }
    else if (st.noscreen) { badge = "NO SCREEN"; bc = "w"; }
    else if (st.off) { badge = "OFF"; }
    else if (s && this._srcState(s)[0] === "LIVE") { badge = "LIVE"; bc = "red"; }
    const np = s && (!st.off || this._picOff(st)) ? this._noPic(s) : "";
    const inner = np ? (url ? this._img(url, s) : "") + np
      : url ? this._img(url, s)
      : st.none ? `<span class="bign none"><b>Nothing on</b><i>Tap to pick a source</i></span>`
      : `<span class="bign"><b>${esc(s ? s.show : st.cur)}</b><i>${esc(s ? s.feeds || "" : "")}</i>${s && s.nopic ? `<i class="np">${esc(s.nopic)}</i>` : ""}</span>`;
    return `<div class="pic${st.off || st.na ? " dimp" : ""}">${inner}${badge ? `<span class="lv ${bc}">${badge}</span>` : ""}</div>`;
  }

  _when(id) {
    const st = this._s(id);
    if (!st || !st.last_updated) return "";
    try { return new Date(st.last_updated).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" }); } catch { return ""; }
  }

  // a display: what it shows, big; its name and room; in full: picture on/off, the screen, what the box reads back
  _dcard(d, full) {
    const st = this._dec(d), arm = this._armed(), busy = (this._busy || {})[d.zone], said = (this._said || {})[d.zone];
    const can = arm && this._can(d, arm), on = arm && d.box === arm.box && st.cur === arm.name;   // the same box: another controller's "Encoder 1" is another source (1.4.20)
    const cls = arm ? (on ? " on" : can ? " can" : " no") : "";
    let o = `<div class="dc${cls}${full ? "" : " cmp"}">${on ? `<span class="go">✓ Showing</span>` : can ? `<span class="go">Show here</span>` : ""}`;
    o += `<button class="tap" data-act="disp" data-d="${d.i}"${arm && !can && !on ? " disabled" : ""} aria-label="${esc(d.name)}">${this._picBig(d, st)}</button>`;
    o += `<div class="bd"><div class="dn"><b>${esc(d.name)}</b>${d.area ? `<span>${esc(d.area)}</span>` : ""}${!full && d.box.format ? `<span class="ft">${esc(d.box.format)}</span>` : ""}${this._renDisp(d)}</div>`;
    let now, nc = "";
    if (busy) now = `Switching to ${this._lab(d, busy)}…`;
    else if (said) { now = said; nc = "b"; }
    else if (st.na) { now = "Not answering"; nc = "b"; }
    else if (st.none) { now = "Nothing"; nc = ""; }
    // a source with no signal is said in words, not painted as an error (an idle matrix input is normal)
    else { const ss = st.src ? this._srcState(st.src)[2] : ""; now = this._lab(d, st.cur) + (ss === "No signal" ? " · no signal" : ss === "Offline" ? " · not answering" : ""); nc = ss === "Offline" ? "b" : ""; }
    o += `<dl class="fx"><dt>Showing</dt><dd class="${nc}">${esc(now)}</dd>`;
    if (st.screen != null) o += `<dt>Screen</dt><dd class="${st.screen ? "ok" : "w"}">${st.screen ? "Connected" : "Not connected"}</dd>`;
    if (full) {
      const t = this._when(d.source);
      if (t && !st.na) o += `<dt>Box says</dt><dd>${esc(st.none ? "Nothing" : this._lab(d, st.cur))} · ${esc(t)}</dd>`;
    }
    o += `</dl>`;
    o += this._qpicks(d, st);
    if (full) o += this._power(d, st);
    return o + `</div></div>`;
  }

  // a room's screens on / off in one tap (parity R3): each display's own screen power where it has one (CEC, through
  // kanexpro.screen_power), else its picture (the decoder's Picture on, or the zone's power); displays not answering are
  // left out. The box reads no screen state back, so neither half is lit.
  _roomPw(r) {
    const ds = this._roomPwOf(r);
    if (!ds.length) return "";
    const scr = ds.filter((x) => x.how === "tv").length, l = scr === ds.length ? "Screens" : scr ? "Screens and pictures" : "Pictures";
    const k = esc("r:" + r.name);
    return `<div class="pw rpw"><span class="l">${l} in ${esc(r.name)}</span><span class="seg" role="group" aria-label="${esc(r.name)} ${l.toLowerCase()}">`
      + `<button data-act="roompw" data-v="${k}" data-on="1">On</button><button data-act="roompw" data-v="${k}" data-on="0">Off</button></span></div>`;
  }

  _roomPwOf(r) {
    const out = [];
    for (const d of r.displays) {
      if (this._dec(d).na) continue;
      const zone = this._s(d.zone);
      if ((d.tv && this._s(d.tv)) || (d.tv_on && d.tv_off && this._s(d.tv_on) && this._s(d.tv_off))) out.push({ d, how: "tv" });
      else if (d.power && this._s(d.power) && !dead(this._s(d.power))) out.push({ d, how: "pic" });
      else if (zone && (zone.attributes.supported_features & 384) === 384) out.push({ d, how: "zone" });
    }
    return out;
  }

  // the display's picture on/off, apart from its source: On | Off, neither lit while the box has not said
  _power(d, st) {
    const pw = this._s(d.power), zone = this._s(d.zone);
    if (pw && !st.na) {
      const v = dead(pw) ? null : pw.state === "on" ? true : pw.state === "off" ? false : null;
      // an assumed switch (the 265HD's "Picture on") is one the box never reports: "not read yet" promised a reading that
      // never comes (app walk 12-15), so say so, and once set here say the lit button is what was sent, not what it reads
      const blind = !!(pw.attributes && pw.attributes.assumed_state);
      const why = v == null ? (blind ? " · the box does not report it" : " · not read yet") : blind ? " · as last set here" : "";
      return `<div class="pw"><span class="l">Picture${why}</span><span class="seg" role="group" aria-label="${esc(d.name)} picture">`
        + `<button class="${v === true ? "on" : ""}" data-act="pset" data-e="${esc(d.power)}" data-on="1" data-n="${esc(d.name)} picture on" aria-pressed="${v === true}">On</button>`
        + `<button class="${v === false ? "on" : ""}" data-act="pset" data-e="${esc(d.power)}" data-on="0" data-n="${esc(d.name)} picture off" aria-pressed="${v === false}">Off</button></span></div>`;
    }
    if (zone && !st.na && (zone.attributes.supported_features & 128)) {
      return `<div class="pw"><span class="l">Power</span><span class="seg" role="group"><button class="${st.off ? "" : "on"}" data-act="power" data-e="${esc(d.zone)}" data-on="1" data-n="${esc(d.name)} on">On</button><button class="${st.off ? "on" : ""}" data-act="power" data-e="${esc(d.zone)}" data-on="0" data-n="${esc(d.name)} off">Off</button></span></div>`;
    }
    return "";
  }

  _srcCard(s, act) {
    const [, , w] = this._srcState(s), k = this._srcKey(s), on = act === "arm" && k === this._arm, dim = !this._online(s);
    const set = this._setTo(s);
    const seen = dim && s.live && !s.state ? npSeen(this._s(s.preview)) : "";
    const sl = dim ? "Not answering" + (seen ? `. Last seen ${seen}.` : "") : set.length ? `On ${set.map((d) => d.name).join(", ")}` : w;
    // no picture linked: a slim strip with its state, not a dark box repeating the name below it
    // with why it has none (s.nopic): those words get their own line under the badge and the pencil (1.4.4)
    const pic = this._picUrl(s) || this._noPic(s) ? this._pic(s, "", on ? "PICKED" : null) : this._pic(s, s.nopic ? "nop npw" : "nop", on ? "PICKED" : null, " ");
    // on the Sources tab (no act) a source with a picture opens it big when tapped (_bigHTML)
    const a = act || (this._picUrl(s) && !dim ? "big" : "");
    return `<button class="so${on ? " on" : ""}${dim ? " dim" : ""}" ${a && !dim ? `data-act="${a}" data-v="${esc(k)}"${a === "big" ? ` aria-label="${esc(s.show)}: see the picture bigger"` : ""}` : "disabled"}>${pic}<span class="nm">${esc(s.show)}</span><span class="sl">${esc(s.feeds).replace(/(input) (?=\d)/gi, "$1&nbsp;")}</span><span class="sl">${esc(sl)}</span></button>`;
  }

  _presets(site, sys, every) {
    // saved ones, and a box's own only on a controller with displays (a box with nothing paired has nothing saved)
    const saved = (this._saved || []).slice().sort((a, b) => kxSort(a.name, b.name));
    const own = [];
    for (const b of site.groups) if ((b.displays || []).length) for (const p of b.presets || []) own.push({ b, p });
    let o = `<div class="card2"><h3>Presets</h3><div class="sub">Put every display back the way you saved it.</div>`;
    if (saved.length || own.length) {
      o += saved.length ? "" : `<div class="say empty">No presets saved yet. Set the displays the way you like, then save it here.</div>`;
      o += `<div class="prs">${saved.map((p) => `<button class="chip" data-act="recall" data-v="${esc(p.name)}">${esc(p.name)}<span class="x" data-act="pedit" data-v="${esc(p.name)}" aria-label="Change ${esc(p.name)}" title="Rename, update or delete">⋯</span></button>`).join("")}`;
      o += `</div>` + this._peditHTML();
      if (own.length) {
        // a box's own preset slots: the boxes cannot say which ones hold anything, so they are kept apart, folded
        const byBox = {};
        for (const x of own) (byBox[x.b.entry_id || x.b.title] = byBox[x.b.entry_id || x.b.title] || { b: x.b, ps: [] }).ps.push(x.p);
        o += `<details class="offl"><summary>▸ Presets stored on the boxes (${own.length})</summary><div class="say">The boxes do not say which of these hold anything; one that is empty does nothing.</div>`;
        for (const { b, ps } of Object.values(byBox)) o += `<div class="og">${esc(b.area ? b.area + " · " + kxWord(b.model) : kxWord(b.model))}</div><div class="prs">${ps.map((p) => `<button class="chip" data-act="press" data-e="${esc(p.button)}" data-n="${esc(p.name)}"${dead(this._s(p.button)) ? " disabled" : ""}>${esc(p.name)}</button>`).join("")}</div>`;
        o += `</details>`;
      }
    } else o += `<div class="say empty">No presets saved yet. Set the displays the way you like, then save it here.</div>`;
    o += this._saving
      ? `<div class="sv"><input data-act="noop" id="pname" maxlength="40" placeholder="Name, e.g. Game night" aria-label="Preset name"><button class="btn p" data-act="save">Save</button><button class="btn" data-act="unsave">Cancel</button></div>`
      : (every.length ? `<div class="sv"><button class="btn p" data-act="saving">Save current as…</button></div>` : "");
    const walls = [];
    for (const b of site.groups) if ((b.displays || []).length) for (const w of b.walls || []) walls.push(w);
    for (const w of walls) {
      const st = this._s(w.control);
      const now = dead(st) ? "" : st.entity_id.startsWith("number.") ? `Preset ${st.state}` : st.state;
      const opts = st && st.entity_id.startsWith("select.") ? st.attributes.options || [] : [];
      if (!opts.length) continue;
      o += `<div class="og">${esc(w.name)}</div><div class="prs">${opts.map((x) => `<button class="chip${x === now ? " on" : ""}" data-act="option" data-e="${esc(w.control)}" data-v="${esc(x)}" data-n="${esc(w.name + ": " + x)}">${esc(x)}</button>`).join("")}</div>`;
    }
    return o + `</div>`;
  }

  _boxRow(r, b) {
    // an encoder or decoder the controller lists: its number, its entry, and its own state
    const k = r.k, role = r.role;
    let s = "", sc = "", d = "", note = "";
    if (role === "enc") {
      const w = this._srcState(r.s)[2];
      s = w === "Live" ? "Live, picture in" : w; sc = w === "Live" ? "ok" : w === "Offline" ? "b" : w === "No signal" ? "w" : "m";
      d = `Encoder ${r.n} on ${kxWord(b.model)}`;
    } else {
      const st = this._dec(r.d);
      s = st.na ? "Not answering" : st.noscreen ? "No screen" : st.off ? "Off" : st.none ? "Nothing on" : `Showing ${this._lab(r.d, st.cur)}`;
      sc = st.na ? "b" : st.noscreen ? "w" : st.none || st.off ? "m" : "ok";
      d = `Decoder ${r.n} on ${kxWord(b.model)}`;
    }
    if (!k) note = `Paired on the controller, not set up in Home Assistant yet.`;
    else if (!k.online) { s = "Not answering"; sc = "b"; }
    const named = role === "enc" && r.s.label && !/^Source \d+$/.test(r.s.label) ? r.s.label : null;
    const title = named || (k ? (role === "enc" ? `${kxWord(k.model)} encoder` : r.d.name) : role === "enc" ? `Encoder ${r.n}` : r.d.name);
    const ren = this._renBtn(role === "enc" ? "source" : "display", b.entry_id, r.n, role === "enc" ? (named || title) : r.d.name, b.own_names || (k && k.own_names));
    return `<div class="bx${sc === "b" ? " off" : ""}"><span class="ic ${role}">${role === "enc" ? "IN" : "OUT"}</span><span style="min-width:0"><b>${esc(title)}</b><span class="d">${esc(k ? k.model + " · " : "")}${esc(d)}</span></span><span class="s ${sc}">${esc(s)}</span>${ren}${note ? `<span class="note">${esc(note)}</span>` : ""}</div>`;
  }

  _render() {
    const h = this._hass;
    if (!h || !this._all) return;
    if (!this.shadowRoot) this.attachShadow({ mode: "open" });
    const sig = this._sigOf(h);
    if (sig === this._sig) return;
    this._sig = sig;
    const cx = this._prep();
    const tabs = this._tabs(cx);
    const tab = cx.tab = this._htab && tabs.some(([k]) => k === this._htab) ? this._htab : (tabs[0] || [""])[0];
    let o = `<style>${RCSS}${GCSS}${HCSS}${this._css()}</style><div class="rv hm${this._dark() ? " dark" : ""}${this._pageCls()}">`;
    o += this._head(cx);
    if (tabs.length > this._minTabs()) o += `<div class="htabs" role="tablist">${tabs.map(([k, l]) => `<button class="htab${k === tab ? " on" : ""}" role="tab" aria-selected="${k === tab}" data-act="htab" data-v="${k}">${l}</button>`).join("")}</div>`;
    o += `<div class="hl">` + this._body(tab, cx);
    o += `</div>`;
    o += this._sheetHTML();
    o += this._renHTML();
    if (this._toast) o += `<div class="toast">${esc(this._toast)}</div>`;
    o += `</div>`;
    const rn = this.shadowRoot.querySelector("#rname");
    if (rn && this._ren && !this._ren.busy) this._ren.typed = rn.value;
    const rnw = this.shadowRoot.querySelector("#rnew");
    if (rnw && this._ren && !this._ren.busy) this._ren.newRoom = rnw.value;
    const name = this.shadowRoot.querySelector("#pname");
    const typed = name ? name.value : "";
    const keep = this.shadowRoot.querySelector(".sheet .in");
    const top = keep ? keep.scrollTop : 0;
    kxDraw(this, o);
    this._after(tab, cx);
    if (this._wireImgs) this._wireImgs();
    if (tab === "network") this._patEmbed();
    const nin = this.shadowRoot.querySelector(".sheet .in");
    if (nin && top) nin.scrollTop = top;
    const n2 = this.shadowRoot.querySelector("#pname");
    if (n2) { n2.value = typed; if (this._saving === 1) { this._saving = 2; n2.focus(); } }
    const r2 = this.shadowRoot.querySelector("#rname");
    if (r2 && this._ren) { r2.value = this._ren.typed; if (!this._ren.focused) { this._ren.focused = true; r2.focus(); r2.select(); } }
    const rr = this.shadowRoot.querySelector("#rroom");
    if (rr && this._ren) rr.addEventListener("change", () => { const r = this._ren; if (!r) return; r.pick = rr.value; if (r.pick === "#new") r.focusNew = true; this._sig = null; this._render(); });
    const rw = this.shadowRoot.querySelector("#rnew");
    if (rw && this._ren) {
      rw.value = this._ren.newRoom || "";
      if (this._ren.focusNew) { this._ren.focusNew = false; rw.focus(); }
      rw.addEventListener("keydown", (e) => { if (e.key === "Enter") this._act({ act: "rensave" }, e, rw); else if (e.key === "Escape") this._act({ act: "rencancel" }, e, rw); });
    }
    this.shadowRoot.querySelectorAll("[data-act]").forEach((el) => {
      if (el.id === "rname") { el.addEventListener("keydown", (e) => { if (e.key === "Enter") this._act({ act: "rensave" }, e, el); else if (e.key === "Escape") this._act({ act: "rencancel" }, e, el); }); return; }
      if (el.id === "pnew") { this._peditWire(el); return; }
      if (el.tagName === "INPUT" && el.type !== "range") { el.addEventListener("keydown", (e) => { if (e.key === "Enter") this._act({ act: "save" }, e, el); }); return; }
      el.addEventListener(el.tagName === "INPUT" ? "change" : "click", (e) => this._act(el.dataset, e, el));
      if (el.tagName === "INPUT") el.addEventListener("input", () => { const v = el.nextElementSibling; if (v) v.textContent = el.value; el.style.setProperty("--p", ((el.value - el.min) / ((el.max - el.min) || 1)) * 100 + "%"); });
    });
    if (kxWalk()) kxCover(this.shadowRoot, kxNames(h, this._all, this._saved));
  }


  // an amplifier's own controls: the whole amplifier, each output by kind, its presets
  _audioBox(b, bi) {
    const bx = b.box || {};
    let o = "";
        const row = [];
        if (bx.volume && this._s(bx.volume)) row.push(this._slider(bx.volume, "Whole amplifier volume"));
        if (bx.mute && this._s(bx.mute)) row.push(this._mute(bx.mute));
        if (row.length) o += `<div class="og">Whole amplifier</div><div class="ctl">${row.join("")}</div>`;
        if (bx.on || bx.standby) o += `<div class="pw" style="margin:12px 0 4px"><span class="l">Power · the amplifier does not report it</span><span class="seg">${bx.on ? `<button data-act="press" data-e="${esc(bx.on)}" data-n="${esc(b.model)} on">On</button>` : ""}${bx.standby ? `<button data-act="press" data-e="${esc(bx.standby)}" data-n="${esc(b.model)} to standby">Standby</button>` : ""}</span></div>`;
        const kinds = {};
        (b.displays || []).forEach((d, j) => { const g = d.name.replace(/\s*\d+$/, "") || "Outputs"; (kinds[g] = kinds[g] || []).push({ d, j }); });
        for (const g of Object.keys(kinds).sort((x, y) => (x.startsWith("Speaker") ? -1 : y.startsWith("Speaker") ? 1 : kxSort(x, y)))) {
          o += `<div class="og">${esc(g)}s</div>`;
          for (const { d, j } of kinds[g].sort((x, y) => kxSort(x.d.name, y.d.name))) {
            const sel = this._s(d.source), zone = this._s(d.zone), off = zone && zone.state === "off";
            o += `<div class="out"><div style="min-width:0"><div class="nm">${esc(d.name)}</div><div class="st ${off ? "m" : ""}"><span class="dot${off ? " off" : ""}"></span><span>${off ? "Off" : sel && !dead(sel) ? `From ${esc(sel.state)}` : "On"}</span></div></div>`;
            if (d.source && sel && !dead(sel)) o += `<button class="pick" data-act="apick" data-b="${bi}" data-d="${j}"><span class="v">${esc(sel.state)}</span><span class="c">▾</span></button>`;
            const c = [];
            if (d.mute && this._s(d.mute)) c.push(this._mute(d.mute));
            if (d.volume && this._s(d.volume)) c.push(this._slider(d.volume, d.name + " volume"));
            if (c.length) o += `<div class="ctl">${c.join("")}</div>`;
            o += `</div>`;
          }
        }
        if ((b.presets || []).length) o += `<div class="og">Presets</div><div class="prs">${b.presets.map((p) => `<button class="chip" data-act="press" data-e="${esc(p.button)}" data-n="${esc(p.name)}">${esc(p.name)}</button>`).join("")}</div>`;
    return o;
  }

  // a box set up in Home Assistant that it could not start: named, with why, on Boxes
  _downCards(downs) {
    return (downs || []).map((x) => `<div class="card2 dwn"><h3><span class="dot b"></span>${esc(x.model)}<span>${esc(x.host || "")}</span></h3><div class="sub">${x.state === "error" ? "Not started: Home Assistant could not set it up (see Settings › Devices &amp; services)" : "Not answering · Home Assistant keeps trying to reach it"}</div></div>`).join("");
  }
  _css() { return ""; }
  _picOff() { return false; }   // a display that is off shows no picture (the AVOIP page: one with no screen keeps its routed picture, dimmed)
  _pageCls() { return ""; }
  _minTabs() { return 0; }
  _after() {}
  // the boxes set up but not loaded (not answering since Home Assistant started): this page's own
  _downs() { const c = this._config || {}; return c.entry_id || c.area ? [] : _down; }

  // the site as this page draws it: rooms, every controller with its boxes, names, and how many boxes answer
  _prep() {
    const h = this._hass;
    const site = this._site = kxSite(this._all, h, this._config);
    // rooms: a display's own area, else its box's; the ones in none last, under "Not in a room yet"
    const rm = {};
    // (displays in no room: one group per box, so a 16-output matrix folds on its own)
    const multi = new Set(site.video.filter((d) => !(d.area || d.box.area)).map((d) => d.box)).size > 1;
    for (const d of site.video) { const a = d.area || d.box.area || ""; const k = a || (multi ? "\u0000" + (d.box.title || "") : ""); (rm[k] = rm[k] || []).push(d); d.room = a || "Not in a room yet"; }
    site.rooms = Object.keys(rm).sort((x, y) => (x.startsWith("\u0000") || !x) - (y.startsWith("\u0000") || !y) || kxSort(x, y)).map((k) => {
      const real = !!k && !k.startsWith("\u0000"), b = rm[k][0].box;
      return { name: real ? k : "Not in a room yet", sub: real || !multi ? "" : kxWord(b.model), real, displays: rm[k].sort((p, q) => kxSort(p.name, q.name)) };
    });
    const sys = this._system();
    // names: a person's, else the encoder that feeds it; every source a display can take
    for (const b of site.tops) if (b.kind !== "audio") for (const s of b.sources || []) {
      if (!site.srcs.some((x) => x.box === b && x.name === s.name) && (b.kind !== "controller" || s.state)) site.srcs.push({ ...s, show: s.label || s.name, box: b, where: "" });
    }
    for (const d of site.video) for (const s of Object.values(d.srcBy)) { s.show = this._name(s, sys); s.feeds = this._feeds(s, sys); }
    for (const s of site.srcs) { s.show = this._name(s, sys); s.feeds = this._feeds(s, sys); }
    // two boxes' sources with one name (each matrix's Input 1): each name says its box (its room, else its model)
    const seen = {};
    for (const s of site.srcs) seen[s.show] = (seen[s.show] || 0) + 1;
    const boxOf = (b) => b.area || kxWord(b.model);
    for (const s of site.srcs) if (seen[s.show] > 1) s.show = `${s.show} · ${boxOf(s.box)}`;
    for (const d of site.video) for (const s of Object.values(d.srcBy)) if (seen[s.show] > 1) s.show = `${s.show} · ${boxOf(s.box)}`;
    site.srcs.sort((a, b) => kxSort(a.show, b.show));
    site.video.forEach((d, i) => { d.i = i; });
    const arm = this._armed();
    if (this._arm && !arm) this._arm = null;
    // every box: controllers, the encoders and decoders each lists, the other boxes
    let boxes = 0, up = 0;
    for (const c of sys.ctls) {
      boxes++; if (c.b.online) up++;
      for (const r of c.rows) { boxes++; const ok = r.k ? r.k.online && (r.role !== "enc" || this._online(r.s)) : r.role === "enc" ? this._online(r.s) : !this._dec(r.d).na; if (ok) up++; }
      for (const k of c.extra) { boxes++; if (k.online) up++; }
    }
    for (const b of sys.other) { boxes++; if (b.online) up++; }
    // a box Home Assistant could not start (not answering: it keeps retrying) has no entities: counted here, or the
    // header says "all answering" without it (1.4.24: the AVO-IPCTL-SDV at Home)
    const downs = this._downs();
    boxes += downs.length;
    const every = site.video.filter((d) => d.source);
    return { site, sys, every, arm, boxes, up, downs };
  }

  _tabs(cx) {
    const site = cx.site;
    const has = { rooms: !!site.video.length, sources: !!site.srcs.length, displays: !!site.video.length, audio: !!site.audio.length, boxes: true, network: true };
    return [["rooms", "Rooms"], ["sources", "Sources"], ["displays", "Displays"], ["audio", "Audio"], ["boxes", "Boxes"], ["network", "Network"]].filter(([k]) => has[k]);
  }

  _head(cx) {
    const h = this._hass, { boxes, up } = cx;
    const where = (this._config || {}).title || (h.config && h.config.location_name) || "KanexPro";
    return `<div class="top">${this._menu ? `<button class="menu" data-act="menu" aria-label="Menu">${KX_MENU}</button>` : ""}<img src="${MARK}" alt="KanexPro"><div class="grow"><div class="t">${esc(where)}</div><div class="m"><span class="dot${up === boxes ? "" : " w"}"></span>${boxes} box${boxes === 1 ? "" : "es"} · ${up === boxes ? "all answering" : `${boxes - up} not answering`}</div></div></div>`;
  }

  _body(tab, cx) {
    const h = this._hass, { site, sys, every, arm } = cx;
    let o = "";
    if (tab === "rooms") {
      const live = site.srcs.filter((s) => this._online(s)), gone = site.srcs.length - live.length;
      o += `<div class="hrl"><div>`;
      o += `<div class="lab"><span class="stp">1</span>Pick a source</div>${this._fmtGroups(live, (s) => s.box, (xs) => `<div class="sg">${xs.map((s) => this._srcCard(s, "arm")).join("")}</div>`, "source")}`;
      if (gone) o += `<div class="hint">${gone} source${gone > 1 ? "s" : ""} not answering: see Sources.</div>`;
      o += `<div class="lab"><span class="stp${arm ? "" : " dim"}">2</span>${arm ? `Tap where ${esc(arm.show)} goes` : "Then tap a display or a room"}</div>`;
      const groups = [];
      if (every.length > 1) groups.push({ key: "*", name: "Every display", ds: every });
      for (const r of site.rooms) { const ds = r.displays.filter((d) => d.source); if (ds.length > 1 && r.real) groups.push({ key: "r:" + r.name, name: r.name, ds }); }
      if (groups.length) o += `<div class="gc">${groups.map((g) => { const can = arm ? g.ds.filter((d) => this._can(d, arm)).length : 0; return `<button class="chip${arm && can ? " can" : ""}" data-act="group" data-v="${esc(g.key)}"${arm && !can ? " disabled" : ""}>${esc(g.name)}<span class="n">${arm ? `${can}/${g.ds.length}` : g.ds.length}</span></button>`; }).join("")}</div>`;
      let hinted = false;
      for (const r of site.rooms) {
        // each room folds (a long house, or a matrix's 16 outputs, is one tap shorter)
        o += `<details class="rg" open><summary class="rh"><b>${esc(r.name)}${r.sub ? ` · ${esc(r.sub)}` : ""}</b><span>${r.displays.length} display${r.displays.length > 1 ? "s" : ""}</span></summary>`;
        if (!r.real && !hinted) { hinted = true; o += `<div class="hint">Give each display a room in Home Assistant (its device, then Area) and it is grouped here.</div>`; }
        if (r.real) o += this._roomPw(r);
        o += `<div class="dg2">${r.displays.map((d) => this._dcard(d, false)).join("")}</div></details>`;
      }
      o += `</div><div>${this._presets(site, sys, every)}</div></div>`;
      if (arm) o += `<div class="armed"><span class="grow">${esc(arm.show)}: tap displays or a room</span><button class="btn" data-act="disarm">Done</button></div>`;
    } else if (tab === "sources") {
      const live = site.srcs.filter((s) => this._online(s)), gone = site.srcs.filter((s) => !this._online(s));
      const card = (s) => `<div class="sow">${this._srcCard(s, "")}${this._renSrc(s)}</div>`;
      o += `<div class="lab">Sources</div>${this._fmtGroups(live, (s) => s.box, (xs) => `<div class="sgrid">${xs.map(card).join("")}</div>`, "source")}`;
      if (!live.length) o += `<div class="say empty">No source is answering right now.</div>`;
      if (gone.length) o += `<details class="offl"><summary>▸ Not answering (${gone.length})</summary><div class="sgrid">${gone.map(card).join("")}</div></details>`;
    } else if (tab === "displays") {
      o += `<div class="lab">Displays<span class="sp"></span>${every.length > 1 ? `<button class="btn" data-act="every">One source on all ${every.length}</button>` : ""}</div>`;
      o += this._fmtGroups(site.video.slice().sort((a, b) => kxSort(a.name, b.name)), (d) => d.box, (xs) => `<div class="dg2">${xs.map((d) => this._dcard(d, true)).join("")}</div>`, "display");
    } else if (tab === "audio") {
      site.audio.forEach((b, bi) => {
        o += `<div class="card2 au2"><h3>${esc(b.area || "Amplifier")}<span>${esc(b.model)}</span></h3>` + this._audioBox(b, bi) + `</div>`;
      });
    } else if (tab === "network") {
      this._patLoad();
      o += this._network(sys, cx.downs);
    } else {
      o += `<div class="lab">Every box, by controller</div><div class="bxs">`;
      for (const c of sys.ctls) {
        const b = c.b, host = b.host || (/(\d+\.\d+\.\d+\.\d+)/.exec(b.title) || [])[1] || "";
        const paired = c.rows.length + c.extra.length;
        o += `<div class="card2"><h3><span class="dot${b.online ? "" : " b"}"></span>${esc(kxBoxName(b))}<span>${esc(host)}</span>${this._renBtn("box", b.entry_id, null, kxBoxName(b), false, b.model)}</h3>`;
        o += `<div class="sub">${!b.online ? "Controller not answering" : c.empty ? "Controller · nothing paired" : `Controller · ${paired} box${paired === 1 ? "" : "es"} paired`}</div>`;
        if (c.empty) o += `<div class="say empty">Nothing is paired with this controller, so it has no sources or displays to show. Pair encoders and decoders on it and they appear here.</div>`;
        for (const r of c.rows) o += this._boxRow(r, b);
        if (c.noDisplay) o += `<div class="say">No decoder is paired with this controller, so ${c.rows.length > 1 ? "its sources have" : "its source has"} no display to show on yet. Pair a decoder on the controller and it appears here.</div>`;
        for (const k of c.extra) o += `<div class="bx"><span class="ic ${kxRole(k)}">${kxRole(k) === "enc" ? "IN" : "OUT"}</span><span style="min-width:0"><b>${esc(k.title)}</b><span class="d">${esc(k.model)}</span></span><span class="s ${k.online ? "m" : "b"}">${k.online ? "Not listed by the controller" : "Not answering"}</span>${this._renBtn("box", k.entry_id, null, k.title, k.own_names, k.model)}</div>`;
        o += `</div>`;
      }
      for (const b of sys.other) {
        const host = b.host || (/(\d+\.\d+\.\d+\.\d+)/.exec(b.title) || [])[1] || "";
        const n = (b.displays || []).length;
        o += `<div class="card2"><h3><span class="dot${b.online ? "" : " b"}"></span>${esc(kxBoxName(b))}<span>${esc(host)}</span>${this._renBtn("box", b.entry_id, null, kxBoxName(b), false, b.model)}</h3><div class="sub">${b.online ? "Answering" : "Not answering"}${n ? ` · ${n} output${n > 1 ? "s" : ""}` : ""}</div></div>`;
      }
      o += this._downCards(cx.downs);
      o += `</div>`;
      // boxes Home Assistant found and offers under Discovered (a JPEG 2000 controller that announces nothing, found by our search):
      // named here, so a box missing from this page is not a mystery (1.4.19)
      if (_found.length) {
        const one = _found.length === 1;
        o += `<div class="lab">Found on the network, not added yet</div><div class="card2"><div class="say">Home Assistant found ${one ? "this KanexPro box" : `these ${_found.length} KanexPro boxes`} and offers ${one ? "it" : "them"} under Settings › Devices &amp; services › Discovered. Press Add there to put ${one ? "it" : "them"} on this page, with ${one ? "its" : "their"} sources and displays. Adding only reads the box.</div>`
          + _found.map((f) => `<div class="bx"><span style="min-width:0"><b>${esc(f.model)}</b><span class="d">${esc(f.host)}</span></span><span class="s m">Not added</span></div>`).join("") + `</div>`;
      }
    }
    return o;
  }

  // ---- Network: the network patrol nested in this page:
  // KanexPro Network Patrol inside this page, AV-over-IP first: multicast / IGMP on each switch read, then every box with
  // its own connection, whether the patrol saw it on the LAN, its switch port's link and its findings (patrol 0.3.2
  // report.avoip, matched by address), the boxes behind each controller (reached through it), then the rest of the patrol.
  _patLoad(force) {
    const h = this._hass;
    if (!h || this._patBusy || (!force && this._patAt && Date.now() - this._patAt < 30000)) return;
    this._patBusy = true;
    Promise.resolve(h.callWS({ type: "kanexpro_patrol/report" })).then((r) => { this._pat = r; this._patErr = null; },
      (e) => { const c = (e && e.code) || ""; this._patErr = c === "unknown_command" || c === "not_loaded" ? "none" : c === "unauthorized" ? "admin" : (e && e.message) || "error"; })
      .finally(() => { this._patBusy = false; this._patAt = Date.now(); this._redraw(true); });
  }
  // Patrol is set up and has checked nothing yet: no result, clean or not, is said for it anywhere on the page
  _patNew() { return !!this._pat && !this._pat.at; }
  // when its first check comes, in Patrol's own words (its report: scanning, waiting, quiet, first_full)
  _patFirst() {
    const p = this._pat, next = p.waiting || [], run = p.scanning || (next.includes("full") ? "full" : next.length ? "light" : null);
    if (run) return ["The first check is running now", `First results in ${run === "full" ? "a few minutes" : "under a minute"}.`];
    if (p.quiet && p.first_full) return ["The first check has not run yet", `It runs ${p.first_full}. Until then KanexPro Patrol sends nothing to any device. To start it now, press Check now.`];
    return ["The first check has not run yet", "It starts by itself. To start it now, press Check now."];
  }
  _patEmbed() {
    // the patrol's own page (Security, Quantum, Devices, Switches...) below ours; kept across draws (its tabs and timers)
    const host = this.shadowRoot && this.shadowRoot.querySelector("#pathost");
    if (!host || !this._pat) return;
    const put = () => {
      if (!this._patEl) { this._patEl = document.createElement("kanexpro-patrol-panel"); this._patEl.embedded = true; }
      this._patEl.hass = this._hass;
      if (this._patEl.parentNode !== host) host.appendChild(this._patEl);
    };
    if (customElements.get("kanexpro-patrol-panel")) put();
    else if (!this._patImport) {
      this._patImport = import(`/kanexpro_patrol_static/patrol-panel.js?v=${encodeURIComponent(this._pat.version || "")}`)
        .then(() => { const h2 = this.shadowRoot.querySelector("#pathost"); if (h2) put(); }, () => { this._patImport = null; });
    }
  }
  _ago(t) {
    if (!t) return "";
    const s = Math.max(0, Date.now() / 1000 - t);
    return s < 90 ? "just now" : s < 5400 ? `${Math.round(s / 60)} min ago` : s < 129600 ? `${Math.round(s / 3600)} h ago` : `${Math.round(s / 86400)} days ago`;
  }
  _link(l) {
    if (!l) return "";
    const sp = l.speed ? (l.speed >= 1000 ? `${l.speed / 1000} Gb/s` : `${l.speed} Mb/s`) : "";
    const bits = [l.up === false ? "link down" : [sp, l.duplex === "half" ? "half duplex" : ""].filter(Boolean).join(" "), `${l.switch} port ${l.port}`];
    if (l.errors) bits.push(`${l.errors} errors`);
    if (l.drops) bits.push(`${l.drops} dropped`);
    if (l.util != null) bits.push(`${Math.round(l.util)}% full`);
    if (l.groups) bits.push(`${l.groups} video group${l.groups > 1 ? "s" : ""}`);
    if (l.sending) bits.push(`sending video, ${Number(l.sending).toLocaleString("en-US")} packets/s`);
    return bits.filter(Boolean).join(" · ");
  }
  // a box the patrol names by address: its name here when it is set up here, else the patrol's label (Patrol 0.3.7)
  _netName(w) {
    const b = w && w.ip ? (this._all || []).find((x) => x.host === w.ip) : null;
    return b ? kxBoxName(b) : (w && (w.label || w.ip)) || "A box";
  }
  // per switch: our boxes sending video, and which of our boxes watch each video group (Patrol 0.3.7)
  _streams(sw) {
    const st = sw.streams || [], snd = sw.senders || [];
    if (!st.length && !snd.length) return "";
    let o = `<details class="offl"><summary>▸ Who sends and who watches (${st.length} video group${st.length === 1 ? "" : "s"})</summary><div class="say">`;
    o += snd.length ? `Sending video on this switch: ${snd.map((x) => `<b>${esc(this._netName(x))}</b> (${Number(x.pps).toLocaleString("en-US")} packets/s)`).join(", ")}.`
      : "No box of ours on this switch is sending video right now.";
    o += `</div>`;
    const lines = st.map((g, i) => {
      const w = (g.watchers || []).map((x) => esc(this._netName(x)));
      if (g.others) w.push(`${g.others} other port${g.others > 1 ? "s" : ""}`);
      return `Group ${i + 1} (${esc(String(g.group).slice(-8))}) is watched by ${w.length ? w.join(", ") : "no port"}`;
    });
    if (lines.length) o += `<div class="say">${lines.join("<br>")}</div>`;
    return o + `</details>`;
  }
  // one box: its own connection (KanexPro), the patrol's view of it on the LAN, its link and its findings
  _netRow(title, model, host, ic, online, via) {
    const av = (this._pat && this._pat.avoip) || { boxes: [], switches: [] };
    const dev = host ? av.boxes.find((x) => (x.ips || [x.ip]).includes(host)) || null : null;
    const other = !dev && host && this._pat ? (this._pat.devices || []).find((x) => x.ip === host) : null;
    const lines = [];
    let s, sc;
    if (via) { s = via[0]; sc = via[1]; }
    else { s = online ? "Answering" : "Not answering"; sc = online ? "ok" : "b"; }
    if (!this._pat) { /* the patrol's part is said once, above */ }
    else if (this._patNew()) { /* nothing checked yet: said once, above */ }
    else if (via && !dev) lines.push(["m", "On its controller's video network: Home Assistant reaches it through the controller"]);
    else if (/^169\.254\./.test(host || "")) lines.push(["m", "On a video network the patrol does not check"]);
    else if (dev || other) {
      const seen = (dev && dev.seen) || null;
      lines.push(["ok", `On the network at ${host}${seen ? ` · seen ${this._ago(seen)}` : ""}`]);
      if (dev && dev.link) lines.push([dev.link.up === false || dev.link.errors || dev.link.drops || dev.link.duplex === "half" || (dev.link.speed && dev.link.speed < 1000) ? "w" : "m", this._link(dev.link)]);
      else if (av.switches.length) lines.push(["m", "Its switch port was not found on the switches read"]);
      const pg = via ? null : this._ping(dev && dev.rtt);   // a box through its controller: the ping is the controller's, said on its row
      if (pg) lines.push(pg);
      const ph = via ? null : this._pingHist(dev && dev.pings);
      if (ph) lines.push(ph);
    } else if (host) lines.push(["w", `Not seen on the network at ${host} in the last patrol`]);
    for (const f of (dev && dev.findings) || []) lines.push([f.sev === "crit" ? "b" : "w", f.title]);
    const bad = lines.some((l) => l[0] === "b") || sc === "b";
    return `<div class="bx nx${bad ? " off" : ""}"><span class="ic ${ic}">${ic === "enc" ? "IN" : ic === "dec" ? "OUT" : "BOX"}</span><span style="min-width:0"><b>${esc(title)}</b><span class="d">${esc(model)}${host && !via ? ` · ${esc(host)}` : ""}</span></span><span class="s ${sc}">${esc(s)}</span>`
      + lines.map(([c, t]) => `<span class="note ${c}">${esc(t)}</span>`).join("") + `</div>`;
  }
  // the patrol's pings to a box in its last full scan (10, 1 s apart; plan §9 M4): a hint, as a box may answer pings last.
  // Marked when over 5 ms average, 2 ms jitter or any loss short of all; no answer at all is said plainly, not marked.
  _ping(r) {
    if (!r || r.loss_pct == null) return null;
    if (r.avg_ms == null || r.loss_pct >= 100) return ["m", "No answer to pings in the last full scan (some boxes do not answer them)"];
    const f = (x) => (x < 10 ? Number(x).toFixed(1) : Math.round(x));
    const lost = r.loss_pct > 0 ? `${Math.round(r.loss_pct)}% lost` : "none lost";
    const bad = r.loss_pct > 0 || r.avg_ms > 5 || (r.jitter_ms || 0) > 2;
    return [bad ? "w" : "m", `Ping ${f(r.avg_ms)} ms${r.jitter_ms != null ? `, varies ${f(r.jitter_ms)} ms` : ""}, ${lost} (last full scan)`];
  }
  // patrol 0.3.6: the same box's pings over the full scans before ([at, avg_ms, loss_pct], oldest first): the range and how
  // often any were lost. Marked when any scan lost some (not all) or averaged over 5 ms; a box that never answers pings is
  // said plainly, not marked. Shown from two scans on (one is the line above).
  _pingHist(h) {
    if (!Array.isArray(h) || h.length < 2) return null;
    const n = h.length, ans = h.filter((x) => x[1] != null && x[2] < 100);
    const since = new Date(h[0][0] * 1000).toLocaleDateString(undefined, { month: "short", day: "numeric" });
    const head = `Last ${n} full scans (since ${since}): `;
    if (!ans.length) return ["m", head + "no answer to pings in any"];
    const f = (x) => (x < 10 ? Number(x).toFixed(1) : Math.round(x));
    const lo = Math.min(...ans.map((x) => x[1])), hi = Math.max(...ans.map((x) => x[1]));
    const lossy = h.filter((x) => x[2] > 0 && x[2] < 100).length, none = h.filter((x) => x[1] == null || x[2] >= 100).length;
    const bits = [lo === hi || f(lo) === f(hi) ? `${f(hi)} ms` : `${f(lo)} to ${f(hi)} ms`];
    bits.push(lossy ? `pings lost in ${lossy} of ${n}` : "none lost");
    if (none) bits.push(`no answer in ${none} of ${n}`);
    return [lossy || hi > 5 || none ? "w" : "m", head + bits.join(", ")];
  }
  _igmpCard() {
    const av = this._pat.avoip || { switches: [] };
    const yes = (v, on, off) => (v === true ? on : v === false ? off : "not read");
    let o = `<div class="card2"><h3>Multicast (IGMP)</h3><div class="sub">AV-over-IP video is multicast: each switch must send a stream only to the ports that asked for it.</div>`;
    if (this._patNew()) return o + `<div class="say empty">Not checked yet. The first check reads the switches added under KanexPro Patrol › Configure.</div></div>`;
    if (!av.switches.length) o += `<div class="say empty">No switch is read yet, so IGMP snooping, the querier and each box's port are not known. Add your switch's address under KanexPro Patrol › Configure (it is only read).</div>`;
    for (const sw of av.switches) {
      const g = sw.igmp || {}, snoop = g.snoop_global != null ? g.snoop_global : g.snoop_vlan;
      o += `<div class="og">${esc(sw.name || sw.host)}<span class="d"> · ${esc(sw.host)}</span></div><dl class="fx">`
        + `<dt>Snooping</dt><dd class="${snoop === false ? "b" : snoop ? "ok" : ""}">${yes(snoop, "On", "Off: every stream goes to every port")}</dd>`
        + `<dt>Querier</dt><dd class="${g.querier_enable === false ? "w" : g.querier_enable ? "ok" : ""}">${yes(g.querier_enable, "On", "Off")}</dd>`
        + (g.version ? `<dt>Version</dt><dd class="${g.version === "v1" ? "w" : ""}">${esc(g.version)}</dd>` : "")
        + (g.unknown_mc ? `<dt>Unknown multicast</dt><dd class="${g.unknown_mc === "forward" ? "w" : "ok"}">${g.unknown_mc === "forward" ? "Sent to every port" : "Dropped"}</dd>` : "")
        + (g.fast_leave != null ? `<dt>Fast leave</dt><dd>${yes(g.fast_leave, "On", "Off")}</dd>` : "")
        + `<dt>Video groups</dt><dd>${sw.groups}</dd></dl>` + this._streams(sw);
    }
    const hm = av.host_mc_pps;
    if (hm != null) o += `<div class="say">${hm > 2000 ? `<b class="bad">Video is reaching Home Assistant's own port: ${Math.round(hm)} multicast packets a second.</b> Streams are flooding the main network.` : `Home Assistant's own port gets ${Math.round(hm)} multicast packets a second: no video is leaking onto it.`}</div>`;
    return o + `</div>`;
  }
  _network(sys, downs) {
    let o = `<div class="lab">AV-over-IP network</div>`;
    o += this._netTop() + this._netBoxes(sys, downs) + this._netExtra();
    if (this._pat) o += `<div class="lab">The rest of the network</div><div id="pathost"></div>`;
    return o;
  }
  // what the patrol found on the AV-over-IP network (or why there is no patrol), and multicast
  _netTop(igmp) {
    let o = "";
    const err = this._patErr, pat = this._pat;
    if (!pat) {
      o += `<div class="card2"><h3>KanexPro Patrol</h3><div class="say${err ? " empty" : ""}">${err === "none" ? "KanexPro Patrol is not set up in this Home Assistant. Add it (Settings › Devices &amp; services › Add integration › KanexPro Patrol) to see multicast, each box's link and the rest of the network here. Each box's own connection is below."
        : err === "admin" ? "Only a Home Assistant administrator can see the network patrol. Each box's own connection is below."
        : err ? `The network patrol did not answer: ${esc(err)}` : "Reading the network patrol…"}</div></div>`;
    } else if (this._patNew()) {
      const [head, say] = this._patFirst();
      o += `<div class="card2"><h3>${esc(head)}</h3><div class="say">${esc(say)} Each box's own connection is below.</div>`
        + (pat.scanning || (pat.waiting || []).length ? "" : `<div class="row"><button class="btn" data-act="patscan">Check now</button></div>`) + `</div>`;
      if (igmp !== false) o += this._igmpCard();
    } else {
      const av = pat.avoip || { findings: [] }, fs = av.findings || [];
      const nc = fs.filter((f) => f.sev === "crit").length, nw = fs.filter((f) => f.sev === "warn").length;
      o += `<div class="card2"><h3><span class="dot${nc ? " b" : nw ? " w" : ""}"></span>${nc || nw ? `${nc ? `${nc} critical` : ""}${nc && nw ? ", " : ""}${nw ? `${nw} warning${nw > 1 ? "s" : ""}` : ""} on the AV-over-IP network` : "No AV-over-IP problem found"}</h3>`
        + `<div class="sub">Last ${pat.full ? "full scan" : "quick check"} ${esc(this._ago(pat.at))}${pat.scanning ? " · checking now" : ""} · ${(av.boxes || []).length} KanexPro box${(av.boxes || []).length === 1 ? "" : "es"} seen on the network</div>`
        + fs.map((f) => `<div class="fd ${f.sev}"><b>${esc(f.title)}</b><span>${esc(f.detail || "")}</span>${f.fix ? `<span class="fx2">${esc(f.fix)}</span>` : ""}</div>`).join("")
        + `<div class="row"><button class="btn" data-act="patscan">Check now</button></div></div>`;
      if (igmp !== false) o += this._igmpCard();
    }
    return o;
  }
  _netBoxes(sys, downs) {
    let o = "";
    // every box: controllers with what each lists, then the boxes on their own address
    o += `<div class="card2"><h3>Controllers and boxes</h3><div class="sub">${this._patNew() ? "Each box's own connection. Whether the patrol sees it on the network, and its switch port, come with the first check." : !this._pat ? "Each box's own connection." : "Each box's own connection, whether the patrol saw it on the network, and its switch port."}</div>`;
    for (const c of sys.ctls) {
      const b = c.b;
      o += this._netRow(kxBoxName(b), b.model, b.host, "", b.online);
      for (const r of c.rows) {
        const n = r.role === "enc" ? `Encoder ${r.n}` : `Decoder ${r.n}`, k = r.k;
        let via;
        if (!b.online) via = ["Not answering", "b"];
        else if (r.role === "enc") { const w = this._srcState(r.s)[2]; via = [w === "Ready" ? "Listed" : w, w === "Live" ? "ok" : w === "Offline" ? "b" : w === "No signal" ? "w" : "m"]; }
        else { const st = this._dec(r.d); via = st.na ? ["Not answering", "b"] : st.noscreen ? ["No screen", "w"] : ["Answering", "ok"]; }
        const kh = k && k.host && k.host !== b.host ? k.host : null;   // set up on its own address too: the patrol's view of that
        o += kh ? this._netRow(`${n} · ${k.title}`, k.model, kh, r.role, k.online) : this._netRow(n + (k ? ` · ${k.model}` : ""), `through ${kxWord(b.model)}`, b.host, r.role, true, via);
      }
    }
    const others = sys.other.slice().sort((x, y) => (["controller", "avoip"].includes(y.kind) - ["controller", "avoip"].includes(x.kind)) || kxSort(kxBoxName(x), kxBoxName(y)));
    for (const b of others) o += this._netRow(kxBoxName(b), b.model, b.host, b.kind === "avoip" ? kxRole(b) : "", b.online);
    // set up, never started (not answering since Home Assistant began): said here too, so no box is missing (1.4.24)
    for (const x of downs || []) o += this._netRow(x.model, x.model, x.host, "", false);
    o += `</div>`;
    return o;
  }
  _netExtra() {
    const pat = this._pat;
    let o = "";
    // KanexPro boxes the patrol saw that are not set up here (by address): listed, so the count above adds up
    const mine = new Set();
    for (const b of this._all || []) if (b.host) mine.add(b.host);
    const extra = ((pat && pat.avoip && pat.avoip.boxes) || []).filter((x) => !(x.ips || [x.ip]).some((i) => mine.has(i)));
    if (extra.length) {
      o += `<details class="offl"><summary>▸ Seen on the network, not set up in Home Assistant (${extra.length})</summary><div class="card2">`;
      for (const x of extra) {
        const ln = x.link ? `<span class="note m">${esc(this._link(x.link))}</span>` : "";
        o += `<div class="bx nx"><span class="ic">BOX</span><span style="min-width:0"><b>${esc(x.label || x.ip)}</b><span class="d">${esc(x.ip)}${x.seen ? ` · seen ${esc(this._ago(x.seen))}` : ""}</span></span><span class="s m">Not set up</span>${ln}${(x.findings || []).map((f) => `<span class="note ${f.sev === "crit" ? "b" : "w"}">${esc(f.title)}</span>`).join("")}</div>`;
      }
      o += `<div class="say">Add one in Settings › Devices &amp; services › Add integration › KanexPro to control it here.</div></div></details>`;
    }
    return o;
  }

  // ---- rename: written into the box where it keeps the name, read back, and Home Assistant's name
  // renaming and moving rooms change Home Assistant's registries: an administrator's change (the websocket commands
  // and kanexpro.rename refuse anyone else), so nobody else is shown a pencil (hacs/default#15518 review, 1.4.21)
  _canRename() { return !!(this._hass && this._hass.user && this._hass.user.is_admin); }
  _renBtn(w, entry, n, name, own, what, room) {
    if (!entry || !this._canRename()) return "";
    return `<button class="ren" data-act="ren" data-w="${w}" data-b="${esc(entry)}" data-n="${n == null ? "" : n}" data-v="${esc(name)}" data-o="${own ? 1 : ""}"${room == null ? "" : ` data-r="1" data-a="${esc(room)}"`} aria-label="Rename ${esc(what || name)}" title="Rename">${KX_PENCIL}</button>`;
  }
  _renEnt(eid, name, own, room) {
    return eid && this._canRename() ? `<button class="ren" data-act="ren" data-w="entity" data-e="${esc(eid)}" data-v="${esc(name)}" data-o="${own ? 1 : ""}"${room == null ? "" : ` data-r="1" data-a="${esc(room)}"`} aria-label="Rename ${esc(name)}" title="Rename">${KX_PENCIL}</button>` : "";
  }
  // a display's pencil also carries its own room (an area of Home Assistant), so the rename box can move it to another
  _renDisp(d) {
    const b = d.box, room = d.area || "";
    if (b.kind === "controller" && d.n != null) return this._renBtn("display", b.entry_id, d.n, d.name, b.own_names, null, room);
    if ((b.displays || []).length === 1) return this._renBtn("box", b.entry_id, null, d.name, b.own_names && !!b.parent, null, d.area || b.area || "");
    return this._renEnt(d.zone, d.name, false, room);
  }
  // every room there is: Home Assistant's areas, else the ones the boxes are in
  _rooms() {
    const h = this._hass || {}, out = new Set();
    for (const a of Object.values(h.areas || {})) if (a && a.name) out.add(a.name);
    for (const b of this._all || []) { if (b.area) out.add(b.area); for (const d of b.displays || []) if (d.area) out.add(d.area); }
    return [...out].sort((x, y) => x.localeCompare(y));
  }
  _renSrc(s) {
    const b = s.box, n = kxNum(s.name);
    if (b.kind === "controller" && n != null && s.state) return this._renBtn("source", b.entry_id, n, s.show, b.own_names);
    return this._renEnt(s.state, s.show, false);
  }
  _renHTML() {
    const r = this._ren;
    if (!r) return "";
    const max = r.own ? 20 : 40;
    const where = r.own ? "Saved in the box and in Home Assistant, so automations and voice use it too. Up to 20 letters, digits and spaces."
      : "Saved in Home Assistant, so automations and voice use it too.";
    let room = "";
    if (r.rm) {
      const rooms = this._rooms();
      if (r.a && !rooms.includes(r.a)) rooms.unshift(r.a);
      room = `<label class="rl" for="rroom">Room</label><select id="rroom" aria-label="Room">`
        + `<option value=""${r.pick === "" ? " selected" : ""}>No room</option>`
        + rooms.map((x) => `<option value="${esc(x)}"${r.pick === x ? " selected" : ""}>${esc(x)}</option>`).join("")
        + `<option value="#new"${r.pick === "#new" ? " selected" : ""}>New room…</option></select>`
        + (r.pick === "#new" ? `<input id="rnew" maxlength="40" autocomplete="off" placeholder="Name of the new room" aria-label="Name of the new room">` : "");
    }
    return `<div class="rnd" role="dialog" aria-modal="true" aria-label="Rename"><div class="rnb"><h3>Rename ${esc(r.v)}</h3><div class="sub">${esc(where)}</div>`
      + `<input id="rname" data-act="noop" maxlength="${max}" autocomplete="off" aria-label="New name">` + room
      + `<div class="row"><button class="btn" data-act="renown"${r.busy ? " disabled" : ""}>Put back its own</button><span class="sp"></span><button class="btn" data-act="rencancel">Cancel</button><button class="btn p" data-act="rensave"${r.busy ? " disabled" : ""}>${r.busy ? "Saving…" : "Save"}</button></div></div></div>`;
  }
  _renSend(name, own) {
    const r = this._ren, h = this._hass;
    if (!r || r.busy) return;
    const room = r.rm ? (r.pick === "#new" ? String(r.newRoom || "").replace(/\s+/g, " ").trim() : r.pick) : null;
    const moved = room != null && room !== r.a && !(r.pick === "#new" && !room);
    const named = own || name !== r.v || !moved;
    r.busy = true; r.typed = name; this._sig = null; this._render();
    const tgt = r.w === "entity" ? { entity_id: r.e } : { entry_id: r.b, what: r.w, ...(r.n !== "" ? { n: +r.n } : {}) };
    const said = [];
    const step1 = !named ? Promise.resolve(true) : Promise.resolve(h.callWS({ type: "kanexpro/rename", ...tgt, name })).then((a) => {
      const bx = a && a.box;
      said.push(a && a.ok === false ? `Not renamed: ${(bx && (bx.error || `the box reads back ${bx.now}`)) || "it did not take"}`
        : `${name ? `Renamed to ${name}` : "Put back its own name"}${bx ? ` · the box reads back ${bx.now}` : ""}`);
      return !(a && a.ok === false);
    }, (err) => { said.push(`Not renamed: ${(err && err.message) || "it did not take"}`); return false; });
    step1.then((ok) => {
      if (!ok || !moved) return null;
      return Promise.resolve(h.callWS({ type: "kanexpro/room", ...(r.w === "entity" ? tgt : { ...tgt, what: r.w === "box" ? "box" : "display" }), room })).then((a) => {
        said.push(a && a.ok === false ? "Not moved: Home Assistant did not keep the room" : (a && a.room ? `In ${a.room}` : "In no room"));
      }, (err) => { said.push(`Not moved: ${(err && err.message) || "it did not take"}`); });
    }).then(() => {
      this._ren = null;
      this._say(said.join(" · "));
      return kxBoxes(h, true).then((all) => { this._all = this._pickBoxes(all); this._sig = null; this._render(); });
    });
  }

  _act(ds, e, el) {
    if (ds.act === "big") { if (e) e.stopPropagation(); this._sheet = { kind: "big", v: ds.v }; this._sig = null; this._render(); return; }
    if (ds.act === "ren") { if (e) e.stopPropagation(); this._ren = { w: ds.w, b: ds.b, n: ds.n || "", e: ds.e, v: ds.v, typed: ds.v, own: !!ds.o, rm: !!ds.r, a: ds.a || "", pick: ds.a || "", newRoom: "" }; this._sig = null; this._render(); return; }
    if (ds.act === "rencancel") { this._ren = null; this._sig = null; this._render(); return; }
    if (ds.act === "rensave") {
      const i = this.shadowRoot.querySelector("#rname"), nw = this.shadowRoot.querySelector("#rnew");
      if (nw && this._ren) this._ren.newRoom = nw.value;
      this._renSend(String(i ? i.value : "").replace(/\s+/g, " ").trim()); return;
    }
    if (ds.act === "renown") { this._renSend("", true); return; }
    if (ds.act === "noop") return;
    if (ds.act === "htab") { this._htab = ds.v; this._arm = null; this._sig = null; this._render(); return; }
    if (ds.act === "patscan") { Promise.resolve(this._hass.callWS({ type: "kanexpro_patrol/scan", full: false })).then(() => setTimeout(() => this._patLoad(true), 1500), (err) => this._say((err && err.message) || "Did not start")); this._say("Checking the network"); return; }
    if (ds.act === "roompw") {
      if (e) e.stopPropagation();
      const r = (this._site.rooms || []).find((x) => "r:" + x.name === ds.v);
      if (!r) return;
      const on = +ds.on === 1, ds2 = this._roomPwOf(r), h = this._hass, fail = (err) => this._say((err && err.message) || "Did not switch");
      const tv = ds2.filter((x) => x.how === "tv").map((x) => x.d.zone), pic = ds2.filter((x) => x.how === "pic").map((x) => x.d.power), zn = ds2.filter((x) => x.how === "zone").map((x) => x.d.zone);
      if (tv.length) Promise.resolve(h.callService("kanexpro", "screen_power", { entity_id: tv, state: on ? "on" : "off" })).catch(fail);
      if (pic.length) Promise.resolve(h.callService("switch", on ? "turn_on" : "turn_off", { entity_id: pic })).catch(fail);
      if (zn.length) Promise.resolve(h.callService("media_player", on ? "turn_on" : "turn_off", { entity_id: zn })).catch(fail);
      const said = [];
      if (tv.length) said.push(`${tv.length} screen${tv.length > 1 ? "s" : ""} ${on ? "on" : "off"}`);
      if (pic.length + zn.length) said.push(`${pic.length + zn.length} picture${pic.length + zn.length > 1 ? "s" : ""} ${on ? "on" : "off"}`);
      this._say(`${r.name}: ${said.join(" · ")}`); this._sig = null; this._render(); return;
    }
    if (ds.act === "qpick") {
      if (e) e.stopPropagation();
      const d = this._site.video[+ds.d];
      if (!d) return;
      const s = this._site.srcs.find((x) => x.box === d.box && x.name === ds.v) || { name: ds.v, show: this._lab(d, ds.v), box: d.box };
      this._route([d], s); return;
    }
    if (ds.act === "part") {
      if (e) e.stopPropagation();
      const d = this._site.video[+ds.d], sig = ds.sig;
      if (!d || !d.zone || !PART_WORDS[sig]) return;
      const k = d.zone + "|" + sig, put = (x) => { this._partSent = { ...(this._partSent || {}), [k]: x }; this._sig = null; this._render(); };
      const at = () => { try { return new Date().toLocaleTimeString([], { hour: "numeric", minute: "2-digit" }); } catch { return ""; } };
      put({ v: ds.v, busy: true });
      Promise.resolve(this._hass.callService("kanexpro", "route", { entity_id: d.zone, source: ds.v, signals: [sig] }, undefined, false, true)).then((r) => {
        const x = ((r && r.response) || r || {}).displays || {}, mine = x[d.zone] || Object.values(x)[0] || {};
        if (mine.ok === false) { put({ v: ds.v, ok: false, err: mine.error || "" }); this._say(`${PART_WORDS[sig][1]}: did not go`); return; }
        put({ v: ds.v, at: at() }); this._say(`${d.name} ${PART_WORDS[sig][1]}: ${this._lab(d, ds.v)}`);
      }, (err) => { put({ v: ds.v, ok: false, err: (err && err.message) || "" }); this._say((err && err.message) || "Did not go"); });
      return;
    }
    if (ds.act === "qpedit") {
      if (e) e.stopPropagation();
      const d = this._site.video[+ds.d];
      if (!d || !d.zone) return;
      const was = this._picksOf(d), on = was.includes(ds.v);
      if (!on && was.length >= 4) { this._say("Up to 4 quick picks"); return; }
      const now = on ? was.filter((x) => x !== ds.v) : was.concat([ds.v]);
      this._picks = { ...(this._picks || {}), [d.zone]: now };
      Promise.resolve(this._hass.callWS({ type: "kanexpro/picks/set", entity_id: d.zone, sources: now }))
        .then(() => this._loadPicks(), (err) => { this._picks = { ...(this._picks || {}), [d.zone]: was }; this._say((err && err.message) || "Not kept"); this._sig = null; this._render(); });
      this._say(on ? `${this._lab(d, ds.v)} off ${d.name}'s quick picks` : `${this._lab(d, ds.v)} on ${d.name}'s quick picks`);
      this._sig = null; this._render(); return;
    }
    if (ds.act === "pset") {
      e.stopPropagation();
      Promise.resolve(this._hass.callService("switch", +ds.on ? "turn_on" : "turn_off", { entity_id: ds.e })).catch((err) => this._say((err && err.message) || "Did not switch"));
      this._say(ds.n); this._sig = null; this._render(); return;
    }
    super._act(ds, e, el);
  }
}

// ---- 1.4.24 (AV-over-IP routing on its own page, KanexPro AVOIP, apart from the other boxes):
// the sidebar's two pages, both of this one integration.
//   KanexPro AVOIP (kanexpro-avoip-card): Route, Sources, Displays, Boxes, Network, for the AV-over-IP boxes only. Route
//     is displays first, each with the picture it shows; tap a display, then the source
//     (two taps); presets one tap at the top; "Show on all" per controller and "Show on several" for one source on many.
//     Network is how each encoder, decoder and stream is doing; the network itself is KanexPro Patrol's own page.
//   KanexPro (kanexpro-lan-card): every other box (amplifiers, switchers, control). One box: its controls at once;
//     several: a list by kind, a tap opens a box's controls.
// The home card (kanexpro-home-card) stays as it was for dashboards that use it.
const ACSS = `
.top .ey{font-size:11.5px;font-weight:800;letter-spacing:.09em;text-transform:uppercase;color:var(--or);line-height:1.1;margin:0 0 1px}
.rv .lk{border:0;background:none;padding:6px 0;min-height:36px;font-weight:700;font-size:14px;color:var(--or);cursor:pointer;text-transform:none;letter-spacing:0;white-space:nowrap}
.rv .lk.in{display:inline;padding:0;min-height:0;font-size:inherit}
.say.intro{margin:2px 2px 12px}
.ban{display:flex;align-items:center;gap:12px;margin:4px 0 6px;padding:12px 14px;border:1.5px solid var(--warn);background:var(--sel);border-radius:16px}
.ban .grow{flex:1;min-width:0}
.ban b{display:block;font-size:15.5px;font-weight:750}
.ban span{display:block;font-size:13.5px;color:var(--ink2);line-height:1.35}
.fmh.a{align-items:center}
.fmh.a b{font-size:17px;font-weight:800}
.fmh.a .sp{flex:1}
.rds{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:10px;margin:0 0 6px}
.rd{position:relative;display:grid;grid-template-columns:42% minmax(0,1fr);align-items:stretch;border:1.5px solid var(--line);background:var(--card);border-radius:16px;overflow:hidden;
  padding:0;text-align:left;cursor:pointer;min-width:0;min-height:104px}
.rd:disabled{cursor:default}
.rd.on{border-color:var(--or);box-shadow:0 0 0 2px rgba(235,99,19,.18)}
.rd .pic{aspect-ratio:auto;height:100%;min-height:104px;border-radius:0}
.rd .bign b{font-size:14.5px;white-space:normal;line-height:1.2}
.rd .bign i{display:none}
.rd .rb{display:flex;flex-direction:column;justify-content:center;gap:3px;padding:10px 12px;min-width:0}
.rd .dnm{font-size:16.5px;font-weight:750;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.rd .rs{font-size:13.5px;font-weight:650;color:var(--mut);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.rd .rs.ok{color:var(--ok)}.rd .rs.w{color:var(--warn)}.rd .rs.b{color:var(--bad)}
.rd .rp{display:flex;align-items:center;gap:8px;margin-top:4px;border:1px solid var(--line2);background:var(--card2);border-radius:999px;padding:8px 12px;min-height:40px;min-width:0;font-weight:700;font-size:14.5px}
.rd .rp .v{flex:1;min-width:0;line-height:1.25;overflow:hidden;overflow-wrap:anywhere;display:-webkit-box;-webkit-box-orient:vertical;-webkit-line-clamp:2}
.rd .rp .c{color:var(--or);flex:none;font-weight:800}
.rd .rp.b{border-color:var(--bad);color:var(--bad)}
.av .sheet .so.on{border-color:var(--or);background:var(--sel)}
.av .sheet .sgrid{grid-template-columns:1fr 1fr}
.opt .d{display:block;font-size:13px;font-weight:500;color:var(--mut)}
.foot{font-size:13.5px;color:var(--mut);margin:12px 2px 0;line-height:1.4}
.emp{text-align:center;padding:26px 18px}
.emp h3{justify-content:center;font-size:19px;margin:0 0 8px}
.emp .row{justify-content:center;margin:16px 0 10px;display:flex}
.emp .btn.p{border-radius:999px;padding:11px 22px;font-size:15px;min-height:46px}
.lb{width:100%;border:0;border-top:1px solid var(--line);background:none;text-align:left;cursor:pointer;min-height:60px}
.lb:first-child{border-top:0}
.card2.lst{padding:2px 16px}
.lbh{border-top:0;padding-top:0}
.back{display:block;margin:0 0 6px}
@container (max-width:560px){
  .rds{grid-template-columns:1fr;gap:8px}
  .lb .s{grid-column:3;text-align:right}
}
`;
const kxPlural = (n, w) => `${n} ${w}${n === 1 ? "" : "s"}`;

class KanexProAvoip extends KanexProHome {
  _pickBoxes(all) { return super._pickBoxes(all).filter(kxIsAv); }
  _downs() { return super._downs().filter((x) => x.av); }
  _css() { return ACSS; }
  _pageCls() { return " av"; }
  _picOff(st) { return !!st.noscreen; }
  _sigOf(h) { return [super._sigOf(h), this._multi ? [...this._multi].join(",") : "-", JSON.stringify(_down), JSON.stringify(_pages)].join("^"); }
  // the box list is read again about once a minute while the page is in view: a controller that comes back (or stops
  // answering at a restart of Home Assistant) changes the page without a reload
  _liveTick() {
    super._liveTick();
    this._ticks = (this._ticks || 0) + 1;
    if (this._ticks % 30 || !this._hass || (typeof document !== "undefined" && document.hidden)) return;
    kxBoxes(this._hass, true).then((all) => { this._all = this._pickBoxes(all); this._redraw(); }, () => {});
  }
  _none(cx) { return !(this._all || []).length && !cx.downs.length; }

  _tabs(cx) {
    if (this._none(cx)) return [];
    const site = cx.site, t = [["route", "Route"]];
    if (site.srcs.length) t.push(["sources", "Sources"]);
    if (site.video.length) t.push(["displays", "Displays"]);
    t.push(["boxes", "Boxes"], ["network", "Network"]);
    return t;
  }

  // controllers that are not answering: set up but never started (Home Assistant keeps trying), or started and gone quiet
  _badCtls(cx) {
    const out = cx.downs.filter((x) => !x.endpoint).map((x) => ({ model: x.model, host: x.host || "" }));
    for (const c of cx.sys.ctls) if (!c.b.online) out.push({ model: c.b.model, host: c.b.host || "" });
    return out;
  }

  _head(cx) {
    const h = this._hass, site = cx.site;
    const where = (this._config || {}).title || (h.config && h.config.location_name) || "Home";
    let m;
    if (this._none(cx)) m = `<span class="dot off"></span>No AV over IP boxes set up`;
    else {
      const bad = cx.boxes - cx.up;
      m = `<span class="dot${bad ? " w" : ""}"></span>AV over IP · ${kxPlural(site.srcs.length, "source")} · ${kxPlural(site.video.length, "display")}${bad ? ` · ${bad} not answering` : ""}`;
    }
    return `<div class="top">${this._menu ? `<button class="menu" data-act="menu" aria-label="Menu">${KX_MENU}</button>` : ""}<img src="${MARK}" alt="KanexPro"><div class="grow"><div class="ey">KanexPro AVOIP</div><div class="t">${esc(where)}</div><div class="m">${m}</div></div></div>`;
  }

  _body(tab, cx) {
    if (this._none(cx)) {
      return `<div class="card2 emp"><h3>No AV over IP boxes here yet</h3><div class="say">This page routes KanexPro encoders to decoders and shows how each stream is doing. Add an AV over IP controller, encoder or decoder and it appears here.</div>`
        + `<div class="row"><button class="btn p" data-act="go" data-v="/config/integrations/dashboard/add?domain=kanexpro">Add a KanexPro box</button></div>`
        + (_pages.lan ? `<div class="say">Your other KanexPro boxes are on <button class="lk in" data-act="go" data-v="/kanexpro">KanexPro ›</button></div>` : "") + `</div>`;
    }
    if (tab === "route") return this._routeTab(cx);
    if (tab === "network") { this._patLoad(); return this._avNetwork(cx); }
    return super._body(tab, cx);
  }

  _banner(cx) {
    const bad = this._badCtls(cx);
    if (!bad.length) return "";
    const one = bad.length === 1;
    return `<div class="ban" role="status"><div class="grow"><b>${one ? "1 controller is" : `${bad.length} controllers are`} not answering</b>`
      + `<span>${bad.map((x) => esc(x.model) + (x.host ? ` · ${esc(x.host)}` : "")).join(", ")} · ${one ? "its" : "their"} sources and displays are not shown</span></div>`
      + `<button class="lk" data-act="htab" data-v="network">Details ›</button></div>`;
  }

  // presets, one tap each, at the top; the boxes' own preset slots and wall layouts folded under them
  _presetBar(cx) {
    const { site, every } = cx;
    const saved = (this._saved || []).slice().sort((a, b) => kxSort(a.name, b.name));
    let o = `<div class="lab">Presets<span class="sp"></span>${every.length && !this._saving ? `<button class="lk" data-act="saving">Save what is showing</button>` : ""}</div>`;
    if (saved.length) o += `<div class="prs">${saved.map((p) => `<button class="chip" data-act="recall" data-v="${esc(p.name)}">${esc(p.name)}<span class="x" data-act="pedit" data-v="${esc(p.name)}" aria-label="Change ${esc(p.name)}" title="Rename, update or delete">⋯</span></button>`).join("")}</div>` + this._peditHTML();
    else if (!this._saving) o += `<div class="say empty">No presets saved yet. One tap puts every display back the way you saved it.</div>`;
    if (this._saving) o += `<div class="sv"><input data-act="noop" id="pname" maxlength="40" placeholder="Name, e.g. Game night" aria-label="Preset name"><button class="btn p" data-act="save">Save</button><button class="btn" data-act="unsave">Cancel</button></div>`;
    for (const b of site.groups) if ((b.displays || []).length) for (const w of b.walls || []) {
      const st = this._s(w.control);
      const now = dead(st) ? "" : st.entity_id.startsWith("number.") ? `Preset ${st.state}` : st.state;
      const opts = st && st.entity_id.startsWith("select.") ? st.attributes.options || [] : [];
      if (!opts.length) continue;
      o += `<div class="og">${esc(w.name)}</div><div class="prs">${opts.map((x) => `<button class="chip${x === now ? " on" : ""}" data-act="option" data-e="${esc(w.control)}" data-v="${esc(x)}" data-n="${esc(w.name + ": " + x)}">${esc(x)}</button>`).join("")}</div>`;
    }
    return o;
  }

  // the boxes' own preset slots, folded at the foot of Route (they cannot say which hold anything)
  _ownPresets(site) {
    let o = "";
    const own = [];
    for (const b of site.groups) if ((b.displays || []).length) for (const p of b.presets || []) own.push({ b, p });
    if (own.length) {
      const byBox = {};
      for (const x of own) (byBox[x.b.entry_id || x.b.title] = byBox[x.b.entry_id || x.b.title] || { b: x.b, ps: [] }).ps.push(x.p);
      o += `<details class="offl"><summary>▸ Presets stored on the boxes (${own.length})</summary><div class="say">The boxes do not say which of these hold anything; one that is empty does nothing.</div>`;
      for (const { b, ps } of Object.values(byBox)) o += `<div class="og">${esc(b.area ? b.area + " · " + kxWord(b.model) : kxWord(b.model))}</div><div class="prs">${ps.map((p) => `<button class="chip" data-act="press" data-e="${esc(p.button)}" data-n="${esc(p.name)}"${dead(this._s(p.button)) ? " disabled" : ""}>${esc(p.name)}</button>`).join("")}</div>`;
      o += `</details>`;
    }
    return o;
  }

  // the displays by video format (a display shows only sources of its own controller), with what else that format has
  _groups(cx) {
    const { site, sys, downs } = cx, gs = [];
    const g = (fmt, b) => {
      let x = gs.find((y) => y.fmt === (fmt || null));
      if (!x) gs.push(x = { fmt: fmt || null, models: [], ds: [], notes: [] });
      if (b && !x.models.includes(b)) x.models.push(b);
      return x;
    };
    for (const d of site.video) g(d.box.format, d.box.model).ds.push(d);
    for (const c of sys.ctls) {
      const x = g(c.b.format, c.b.model);
      if (!c.b.online) continue;
      if (c.empty) x.notes.push(`Nothing is paired with ${c.b.model} yet, so it has no sources or displays to show.`);
      else if (c.noDisplay) {
        const ss = site.srcs.filter((s) => s.box === c.b), live = ss.filter((s) => this._srcState(s)[2] === "Live");
        const names = ss.map((s) => s.show).join(" and ") || "Its source";
        x.notes.push(`${names} ${ss.length > 1 ? "are" : "is"} ${live.length === ss.length && ss.length ? "live" : "set up"}, but no decoder is paired with this controller, so ${ss.length > 1 ? "they have" : "it has"} no display to show on yet.`);
      }
    }
    for (const x of downs) if (!x.endpoint) g(x.format, x.model).notes.push(`${x.model}${x.host ? ` (${x.host})` : ""} is not answering, so its sources and displays are not shown.`);
    const rank = (f) => (f == null ? 99 : KX_FORMATS.includes(f) ? KX_FORMATS.indexOf(f) : 50);
    gs.sort((a, b) => rank(a.fmt) - rank(b.fmt));
    return gs;
  }

  _rcard(d) {
    const st = this._dec(d), busy = (this._busy || {})[d.zone], said = (this._said || {})[d.zone];
    const sel = !!(this._multi && this._multi.has(d.i));
    let line, lc;
    if (st.na) { line = "Not answering"; lc = "b"; }
    else if (st.screen === true) { line = "Screen connected"; lc = "ok"; }
    else if (st.screen === false) { line = "Screen not connected"; lc = "w"; }
    else if (st.off) { line = "Off"; lc = ""; }
    else { line = d.area || ""; lc = ""; }
    let now, dot = "", pc = "";
    if (busy) { now = `Switching to ${this._lab(d, busy)}…`; dot = "off"; }
    else if (said) { now = said; pc = " b"; dot = "b"; }
    else if (st.na) { now = "Cannot be switched now"; dot = "off"; }
    else if (st.none) { now = "Nothing on · pick a source"; dot = "off"; }
    else { const w = st.src ? this._srcState(st.src)[2] : ""; now = this._lab(d, st.cur); dot = w === "Offline" ? "b" : w === "No signal" ? "w" : ""; }
    const can = !!d.source && !st.na;
    return `<button class="rd${sel ? " on" : ""}" data-act="rpick" data-d="${d.i}" aria-label="${esc(d.name)}: ${this._multi ? "pick it" : "choose what it shows"}"${this._multi ? ` aria-pressed="${sel}"` : ""}${can ? "" : " disabled"}>${this._picBig(d, st)}`
      + `<span class="rb"><b class="dnm">${esc(d.name)}</b><span class="rs ${lc}">${esc(line)}</span><span class="rp${pc}"><span class="dot ${dot}"></span><span class="v">${esc(now)}</span><span class="c">${this._multi ? (sel ? "✓" : "+") : "›"}</span></span></span></button>`;
  }

  _routeTab(cx) {
    const { every } = cx, multi = this._multi;
    let o = this._banner(cx) + this._presetBar(cx);
    o += `<div class="lab">Displays<span class="sp"></span>${every.length > 1 ? `<button class="lk" data-act="multi">${multi ? "Cancel" : "Show on several"}</button>` : ""}</div>`;
    const gs = this._rgroups = this._groups(cx);
    if (every.length) o += `<div class="hint">${multi ? "Tap each display to pick it, then choose the source." : "Tap a display, then the source to show on it."}</div>`;
    gs.forEach((g, gi) => {
      const n = g.ds.filter((d) => d.source && !this._dec(d).na).length;
      if (gs.length > 1 || g.fmt) o += `<div class="fmh a" data-fmt="${esc(g.fmt || "")}"><b>${esc(g.fmt || "Other displays")}</b><span>${esc(g.models.slice().sort(kxSort).join(", "))}</span><span class="sp"></span>${n > 1 && !multi ? `<button class="lk" data-act="rall" data-v="${gi}">Show on all ${n}</button>` : ""}</div>`;
      if (g.ds.length) o += `<div class="rds">${g.ds.slice().sort((a, b) => kxSort(a.name, b.name)).map((d) => this._rcard(d)).join("")}</div>`;
      for (const t of g.notes) o += `<div class="say empty">${esc(t)}</div>`;
    });
    o += this._ownPresets(cx.site);
    if (multi) o += `<div class="armed"><span class="grow">${multi.size ? `${kxPlural(multi.size, "display")} picked` : "Tap the displays"}</span><button class="btn p" data-act="mgo"${multi.size ? "" : " disabled"}>Choose the source</button><button class="btn" data-act="multi">Cancel</button></div>`;
    return o;
  }

  // the second tap: the sources these displays can show, each with its live picture
  _rtiles(ds, cur) {
    const one = ds.length === 1 ? ds[0] : null;
    const list = one ? this._choices(one).map((x) => one.srcBy[x] || { name: x, show: x, box: one.box })
      : this._site.srcs.filter((s) => ds.some((d) => this._can(d, s)));
    this._rt = list;
    if (!list.length) return `<div class="say empty">No source can be shown here right now.</div>`;
    let o = `<div class="sgrid">`;
    list.forEach((s, i) => {
      const on = !!one && cur === s.name, w = s.state ? this._srcState(s)[2] : "";
      const set = this._setTo(s).filter((d) => d !== one);
      let sub;
      if (on) sub = "Showing now ✓";
      else if (!one) { const c = ds.filter((d) => this._can(d, s)).length; sub = c === ds.length ? `On all ${ds.length}` : `On ${c} of ${ds.length}`; }
      else if (w === "Offline") sub = "Not answering";
      else if (w === "No signal") sub = "No signal";
      else sub = set.length ? `On ${set.map((d) => d.name).join(", ")}` : w === "Live" ? "Live" : "Ready";
      o += `<button class="so${on ? " on" : ""}" data-act="rsrc" data-i="${i}" aria-label="${esc(s.show || s.name)}">${this._pic(s.state || s.preview ? s : null, "", null, s.show || s.name)}<span class="nm">${esc(s.show || s.name)}</span><span class="sl">${esc(sub)}</span></button>`;
    });
    return o + `</div>`;
  }

  _sheetHTML() {
    const sh = this._sheet;
    if (!sh || !["rpick", "rall", "rmulti"].includes(sh.kind)) return super._sheetHTML();
    const site = this._site;
    let o = `<div class="sheet" data-act="close"><div class="in" data-act="stay"><div class="grab"></div>`;
    const head = (t, s) => `<div class="sh"><div class="grow"><b>${esc(t)}</b><span>${esc(s)}</span></div><button class="btn" data-act="close">Done</button></div>`;
    if (sh.kind === "rpick") {
      const d = site.video[sh.d];
      if (!d) return "";
      const st = this._dec(d), sel = this._s(d.source);
      o += head(d.name, `${d.box.format ? d.box.format + " · " : ""}tap the source to show`);
      o += this._rtiles([d], st.none ? null : st.cur);
      const nothing = ((sel && sel.attributes.options) || []).find((x) => NOTHING.has(String(x).toLowerCase()));
      if (nothing) o += `<button class="opt blank" data-act="option" data-e="${esc(d.source)}" data-v="${esc(nothing)}" data-n="${esc(d.name)}: blank">Nothing (blank the screen)${st.none && st.cur ? '<span class="tk">✓</span>' : ""}</button>`;
      const parts = (d.parts || []).filter((x) => PART_WORDS[x]);
      o += `<button class="opt" data-act="open" data-d="${d.i}"><span>${parts.includes("audio") ? "Sound from another source" : "More for this display"}<span class="d">${parts.includes("audio") ? "Also its screen, volume and quick picks" : "Its screen, volume and quick picks"}</span></span></button>`;
      const others = site.srcs.filter((s) => s.box !== d.box).map((s) => s.show);
      if (others.length) o += `<div class="foot">${esc(others.join(", ").replace(/, ([^,]*)$/, " and $1"))} ${others.length > 1 ? "are other formats: they" : "is another format: it"} cannot show on this display.</div>`;
    } else {
      const ds = this._targets(sh);
      if (!ds.length) return "";
      const g = sh.kind === "rall" ? (this._rgroups || [])[sh.g] : null;
      o += head(g ? `${g.fmt || "Every display"}` : kxPlural(ds.length, "display"), `tap the source to show on ${ds.length === 1 ? "it" : g ? `all ${ds.length}` : "them"}`);
      o += this._rtiles(ds, null);
    }
    return o + `</div></div>`;
  }

  _targets(sh) {
    const site = this._site;
    if (!sh) return [];
    if (sh.kind === "rpick") return [site.video[sh.d]].filter(Boolean);
    if (sh.kind === "rall") return (((this._rgroups || [])[sh.g] || {}).ds || []).filter((d) => d.source && !this._dec(d).na);
    return [...(this._multi || [])].map((i) => site.video[i]).filter(Boolean);
  }

  // Network: how each encoder, decoder and stream is doing. The network itself is KanexPro Patrol's page.
  _avNetwork(cx) {
    const pat = this._pat, patrol = _pages.patrol || !!pat;
    const link = (t, tab) => `<button class="lk in" data-act="go" data-v="/kanexpro-patrol">${t} ›</button>`;
    let o = `<div class="say intro"><b>How each encoder, decoder and stream is doing.</b> The network itself (every device, switches, IGMP, security) is on ${patrol ? link("KanexPro Patrol") : "KanexPro Patrol, once it is set up"}</div>`;
    o += this._banner(cx).replace(/<button class="lk" data-act="htab"[^>]*>[^<]*<\/button>/, "");
    o += this._netTop(false) + this._netBoxes(cx.sys, cx.downs) + this._netExtra();
    const sws = (pat && pat.avoip && pat.avoip.switches) || [];
    let ig;
    if (!pat) ig = "Not checked: KanexPro Patrol reads the switches.";
    else if (this._patNew()) ig = "Not checked yet: the first check has not finished.";
    else if (!sws.length) ig = "Not checked: no switch is read yet.";
    else ig = sws.map((sw) => { const g = sw.igmp || {}, sn = g.snoop_global != null ? g.snoop_global : g.snoop_vlan; return `${sw.name || sw.host}: snooping ${sn === true ? "on" : sn === false ? "off" : "not read"}, querier ${g.querier_enable === true ? "on" : g.querier_enable === false ? "off" : "not read"}`; }).join(" · ");
    o += `<div class="card2"><h3>Multicast (IGMP)</h3><div class="say">${esc(ig)} The same reading as on KanexPro Patrol, where the switch is added.</div>${patrol ? `<div class="row">${link("Patrol › IGMP")}</div>` : ""}</div>`;
    return o;
  }

  _act(ds, e, el) {
    const a = ds.act, stop = () => { if (e && e.stopPropagation) e.stopPropagation(); };
    const draw = () => { this._sig = null; this._render(); };
    if (a === "go") { stop(); kxGo(ds.v); return; }
    if (a === "rpick") {
      stop();
      const i = +ds.d;
      if (this._multi) { this._multi.has(i) ? this._multi.delete(i) : this._multi.add(i); this._multi = new Set(this._multi); }
      else this._sheet = { kind: "rpick", d: i };
      draw(); return;
    }
    if (a === "multi") { stop(); this._multi = this._multi ? null : new Set(); draw(); return; }
    if (a === "mgo") { stop(); if (this._multi && this._multi.size) this._sheet = { kind: "rmulti" }; draw(); return; }
    if (a === "rall") { stop(); this._sheet = { kind: "rall", g: +ds.v }; draw(); return; }
    if (a === "rsrc") {
      stop();
      const s = (this._rt || [])[+ds.i], sh = this._sheet, tg = this._targets(sh);
      this._sheet = null;
      if (sh && sh.kind === "rmulti") this._multi = null;
      if (!s || !tg.length) { draw(); return; }
      if (!tg.some((d) => this._can(d, s))) { this._say("That source cannot show there"); draw(); return; }
      this._route(tg, s); return;   // kanexpro.route: sent, read back from the box, said on each display's card
    }
    if (a === "htab") this._multi = null;
    super._act(ds, e, el);
  }
}

// a box's kind in words, for the KanexPro page's list (the same split as view.py kind_of, by model for a box not started)
const LAN_KINDS = [["matrix", "Matrix switchers", "MX", "Matrix switcher"], ["switcher", "Switchers", "SW", "Switcher"], ["audio", "Amplifiers and audio", "AMP", "Amplifier"],
  ["panel", "Control", "CR", "Control"], ["box", "Other boxes", "BOX", "KanexPro box"]];
function kxLanKind(b) {
  if (b.kind && LAN_KINDS.some((k) => k[0] === b.kind)) return b.kind;
  const m = String(b.model || "").toUpperCase();
  return /^(AUD|DSP|AMP)/.test(m) ? "audio" : /^(MMX|HDMX|MX)/.test(m) ? "matrix" : /^(SW|COL)/.test(m) ? "switcher" : /^CR/.test(m) ? "panel" : "box";
}

class KanexProLan extends KanexProHome {
  _pickBoxes(all) { return super._pickBoxes(all).filter((b) => !kxIsAv(b)); }
  _downs() { return super._downs().filter((x) => !x.av); }
  _css() { return ACSS; }
  _pageCls() { return " ln"; }
  _tabs() { return []; }
  _sigOf(h) { return [super._sigOf(h), this._lbox || "", this._lkind || "", JSON.stringify(_down), JSON.stringify(_pages), (this._site ? this._site.tops : []).map((b) => b.online).join("")].join("^"); }
  set hass(h) { super.hass = h; if (this._lel) this._lel.hass = h; }

  _rows(cx) {
    const rows = cx.site.tops.map((b) => ({ b, id: b.entry_id, name: kxBoxName(b), model: b.model, host: b.host || "", kind: kxLanKind(b), online: !!b.online }));
    for (const x of cx.downs) rows.push({ b: null, id: x.entry_id, name: x.model, model: x.model, host: x.host || "", kind: kxLanKind(x), online: false, down: x });
    return rows.sort((p, q) => kxSort(p.name, q.name));
  }

  _head(cx) {
    const h = this._hass, rows = this._rows(cx), bad = rows.filter((r) => !r.online).length;
    const where = (this._config || {}).title || (h.config && h.config.location_name) || "Home";
    const m = !rows.length ? `<span class="dot off"></span>No boxes set up here` : `<span class="dot${bad ? " w" : ""}"></span>${kxPlural(rows.length, "box").replace("boxs", "boxes")} · ${bad ? `${bad} not answering` : rows.length === 1 ? "answering" : "all answering"}`;
    return `<div class="top">${this._menu ? `<button class="menu" data-act="menu" aria-label="Menu">${KX_MENU}</button>` : ""}<img src="${MARK}" alt="KanexPro"><div class="grow"><div class="ey">KanexPro</div><div class="t">${esc(where)}</div><div class="m">${m}</div></div></div>`;
  }

  _body(tab, cx) {
    const rows = this._rows(cx), av = _pages.av ? ` AV over IP routing is on <button class="lk in" data-act="go" data-v="/kanexpro-avoip">KanexPro AVOIP ›</button>` : "";
    this._lcur = null;
    if (!rows.length) {
      return `<div class="card2 emp"><h3>No other KanexPro boxes here yet</h3><div class="say">This page has your KanexPro switchers, amplifiers and control boxes, each with its own controls. Add one and it appears here.</div>`
        + `<div class="row"><button class="btn p" data-act="go" data-v="/config/integrations/dashboard/add?domain=kanexpro">Add a KanexPro box</button></div>${av ? `<div class="say">${av}</div>` : ""}</div>`;
    }
    const cur = rows.length === 1 ? rows[0] : rows.find((r) => r.id === this._lbox && r.b) || null;
    let o = `<div class="say intro">Your KanexPro switchers, amplifiers and control boxes.${rows.length > 1 && !cur ? " Tap a box for its controls." : ""}${av}</div>`;
    if (cur) {
      if (rows.length > 1) o += `<button class="lk back" data-act="lbox" data-v="">‹ All ${rows.length} boxes</button>`;
      return o + this._lboxHTML(cur, cx);
    }
    const kinds = LAN_KINDS.map(([k, label, ic, one]) => ({ k, label, ic, one, rows: rows.filter((r) => r.kind === k) })).filter((x) => x.rows.length);
    const pick = kinds.some((x) => x.k === this._lkind) ? this._lkind : "";
    if (kinds.length > 1) o += `<div class="prs" role="group" aria-label="Kind of box" style="margin:0 0 6px"><button class="chip${pick ? "" : " on"}" data-act="lkind" data-v="" aria-pressed="${!pick}">All ${rows.length}</button>${kinds.map((x) => `<button class="chip${pick === x.k ? " on" : ""}" data-act="lkind" data-v="${x.k}" aria-pressed="${pick === x.k}">${esc(x.label)} ${x.rows.length}</button>`).join("")}</div>`;
    for (const x of kinds) {
      if (pick && pick !== x.k) continue;
      o += `<div class="lab">${esc(x.label)}</div><div class="card2 lst">`;
      for (const r of x.rows) {
        const s = r.online ? "Answering" : r.down && r.down.state === "error" ? "Not started" : "Not answering";
        o += `<button class="bx lb${r.online ? "" : " off"}" data-act="lbox" data-v="${esc(r.id)}"${r.b ? "" : " disabled"} aria-label="${esc(r.name)}"><span class="ic">${x.ic}</span><span style="min-width:0"><b>${esc(r.name)}</b><span class="d">${esc(r.name === r.model ? x.one : r.model)}${r.host ? ` · ${esc(r.host)}` : ""}</span></span><span class="s ${r.online ? "ok" : "b"}">${s}${r.b ? " ›" : ""}</span></button>`;
      }
      o += `</div>`;
    }
    return o;
  }

  // one box: who it is, then its own controls (an amplifier's outputs here; any other box's card)
  _lboxHTML(r, cx) {
    const k = LAN_KINDS.find((x) => x[0] === r.kind) || LAN_KINDS[4];
    let o = `<div class="card2 au2"><div class="bx lbh${r.online ? "" : " off"}"><span class="ic">${k[2]}</span><span style="min-width:0"><b>${esc(r.name)}</b><span class="d">${esc(r.name === r.model ? k[3] : r.model)}${r.host ? ` · ${esc(r.host)}` : ""}</span></span><span class="s ${r.online ? "ok" : "b"}">${r.online ? "Answering" : "Not answering"}</span>${r.b ? this._renBtn("box", r.b.entry_id, null, r.name, false, r.model) : ""}</div>`;
    if (!r.b) return o + `<div class="say">Home Assistant keeps trying to reach it; its controls appear here when it answers.</div></div>`;
    const bi = cx.site.audio.indexOf(r.b);
    if (bi >= 0) return o + this._audioBox(r.b, bi) + `</div>`;
    this._lcur = r.b;
    return o + `</div><div id="lhost"></div>`;
  }

  _after() {
    const host = this.shadowRoot && this.shadowRoot.querySelector("#lhost"), b = this._lcur;
    if (!host || !b) return;
    if (!this._lel || this._lelFor !== b.entry_id) { this._lel = document.createElement("kanexpro-card"); this._lel.setConfig({ theme: (this._config || {}).theme }); this._lelFor = b.entry_id; }
    this._lel.boxes = (this._all || []).filter((x) => x === b || x.parent === b.entry_id);
    this._lel.hass = this._hass;
    host.appendChild(this._lel);
  }

  _act(ds, e, el) {
    const a = ds.act, stop = () => { if (e && e.stopPropagation) e.stopPropagation(); };
    if (a === "go") { stop(); kxGo(ds.v); return; }
    if (a === "lbox") { stop(); this._lbox = ds.v || null; this._sig = null; this._render(); return; }
    if (a === "lkind") { stop(); this._lkind = ds.v || ""; this._sig = null; this._render(); return; }
    super._act(ds, e, el);
  }
}

if (!customElements.get("kanexpro-route")) customElements.define("kanexpro-route", KanexProRoute);
if (!customElements.get("kanexpro-routing-card")) customElements.define("kanexpro-routing-card", KanexProRouting);
if (!customElements.get("kanexpro-card")) customElements.define("kanexpro-card", KanexProCard);
if (!customElements.get("kanexpro-home-card")) customElements.define("kanexpro-home-card", KanexProHome);
if (!customElements.get("kanexpro-avoip-card")) customElements.define("kanexpro-avoip-card", KanexProAvoip);
if (!customElements.get("kanexpro-lan-card")) customElements.define("kanexpro-lan-card", KanexProLan);
if (!customElements.get("kanexpro-panel")) customElements.define("kanexpro-panel", KanexProPanel);
window.customCards = window.customCards || [];
if (!window.customCards.some((c) => c.type === "kanexpro-card")) {
  window.customCards.push({ type: "kanexpro-card", name: "KanexPro", description: "KanexPro boxes: displays with what each shows, sources, presets and video walls.", preview: false });
}
if (!window.customCards.some((c) => c.type === "kanexpro-routing-card")) {
  window.customCards.push({ type: "kanexpro-routing-card", name: "KanexPro routing", description: "Tap a source, then a display, a room or every display. Presets and video wall layouts.", preview: false });
}
if (!window.customCards.some((c) => c.type === "kanexpro-avoip-card")) {
  window.customCards.push({ type: "kanexpro-avoip-card", name: "KanexPro AVOIP", description: "AV over IP: tap a display, then the source to show on it. Presets, sources, displays, and how each box is doing.", preview: false });
  window.customCards.push({ type: "kanexpro-lan-card", name: "KanexPro boxes", description: "Your KanexPro amplifiers, switchers and control boxes, each with its own controls.", preview: false });
}
if (!window.customCards.some((c) => c.type === "kanexpro-home-card")) {
  window.customCards.push({ type: "kanexpro-home-card", name: "KanexPro home", description: "Rooms, sources, displays, audio and every box by controller: tap a source, then a display or a room.", preview: false });
}
window.KANEXPRO_CARD = KX_VERSION;
