{
const $ = (id) => document.getElementById(id), N = FT.N, TAU = Math.PI * 2;
let C = SCHEMES.graphite;
const UI = '"Instrument Sans", system-ui, sans-serif', still = matchMedia("(prefers-reduced-motion: reduce)").matches;
const clamp = (x, a, b) => Math.min(b, Math.max(a, x)), mix = (a, b, k) => a + (b - a) * k;
const rgb = (h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16));
const ramp = (stops) => { const c = stops.map(rgb); return (v) => { const x = clamp(v, 0, 1) * (c.length - 1), i = Math.min(c.length - 2, Math.floor(x)); return c[i].map((p, k) => Math.round(mix(p, c[i + 1][k], x - i))); }; };
let heat = () => [0, 0, 0]; const css = (a) => `rgb(${a})`;
const num = (v) => (v >= 1000 ? Math.round(v).toLocaleString("en-US") : v >= 10 || v === 0 ? String(Math.round(v)) : String(+v.toFixed(v < 1 ? 2 : 1)));
const dur = (s) => (s < 1 ? `${Math.round(s * 1000)} ms` : s < 100 ? `${+s.toFixed(s < 10 ? 1 : 0)} s` : s < 5400 ? `${Math.round(s / 60)} min` : `${+(s / 3600).toFixed(1)} h`);

// ---------------------------------------------------------------- state
let key = "checkout", tune = TUNES[key], model, out, base, max = {}, err = null, modelText = "";
let on = !still, T = 108, ti = 108, synth = null, audio = null, lastStep = -1, focus = { name: "pricing", key: "servers" }, typing = 0, touring = 0, small = false, open = null, scheme = "graphite", layout = "patch";
let moved = {}, hover = null, drag = null, linked = null, flash = {}, wire = null, mouse = { x: -1, y: -1 };
const ranges = {}, rings = {}, cables = {}, falling = [];
const LAYOUTS = { patch: "Patch", flow: "Flow", matrix: "Matrix", tracks: "Tracks", reef: "Reef", sketches: "Sketches" }, BOARD = { matrix: true, tracks: true, reef: true, sketches: true }; // here the modules are drawn another way, and the open one gets a card
const NOISES = typeof SOUNDS === "undefined" ? {} : SOUNDS; let noise = Object.keys(NOISES)[0];
const seconds = () => (layout === "tracks" || synth?.grid ? TRK.SECONDS : 40); // one pass over the window

// ---------------------------------------------------------------- the score
CodeMirror.defineMode("score", () => ({
  startState: () => ({ q: false }),
  token(s, st) {
    if (st.q) { if (s.eat('"')) { st.q = false; return "string"; } if (s.match(/^\d*\.?\d+(ms|s|m|h)?(?![A-Za-z])/)) return "number"; if (s.match(/^[A-Za-z_]\w*/)) return "target"; s.next(); return "op"; }
    if (s.eatSpace()) return null; if (s.match("//")) { s.skipToEnd(); return "comment"; } if (s.eat('"')) { st.q = !!s.string.indexOf('"', s.pos) + 1 > 0; return "string"; }
    if (s.match(/^\d*\.?\d+/)) return "number"; if (s.match(/^[A-Za-z]\w*(?=\s*:)/)) return "label"; if (s.match(/^_\w+/)) return "lens"; if (s.match(/^[A-Za-z]\w*/)) return "method"; s.next(); return "op";
  },
}));
const cm = CodeMirror($("code"), { mode: "score", lineWrapping: true, viewportMargin: Infinity, indentUnit: 2, inputStyle: "contenteditable", extraKeys: { Tab: false, "Shift-Tab": false } });
cm.getWrapperElement().setAttribute("aria-label", "Score");
let marks = [], wrong = null, nowKey = "", lenses = {};
const at = (i) => cm.posFromIndex(i);
const put = (s, e, str) => cm.replaceRange(str, at(s), at(e), "+patch");
const fresh = () => modelText === cm.getValue();

function recompile() {
  const text = cm.getValue(); if (wrong) { wrong.clear(); wrong = null; }
  try { const m = FT.compile(text), o = FT.run(m); model = m; out = o; modelText = text; err = null; } catch (e) { err = e; if (!("pos" in e)) console.error(e); }
  if (err && !typing) { const p = Math.min(err.pos ?? 0, text.length); wrong = cm.markText(at(p), at(Math.min(text.length, p + Math.max(1, (/^\w+/.exec(text.slice(p)) || [""])[0].length))), { className: "wrong" }); }
  $("error").textContent = err && !typing ? `${err.message}. The last working version is still playing.` : "";
  if (err) return;
  if (!base) { base = out; max = {}; for (const n of model.order) max[n.name] = Math.max(...out.r[n.name].arr) || 1; }
  for (const n of model.order) max[n.name] ??= Math.max(1e-6, ...out.r[n.name].arr);
  nowKey = ""; place(); syncLenses(); plan();
  for (const b of $("tries").children) b.setAttribute("aria-pressed", String(isOn(tune.tries[b.dataset.i])));
}
cm.on("change", recompile);
cm.on("cursorActivity", () => { if (!cm.hasFocus() || !model || !fresh()) { return; } const i = cm.indexFromPos(cm.getCursor()); hover = model.nodes.find((n) => i >= n.st.s && i <= n.st.e)?.name || null; });

function syncLenses() {
  const want = {}; for (const n of model.nodes) n.lenses.forEach((l) => { want[`${n.name} ${l.kind}`] = { n: n.name, kind: l.kind, line: at(l.pos).line }; });
  for (const k in lenses) { const w = lenses[k].w; if (!want[k] || cm.getLineNumber(w.line) !== want[k].line) { w.clear(); delete lenses[k]; } }
  for (const k in want) if (!lenses[k]) { const d = document.createElement("div"); d.className = "lens"; const c = document.createElement("canvas"); d.append(c); lenses[k] = { ...want[k], c, w: cm.addLineWidget(want[k].line, d) }; }
}
function markNow() {
  if (!fresh() || err) return; const spans = [];
  for (const n of model.nodes) for (const k in n.p) if (!n.p[k].flat) { const g = n.p[k].segs.find((s) => (ti + 0.5) / N < s.b); if (g) spans.push([g.s, g.e]); }
  const k = spans.join(";"); if (k === nowKey) return; nowKey = k;
  cm.operation(() => { marks.forEach((m) => m.clear()); marks = spans.map(([s, e]) => cm.markText(at(s), at(e), { className: "now" })); });
}
function link(name) {
  if (name === linked) return; linked = name;
  cm.operation(() => { cm.eachLine((l) => cm.removeLineClass(l, "wrap", "linked")); const n = name && fresh() && model.by[name]; if (n && !cm.hasFocus()) cm.scrollIntoView({ from: at(n.st.s), to: at(n.st.e) }, 30); if (n) for (let i = at(n.st.s).line; i <= at(n.st.e).line; i++) cm.addLineClass(i, "wrap", "linked"); });
}

// ---------------------------------------------------------------- edits that write the score
const arg = (n, fn, i = 0) => n.calls[fn]?.args[i];
const FN = { servers: "service", takes: "takes", timeout: "timeout", retry: "retry", limit: "limit", breaker: "breaker", level: "demand" };
const UNITS = { ms: 0.001, s: 1, m: 60, h: 3600 };
function word(v, unit, whole) { const x = v / (UNITS[unit] || 1); return (whole ? String(Math.max(0, Math.round(x))) : String(+x.toPrecision(2))) + unit; }
function setValue(name, k, v) { const n = model.by[name], g = n.p[k].segs[0]; put(g.s, g.e, word(v, g.unit, k === "servers" || (k === "limit" && v < 100))); }
function addCall(n, code) { const cs = n.st.calls.filter((c) => c.fn[0] !== "_"), p = cs[cs.length - 1].e; put(p, p, code); }
function dropCall(n, fn) { const c = n.calls[fn]; if (c) put(c.start, c.e, ""); }
const barsOut = (a) => (a.num ? [a.s, a.e] : [a.s - 1, a.e + 1]);
function toggle(name, fn) {
  const n = model.by[name]; if (n.calls[fn]) return dropCall(n, fn);
  const o = out.r[name], cap = Math.max(...o.served) || 1, tmo = n.calls.timeout ? "" : `\n  .timeout("${Math.round(model.bin * 3)}s")`;
  const wait = n.p.timeout ? n.p.timeout.segs[0].v : model.bin * 3;
  addCall(n, { limit: `\n  .limit(${+(cap * wait * 0.85).toPrecision(2)})`, breaker: `${tmo}\n  .breaker(0.5)`, cancel: `${tmo}.cancel()`, retry: `${tmo}.retry(0.5)` }[fn]);
}
function rewire(n, edges) {
  if (!edges.length) return dropCall(n, "to"); const g = {}; for (const e of edges) (g[e.group] ??= []).push(e.raw);
  const str = Object.values(g).map((x) => x.join(" | ")).join(", "), a = arg(n, "to"); if (a) put(a.s, a.e, str); else addCall(n, `.to("${str}")`);
}
function isOn(t) { const n = model.by[t.node]; if (!n) return false; if (!t.arg) return !!n.calls[t.fn]; const a = arg(n, t.arg[0], t.arg[1]); return !!a && a.str === t.to.replace(/"/g, ""); }
function type(pos, str) {
  return new Promise((done) => {
    const me = ++typing; let i = 0, m = null;
    const go = () => { if (i < str.length) { put(pos + i, pos + i, str[i]); i++; if (m) m.clear(); m = cm.markText(at(pos), at(pos + i), { className: "fresh" }); setTimeout(go, still ? 0 : 38); } else { if (typing === me) typing = 0; recompile(); setTimeout(() => m && m.clear(), 1600); done(); } };
    go();
  });
}
async function attempt(t) {
  if (typing || err) return; const n = model.by[t.node]; if (!n) return; if (small || BOARD[layout]) { open = t.node; place(); }
  if (!t.arg) { if (n.calls[t.fn]) return dropCall(n, t.fn); focus = { ...focus }; const cs = n.st.calls.filter((c) => c.fn[0] !== "_"); return type(cs[cs.length - 1].e, t.code); }
  const a = arg(n, ...t.arg); if (!a) return; const old = FT.compile(tune.text).by[t.node], o = arg(old, ...t.arg), [s, e] = barsOut(a), str = isOn(t) ? (o.num ? o.str : `"${o.str}"`) : t.to;
  if (FN[Object.keys(FN).find((k) => FN[k] === t.arg[0])] && n.p[t.arg[0] === "service" ? "servers" : t.arg[0]]?.flat) focus = { name: t.node, key: t.arg[0] === "service" ? "servers" : t.arg[0] };
  put(s, e, ""); typing++; recompile(); return type(s, str);
}

// ---------------------------------------------------------------- running every setting ahead of time, a few milliseconds a frame
const DIALS = ["servers", "takes", "timeout", "retry", "limit"], RINGS = 23, ROWS = 46;
let jobs = [], spec = { rows: null, sig: "", img: null, done: 0 }, ms = 0;
function range(name, k, v) {
  const id = `${key} ${name} ${k}`; if (ranges[id] && v >= ranges[id].a && v <= ranges[id].b) return ranges[id];
  if (k === "retry") return (ranges[id] = { a: 0, b: 0.95, log: false });
  const f = { servers: [0.4, 2.4], takes: [0.3, 3], timeout: [0.3, 6], limit: [0.05, 2] }[k] || [0.2, 4], x = v || 1;
  return (ranges[id] = { a: k === "servers" ? Math.max(1, Math.floor(x * f[0])) : x * f[0], b: k === "servers" ? Math.max(6, Math.ceil(x * f[1])) : x * f[1], log: true });
}
const toV = (r, u) => (r.log ? r.a * Math.pow(r.b / r.a, u) : mix(r.a, r.b, u)), toU = (r, v) => clamp(r.log ? Math.log(v / r.a) / Math.log(r.b / r.a) : (v - r.a) / (r.b - r.a), 0, 1);
const neat = (k, v) => (k === "servers" ? Math.max(1, Math.round(v)) : k === "retry" ? Math.round(v * 20) / 20 : +v.toPrecision(2));
function plan() {
  jobs = []; const m = model;
  const f = m.by[focus.name]?.p[focus.key]; if (!f?.flat) { const n = m.order.find((x) => x.kind === "service" && x.p.servers.flat) || null; focus = n ? { name: n.name, key: "servers" } : null; }
  if (focus) {
    const g = m.by[focus.name].p[focus.key].segs[0], r = range(focus.name, focus.key, g.v), sig = `${key}${focus.name}${focus.key}${r.a}${r.b}` + modelText.slice(0, g.s) + "#" + modelText.slice(g.e);
    if (sig !== spec.sig) spec = { sig, r, rows: Array(ROWS).fill(null), name: focus.name, key: focus.key, max: spec.max || 1, dirty: true, metric: m.hasTimeout };
    for (let j = 0; j < ROWS; j++) if (!spec.rows[(j * 17) % ROWS]) jobs.push({ go: ((s, q) => () => { const o = FT.run(m, { name: s.name, key: s.key, value: neat(s.key, toV(s.r, q / (ROWS - 1))) }); s.rows[q] = { v: s.metric ? o.loss : o.line, lost: o.lost, mean: o.meanLine }; s.dirty = true; })(spec, (j * 17) % ROWS) });
  }
  for (const n of m.order) if (n.kind === "service" && ((!small && !BOARD[layout]) || n.name === open)) for (const k of DIALS) if (n.p[k]?.flat) {
    const g = n.p[k].segs[0], r = range(n.name, k, g.v), id = `${n.name} ${k}`, sig = `${key}${r.a}${r.b}` + modelText.slice(0, g.s) + "#" + modelText.slice(g.e); if (rings[id]?.sig === sig && rings[id].done) continue;
    const ring = (rings[id] = { sig, v: rings[id]?.v || null }); const raw = [];
    for (let j = 0; j < RINGS; j++) jobs.push({ go: () => { const o = FT.run(m, { name: n.name, key: k, value: neat(k, toV(r, j / (RINGS - 1))) }); raw[j] = m.hasTimeout ? o.lost * 1.5 : o.meanLine; if (j === RINGS - 1) { const lo = Math.min(...raw), hi = Math.max(...raw); ring.idle = m.hasTimeout ? hi - lo < 0.06 : hi < lo * 1.05 + 1; ring.v = m.hasTimeout ? raw : raw.map((x) => (hi > lo * 1.02 ? (x - lo) / hi : 0)); ring.done = true; } } });
  }
}
function work() { const t0 = performance.now(); let n = 0; while (jobs.length && performance.now() - t0 < 7) { jobs.shift().go(); n++; } if (n > 2) ms = mix(ms || (performance.now() - t0) / n, (performance.now() - t0) / n, 0.2); }

// ---------------------------------------------------------------- the patch
// Two sizes. "Full" modules carry their dials; "small" ones keep the name, load, line and history, and open when clicked.
const pc = $("patch"), px = pc.getContext("2d"), TOP = 34, FULL = { w: 184, h: { demand: 140, service: 160, queue: 92, answers: 140 }, gx: 34, gy: 34 }, SMALL = { w: 132, h: 52, gx: 26, gy: 36 };
let scale = 1, cols = 4, hits = [], spots = {}, dpr = 1;
function size(c, h) { const w = c.clientWidth, r = Math.min(3, devicePixelRatio || 1); if (c.width !== Math.round(w * r) || c.height !== Math.round(h * r)) { c.width = Math.round(w * r); c.height = Math.round(h * r); c.style.height = `${h}px`; } dpr = r; return w; }
const kindOf = (name) => (name === "answers" ? "answers" : model.by[name].kind);
const isSmall = (name) => small && name !== open;
let goal = {}, goalScale = 1, morph = 0, slotGoal = {}, slots = {}, flowNow = null, flowSeen = {}, mx = null, tk = null, wd = null, songNow = null;
const song = () => (songNow?.out === out ? songNow : (songNow = { out, list: TRK.song(model, out) })).list;
const at_ = (name) => {
  if (WORLDS[layout]) return name === open && wd.card ? { ...wd.card, sm: false } : { sm: true, ...(WORLDS[layout].box?.[name] || { x: -99, y: -99, w: 1, h: 1 }) };
  if (BOARD[layout]) { const m = layout === "matrix" ? mx : tk; return name === open && m.card ? { ...m.card, sm: false } : name === "answers" && m.answers ? { sm: true, ...m.answers } : { x: 0, y: m.top + (m.row[name] ?? 0) * m.ch, w: m.label, h: m.ch, sm: true }; }
  const s = spots[name], sm = isSmall(name), w = sm ? SMALL.w : FULL.w, h = sm ? SMALL.h : FULL.h[kindOf(name)]; if (!small || sm || layout === "flow") return { x: s.x, y: s.y, w, h, sm };
  return { x: clamp(s.x - 26, 4, pc.clientWidth / scale - w - 4), y: clamp(s.y - 8, 22, Math.max(22, pc.clientHeight / scale - h - 14)), w, h, sm };
};
const names_ = () => { const a = model.order.map((n) => n.name); a.splice(1, 0, "answers"); return a; };
// Every layout answers with the size it needs and where each module goes. Modules glide there.
function place(jump) {
  const box = pc.parentElement; box.style.minHeight = "0px"; const w = box.clientWidth || 900, h = Math.max(box.clientHeight, w < 700 ? 380 : 538), L = { patch: placePatch, flow: placeFlow, matrix: placeMatrix, tracks: placeTracks, reef: placeWorld, sketches: placeWorld }[layout](w, h);
  box.style.minHeight = `${Math.round(L.h)}px`; const wide = L.w > w + 1; pc.style.width = wide ? `${Math.round(L.w)}px` : ""; box.classList.toggle("wide", wide); if (!wide) box.scrollLeft = 0; size(pc, Math.max(Math.round(L.h), box.clientHeight));
  goal = L.spots; goalScale = L.scale; slotGoal = L.slots || {}; for (const n in spots) if (!goal[n]) delete spots[n]; for (const n in goal) if (!spots[n] || jump || still) spots[n] = { ...goal[n] }; if (jump || still) { scale = goalScale; slots = {}; morph = layout === "flow" ? 1 : 0; }
}
function placePatch(w, tall) {
  const S = small ? SMALL : FULL, cw = S.w + S.gx, rh = (small ? SMALL.h : FULL.h.service) + S.gy, names = names_();
  const own = 1 + Math.max(...names.map((n) => tune.pos[n]?.[0] ?? 0)), fits = w / (own * cw) >= 0.86, three = !fits && tune.pos3 && w / (3 * cw) >= 0.86; cols = fits ? own : three ? 3 : clamp(Math.floor(w / (cw * 0.92)), 1, own);
  const used = new Set(), cell = {}, take = (n, c) => { cell[n] = c; used.add(String(c)); };
  if (fits || three) { for (const n of names) if (tune.pos[n]) take(n, (three && tune.pos3[n]) || tune.pos[n]); for (const n of names) if (!cell[n]) { let i = 0, c; do { c = [cols - 1 - (i % cols), Math.floor(i / cols)]; i++; } while (used.has(String(c))); take(n, c); } } else names.forEach((n, i) => take(n, [i % cols, Math.floor(i / cols)]));
  const rows = 1 + Math.max(...Object.values(cell).map((c) => c[1])), sc = clamp(w / (cols * cw + 8), 0.8, 1.3), x0 = cols === 1 ? 8 : (w / sc - (cols * cw - S.gx)) / 2, need = (rows * rh + 16) * sc, h = Math.max(need, tall), pitch = clamp((h / sc - 16) / rows, rh, rh + 46), out = {};
  for (const n of names) out[n] = moved[n] || { x: x0 + cell[n][0] * cw, y: TOP + cell[n][1] * pitch }; return { w, h: need, scale: sc, spots: out };
}
function placeFlow(w, tall) {
  const names = names_(), head = (n) => (n !== "answers" && model.by[n].p.retry ? (small ? 16 : 28) : 0), tallOf = (n, op) => (small && !(op && n === open) ? SMALL.h : FULL.h[kindOf(n)]) + head(n);
  const links = model.order.flatMap((n) => n.edges.map((e) => ({ from: n.name, to: e.to, key: `${n.name}>${e.to}` }))), sig = JSON.stringify([key, small, names, links.map((l) => l.key), names.map((n) => head(n))]);
  if (!flowSeen[sig]) flowSeen[sig] = LAY.flow(names.map((n) => ({ id: n, col: n === "answers" ? 0 : model.by[n].depth, h: tallOf(n), port: (small ? 26 : 30) + head(n), last: n === "answers" })), links, small ? 24 : 30, flowNow?.of === key + small ? flowNow.f : null);
  const f = flowSeen[sig]; flowNow = { of: key + small, f }; cols = Math.max(2, f.cols.length); const colW = f.cols.map((l) => Math.max(...l.map((n) => (n.slot ? 0 : small && n.id !== open ? SMALL.w : FULL.w)))), sum = colW.reduce((a, b) => a + b, 0), least = sum + (small ? 44 : 50) * (f.cols.length - 1) + 24;
  const height = (n) => (n.slot ? n.h : tallOf(n.id, true)), fit = LAY.room(f, height, 1), sc = clamp(Math.min(w / least, Math.max(0.86, (tall - 42) / fit.height)), 0.8, 1.3), W = Math.max(w, least * 0.8) / sc, gap = Math.min(small ? 120 : 150, (W - 24 - sum) / Math.max(1, f.cols.length - 1));
  const spare = (tall / sc - 42) / fit.height, stretch = clamp(spare, 1, 1.5), g = stretch > 1.01 ? LAY.room(f, height, stretch) : fit, y0 = Math.max(14, (tall / sc - 14 - g.height) / 2), xs = []; let x = (W - sum - gap * (f.cols.length - 1)) / 2; for (const c of colW) { xs.push(x); x += c + gap; }
  const out = {}, sl = {}; for (const n of names) out[n] = { x: xs[f.col[n]], y: y0 + g.y[n] + head(n) }; for (const k in f.slots) sl[k] = f.slots[k].map((q) => ({ x0: xs[q.col], x1: xs[q.col] + colW[q.col], y: y0 + g.y[q.id] + q.port }));
  return { w: Math.max(w, W * sc), h: (g.height + 42) * sc, scale: sc, spots: out, slots: sl };
}
function placeMatrix(w, tall) {
  cols = 2; const order = LAY.chain(model.order), up = order.filter((n) => n.kind !== "demand"), D = order.length - up.length, nr = order.length, nc = up.length, label = w < 600 ? 112 : 150; px.font = `400 10.5px ${UI}`;
  const long = Math.max(...up.map((n) => px.measureText(n.name).width)), cw0 = clamp((w - label - 12) / nc, 22, 112), turn = long + 12 > cw0, cw = turn ? clamp((w - label - 48) / nc, 22, 112) : cw0, top = turn ? 22 + long * 0.72 : 32, ch = clamp((tall - top - 14) / nr, 17, 56);
  const m = { order, up, D, label, cw, ch, top, turn, row: {}, colOf: {}, bottom: top + nr * ch }; order.forEach((n, i) => { m.row[n.name] = i; }); up.forEach((n, i) => { m.colOf[n.name] = i; });
  // Nothing sits below the diagonal, so the open module goes there. Without room for it there, it goes to the right or underneath.
  const x = label + 12, free = (width) => top + (D + Math.floor((width + 20) / cw) + 1) * ch + 8, side = FULL.w + 10 + SMALL.w, right = label + nc * cw + 24; let y = free(FULL.w), need = m.bottom + 14;
  if (y + 160 + 10 + SMALL.h <= m.bottom) { y = m.bottom - 160 - 10 - SMALL.h; m.card = { x, y }; m.answers = { x, y: y + 170 }; } else if (free(side) + 160 <= m.bottom) { y = m.bottom - 160; m.card = { x, y }; m.answers = { x: x + FULL.w + 10, y: y + 108 }; } else if (right + side - SMALL.w - 10 + 12 <= w && 160 + 10 + SMALL.h <= tall) { m.card = { x: right, y: top }; m.answers = { x: right, y: top + 170 }; } else { y = m.bottom + 16; m.card = { x: 10, y }; m.answers = side + 20 <= w ? { x: 10 + FULL.w + 10, y } : { x: 10, y: y + 170 }; need = m.answers.y > y ? y + 170 + SMALL.h + 12 : y + 172; }
  Object.assign(m.answers, { w: SMALL.w, h: SMALL.h }); if (open) Object.assign(m.card, { w: FULL.w, h: FULL.h[kindOf(open)] }); else m.card = null; mx = m;
  m.peak = 1e-9; for (const n of model.order) { const s = Math.max(...out.r[n.name].served); for (const e of n.edges) m.peak = Math.max(m.peak, s * e.mult * e.share); }
  const out_ = {}; for (const n of names_()) out_[n] = { x: 0, y: 0 }; return { w: Math.max(w, label + nc * cw + (turn ? 48 : 12)), h: need, scale: 1, spots: out_ };
}
function placeTracks(w, tall) {
  cols = 2; const list = song(), label = w < 600 ? 112 : 172, gap = w < 600 ? 4 : 8, side = FULL.w + 26, beside = w - side >= label + 16 * 24 + 3 * gap + 18, end = beside ? w - side : w, free = end - label - 18 - 3 * gap, past = free >= 16 * 24 + 116, cw = past ? clamp((free - 116) / 16, 24, 46) : Math.min(46, free / 16);
  const top = 34, foot = w < 600 ? 40 : 26, ch = clamp((tall - top - foot) / list.length, 46, 60), bottom = top + list.length * ch, m = { label, gap, cw, ch, top, end, bottom, x0: label + 8, row: {} }; list.forEach((tr, i) => { for (const n of tr.names) m.row[n] = i; });
  m.hist = past ? { x: m.x0 + 16 * cw + 3 * gap + 14 } : null; if (past) m.hist.w = end - m.hist.x - 2; let need = bottom + foot; const card = open && { w: FULL.w, h: FULL.h[kindOf(open)] };
  if (beside) { m.card = card && { x: w - FULL.w - 10, y: top, ...card }; m.answers = { x: w - FULL.w - 10, y: top + (card ? card.h + 12 : 0), w: FULL.w, h: FULL.h.answers, sm: false }; need = Math.max(need, m.answers.y + m.answers.h + 12); } else if (card) { m.card = { x: 10, y: need, ...card }; need += card.h + 12; }
  tk = m; const spots_ = {}; for (const n of names_()) spots_[n] = { x: 0, y: 0 }; return { w, h: need, scale: 1, spots: spots_ };
}
// What a world gets to see. The dials of the open module lie on top of it, or underneath on a narrow screen.
const view = () => ({ g: px, dpr, w: pc.clientWidth, h: wd?.scene || pc.height / dpr, key, tune, model, out, base, run: modelText, ti, T, C, open, mouse, clock: hhmm, hover: hover || linked, flash, still, num, peak: Math.max(1e-9, ...model.order.map((n) => max[n.name])), top: Math.max(...out.wanted, ...base.wanted) });
function placeWorld(w, tall) {
  cols = 2; const L = WORLDS[layout].place(view(), w, tall), card = open && !WORLDS[layout].plain && { w: FULL.w, h: FULL.h[kindOf(open)] }; wd = { card: card && (L.card ? { ...L.card, ...card, y: L.card.y > 99 ? L.h - card.h - 14 : L.card.y } : { x: 10, y: L.h + 10, ...card }), scene: L.h };
  const s = {}; for (const n of names_()) s[n] = { x: 0, y: 0 }; return { w: L.w, h: L.h + (card && !L.card ? card.h + 20 : 0), scale: 1, spots: s };
}
function drawWorld(dt, real) {
  const W = WORLDS[layout], w = pc.clientWidth, h = pc.height / dpr, k = view(); hits = []; falling.length = 0; px.textRendering = "geometricPrecision"; px.setTransform(dpr, 0, 0, dpr, 0, 0); if (h > wd.scene) box(0, wd.scene, w, h - wd.scene, C.patch); px.save(); px.beginPath(); px.rect(0, 0, w, wd.scene); px.clip(); W.draw(k, dt, still ? 0 : real); px.restore();
  if (W.plain) { for (const a of W.areas) hit(a.x, a.y, a.w, a.h, { type: "pick", id: a.id }); for (const n in W.box) hit(...["x", "y", "w", "h"].map((q) => W.box[n][q]), { type: "look", name: n }); const top = under(mouse); if (top?.type === "look") note(tell(model.by[top.name]).filter((t) => !t.startsWith("Click")), w, h); return; }
  for (const n of model.order) hit(...["x", "y", "w", "h"].map((q) => W.box[n.name][q]), { type: "thing", name: n.name });
  const pc_ = `${Math.round(100 - out.loss[ti] * 100)}%`, dark = (t, x, y, c, f) => { px.font = `${f} ${UI}`; px.textAlign = "left"; px.globalAlpha = 0.5; px.strokeStyle = C.ground; px.lineWidth = 4; px.lineJoin = "round"; px.strokeText(t, x, y); px.globalAlpha = 1; text(t, x, y, c, f); return px.measureText(t).width; };
  const pw = dark(pc_, 12, 26, C.text, "400 20px"); dark(`of ${tune.unit} answered`, 18 + pw, 26, C.dim, "400 10.5px"); if (w >= 700) W.key.forEach((t, i) => dark(t, 12, wd.scene - 23 + i * 14, C.dim, "400 10.5px"));
  if (open && wd.card) module(open); const top = drag ? null : under(mouse); if (top?.type === "thing") note(tell(model.by[top.name]), w, h);
}
function tell(n) {
  const r = out.r[n.name]; if (n.kind === "demand") return [`${n.name}: ${num(r.arr[ti] * (n.per || 1))} ${tune.unit} ${tune.per}`]; if (n.kind === "queue") return [`${n.name}: ${num(r.backlog[ti])} waiting for the next departure`]; const b = serviceBits(n, r), a = [r.servers[ti] ? `${n.name}: ${Math.round(r.busy[ti] * 100)}% of ${num(r.servers[ti])} servers busy` : `${n.name} is closed`];
  if (r.open[ti]) a.push("Its breaker is open, so calls are turned away"); else if (b.waste > 0.5) a.push("Its answers come too late, the callers have left"); else if (r.backlog[ti] >= 0.5) a.push(`${num(r.backlog[ti])} in line${b.tmo ? `, and they leave after ${dur(b.tmo)}` : ""}`); a.push(n.p.servers.flat ? "Click for its dials, or pull it up for more servers" : "Click for its dials"); return a;
}
function glide(dt) {
  if (drag?.type === "body" || still) dt = drag ? 0 : 1; const q = still ? 1 : 1 - Math.exp(-dt * 9), to = (o, g, ks) => { for (const k of ks) o[k] = Math.abs(g[k] - o[k]) < 0.05 ? g[k] : mix(o[k], g[k], q); };
  for (const n in goal) if (spots[n]) to(spots[n], goal[n], ["x", "y"]); scale = Math.abs(goalScale - scale) < 0.0005 ? goalScale : mix(scale, goalScale, q); const m = layout === "flow" ? 1 : 0; morph = Math.abs(m - morph) < 0.004 ? m : mix(morph, m, q);
  for (const k in slotGoal) { const g = slotGoal[k]; if (slots[k]?.length !== g.length) slots[k] = g.map((p) => ({ ...p })); else g.forEach((p, i) => to(slots[k][i], p, ["x0", "x1", "y"])); }
}
const settled = () => scale === goalScale && Object.keys(goal).every((n) => spots[n].x === goal[n].x && spots[n].y === goal[n].y);
const text = (s, x, y, c = C.text, f = "400 10.5px", al = "left") => { px.font = `${f} ${UI}`; px.fillStyle = c; px.textAlign = al; px.fillText(s, x, y); };
const box = (x, y, w, h, c) => { px.fillStyle = c; px.fillRect(x, y, w, h); };
const hollow = (x, y, w, h, c) => { px.strokeStyle = c; px.lineWidth = 0.8; px.strokeRect(x + 0.4, y + 0.4, w - 0.8, h - 0.8); };
const hit = (x, y, w, h, o) => hits.push({ x, y, w, h, ...o });
const seen = (x, y, w, h) => mouse.x >= x && mouse.x <= x + w && mouse.y >= y && mouse.y <= y + h;
const vline = (x, y, h, c = C.text, w = 0.8) => { px.fillStyle = c; px.fillRect(x - w / 2, y, w, h); };
// A level is always a length first and a colour second.
const lvl = (u) => C.level[u < 0.6 ? 0 : u < 0.85 ? 1 : u <= 1 ? 2 : 3];
const outcome = (lost) => C.level[lost < 0.02 ? 0 : lost < 0.2 ? 1 : lost < 0.5 ? 2 : 3];
function meter(x, y, w, h, v, n, dead = 0) { const s = w / n; for (let j = 0; j < n; j++) { const u = (j + 0.5) / n; if (u < v * (1 - dead)) box(x + j * s, y, s - 1, h, lvl(u)); else if (u < v) hollow(x + j * s, y, s - 1, h, C.level[3]); else box(x + j * s, y, s - 1, h, C.faint); } }
function scope(c, a, x, y, w, h, top, col, fill, lw = 1) {
  c.beginPath(); const st = w > 260 ? 1 : 3; for (let t = 0; t < N; t += st) { const X = x + w * t / (N - 1), Y = y + h - h * clamp(a[t] / (top || 1), 0, 1); t ? c.lineTo(X, Y) : c.moveTo(X, Y); }
  c.strokeStyle = col; c.lineWidth = lw; c.stroke(); if (fill) { c.lineTo(x + w, y + h); c.lineTo(x, y + h); c.closePath(); c.globalAlpha *= 0.14; c.fillStyle = col; c.fill(); c.globalAlpha = 1; }
}
function steps(n, k, x, y, w, h) {
  const p = n.p[k], top = drag?.type === "step" && drag.name === n.name ? drag.top : Math.max(...p.segs.map((s) => s.v)) * 1.25 || 1;
  p.segs.forEach((s, i) => { const X = x + w * s.a, W = w * (s.b - s.a), live = (ti + 0.5) / N >= s.a && (ti + 0.5) / N < s.b, H = Math.max(1, h * s.v / top), over = !drag && seen(X, y, W, h); box(X, y + h - H, Math.max(1, W - 1.5), H, live ? C.vary : over ? C.dim : C.line); hit(X, y, W, h, { type: "step", name: n.name, key: k, i, top }); });
  return top;
}
function dial(n, k, x, y) {
  const g = n.p[k].segs[0], r = range(n.name, k, g.v), u = toU(r, g.v), a0 = Math.PI * 0.75, sweep = Math.PI * 1.5, rg = rings[`${n.name} ${k}`], ring = rg?.v, foc = focus && focus.name === n.name && focus.key === k, over = seen(x - 15, y - 13, 30, 46);
  px.lineWidth = 2; for (let j = 0; j < RINGS; j++) { px.beginPath(); px.arc(x, y, 11.5, a0 + sweep * j / RINGS, a0 + sweep * (j + 1) / RINGS - 0.03); px.strokeStyle = !ring ? C.faint : rg.idle ? C.line : ringCol(ring[j]); px.stroke(); }
  px.beginPath(); px.arc(x, y, 7.6, 0, TAU); px.fillStyle = foc || over ? C.faint : C.card; px.fill(); px.strokeStyle = foc ? C.text : C.dim; px.lineWidth = 0.8; px.stroke();
  const a = a0 + sweep * u; px.beginPath(); px.moveTo(x + Math.cos(a) * 1.5, y + Math.sin(a) * 1.5); px.lineTo(x + Math.cos(a) * 9.4, y + Math.sin(a) * 9.4); px.strokeStyle = C.text; px.lineWidth = 1.4; px.stroke();
  const v = g.v, s = k === "takes" || k === "timeout" ? dur(v) : k === "retry" ? `${Math.round(v * 100)}%` : v >= 10000 ? `${+(v / 1000).toFixed(1)}k` : num(v);
  text(s, x, y + 23, C.text, "500 10.5px", "center"); text(k, x, y + 33, C.dim, "400 9.5px", "center"); hit(x - 15, y - 13, 30, 48, { type: "dial", name: n.name, key: k, r });
}
const ringCol = (v) => (model.hasTimeout ? outcome(v / 1.5) : C.level[v < 0.08 ? 0 : v < 0.25 ? 1 : v < 0.5 ? 2 : 3]);
function jack(x, y, c, lit) { px.beginPath(); px.arc(x, y, 3, 0, TAU); px.fillStyle = C.patch; px.fill(); px.lineWidth = 1; px.strokeStyle = lit ? C.text : c; px.stroke(); }

function serviceBits(n, r) {
  const waste = r.served[ti] > 0 ? r.wasted[ti] / r.served[ti] : 0, tmo = n.p.timeout?.series[ti], S = tmo ? tmo * 2.5 : Math.max(model.bin * 6, ...r.wait), wt = r.wait[ti];
  const word = r.open[ti] ? "breaker open" : waste > 0.5 ? "too late" : r.servers[ti] === 0 ? "off" : `${Math.round(r.busy[ti] * 100)}%`, mark = r.open[ti] ? C.level[2] : waste > 0.5 ? C.level[3] : null;
  return { waste, tmo, S, wt, word, mark };
}
function lineBar(x, y, w, h, b) { // the wait, measured against how long callers stay
  const n = Math.round(w / 4), s = w / n; for (let j = 0; j < n; j++) { const sec = (j + 0.5) / n * b.S, u = b.tmo ? sec / b.tmo : 0.7 * sec / b.S, on = sec < b.wt; if (!on) box(x + j * s, y, s - 1, h, C.faint); else if (u > 1) hollow(x + j * s, y, s - 1, h, C.level[3]); else box(x + j * s, y, s - 1, h, lvl(u)); }
  if (b.tmo) vline(x + w * b.tmo / b.S - 0.5, y - 2, h + 4);
}
function status(s, mark, x, y) { px.font = `400 10.5px ${UI}`; const w = px.measureText(s).width; text(s, x, y, mark ? C.text : C.dim, "400 10.5px", "right"); if (mark) { px.beginPath(); px.arc(x - w - 6, y - 3.5, 2.6, 0, TAU); px.fillStyle = mark; px.fill(); } return w + (mark ? 12 : 0); }
function clip(s, w, f) { px.font = `${f} ${UI}`; if (px.measureText(s).width <= w) return s; while (s.length > 2 && px.measureText(s + "…").width > w) s = s.slice(0, -1); return s + "…"; }

function module(name) {
  const { x, y, w: MW, h, sm } = at_(name), kind = kindOf(name), n = model.by[name], r = n && out.r[name], lit = hover === name || linked === name, f = flash[name] || 0, L = x + 9, W = MW - 18, R = x + MW - 9;
  box(x, y, MW, h, lit ? C.cardOn : C.card); px.strokeStyle = f > 0.05 ? C.dim : lit ? C.dim : C.line; px.lineWidth = small && !sm ? 1.2 : 0.8; px.strokeRect(x, y, MW, h); hit(x, y, MW, h, { type: "body", name });
  const ph = (Y, H) => vline(L + W * ti / (N - 1), Y, H), title = (s, m) => { const w = status(s, m, R, y + 14); text(clip(name, W - w - 6, "500 11.5px"), L, y + 14, C.text, "500 11.5px"); };
  if (kind === "demand") {
    const k = n.per || 1, now = num(r.arr[ti] * k); if (sm) { title(now); const top = steps(n, "level", L, y + 20, W, 26); scope(px, n.rate, L, y + 20, W, 26, top / k, C.dim); return; }
    title(""); text(now, L, y + 40, C.text, "400 20px"); px.font = `400 20px ${UI}`; const w = px.measureText(now).width; text(`${tune.unit} ${tune.per}`, L + w + 6, y + 40, C.dim); const top = steps(n, "level", L, y + 52, W, 78); scope(px, n.rate, L, y + 52, W, 78, top / k, C.dim);
  } else if (kind === "answers") {
    const w = out.wanted[ti], a = out.answered[ti], top = Math.max(...out.wanted, ...base.wanted) || 1, share = w ? a / w : 1, pc_ = `${Math.round(100 * share)}%`, m = share < 0.98 ? outcome(1 - share) : null;
    if (sm) { title(pc_, m); const bar = (Y, v, c) => { const q = 32, s = W / q; for (let j = 0; j < q; j++) { const u = (j + 0.5) / q * top; if (u < v) box(L + j * s, Y, s - 1, 4, c); else if (c !== C.dim && u < w) hollow(L + j * s, Y, s - 1, 4, C.level[3]); else box(L + j * s, Y, s - 1, 4, C.faint); } }; bar(y + 21, w, C.dim); bar(y + 27, a, C.level[0]); scope(px, out.loss, L, y + 35, W, 12, 1, C.level[3], true); ph(y + 35, 12); return; }
    title(""); const vu = (X, v, c, gap) => { for (let j = 0; j < 26; j++) { const u = (j + 0.5) / 26 * top, Y = y + 116 - j * 3.6; if (u < v) box(X, Y, 15, 2.4, c); else if (gap && u < w) hollow(X, Y, 15, 2.4, C.level[3]); else box(X, Y, 15, 2.4, C.faint); } };
    vu(L + 3, w, C.dim); vu(L + 32, a, C.level[0], true); text("asked", L + 10.5, y + 130, C.dim, "400 9.5px", "center"); text("done", L + 39.5, y + 130, C.dim, "400 9.5px", "center");
    if (m) { px.beginPath(); px.arc(L + 63, y + 42, 3, 0, TAU); px.fillStyle = m; px.fill(); } text(pc_, L + 72, y + 50, C.text, "400 24px"); text("answered now", L + 72, y + 64, C.dim); text(`${Math.round(100 - out.lost * 100)}%`, L + 72, y + 90, C.text, "400 16px"); text("over the window", L + 72, y + 103, C.dim); text(`${dur(out.latency[ti])} each`, L + 72, y + 124, C.dim);
  } else if (kind === "queue") {
    const top = Math.max(1, ...r.backlog), v = r.backlog[ti] / top, cells = sm ? 32 : 40, s = W / cells, Y = y + 21, H = sm ? 8 : 12; title(sm ? num(r.backlog[ti]) : `${num(r.backlog[ti])} waiting`);
    for (let j = 0; j < cells; j++) box(L + j * s, Y, s - 1, H, (j + 0.5) / cells < v ? C.dim : C.faint); const sy = sm ? y + 33 : y + 44, sh = sm ? 14 : 38; scope(px, r.backlog, L, sy, W, sh, top, C.dim, true); ph(sy, sh);
  } else {
    const b = serviceBits(n, r); title(b.word, b.mark);
    if (sm) { if (r.servers[ti] === 0) meter(L, y + 21, W, 4, 0, 32); else meter(L, y + 21, W, 4, r.busy[ti], 32, b.waste); lineBar(L, y + 28, W, 3, b); const top = Math.max(1, ...r.backlog), q = r.backlog.some((v) => v > 1); scope(px, q ? r.backlog : r.busy, L, y + 35, W, 13, q ? top : 1.05, q ? C.level[2] : C.dim, q); ph(y + 35, 13); return; }
    const most = Math.max(1, ...n.p.servers.segs.map((s) => s.v)), per = Math.ceil(most / 60), cells = Math.ceil(most / per), have = Math.round(r.servers[ti] / per), cw = W / 20, bz = r.busy[ti] * have, rows = Math.ceil(cells / 20), ch = rows > 2 ? 4 : 6;
    for (let j = 0; j < cells; j++) { const X = L + (j % 20) * cw, Y = y + 22 + Math.floor(j / 20) * (ch + 2), u = (j + 0.5) / Math.max(1, have); if (j >= have) hollow(X, Y, cw - 1.6, ch, C.faint); else if (j < bz * (1 - b.waste)) box(X, Y, cw - 1.6, ch, lvl(u)); else if (j < bz) hollow(X, Y, cw - 1.6, ch, C.level[3]); else box(X, Y, cw - 1.6, ch, C.faint); }
    lineBar(L, y + 45, W, 5, b); text(r.backlog[ti] >= 0.5 ? `${num(r.backlog[ti])} in line` : "no line", L, y + 62, r.backlog[ti] >= 0.5 ? C.text : C.dim); if (b.tmo) text(`leave after ${dur(b.tmo)}`, R, y + 62, C.dim, "400 10.5px", "right"); else if (b.wt > model.bin / 50) text(dur(b.wt), R, y + 62, C.dim, "400 10.5px", "right");
    if (!n.p.servers.flat) steps(n, "servers", L, y + 68, W, 20); else { const q = r.backlog.some((v) => v > 1); scope(px, q ? r.backlog : r.busy, L, y + 68, W, 19, q ? Math.max(1, ...r.backlog) : 1.05, q ? C.level[2] : C.dim, q); ph(y + 68, 19); }
    const ds = DIALS.filter((k) => n.p[k]?.flat && !(k === "takes" && !n.calls.takes)), gap = Math.min(40, (W + 4) / ds.length); ds.forEach((k, i) => dial(n, k, x + MW / 2 + (i - (ds.length - 1) / 2) * gap, y + 104));
    const opts = ["retry", "limit", "breaker", "cancel"]; px.font = `400 10.5px ${UI}`; const ws = opts.map((o) => px.measureText(o).width), sp = (W - ws.reduce((p, q) => p + q, 0) - 4 * 7) / 3; let X = L;
    opts.forEach((o, i) => { const act = !!n.calls[o], Y = y + 153, wd = ws[i] + 7; if (act) { px.beginPath(); px.arc(X + 2, Y - 3.4, 2, 0, TAU); px.fillStyle = o === "breaker" && r.open[ti] ? C.level[2] : C.text; px.fill(); } else { px.beginPath(); px.arc(X + 2, Y - 3.4, 1.7, 0, TAU); px.strokeStyle = C.dim; px.lineWidth = 0.7; px.stroke(); } text(o, X + 7, Y, act || seen(X, Y - 10, wd, 14) ? C.text : C.dim); hit(X - 3, Y - 12, wd + 6, 17, { type: "toggle", name, fn: o }); X += wd + sp; });
  }
}
const port = (name, side) => { const s = at_(name); if (cols === 1 && layout === "patch" && name !== "answers") return { x: s.x + s.w, y: s.y + (side ? 34 : 10) }; return { x: s.x + (side ? s.w : 0), y: s.y + (s.sm ? 26 : 30) }; };
function curve(k, a, b, loop, hi = 160) {
  const c = (cables[k] ??= { vx: 0, vy: 0, dots: [], acc: 0 }), d = Math.hypot(b.x - a.x, b.y - a.y), S = small ? SMALL : FULL, back = !loop && b.x < a.x + 6, far = !loop && !back && !small && b.x - a.x > S.w && Math.abs(a.y - b.y) < 50, tx = (a.x + b.x) / 2, ty = loop ? a.y - (small ? 52 : 76) : back ? (Math.abs(b.y - a.y) < 30 ? a.y + hi : Math.max(a.y, b.y) - 38) : far ? a.y + 186 : (a.y + b.y) / 2 + (small ? 4 : 12) + d * (small ? 0.03 : 0.08);
  if (c.mx === undefined || still) { c.mx = tx; c.my = ty; } c.vx = (c.vx + (tx - c.mx) * 0.09) * 0.86; c.vy = (c.vy + (ty - c.my) * 0.09) * 0.86; c.mx += c.vx; c.my += c.vy; c.a = a; c.b = b; c.loop = loop; c.back = back; c.far = far; c.live = true; c.Q = morph > 0 && !loop && k !== "wire" ? track(c, slots[k] || []) : null; return c;
}
// Left to right, a cable runs level through the free slot in every column it passes.
const { track, along } = LAY;
const point = (c, u) => { const p = droop(c, u); if (!c.Q || !morph) return p; const q = along(c.Q, u); return { x: mix(p.x, q.x, morph), y: mix(p.y, q.y, morph), P: p.P }; };
const trouble = (n) => { const lost = 1 - out.r[n].ok[ti]; return lost < 0.02 ? null : outcome(lost); };
const droop = (c, u) => {
  const side = cols === 1 && layout === "patch" && !c.wire, v = 1 - u; let P;
  if (side) { const r = 14 + Math.min(20, Math.abs(c.b.y - c.a.y) / 40); P = [c.a, { x: c.a.x + r, y: mix(c.a.y, c.b.y, 0.12) }, { x: c.b.x + r, y: mix(c.b.y, c.a.y, 0.12) }, c.b]; }
  else { const own = c.loop || c.back || c.far, r = c.loop ? 24 : c.back ? 70 : c.far ? 40 : clamp(Math.abs(c.b.x - c.a.x) * 0.5, 16, 90); P = [c.a, { x: c.a.x + r, y: own ? c.my : mix(c.a.y, c.my, 0.4) }, { x: c.b.x - r, y: own ? c.my : mix(c.b.y, c.my, 0.4) }, c.b]; }
  const f = (k) => v * v * v * P[0][k] + 3 * v * v * u * P[1][k] + 3 * v * u * u * P[2][k] + u * u * u * P[3][k]; return { x: f("x"), y: f("y"), P };
};
const thick = (rate) => (rate > 0 ? 0.7 + 2.9 * Math.pow(clamp(rate, 0, 1.4), 0.8) : 0.7); // more calls, thicker line
function cable(c, col, rate, dt) {
  const { P } = point(c, 0), q = Math.sqrt(clamp(rate, 0, 1.4)); px.beginPath(); px.moveTo(P[0].x, P[0].y);
  if (!c.Q || !morph) px.bezierCurveTo(P[1].x, P[1].y, P[2].x, P[2].y, P[3].x, P[3].y); else if (morph === 1) for (const [a, b] of c.Q.seg) { const m = (a.x + b.x) / 2; b.flat ? px.lineTo(b.x, b.y) : px.bezierCurveTo(m, a.y, m, b.y, b.x, b.y); } else for (let i = 1; i <= 48; i++) { const p = point(c, i / 48); px.lineTo(p.x, p.y); }
  px.lineCap = px.lineJoin = "round"; px.globalAlpha = rate > 0 ? 1 : 0.45; px.strokeStyle = col; px.lineWidth = thick(rate); px.stroke(); px.globalAlpha = 1;
  if (dt > 0 && rate > 0) { c.acc += dt * (0.7 + (small ? 6 : 10) * q); while (c.acc > 1) { c.acc--; c.dots.push(0); } }
  const v = c.loop ? 0.8 : clamp(170 / Math.max(60, Math.hypot(c.b.x - c.a.x, c.b.y - c.a.y)), 0.4, 1.6); c.dots = c.dots.map((d) => d + dt * v).filter((d) => d < 1); px.fillStyle = c.loop ? col : C.dot; for (const d of c.dots) { const p = point(c, d); px.beginPath(); px.arc(p.x, p.y, small ? 1.4 : 1.8, 0, TAU); px.fill(); }
}
// Call counts, in Flow. Each sits on its own line, clear of modules and other counts, and where it can of other lines.
let tags = { at: "", list: [] };
const TAG = "500 9.5px", TAGH = 11;
function placeTags(all, loops) {
  const id = JSON.stringify([goal, open, all.map((a) => [a[1].name, a[2].to])]); if (tags.at === id) return; tags = { at: id, list: [] };
  const boxes = Object.keys(goal).map((n) => at_(n)), lines = all.map(([c]) => Array.from({ length: 61 }, (_, i) => point(c, i / 60))), k = model.order[0].per || 1; px.font = `${TAG} ${UI}`;
  const cross = (a, b, pad) => a.x < b.x + b.w + pad && b.x < a.x + a.w + pad && a.y < b.y + b.h + pad && b.y < a.y + a.h + pad;
  const put = (key, c, most, tries, mine) => {
    const w = px.measureText(num(most * k)).width + 5; let best = null;
    tries.forEach((u, i) => { const p = point(c, u), q = { x: p.x - w / 2, y: p.y - TAGH / 2, w, h: TAGH }; let cost = i * 0.4; for (const b of boxes) if (cross(q, b, 1)) cost += 100; for (const t of tags.list) if (cross(q, t.q, 2)) cost += 100; lines.forEach((l, j) => { if (j !== mine && l.some((o) => o.x > q.x - 1 && o.x < q.x + w + 1 && o.y > q.y - 1 && o.y < q.y + TAGH + 1)) cost += 6; }); if (!best || cost < best.cost) best = { key, u, q, cost }; });
    tags.list.push({ ...best, hide: best.cost >= 100 });
  };
  const order = all.map(([c, n, e], i) => ({ c, i, key: `${n.name}>${e.to}`, most: Math.max(...out.r[n.name].served) * e.mult * e.share })).sort((a, b) => b.most - a.most);
  for (const o of loops) put(o.key, o.c, Math.max(...out.r[o.n.name].again), [0.5, 0.4, 0.6, 0.3, 0.7], -1);
  for (const o of order) put(o.key, o.c, o.most, [0.62, 0.55, 0.7, 0.47, 0.78, 0.39, 0.86, 0.31, 0.24, 0.17], o.i);
}
function drawTags(all, loops) {
  placeTags(all, loops); const k = model.order[0].per || 1, val = {}; for (const [c, n, e, v, , bad] of all) val[`${n.name}>${e.to}`] = [c, out.r[n.name].served[ti] * e.mult * e.share, bad || hover === n.name || hover === e.to, hover === n.name || hover === e.to]; for (const o of loops) val[o.key] = [o.c, out.r[o.n.name].again[ti], true, hover === o.n.name];
  px.textBaseline = "middle"; px.lineJoin = "round"; for (const t of tags.list) { const [c, v, strong, over] = val[t.key] || []; if (!(v * k >= 0.05) || (t.hide && !over)) continue; const p = point(c, t.u), str = num(v * k); px.font = `${TAG} ${UI}`; px.textAlign = "center"; px.strokeStyle = C.patch; px.lineWidth = 4; px.strokeText(str, p.x, p.y + 0.5); px.fillStyle = strong ? C.text : C.dim; px.fillText(str, p.x, p.y + 0.5); } px.textBaseline = "alphabetic";
  text(`Numbers on the lines: ${tune.on || "calls"} ${tune.per}`, 12, pc.height / dpr / scale - 9, C.dim);
}
function drawPatch(dt, real) {
  if (BOARD[layout]) return drawBoard(dt, real); glide(real);
  hits = []; px.textRendering = "geometricPrecision"; px.setTransform(dpr * scale, 0, 0, dpr * scale, 0, 0); const w = pc.clientWidth / scale, h = pc.height / dpr / scale; px.fillStyle = C.patch; px.fillRect(0, 0, w, h);
  for (const [c, s] of [[C.grid, 16], [C.grid2, 80]]) { px.fillStyle = c; for (let X = s / 2; X < w; X += s) px.fillRect(X, 0, 0.8, h); for (let Y = s / 2; Y < h; Y += s) px.fillRect(0, Y, w, 0.8); }
  for (const k in cables) cables[k].live = false; const names = Object.keys(spots).filter((n) => n === "answers" || model.by[n]); let peak = 1e-9; for (const n of model.order) peak = Math.max(peak, max[n.name]); const all = [];
  for (const n of model.order) {
    const r = out.r[n.name]; for (const e of n.edges) { const c = curve(`${n.name}>${e.to}`, port(n.name, 1), port(e.to, 0)), v = r.served[ti] * e.mult * e.share / peak, bad = v > 0 && trouble(e.to); all.push([c, n, e, v, bad || (hover === n.name || hover === e.to ? C.text : C.cable), bad ? 1 : 0]); }
    if (n.kind === "service" && dt > 0) { const p = at_(n.name), lost = (r.blocked[ti] + r.failed[ti] * (1 - (n.p.retry?.series[ti] || 0))) / peak; if (lost > 0 && Math.random() < dt * 40 * Math.sqrt(clamp(lost, 0, 1))) falling.push({ x: p.x - 2 - Math.random() * 7, y: p.y + 30, vx: -5 - Math.random() * 12, vy: 6, life: 1.3 }); }
  }
  for (const [c, , , v, col] of [...all].sort((p, q) => p[5] - q[5] || p[3] - q[3])) cable(c, col, v, dt);
  const root = model.order.find((n) => n.kind === "demand"), first = root.edges[0]; let link_ = null;
  if (first && spots.answers) { const f = at_(first.to); link_ = { x: f.x + (cols === 1 && layout === "patch" ? f.w : 0), y: f.y + f.h - 8 }; cable(curve("answers", link_, port("answers", 1)), C.cable, out.answered[ti] / peak, dt); }
  const loops = []; for (const n of names) if (n !== drag?.name && n !== open) module(n); for (const n of [open, drag?.name]) if (n && spots[n] && names.includes(n) && !(n === open && drag?.name === open)) module(n);
  for (const n of model.order) if (n.p.retry) { const r = out.r[n.name], c = curve(`${n.name}~`, port(n.name, 1), port(n.name, 0), true); cable(c, r.again[ti] > 0 ? C.level[2] : C.cable, r.again[ti] / peak, dt); if (n.p.retry && r.again.some((v) => v > 0)) loops.push({ key: `${n.name}~`, c, n }); }
  if (layout === "flow" && morph === 1 && settled()) drawTags(all, loops);
  for (const k in cables) if (!cables[k].live) delete cables[k];
  for (let i = falling.length - 1; i >= 0; i--) { const d = falling[i]; d.vy += 260 * dt; d.x += d.vx * dt; d.y += d.vy * dt; d.life -= dt; if (d.life <= 0) { falling.splice(i, 1); continue; } px.globalAlpha = clamp(d.life * 1.4, 0, 1); px.fillStyle = C.level[3]; px.fillRect(d.x, d.y, 1.6, 2 + d.vy / 45); px.globalAlpha = 1; }
  if (link_) for (const p of [port("answers", 1), link_]) jack(p.x, p.y, C.cable);
  for (const n of names) { const kind = kindOf(n), b = at_(n); if (small && open && n !== open && layout === "patch") { const o = at_(open); if (b.x + b.w > o.x - 4 && b.x < o.x + o.w + 4 && b.y + 26 > o.y - 4 && b.y + 26 < o.y + o.h + 4) continue; } if (kind !== "demand" && kind !== "answers") { const p = port(n, 0); jack(p.x, p.y, C.cable, wire && seen(b.x, b.y, b.w, b.h)); } if (kind !== "answers") { const p = port(n, 1); jack(p.x, p.y, C.dim, seen(p.x - 9, p.y - 9, 18, 18)); hit(p.x - 9, p.y - 9, 18, 18, { type: "jack", name: n }); } }
  if (!small || !hits.some((o) => o.type === "body" && seen(o.x, o.y, o.w, o.h))) for (const [c, n, e] of all) { const p = point(c, 0.5); if (!wire && Math.hypot(mouse.x - p.x, mouse.y - p.y) < 13) { px.beginPath(); px.arc(p.x, p.y, 6.5, 0, TAU); px.fillStyle = C.text; px.fill(); px.strokeStyle = C.card; px.lineWidth = 1.3; px.beginPath(); px.moveTo(p.x - 2.3, p.y - 2.3); px.lineTo(p.x + 2.3, p.y + 2.3); px.moveTo(p.x + 2.3, p.y - 2.3); px.lineTo(p.x - 2.3, p.y + 2.3); px.stroke(); hit(p.x - 8, p.y - 8, 16, 16, { type: "cut", n, e }); break; } }
  if (wire) { const p = port(wire, 1), c = curve("wire", p, mouse); c.wire = true; cable(c, C.text, 0.3, dt); }
}

// ---------------------------------------------------------------- the pin board
// Callers are rows, the called are columns. A pin sits where they cross; the line runs from the caller to the pin and down to the called.
const crossing = () => { const c = Math.floor((mouse.x - mx.label) / mx.cw), r = Math.floor((mouse.y - mx.top) / mx.ch); return mouse.x >= mx.label && c >= 0 && c < mx.up.length && r >= 0 && r < mx.order.length ? { r, c, from: mx.order[r], to: mx.up[c] } : null; };
function drawMatrix(dt) {
  const m = mx, w = pc.clientWidth, h = pc.height / dpr, X = (c) => m.label + (c + 0.5) * m.cw, Y = (r) => m.top + (r + 0.5) * m.ch, dw = Math.min(m.cw - 6, 30), dh = Math.min(m.ch - 7, 14), overCard = [open, "answers"].some((n) => n && (n !== open || m.card) && ((b) => seen(b.x, b.y, b.w, b.h))(at_(n))), at = overCard ? null : crossing(), k = model.order[0].per || 1; let tip = null;
  hits = []; falling.length = 0; px.textRendering = "geometricPrecision"; px.setTransform(dpr, 0, 0, dpr, 0, 0); box(0, 0, w, h, C.patch); px.lineCap = "butt";
  if (at) { px.globalAlpha = 0.55; box(0, m.top + at.r * m.ch, m.label + m.up.length * m.cw, m.ch, C.cardOn); box(m.label + at.c * m.cw, 0, m.cw, m.bottom, C.cardOn); px.globalAlpha = 1; } else for (const n of [hover, linked]) if (n in m.row) { box(0, m.top + m.row[n] * m.ch, m.label + m.up.length * m.cw, m.ch, C.cardOn); break; }
  for (let r = 0; r < m.order.length; r++) for (let c = Math.max(0, r - m.D + 1); c < m.up.length; c++) box(X(c) - 0.9, Y(r) - 0.9, 1.8, 1.8, C.line);
  const pins = m.order.flatMap((n, r) => n.edges.map((e) => { const v = out.r[n.name].served[ti] * e.mult * e.share, bad = v > 0 ? trouble(e.to) : null, c = m.colOf[e.to]; return { n, e, r, c, v, bad, on: at && at.r === r && at.c === c, lit: hover === n.name || hover === e.to }; })).sort((a, b) => !!a.bad - !!b.bad || a.v - b.v);
  for (const p of pins) { const x0 = p.r < m.D ? m.label - 4 : X(p.r - m.D) + dw / 2 + 3, x = X(p.c), y = Y(p.r), y1 = Y(p.c + m.D) - dh / 2 - 3; px.beginPath(); px.moveTo(x0, y); px.lineTo(x, y); px.lineTo(x, y1); px.strokeStyle = p.bad || (p.on || p.lit ? C.text : C.cable); px.globalAlpha = p.v > 0 ? (p.bad ? 0.8 : p.on || p.lit ? 1 : 0.55) : 0.35; px.lineWidth = Math.min(m.ch / 6, thick(p.v / m.peak)); px.stroke(); px.globalAlpha = 1; }
  const big = Math.min(m.cw / 2 - 1, m.ch / 2 - 1.5, 15);
  for (const p of pins) {
    const x = X(p.c), y = Y(p.r), ok = out.r[p.e.to].ok[ti], r = p.v > 0 ? Math.max(1.8, big * Math.sqrt(clamp(p.v / m.peak, 0, 1))) : 1.8, dot = (q, c) => { px.beginPath(); px.arc(x, y, q, 0, TAU); px.fillStyle = c; px.fill(); };
    dot(r + 1.5, C.patch); if (p.v <= 0 || p.bad) { px.beginPath(); px.arc(x, y, r - 0.4, 0, TAU); px.strokeStyle = p.bad || C.dim; px.lineWidth = 1; px.stroke(); if (p.bad && ok > 0.01) dot(Math.max(0.8, (r - 2) * Math.sqrt(ok)), p.bad); } else dot(r, p.on || p.lit ? C.text : C.dim);
    if (p.on) tip = [tune.on ? `${p.n.name} sends ${p.e.to} ${num(p.v * k)} ${tune.on} ${tune.per}` : `${p.n.name} calls ${p.e.to} ${num(p.v * k)} times ${tune.per}`, p.v > 0 && model.hasTimeout && kindOf(p.e.to) !== "queue" ? `${Math.round(ok * 100)}% get their answer. Click to unplug.` : "Click to unplug."];
  }
  m.order.forEach((n, r) => {
    const y = m.top + r * m.ch, mid = Y(r), R = out.r[n.name], f = flash[n.name] || 0; let word = "", mark = null;
    if (r >= m.D) {
      const x = X(r - m.D) - dw / 2, q = Math.max(3, Math.round(dw / 5)), s = dw / q; box(x - 1.5, mid - dh / 2 - 1.5, dw + 2, dh + 3, f > 0.1 ? C.line : C.patch);
      if (n.kind === "queue") { const v = R.backlog[ti] / Math.max(1, ...R.backlog); for (let j = 0; j < q; j++) box(x + j * s, mid - dh / 2, s - 1, dh, (j + 0.5) / q < v ? C.dim : C.faint); word = num(R.backlog[ti]); }
      else { const b = serviceBits(n, R); word = b.word; mark = b.mark; meter(x, mid - dh / 2, dw, dh, R.servers[ti] ? R.busy[ti] : 0, q, b.waste); if (n.p.retry) { px.strokeStyle = R.again[ti] > 0 ? C.level[2] : C.line; px.lineWidth = R.again[ti] > 0 ? 1.4 : 0.8; px.strokeRect(x - 2.6, mid - dh / 2 - 2.4, dw + 4.2, dh + 4.8); } }
    } else word = num(R.arr[ti] * (n.per || 1));
    const sw = status(word, mark, m.label - 10, mid + 3.8), sel = n.name === open; text(clip(n.name, m.label - sw - 24, "500 11px"), 10, mid + 3.8, C.text, "500 11px"); if (sel) box(3, y + 3, 2, m.ch - 6, C.text); hit(0, y, m.label, m.ch, { type: "row", name: n.name });
  });
  m.up.forEach((n, c) => { const lit = at?.c === c || hover === n.name; px.save(); if (m.turn) { px.translate(X(c) - 3, m.top - 7); px.rotate(-Math.PI / 4); text(n.name, 0, 0, lit ? C.text : C.dim); } else text(n.name, X(c), m.top - 10, lit ? C.text : C.dim, "400 10.5px", "center"); px.restore(); });
  text("calls", m.label - 10, m.top - 10, C.dim, "400 10.5px", "right");
  if (at) {
    const p = pins.find((q) => q.on), self = at.from === at.to, bad = self || LAY.reaches(at.to, at.from); hit(m.label + at.c * m.cw, m.top + at.r * m.ch, m.cw, m.ch, p ? { type: "cut", n: p.n, e: p.e, name: p.n.name } : bad ? { type: "none", name: at.from.name } : { type: "plug", name: at.from.name, to: at.to.name });
    if (!p) { if (self) { const R = out.r[at.from.name]; tip = at.from.p.retry ? [`${at.from.name} is asked again ${num(R.again[ti] * k)} times ${tune.per}`, "These calls are repeats after a failure."] : null; } else if (bad) tip = [`${at.from.name} can't call ${at.to.name}`, "That would make a loop."]; else { tip = [`Click to let ${at.from.name} call ${at.to.name}`]; px.beginPath(); px.arc(X(at.c), Y(at.r), 3.4, 0, TAU); px.strokeStyle = C.text; px.lineWidth = 1; px.stroke(); } }
  }
  for (const n of ["answers", open]) if (n && (n === "answers" || m.card)) module(n);
  if (tip) note(tip, w, h);
}
function note(tip, w, h) { px.font = `400 11px ${UI}`; const tw = Math.max(...tip.map((t) => px.measureText(t).width)) + 16, th = 10 + tip.length * 15, x = clamp(mouse.x + 14 + tw > w - 4 ? mouse.x - tw - 12 : mouse.x + 14, 4, w - tw - 4), y = clamp(mouse.y + 16, 4, h - th - 4); box(x, y, tw, th, C.text); tip.forEach((t, i) => text(t, x + 8, y + 16 + i * 15, C.ground, "400 11px")); }

// ---------------------------------------------------------------- the drum machine
// A row per track, 16 steps for the bar that is playing. A service fills as many steps as it is busy; answers are the beat.
function drawTracks() {
  const m = tk, list = song(), w = pc.clientWidth, h = pc.height / dpr, q = T / N * TRK.BARS * TRK.STEPS, now = Math.min(TRK.BARS * TRK.STEPS - 1, Math.floor(q)), b = Math.floor(now / TRK.STEPS), cur = now % TRK.STEPS, X = (s) => m.x0 + s * m.cw + Math.floor(s / 4) * m.gap, W = m.cw - 3, H = Math.min(m.ch - 18, 30), stop = X(15) + m.cw; let tip = null;
  hits = []; falling.length = 0; px.textRendering = "geometricPrecision"; px.setTransform(dpr, 0, 0, dpr, 0, 0); box(0, 0, w, h, C.patch); px.lineCap = "butt";
  text(`Bar ${b + 1} of ${TRK.BARS}`, 10, 20); for (let i = 0; i < 4; i++) text(String(i + 1), X(i * 4), 20, Math.floor(cur / 4) === i ? C.text : C.dim); if (m.hist) text(`${hhmm(0)} to ${hhmm(N)}`, m.hist.x, 20, C.dim);
  list.forEach((tr, i) => {
    const y = m.top + i * m.ch, cy = y + (m.ch - H) / 2, bar = tr.bars[b], n = bar.name, R = out.r[n], lit = tr.names.includes(hover) || tr.names.includes(linked), s = tr.kind === "service" && serviceBits(model.by[n], R), quiet = synth?.solo && synth.solo !== tr.id;
    if (lit) box(0, y, m.end, m.ch, C.cardOn); px.globalAlpha = 1; box(0, y + m.ch - 0.4, m.end, 0.8, C.faint); if (n === open) box(3, y + 5, 2, m.ch - 10, C.text);
    hit(0, y, m.label, m.ch, { type: tr.kind === "answers" ? "none" : "row", name: n }); hit(m.label, y, m.end - m.label, m.ch, { type: "none", name: n }); if (quiet) px.globalAlpha = 0.3;
    // the name, how it is doing now, and its line
    const share = out.wanted[ti] ? out.answered[ti] / out.wanted[ti] : 1, [word, mark] = s ? [s.word, s.mark] : tr.kind === "queue" ? [num(R.backlog[ti]), null] : [`${Math.round(share * 100)}%`, share < 0.98 ? outcome(1 - share) : null];
    const below = [synth?.label?.(tr), tr.names.length > 1 ? `${s ? "busiest" : "fullest"} of ${tr.names.length}` : ""].filter(Boolean).join(", "), y0 = y + m.ch / 2 + (below ? -6 : 1), sw = status(word, mark, m.label - 8, y0); text(clip(n, m.label - sw - 24, "500 11px"), 10, y0, C.text, "500 11px"); if (s) lineBar(10, y0 + 6, m.label - 18, 2.4, s);
    if (below) text(below, 10, y0 + 21, C.dim, "400 9.5px"); if (synth?.grid) { const on = synth.solo === tr.id, x = m.label - 36, Y = y0 + 11.5; if (on) box(x, Y, 28, 13, C.text); else hollow(x, Y, 28, 13, C.line); text("solo", x + 14, Y + 9.6, on ? C.ground : C.dim, "400 9.5px", "center"); hit(x - 8, Y - 5, 44, 24, { type: "solo", name: n, id: tr.id }); }
    // the steps: colour for how full, hollow for work that came too late, a line underneath for a repeat
    const base_ = quiet ? 0.3 : 1; for (let j = 0; j < TRK.STEPS; j++) {
      const x = X(j), glow = j <= cur ? Math.exp(-(q - now + cur - j) * 0.9) : 0, v = bar.steps?.[j]; px.globalAlpha = base_; box(x, cy, W, H, C.faint);
      if (tr.kind === "queue") { const a = H * bar.level[j]; px.globalAlpha = base_ * (0.6 + 0.4 * glow); if (a > 0.3) box(x, cy + H - a, W, a, C.dim); }
      else if (v === TRK.DONE) { px.globalAlpha = base_ * (0.62 + 0.38 * glow); box(x, cy, W, H, s ? lvl(bar.load) : C.level[0]); }
      else if (v === TRK.LATE) { px.globalAlpha = base_; box(x, cy, W, H, C.patch); hollow(x, cy, W, H, C.level[3]); px.globalAlpha = base_ * 0.6 * glow; box(x, cy, W, H, C.level[3]); }
      px.globalAlpha = base_; if (bar.again?.[j]) box(x, cy + H + 2.4, W, 1.6, C.level[2]); if (j === cur) hollow(x - 1.5, cy - 1.5, W + 3, H + 3, v || bar.level ? C.text : C.dim);
    }
    if (m.hist) { const { x, w: hw } = m.hist, late = tr.kind === "answers", busy = s && !R.backlog.some((z) => z > 1), a = late ? out.loss : busy ? R.busy : R.backlog; box(x + hw * b / TRK.BARS, cy, hw / TRK.BARS, H, C.faint); vline(x + hw * ti / (N - 1), cy, H, C.dim); scope(px, a, x, cy, hw, H, late ? 1 : busy ? 1.05 : Math.max(1, ...a), late ? C.level[3] : busy || !s ? C.dim : C.level[2], !busy); }
    px.globalAlpha = 1;
    if (seen(m.x0, y, stop - m.x0, m.ch) && !drag) { const pc_ = Math.round(bar.load * 100), late = bar.steps?.filter((v) => v === TRK.LATE).length; tip = tr.kind === "queue" ? [`${num(R.backlog[ti])} wait at ${n} now.`, "The bars show how full it is at each step."] : tr.kind === "answers" ? [`${pc_}% of ${tune.unit} get their answer in this bar.`, late ? "A hollow beat is lost." : "All four beats play."] : bar.hits ? [`${n} is ${pc_}% busy in this bar, so it fills ${bar.hits} of 16 steps.`, ...(late ? [`${late} of them come too late.`] : [])] : [`${n} has nothing to do in this bar.`]; }
  });
  const say = ["Filled steps: how busy. Hollow: too late or lost.", "Line underneath: a repeat."]; w < 600 ? say.forEach((t, i) => text(t, 10, m.bottom + 17 + i * 14, C.dim)) : text(say.join(" "), 10, m.bottom + 17, C.dim);
  for (const n of ["answers", open]) if (n === "answers" ? m.answers : n && m.card) module(n); if (tip) note(tip, w, h);
}
const drawBoard = (dt, real = 0) => (WORLDS[layout] ? drawWorld(dt, real) : layout === "matrix" ? drawMatrix(dt) : drawTracks());

// ---------------------------------------------------------------- the whole window, and every setting of one dial
const sc = $("strip"), sx = sc.getContext("2d"), spic = document.createElement("canvas"); spic.width = N; spic.height = ROWS; const PAD = 62, H1 = 70, AX = 20, H2 = 116, HEAD = 26;
const hhmm = (t) => { const m = Math.round(model.from + (model.to - model.from) * t / N); return `${String(Math.floor(m / 60) % 24).padStart(2, "0")}:${String(m % 60).padStart(2, "0")}`; };
let stripMouse = null;
function drawStrip() {
  const w = size(sc, H1 + AX + HEAD + H2 + 4), W = w - PAD - 1, X = (t) => PAD + W * t / (N - 1); sx.textRendering = "geometricPrecision"; sx.setTransform(dpr, 0, 0, dpr, 0, 0); sx.clearRect(0, 0, w, sc.height);
  const say = (s, x, y, c = C.dim, f = "400 11px", al = "left") => { sx.font = `${f} ${UI}`; sx.fillStyle = c; sx.textAlign = al; sx.fillText(s, x, y); };
  const line = !model.hasTimeout, top = Math.max(...out.wanted, ...base.wanted) * 1.1 || 1, Y = (v) => H1 - (H1 - 6) * v / top;
  sx.fillStyle = C.patch; sx.fillRect(PAD, 0, W, H1); sx.fillStyle = C.grid2; const every = w < 600 ? 4 : w < 1000 ? 6 : 12; for (let i = 0; i <= every; i++) sx.fillRect(PAD + W * i / every - 0.4, 0, 0.8, H1); sx.fillRect(PAD, H1 - 0.8, W, 0.8);
  const area = (a, b, c, al) => { sx.beginPath(); for (let t = 0; t < N; t++) sx.lineTo(X(t), Y(a[t])); for (let t = N - 1; t >= 0; t--) sx.lineTo(X(t), b ? Y(b[t]) : H1); sx.closePath(); sx.globalAlpha = al; sx.fillStyle = c; sx.fill(); sx.globalAlpha = 1; };
  const stroke = (a, c, d, lw, y = Y) => { sx.beginPath(); for (let t = 0; t < N; t++) sx.lineTo(X(t), y(a[t])); sx.strokeStyle = c; sx.lineWidth = lw; sx.setLineDash(d); sx.stroke(); sx.setLineDash([]); };
  area(out.answered, null, C.dim, 0.16); area(out.wanted, out.answered, C.level[3], 0.55); stroke(out.answered, C.level[0], [], 1.2); stroke(out.wanted, C.text, [], 1);
  const changed = line ? Math.abs(base.meanLine - out.meanLine) > 1 : Math.abs(base.lost - out.lost) > 0.002, m = line ? Math.max(1, ...out.line, ...base.line) : top, yl = (v) => H1 - (H1 - 6) * v / m, src = line ? base.line : base.answered; if (line) stroke(out.line, C.level[2], [], 1.2, yl);
  if (changed) { stroke(src, C.text, [2, 3], 1, yl); let far = N - 20, gap = -1; for (let t = 40; t < N - 20; t++) { const g = Math.abs(src[t] - (line ? out.line : out.answered)[t]) + t * m * 1e-4; if (g > gap) { gap = g; far = t; } } const s = "before your change", yy = clamp(yl(src[far]) - 6, 13, H1 - 6); sx.font = `400 11px ${UI}`; const tw = sx.measureText(s).width; sx.fillStyle = C.patch; sx.fillRect(X(far) - tw - 10, yy - 11, tw + 8, 15); say(s, X(far) - 6, yy, C.text, "400 11px", "right"); }
  say("asked", PAD - 8, clamp(Y(out.wanted[2]) + 3, 10, H1 - 17), C.text, "400 11px", "right"); say(line ? "waiting" : "answered", PAD - 8, H1 - 3, C.dim, "400 11px", "right");
  for (let i = 0; i <= every; i++) say(hhmm(N * i / every), PAD + W * i / every, H1 + 14, C.dim, "400 11px", i === 0 ? "left" : i === every ? "right" : "center");
  const y0 = H1 + AX + HEAD; if (focus && spec.rows) {
    const nm = focus.key, ready = spec.rows.filter(Boolean).length, lw = 5 * 14; let lx = PAD + W; say(line ? "long line" : "lost", lx, y0 - 8, C.dim, "400 11px", "right"); sx.font = `400 11px ${UI}`; lx -= sx.measureText(line ? "long line" : "lost").width + 6 + lw; for (let j = 0; j < 14; j++) { sx.fillStyle = css(heat(j / 13)); sx.fillRect(lx + j * 5, y0 - 16, 5, 8); } say("fine", lx - 6, y0 - 8, C.dim, "400 11px", "right");
    say(w < 700 ? `Every ${nm} setting on ${focus.name}` : `Every setting of the ${nm} dial on ${focus.name}, already run${ready < ROWS ? "" : ` (${ROWS} runs, ${ms < 0.1 ? "under 0.1" : ms.toFixed(1)} ms each)`}. Click a row to use it.`, PAD, y0 - 8, C.text, "400 12px");
    if (spec.dirty) { const g = spic.getContext("2d"), im = g.createImageData(N, ROWS), quiet = rgb(C.faint); let m = 1; if (!spec.metric) for (const r of spec.rows) if (r) for (let t = 0; t < N; t += 4) m = Math.max(m, r.v[t]); for (let j = 0; j < ROWS; j++) { const r = spec.rows[j]; for (let t = 0; t < N; t++) { const o = ((ROWS - 1 - j) * N + t) * 4, c = r ? heat(r.v[t] / m) : quiet; im.data[o] = c[0]; im.data[o + 1] = c[1]; im.data[o + 2] = c[2]; im.data[o + 3] = 255; } } g.putImageData(im, 0, 0); spec.dirty = false; }
    sx.imageSmoothingEnabled = false; sx.drawImage(spic, PAD, y0, W, H2); const v = model.by[focus.name].p[focus.key].segs[0].v, yv = (u) => y0 + H2 - H2 * (u * (ROWS - 1) + 0.5) / ROWS, u = toU(spec.r, v), show = (x) => (nm === "takes" || nm === "timeout" ? dur(x) : nm === "retry" ? `${Math.round(x * 100)}%` : num(x));
    sx.fillStyle = C.patch; sx.fillRect(PAD, yv(u) - 1.6, W, 3.2); sx.fillStyle = C.text; sx.fillRect(PAD - 4, yv(u) - 0.6, W + 4, 1.2); say(show(v), PAD - 8, yv(u) + 4, C.text, "500 12px", "right"); for (const q of [0, 1]) if (Math.abs(yv(q) - yv(u)) > 15) say(show(neat(nm, toV(spec.r, q))), PAD - 8, yv(q) + 3, C.dim, "400 11px", "right");
    if (stripMouse && stripMouse.y > y0 && stripMouse.y < y0 + H2 && stripMouse.x > PAD) {
      const j = clamp(Math.floor((y0 + H2 - stripMouse.y) / H2 * ROWS), 0, ROWS - 1), r = spec.rows[j], val = neat(nm, toV(spec.r, j / (ROWS - 1))), yy = yv(j / (ROWS - 1)); sx.fillStyle = C.text; sx.fillRect(PAD, yy - 0.4, W, 0.8);
      if (r) { const s = `${show(val)}: ${line ? `${num(r.mean)} waiting on average` : `${Math.round(100 - r.lost * 100)}% answered over the window`}`; sx.font = `400 12px ${UI}`; const tw = sx.measureText(s).width + 16, tx = clamp(stripMouse.x + 12, PAD, w - tw), ty = clamp(yy - 30, y0, y0 + H2 - 24); sx.fillStyle = C.text; sx.fillRect(tx, ty, tw, 22); say(s, tx + 8, ty + 15, C.ground, "400 12px"); }
    }
  }
  sx.fillStyle = C.text; sx.fillRect(X(T) - 0.6, 0, 1.2, H1); sx.globalAlpha = 0.6; sx.fillRect(X(T) - 0.6, y0, 1.2, H2); sx.globalAlpha = 1; sx.beginPath(); sx.moveTo(X(T) - 4, 0); sx.lineTo(X(T) + 4, 0); sx.lineTo(X(T), 6); sx.fill();
}
const LH = 38;
function drawLenses() {
  for (const k in lenses) {
    const l = lenses[k], n = model.by[l.n]; if (!n) continue; const w = size(l.c, LH), g = l.c.getContext("2d"), r = out.r[l.n], b = base.r[l.n], f = { queue: "backlog", busy: "busy", wait: "wait", flow: "served" }[l.kind], top = l.kind === "busy" ? 1 : Math.max(1e-6, ...r[f], ...(b ? b[f] : [])) * 1.08;
    g.setTransform(dpr, 0, 0, dpr, 0, 0); g.clearRect(0, 0, w, LH); if (b && out !== base) { g.setLineDash([2, 3]); scope(g, b[f], 0, 3, w, LH - 4, top, C.dim); g.setLineDash([]); } scope(g, r[f], 0, 3, w, LH - 4, top, l.kind === "busy" || l.kind === "flow" ? C.level[0] : C.level[2], true, 1.2);
    g.fillStyle = C.text; g.fillRect(w * ti / (N - 1), 0, 1, LH); const v = r[f][ti], s = l.kind === "busy" ? `${Math.round(v * 100)}% busy` : l.kind === "wait" ? `${dur(Math.min(v, n.p.timeout?.series[ti] ?? 1e9))} wait` : l.kind === "flow" ? `${num(v * (model.order[0].per || 1))} ${tune.per}` : `${num(v)} in line`; g.font = `400 11px ${UI}`; g.textAlign = "left"; const tw = g.measureText(s).width; g.fillStyle = C.card; g.globalAlpha = 0.85; g.fillRect(2, 2, tw + 8, 15); g.globalAlpha = 1; g.fillStyle = C.text; g.fillText(s, 6, 13);
  }
}

// ---------------------------------------------------------------- saying what is happening, from the numbers
let said = "", saidAt = 0, saidTi = 0, script = null;
function narrate(now) {
  let s; const k = model.order[0].per || 1; if (Math.abs(ti - saidTi) > 9) saidAt = 0; saidTi = ti;
  if (script) s = script; else {
    const svc = model.order.filter((n) => n.kind === "service"), pain = (n) => { const r = out.r[n.name], tm = n.p.timeout?.series[ti] || model.bin * 60; if (r.arr[ti] <= 0 && r.backlog[ti] < 1) return 0; return r.open[ti] * 3 + r.wait[ti] / tm + (r.served[ti] > 0 ? 3 * r.wasted[ti] / r.served[ti] : 0); };
    const n = svc.reduce((a, b) => (pain(b) > pain(a) + 1e-9 ? b : a), svc[0]), r = n && out.r[n.name], w = out.wanted, peakW = Math.max(...w), calm = w[ti] < peakW * 0.7 && ti > w.indexOf(peakW), share = r && r.arr[ti] > 0 ? r.again[ti] / r.arr[ti] : 0, tp = Math.max(0, ti - 6);
    const cap = r ? r.servers[ti] / (n.p.takes.series[ti] || 1) * k : 0, u = tune.unit;
    if (!n) s = "Add a service to give the work somewhere to go.";
    else if (r.open[ti]) s = `${n.name}'s breaker is open. It turns calls away while the line clears, then lets them back in.`;
    else if (r.served[ti] > 0 && r.wasted[ti] / r.served[ti] > 0.5) s = calm ? `The rush is over, but ${n.name} is still stuck. Every server is busy with callers who have already left, and those callers keep trying again.` : `${n.name} works flat out, but each answer comes too late. The caller has gone, and ${share > 0.05 ? `${Math.round(share * 100)}% of its calls are repeats` : "nobody hears it"}.`;
    else if (n.cancel && r.failed[ti] > 0.02 * r.arr[ti] && !(n.p.limit && r.wait[ti] < n.p.timeout.series[ti] * 0.95)) s = `${n.name} can finish ${num(cap)} ${tune.per} and is asked for ${num(r.arr[ti] * k)}. People leave after ${dur(n.p.timeout.series[ti])}${share > 0.05 ? `, and ${Math.round(share * 100)}% of those asking are back for another try` : ""}.`;
    else if (r.backlog[ti] > r.backlog[tp] + 0.5 && r.busy[ti] > 0.97) s = `${n.name} is asked for ${num(r.arr[ti] * k)} ${tune.per} and can finish ${num(cap)}. The line grows${share > 0.05 ? `, and ${Math.round(share * 100)}% of it is people trying again` : ""}.`;
    else if (r.backlog[ti] > 1 && r.busy[ti] > 0.97) s = r.failed[ti] > 0 && n.p.limit ? `The line at ${n.name} is full, so some calls are turned away at once. The ones let in are answered in time.` : `${n.name} is working off its line: ${num(r.backlog[ti])} to go.`;
    else { const fed = svc.filter((x) => !model.order.some((q) => q.kind === "queue" && q.edges.some((e) => e.node === x))), b = (fed.length ? fed : svc).reduce((a, c) => (out.r[c.name].busy[ti] > out.r[a.name].busy[ti] ? c : a)), q = model.order.filter((x) => x.kind === "queue").sort((a, c) => out.r[c.name].backlog[ti] - out.r[a.name].backlog[ti])[0]; s = `All ${u} are answered. ${b.name} is the busiest, at ${Math.round(out.r[b.name].busy[ti] * 100)}%.`; if (!model.hasTimeout && q && out.r[q.name].backlog[ti] > 1) s = `${num(out.r[q.name].backlog[ti])} ${u} wait at ${q.name} for the next departure. ${b.name} is ${Math.round(out.r[b.name].busy[ti] * 100)}% busy.`; }
    s = s[0].toUpperCase() + s.slice(1);
  }
  const shape = s.replace(/[\d.,]+/g, "#"); if (s !== said && (now - saidAt > 1700 || !said || script || !on) && (shape !== said.replace(/[\d.,]+/g, "#") || now - saidAt > 400)) { if (shape !== said.replace(/[\d.,]+/g, "#")) saidAt = now; said = s; $("say").textContent = s; }
}

// ---------------------------------------------------------------- transport
function setPlay(v) { on = v; $("play").textContent = v ? "Pause" : "Play"; $("play").setAttribute("aria-pressed", String(v)); if (audio) v ? audio.resume() : audio.suspend(); }
// The sounds that play the steps of a bar are asked a little ahead of time; their modules light up when it is heard.
function playSteps() {
  const n = TRK.BARS * TRK.STEPS, sN = N / n, s = Math.floor((T + 0.2 * N / seconds()) / sN) % n; if (s === lastStep) return; if (lastStep < 0 || (s - lastStep + n) % n > 4) lastStep = (s - 1 + n) % n;
  while (lastStep !== s) { lastStep = (lastStep + 1) % n; const ahead = ((lastStep * sN - T + 1.5 * N) % N - N / 2) * seconds() / N; const names = synth.step(lastStep, audio.currentTime + Math.max(0, ahead), song(), out, model); if (names.length) setTimeout(() => { for (const n of names) flash[n] = 1; }, Math.max(0, ahead) * 1000); }
}
async function setSound(k) {
  let v = NOISES[k]; if (synth) { synth.stop(); synth = null; } if (v) try { audio ??= new (window.AudioContext || window.webkitAudioContext)(); await audio.resume(); synth = new v.make(audio, tune); noise = k; lastStep = -1; setPlay(true); } catch (e) { console.error(e); v = null; $("error").textContent = "This browser didn't allow sound."; }
  $("sound").textContent = `Sound: ${v ? v.title : "off"}`; for (const b of $("sounds").children) b.setAttribute("aria-pressed", String((b.dataset.k || null) === (v ? k : null)));
}
let last = performance.now();
function frame(now) {
  const dt = Math.min(0.1, (now - last) / 1000); last = now;
  if (on && !drag?.scrub) { T += dt * N / seconds(); if (T >= N) T -= N; } ti = clamp(Math.floor(T), 0, N - 1);
  if (synth?.grid && on) playSteps(); else if (synth && on) { const LOOP = seconds(), sN = N / 160, s = Math.floor((T + 0.1 * N / LOOP) / sN) % 160; if (s !== lastStep) { lastStep = s; const when = audio.currentTime + clamp(((s * sN - T + N) % N) * LOOP / N, 0, 0.12); for (const n of synth.step(s, when, model, out, Math.min(N - 1, Math.floor(s * sN)), max)) flash[n] = 1; } }
  for (const k in flash) flash[k] *= Math.exp(-dt * 6);
  if (model) { work(); drawPatch(on ? dt : 0, dt); drawStrip(); drawLenses(); markNow(); narrate(now); $("clock").textContent = hhmm(ti); if (!cm.hasFocus() || hover) link(hover); }
  requestAnimationFrame(frame);
}

// ---------------------------------------------------------------- hands on the patch
const where = (e) => { const b = pc.getBoundingClientRect(); return { x: (e.clientX - b.left) / scale, y: (e.clientY - b.top) / scale }; };
const under = (p) => { for (let i = hits.length - 1; i >= 0; i--) { const h = hits[i]; if (p.x >= h.x && p.x <= h.x + h.w && p.y >= h.y && p.y <= h.y + h.h) return h; } return null; };
const CUR = { pick: "pointer", look: "default", thing: "pointer", row: "pointer", solo: "pointer", plug: "pointer", none: "default", dial: "ns-resize", step: "ns-resize", toggle: "pointer", jack: "crosshair", cut: "pointer", body: "grab" };
const quit = () => { if (touring) { touring = 0; script = null; $("tour").textContent = noise ? "Show me, with sound" : "Show me"; } };
function connect(from, to) { const n = model.by[from]; if (n.edges.some((x) => x.to === to)) return; rewire(n, [...n.edges, { group: 99, raw: to }]); if (err) { const m = err.message; cm.undo(); $("error").textContent = `${m}.`; } }
function show(name) { open = name; const n = name && model.by[name]; if (n?.kind === "service") { const k = DIALS.find((q) => n.p[q]?.flat); if (k && focus?.name !== name) focus = { name, key: k }; } place(); plan(); }
// Dials, bars and sockets take the finger; anywhere else, the page scrolls.
pc.addEventListener("touchstart", (e) => { const h = under(where(e.touches[0])); if (h && ["dial", "step", "jack"].includes(h.type)) e.preventDefault(); }, { passive: false });
pc.addEventListener("pointerdown", (e) => {
  mouse = where(e); if (BOARD[layout]) drawBoard(0); const h = under(mouse); quit(); if (!h || typing) return; // a tap comes without a hover, so look again
  if (err && !["body", "row", "solo", "thing", "pick", "look"].includes(h.type)) return; // the drawing shows the last working score, so its positions don't fit the text
  if (h.type === "none") return; if (h.type === "plug") return connect(h.name, h.to); if (h.type === "row") return show(h.name); if (h.type === "solo") { synth.solo = synth.solo === h.id ? null : h.id; return; }
  if (h.type === "toggle") return toggle(h.name, h.fn); if (h.type === "cut") return rewire(h.n, h.n.edges.filter((x) => x !== h.e));
  pc.setPointerCapture(e.pointerId); if (e.pointerType === "mouse") e.preventDefault(); cm.getInputField().blur();
  if (h.type === "jack") { wire = h.name; drag = { type: "wire", name: h.name }; return; }
  if (h.type === "look") return; if (h.type === "pick") { drag = { type: "pick", id: h.id, p: mouse }; return; }
  if (h.type === "thing") { const n = model.by[h.name], flat = !err && e.pointerType === "mouse" && n.p.servers?.flat, r = flat && range(h.name, "servers", n.p.servers.segs[0].v); drag = { type: "pull", name: h.name, p: mouse, r, u: r && toU(r, n.p.servers.segs[0].v) }; return; }
  if (h.type === "dial") { focus = { name: h.name, key: h.key }; plan(); drag = { ...h, p: mouse, u: toU(h.r, model.by[h.name].p[h.key].segs[0].v) }; return; }
  if (h.type === "step") { drag = { ...h, y0: h.y, hh: h.h }; stepTo(mouse); return; }
  const s = spots[h.name]; drag = { type: "body", name: h.name, dx: mouse.x - s.x, dy: mouse.y - s.y, from: mouse };
});
function stepTo(p) { const n = model.by[drag.name], g = n?.p[drag.key].segs[drag.i]; if (!g) return; const v = clamp((drag.y0 + drag.hh - p.y) / drag.hh, 0, 1) * drag.top, s = word(drag.top > 20 ? Math.round(v) : v, g.unit, drag.top > 8 || drag.key === "servers"); if (s !== modelText.slice(g.s, g.e)) put(g.s, g.e, s); }
pc.addEventListener("pointermove", (e) => {
  mouse = where(e); const h = under(mouse); if (!drag) { hover = h?.name || null; pc.style.cursor = !h ? "default" : h.type === "body" && layout !== "patch" ? (small && layout === "flow" ? "pointer" : "default") : CUR[h.type]; return; }
  if (drag.type === "pick") return; if (drag.type === "pull") { if (drag.far ||= Math.hypot(mouse.x - drag.p.x, mouse.y - drag.p.y) > 5) { if (!drag.r || err) return; if (focus?.name !== drag.name || focus.key !== "servers") focus = { name: drag.name, key: "servers" }; const v = neat("servers", toV(drag.r, clamp(drag.u + (drag.p.y - mouse.y) / 170, 0, 1))); if (v !== model.by[drag.name].p.servers.segs[0].v) setValue(drag.name, "servers", v); } return; }
  if (err) return; if (drag.type === "dial") { const u = clamp(drag.u + (drag.p.y - mouse.y + (mouse.x - drag.p.x)) * scale / 150, 0, 1), v = neat(drag.key, toV(drag.r, u)), g = model.by[drag.name]?.p[drag.key]?.segs[0]; if (g && Math.abs(g.v - v) > 1e-9) setValue(drag.name, drag.key, v); }
  else if (drag.type === "step") stepTo(mouse); else if (drag.type === "body" && layout !== "patch") drag.far ||= Math.hypot(mouse.x - drag.from.x, mouse.y - drag.from.y) > 6; else if (drag.type === "body" && (drag.far ||= Math.hypot(mouse.x - drag.from.x, mouse.y - drag.from.y) > 4)) { const b = at_(drag.name); const to = { x: clamp(mouse.x - drag.dx, 4, pc.clientWidth / scale - b.w - 4), y: clamp(mouse.y - drag.dy, 22, pc.height / dpr / scale - b.h - 6) }; moved[drag.name] = to; goal[drag.name] = to; spots[drag.name] = { ...to }; pc.style.cursor = "grabbing"; }
});
const drop = (e) => {
  if (drag?.type === "pick") { const d = drag, p = where(e); drag = null; if (e.type === "pointerup" && Math.hypot(p.x - d.p.x, p.y - d.p.y) < 8) pick(d.id); return; }
  if (drag?.type === "pull" && !drag.far && e.type === "pointerup") { const n = drag.name; drag = null; show(open === n ? null : n); }
  if (small && !BOARD[layout] && drag?.type === "body" && !drag.far) show(open === drag.name || kindOf(drag.name) === "answers" ? null : drag.name);
  if (wire && !err) { const to = Object.keys(spots).find((n) => n !== "answers" && n !== wire && model.by[n]?.kind !== "demand" && ((b) => seen(b.x, b.y, b.w, b.h))(at_(n))); if (to) connect(wire, to); }
  wire = null; drag = null;
};
pc.addEventListener("pointerup", drop); pc.addEventListener("pointercancel", drop); pc.addEventListener("pointerleave", () => { if (!drag) { hover = null; mouse = { x: -1, y: -1 }; } });
const spot = (e) => { const b = sc.getBoundingClientRect(); return { x: e.clientX - b.left, y: e.clientY - b.top }; };
const scrub = (p) => { T = clamp((p.x - PAD) / (sc.clientWidth - PAD - 2), 0, 0.9999) * N; };
sc.addEventListener("pointerdown", (e) => { quit(); const p = spot(e); sc.setPointerCapture(e.pointerId); if (p.y < H1 + AX) { drag = { scrub: true }; scrub(p); } else if (focus && !err && !typing) { const y0 = H1 + AX + HEAD; if (p.y > y0 && p.x > PAD) { const j = clamp(Math.floor((y0 + H2 - p.y) / H2 * ROWS), 0, ROWS - 1); setValue(focus.name, focus.key, neat(focus.key, toV(spec.r, j / (ROWS - 1)))); } } });
sc.addEventListener("pointermove", (e) => { stripMouse = spot(e); if (drag?.scrub) scrub(stripMouse); }); sc.addEventListener("pointerup", () => { drag = null; }); sc.addEventListener("pointercancel", () => { drag = null; }); sc.addEventListener("pointerleave", () => { stripMouse = null; });

// ---------------------------------------------------------------- buttons
function load(k, txt) {
  key = k; tune = TUNES[k]; base = null; moved = {}; hover = null; focus = { ...tune.start }; small = !!tune.small; open = small || BOARD[layout] ? tune.start.name : null; spots = {}; for (const c in cables) delete cables[c]; flowNow = null; showSize(); for (const r in rings) delete rings[r]; said = "";
  $("tries").innerHTML = tune.tries.map((t, i) => `<button data-i="${i}" id="try-${i}">${t.label}</button>`).join(""); for (const b of $("tunes").children) b.setAttribute("aria-pressed", String(b.dataset.k === k));
  cm.operation(() => cm.setValue(tune.text)); if (!model || modelText !== cm.getValue()) recompile(); cm.clearHistory(); place(true); if (txt && txt !== tune.text) cm.setValue(txt); if (synth) setSound(noise);
}
function showSize() { $("size").textContent = small ? "Modules: small" : "Modules: full"; $("size").setAttribute("aria-pressed", String(small)); $("size").disabled = !!BOARD[layout]; for (const b of $("layouts").children) b.setAttribute("aria-pressed", String(b.dataset.k === layout)); }
// A sketch in the full picture, or all of them.
function pick(id) { WORLDS.sketches.big = id; hover = null; place(true); }
function setLayout(k) {
  if (!LAYOUTS[k] || k === layout) return; const cut = BOARD[k] || BOARD[layout]; layout = k; if (!small) open = BOARD[k] ? focus?.name || null : null; else if (BOARD[k]) open ??= focus?.name || null; wire = drag = hover = null; if (cut) for (const c in cables) delete cables[c];
  showSize(); dress(); place(cut); plan(); try { localStorage.setItem("playable-layout", k); } catch {}
}
$("layouts").innerHTML = Object.entries(LAYOUTS).map(([k, t]) => `<button data-k="${k}" id="layout-${k}">${t}</button>`).join("");
$("layouts").addEventListener("click", (e) => { quit(); setLayout(e.target.dataset.k); });
$("size").addEventListener("click", () => { small = !small; open = small && focus ? focus.name : null; moved = {}; for (const k in cables) delete cables[k]; showSize(); place(true); plan(); });
$("tunes").innerHTML = Object.keys(TUNES).map((k) => `<button data-k="${k}" id="tune-${k}">${TUNES[k].title}</button>`).join("");
$("tunes").addEventListener("click", (e) => { const k = e.target.dataset.k; if (k && !typing) { quit(); load(k); T = N * 0.3; } });
$("tries").addEventListener("click", (e) => { const i = e.target.dataset.i; if (i !== undefined) { quit(); attempt(tune.tries[i]); } });
$("play").addEventListener("click", () => { quit(); setPlay(!on); });
$("undo").addEventListener("click", () => { quit(); if (!typing) cm.undo(); }); $("reset").addEventListener("click", () => { quit(); if (!typing) { moved = {}; flowNow = null; cm.setValue(tune.text); place(); } });
$("add").addEventListener("click", () => { if (err || typing) return; let i = 1; while (model.by[`extra${i}`]) i++; const e = cm.getValue().length; put(e, e, `\nextra${i}: service(8).takes("100ms")\n`); });
document.addEventListener("visibilitychange", () => { if (audio) document.hidden ? audio.suspend() : on && audio.resume(); });
const until = (id, f) => new Promise((ok) => { const go = () => (touring !== id ? ok(false) : f() ? ok(true) : setTimeout(go, 60)); go(); });
$("tour").addEventListener("click", async () => {
  if (touring) { quit(); return; } if (typing) return; const id = (touring = Date.now()); $("tour").textContent = "Stop"; load("checkout"); T = N * 0.17; if (noise) await setSound(noise); setPlay(true);
  if (!await until(id, () => ti > N * 0.76)) return; const before = Math.round(100 - out.lost * 100);
  script = "Now turn one dial. The line has room for 20,000 callers. Give it room for only 4,000, and play the same hour again."; if (!await until(id, () => ti > N * 0.84)) return; await attempt(tune.tries[0]); if (touring !== id) return; T = N * 0.22; script = null;
  if (!await until(id, () => ti > N * 0.72)) return; script = `Same rush, same ${model.by.pricing.p.servers.segs[0].v} servers. A shorter line took the hour from ${before}% answered to ${Math.round(100 - out.lost * 100)}%.`; if (!await until(id, () => ti < N * 0.5)) return; quit();
});
new ResizeObserver(() => model && place(true)).observe(pc.parentElement);
// A world brings its own colours, for the whole page.
const dress = () => {
  C = WORLDS[layout]?.colours || SCHEMES[scheme]; const soft = (h, k) => `#${rgb(h).map((v, i) => Math.round(mix(rgb(C.patch)[i], v, k)).toString(16).padStart(2, "0")).join("")}`; heat = ramp([soft(C.faint, 0.75), soft(C.level[1], 0.7), soft(C.level[2], 0.8), soft(C.level[3], 0.72)]); spec.dirty = true; const st = document.documentElement.style; st.colorScheme = C.dark ? "dark" : "light";
  for (const v of ["ground", "patch", "card", "cardOn", "line", "faint", "text", "dim", "vary"]) st.setProperty(`--${v}`, C[v]); for (const v in C.syntax) st.setProperty(`--s-${v}`, C.syntax[v]); C.level.forEach((c, i) => st.setProperty(`--l${i}`, c));
  $("scheme").textContent = `Colours: ${C.title}`; $("scheme").disabled = !!WORLDS[layout]?.colours;
};
const paint = (k) => { scheme = SCHEMES[k] ? k : "graphite"; dress(); for (const b of $("schemes").children) b.setAttribute("aria-pressed", String(b.dataset.k === scheme)); try { localStorage.setItem("playable-scheme", scheme); } catch {} };
$("schemes").innerHTML = Object.entries(SCHEMES).map(([k, s]) => `<button data-k="${k}" id="scheme-${k}"><span class="chip" style="background:${s.patch};border-color:${s.line}">${[s.text, s.dim, s.faint].map((c) => `<i style="background:${c}"></i>`).join("")}${s.level.map((c) => `<b style="background:${c}"></b>`).join("")}</span><span>${s.title}<small>${s.note}</small></span></button>`).join("");
$("sounds").innerHTML = [...Object.entries(NOISES), ["", { title: "Off", note: "Silent." }]].map(([k, s]) => `<button data-k="${k}" id="sound-${k || "off"}" aria-pressed="${!k}"><span>${s.title}<small>${s.note}</small></span></button>`).join(""); $("sound").hidden = !noise; if (!noise) $("tour").textContent = "Show me";
const MENUS = { scheme: ["schemes", paint], sound: ["sounds", (k) => { quit(); setSound(k); }] }, menu = (id, o) => { for (const m in MENUS) { const v = m === id && o; $(MENUS[m][0]).hidden = !v; $(m).setAttribute("aria-expanded", String(v)); } };
for (const m in MENUS) { const [list, pick] = MENUS[m]; $(m).addEventListener("click", () => menu(m, $(list).hidden)); $(list).addEventListener("click", (e) => { const b = e.target.closest("button"); if (b) pick(b.dataset.k); }); }
document.addEventListener("pointerdown", (e) => { if (!e.target.closest(".menu, #scheme, #sound")) menu(); });
document.addEventListener("keydown", (e) => { const m = Object.keys(MENUS).find((k) => !$(MENUS[k][0]).hidden); if (e.key === "Escape" && m) { menu(); $(m).focus(); } else if (e.key === "Escape" && layout === "sketches" && WORLDS.sketches.big) pick(null); });
window.demo = { paint, setLayout, get layout() { return layout; }, get settled() { return settled(); }, get mx() { return mx; }, get tk() { return tk; }, get wd() { return wd; }, get C() { return C; }, get song() { return song(); }, get synth() { return synth; }, get audio() { return audio; }, get on() { return on; }, get flash() { return flash; }, get cables() { return cables; }, get tags() { return tags.list; }, point: (c, u) => point(c, u), get hits() { return hits; }, geom: { H1, AX, HEAD, H2, PAD }, at: (n) => at_(n), get small() { return small; }, get open() { return open; }, get scheme() { return scheme; }, get out() { return out; }, get model() { return model; }, get spots() { return spots; }, get scale() { return scale; }, get T() { return T; }, set T(v) { T = v; }, get ti() { return ti; }, get jobs() { return jobs.length; }, get err() { return err; }, get base() { return base; }, get rings() { return rings; }, get ms() { return ms; }, cm };
const boot = (d) => { let k = d?.scheme; try { k ??= localStorage.getItem("playable-scheme"); } catch {} let l = d?.layout; try { l ??= localStorage.getItem("playable-layout"); } catch {} if (LAYOUTS[l]) layout = l; paint(k || "graphite"); load(TUNES[d?.key] ? d.key : "checkout", d?.text); setPlay(on); requestAnimationFrame(frame); };
window.claude?.hot?.snapshot?.(() => ({ key, scheme, layout, text: cm.getValue() })); if (window.claude?.hot?.ready) window.claude.hot.ready(boot); else boot(window.claude?.hot?.data);
}
