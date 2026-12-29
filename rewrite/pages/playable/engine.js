// A toy flow engine with a Strudel-like score as its input. Text in, one row per series out, no randomness.
// The window is always cut into N bins, whatever its length.
const FT = (() => {
  const N = 360, AGES = 64;
  const UNIT = { ms: 0.001, s: 1, m: 60, h: 3600 };
  const fail = (msg, pos) => { const e = new Error(msg); e.pos = pos; throw e; };

  // ---- score text -> statements, keeping where every part sits in the text
  function parse(text) {
    let i = 0; const out = [];
    const skip = () => { for (;;) { const m = /^(\s+|\/\/[^\n]*)/.exec(text.slice(i, i + 400)); if (!m) return; i += m[0].length; } };
    const ident = () => { const m = /^[A-Za-z_]\w*/.exec(text.slice(i, i + 60)); if (!m) return null; i += m[0].length; return m[0]; };
    const call = (start) => {
      const s = i, fn = ident(); if (!fn) fail("A name is missing here", i);
      const fe = i; skip(); if (text[i] !== "(") fail(`${fn} needs brackets: ${fn}()`, s); i++;
      const args = [];
      for (;;) {
        skip(); if (text[i] === ")") { i++; break; }
        if (i >= text.length) fail(`${fn}( is not closed`, s);
        if (args.length) { if (text[i] !== ",") fail("Expected a comma or a closing bracket", i); i++; skip(); }
        if (text[i] === '"') {
          const e = text.indexOf('"', i + 1); if (e < 0 || text.slice(i, e).includes("\n")) fail("This quote is not closed", i);
          args.push({ str: text.slice(i + 1, e), s: i + 1, e }); i = e + 1;
        } else {
          const m = /^(\d+\.?\d*|\.\d+)/.exec(text.slice(i, i + 30)); if (!m) fail("Expected a number or a quoted pattern", i);
          args.push({ str: m[0], num: true, s: i, e: i + m[0].length }); i += m[0].length;
        }
      }
      return { fn, start: start ?? s, s, fe, e: i, args };
    };
    for (;;) {
      skip(); if (i >= text.length) return out;
      const s = i, name = ident(); if (!name) fail(`"${text[i]}" does not start a line`, i);
      const ne = i; skip(); let label = null;
      if (text[i] === ":") { i++; label = name; skip(); } else i = s;
      const calls = [call()];
      for (;;) { const back = i; skip(); if (text[i] !== ".") { i = back; break; } i++; calls.push(call(back)); }
      out.push({ name: label, s, ne, e: i, calls });
    }
  }

  // ---- mini-notation: "40 40 [70 90] 40!2 60@2 10*3" fills the whole window
  function pattern(arg) {
    const str = arg.str; let i = 0;
    const seq = (inner) => {
      const kids = [];
      for (;;) {
        while (/\s/.test(str[i] || "")) i++;
        if (i >= str.length) { if (inner) fail("A [ is not closed", arg.s); return kids; }
        if (str[i] === "]") { if (!inner) fail("A ] too many", arg.s + i); i++; return kids; }
        let node, reps = 1, w = 1;
        if (str[i] === "[") { i++; node = { kids: seq(true) }; if (!node.kids.length) fail("Empty brackets", arg.s + i - 1); }
        else if (str[i] === "~") { node = { v: 0, s: arg.s + i, e: arg.s + i + 1 }; i++; }
        else {
          const m = /^(\d+\.?\d*|\.\d+)(ms|s|m|h)?(?![A-Za-z])/.exec(str.slice(i)); if (!m) fail(`"${str.slice(i).split(/\s/)[0]}" is not a number`, arg.s + i);
          node = { v: +m[1] * (UNIT[m[2]] || 1), unit: m[2] || "", s: arg.s + i, e: arg.s + i + m[0].length }; i += m[0].length;
        }
        for (let m; (m = /^([*!@])(\d+\.?\d*)/.exec(str.slice(i)));) {
          const n = +m[2]; i += m[0].length;
          if (m[1] === "@") w = n || 1;
          else if (n < 1 || n > 64) fail("Repeat between 1 and 64 times", arg.s + i - 1);
          else if (m[1] === "*") node = { kids: Array(Math.round(n)).fill({ ...node, w: 1 }) };
          else reps = Math.round(n);
        }
        for (let r = 0; r < reps; r++) kids.push({ ...node, w });
      }
    };
    const kids = seq(false); if (!kids.length) fail("An empty pattern", arg.s);
    const segs = [];
    const place = (ks, a, b) => {
      let sum = 0; for (const k of ks) sum += k.w; let x = a;
      for (const k of ks) { const y = x + (b - a) * k.w / sum; if (k.kids) place(k.kids, x, y); else segs.push({ a: x, b: y, v: k.v, unit: k.unit, s: k.s, e: k.e }); x = y; }
    };
    place(kids, 0, 1);
    const series = new Float64Array(N); let j = 0;
    for (let t = 0; t < N; t++) { const x = (t + 0.5) / N; while (j < segs.length - 1 && x >= segs[j].b) j++; series[t] = segs[j].v; }
    return { segs, series, flat: segs.length === 1, arg };
  }
  function smooth(x, bins) {
    const h = Math.max(0, Math.round(bins / 2)), y = new Float64Array(N);
    for (let t = 0; t < N; t++) { let s = 0; for (let k = -h; k <= h; k++) s += x[Math.min(N - 1, Math.max(0, t + k))]; y[t] = s / (2 * h + 1); }
    return y;
  }
  const clock = (a) => { const m = /^(\d{1,2}):(\d\d)$/.exec(a?.str || ""); if (!m) fail('Write a time like "10:00"', a?.s ?? 0); return +m[1] * 60 + +m[2]; };

  // ---- targets: "cart, pricing*3" calls all of them; "card@8 | cash@2" picks one by weight
  function targets(arg) {
    const edges = []; let pos = arg.s;
    arg.str.split(",").forEach((group, g) => {
      const parts = []; let p = pos;
      for (const raw of group.split("|")) {
        const m = /^\s*([A-Za-z_]\w*)((?:[*@]\d+\.?\d*)*)\s*$/.exec(raw); if (!m) { if (!arg.str.trim()) return; fail(`"${raw.trim()}" is not a target`, p); }
        const mult = /\*(\d+\.?\d*)/.exec(m[2]), w = /@(\d+\.?\d*)/.exec(m[2]);
        parts.push({ to: m[1], mult: mult ? +mult[1] : 1, w: w ? +w[1] : 1, group: g, s: p + raw.indexOf(m[1]), raw: raw.trim() }); p += raw.length + 1;
      }
      const sum = parts.reduce((a, b) => a + b.w, 0); for (const x of parts) { x.share = x.w / sum; edges.push(x); }
      pos += group.length + 1;
    });
    return edges;
  }

  const KINDS = { demand: ["per", "smooth", "to"], service: ["takes", "to", "timeout", "retry", "limit", "breaker", "cancel"], queue: ["to"] };
  const LENSES = ["_queue", "_busy", "_wait", "_flow"];

  function compile(text) {
    const stmts = parse(text), nodes = [], by = {}; let from = 600, to = 660;
    for (const st of stmts) {
      const head = st.calls[0];
      if (!st.name) { if (head.fn !== "window") fail(`Give this a name first, like  api: ${head.fn}()`, head.s); from = clock(head.args[0]); to = clock(head.args[1]); if (to <= from) to += 1440; continue; }
      if (!KINDS[head.fn]) fail(`"${head.fn}" is not a module. There are demand, service and queue.`, head.s);
      if (by[st.name]) fail(`There are two modules called ${st.name}`, st.s);
      const n = { name: st.name, kind: head.fn, st, edges: [], lenses: [], p: {}, calls: {} };
      n.calls[head.fn] = head;
      if (head.fn === "demand") n.p.level = pattern(head.args[0] || fail("How much? Try demand(\"40 70 40\")", head.s));
      if (head.fn === "service") n.p.servers = pattern(head.args[0] || fail("How many servers? Try service(8)", head.s));
      for (const c of st.calls.slice(1)) {
        if (c.fn[0] === "_") { if (!LENSES.includes(c.fn)) fail(`No lens ${c.fn}. There are ${LENSES.join(", ")}.`, c.s); n.lenses.push({ kind: c.fn.slice(1), pos: c.s }); continue; }
        if (!KINDS[n.kind].includes(c.fn)) fail(`A ${n.kind} has no .${c.fn}(). It has ${KINDS[n.kind].map((k) => "." + k).join(" ")}`, c.s);
        n.calls[c.fn] = c; const a = c.args[0];
        if (!a && c.fn !== "cancel") fail(`.${c.fn}() needs a value`, c.s);
        if (c.fn === "to") n.edges = targets(a);
        else if (c.fn === "per") n.per = pattern(a).segs[0].v;
        else if (c.fn === "smooth") n.smooth = pattern(a).segs[0].v;
        else if (c.fn === "cancel") n.cancel = true;
        else if (c.fn === "breaker") { n.p.breaker = pattern(a); n.cool = c.args[1] ? pattern(c.args[1]).segs[0].v : 60; }
        else if (c.fn === "retry") { n.p.retry = pattern(a); n.echo = pattern(c.args[1] || { str: "6 3 1", s: c.s }).segs.map((x) => x.v); }
        else n.p[c.fn] = pattern(a);
      }
      if (n.kind === "service" && !n.p.takes) n.p.takes = pattern({ str: "100ms", s: head.e });
      by[n.name] = n; nodes.push(n);
    }
    if (!nodes.some((n) => n.kind === "demand")) fail("Nothing arrives yet. Add a line like  orders: demand(\"40 70 40\")", 0);
    const bin = (to - from) * 60 / N;
    for (const n of nodes) {
      n.parents = 0;
      if (n.kind === "demand") { const k = n.per || 1; let s = n.p.level.series.map((v) => v / k); if (n.smooth) s = smooth(s, n.smooth / bin); n.rate = s; }
    }
    for (const n of nodes) for (const e of n.edges) { const c = by[e.to]; if (!c) fail(`There is no module called ${e.to}`, e.s); if (c.kind === "demand") fail("Nothing can flow into demand", e.s); c.parents++; }
    const left = new Map(nodes.map((n) => [n, n.parents])), order = [], ready = nodes.filter((n) => !n.parents);
    while (ready.length) { const n = ready.shift(); n.depth = n.depth || 0; order.push(n); for (const e of n.edges) { const c = by[e.to]; c.depth = Math.max(c.depth || 0, n.depth + 1); left.set(c, left.get(c) - 1); if (!left.get(c)) ready.push(c); } }
    if (order.length < nodes.length) { const n = nodes.find((x) => !order.includes(x)); fail(`${n.name} is part of a loop. Work that comes back is written with .retry()`, n.st.s); }
    order.forEach((n, i) => { n.i = i; });
    for (const n of nodes) for (const e of n.edges) e.node = by[e.to];
    return { nodes, by, order, from, to, bin, hasTimeout: nodes.some((n) => n.p.timeout), stmts };
  }

  function erlangC(c, a) { let b = 1; for (let k = 1; k <= c; k++) b = a * b / (k + a * b); return b / (1 - (a / c) * (1 - b)); }

  // ---- one pass over the window. ov = {name, key, value} replaces one setting, for "what would this dial do" runs
  const SERIES = ["arr", "first", "again", "served", "good", "wasted", "backlog", "wait", "busy", "failed", "blocked", "open", "late", "own", "servers", "ok"];
  function run(model, ov) {
    const { order, bin } = model, R = {}, S = [];
    for (const n of order) {
      const r = {}; for (const k of SERIES) r[k] = new Float32Array(N); R[n.name] = r;
      S.push({ r, a: new Float64Array(AGES), again: new Float64Array(N + 16), q: 0, fr: 0, openTill: -1, last: 1 });
    }
    const val = (n, k, t) => (ov && ov.name === n.name && ov.key === k ? ov.value : n.p[k] ? n.p[k].series[t] : undefined);
    const capOf = (n, t) => { const tk = val(n, "takes", t); return tk > 0 ? val(n, "servers", t) * bin / tk : 0; };
    const answered = new Float32Array(N), wanted = new Float32Array(N), latency = new Float32Array(N), loss = new Float32Array(N), line = new Float32Array(N);
    const inflow = new Float64Array(order.length), g = new Float64Array(order.length), L = new Float64Array(order.length);
    for (let t = 0; t < N; t++) {
      inflow.fill(0);
      for (const n of order) {
        const s = S[n.i], r = s.r; let out = 0;
        if (n.kind === "demand") { const k = ov && ov.name === n.name && ov.key === "scale" ? ov.value : 1; out = n.rate[t] * k * bin; r.arr[t] = r.served[t] = r.first[t] = out / bin; r.own[t] = 1; }
        else if (n.kind === "queue") {
          let cap = 0; for (const e of n.edges) cap += capOf(e.node, t); const A = inflow[n.i], x = s.q + A; out = n.edges.length ? Math.min(cap, x) : 0; s.q = x - out;
          r.arr[t] = r.first[t] = A / bin; r.served[t] = out / bin; r.backlog[t] = s.q; r.wait[t] = cap > 0 ? s.q / cap * bin : t ? r.wait[t - 1] + bin : 0; r.own[t] = 1; line[t] += s.q;
        } else {
          const a = s.a, c = val(n, "servers", t), tk = val(n, "takes", t), T = val(n, "timeout", t), lim = val(n, "limit", t), th = val(n, "breaker", t), rt = val(n, "retry", t) || 0;
          const K = T ? Math.max(1, Math.round(T / bin)) : AGES, cap = capOf(n, t), mu = cap / bin, first = inflow[n.i], again = s.again[t];
          let A = first + again, blocked = 0, failed = 0, q0 = 0; const busy = s.q > 0; if (busy) for (let k = 1; k < AGES; k++) q0 += a[k];
          if (th !== undefined) {
            if (s.openTill >= 0 && t >= s.openTill && (mu > 0 ? q0 / mu : 1e9) < (T || 1e9)) { s.openTill = -1; s.fr = 0; }
            if (s.openTill < 0 && s.fr > th) s.openTill = t + Math.max(1, Math.round(n.cool / bin));
            if (s.openTill >= 0) { blocked = A; A = 0; }
          }
          if (T && busy) { if (n.cancel) for (let k = K + 1; k < AGES; k++) { failed += a[k]; a[k] = 0; } else failed += K + 1 < AGES ? a[K + 1] : 0; }
          let left = cap, wasted = 0, served = 0;
          if (busy) for (let k = AGES - 1; k >= 1 && left > 0; k--) if (a[k] > 0) { const x = Math.min(a[k], left); a[k] -= x; left -= x; served += x; if (k > K) wasted += x; }
          const now = Math.min(A, left); served += now; let rest = A - now;
          let q = rest; if (busy) for (let k = 1; k < AGES; k++) q += a[k];
          if (lim !== undefined && q > lim) { const x = Math.min(rest, q - lim); rest -= x; q -= x; failed += x; }
          s.q = q > 1e-9 ? q : 0;
          if (busy) { a[AGES - 1] += a[AGES - 2]; for (let k = AGES - 2; k >= 2; k--) a[k] = a[k - 1]; } a[1] = rest;
          let late = 0; if (T && busy && !n.cancel) for (let k = K + 1; k < AGES; k++) late += a[k];
          const good = served - wasted;
          if (rt && failed) { let sum = 0; for (const e of n.echo) sum += e; n.echo.forEach((e, j) => { if (t + 1 + j < N) s.again[t + 1 + j] += failed * rt * e / (sum || 1); }); }
          s.fr = 0.5 * s.fr + 0.5 * (failed + good > 0 ? failed / (failed + good) : 0);
          const lam = A / bin, off = lam * tk; let w = mu > 0 ? (q0 + q) / 2 / mu : q < 1e-6 ? 0 : t ? r.wait[t - 1] + bin : 0;
          if (off < c && off > 0.3 * c && q < 1) {
            if (off !== s.eo || c !== s.ec) { const k = Math.max(1, Math.round(c)); s.eo = off; s.ec = c; s.ew = erlangC(k, Math.min(off, 0.995 * k)) / Math.max(1e-6, c / tk - lam); }
            w += Math.min(bin * 3, s.ew);
          }
          const lost = (1 - rt) * failed + blocked, decided = good + lost; if (decided > 1e-6) s.last = good / decided;
          r.arr[t] = (first + again) / bin; r.first[t] = first / bin; r.again[t] = again / bin; r.served[t] = served / bin; r.good[t] = good / bin; r.wasted[t] = wasted / bin;
          r.backlog[t] = q; r.wait[t] = w; r.busy[t] = cap > 0 ? served / cap : 0; r.failed[t] = failed / bin; r.blocked[t] = blocked / bin; r.open[t] = s.openTill >= 0 ? 1 : 0; r.late[t] = late; r.own[t] = s.last; r.servers[t] = c;
          out = served; line[t] += q;
        }
        for (const e of n.edges) inflow[e.node.i] += out * e.mult * e.share;
      }
      // answered: every module called must answer; a split counts by its shares; what waits in a queue is answered later
      for (let i = order.length - 1; i >= 0; i--) {
        const n = order[i], r = S[i].r; let ok = 1, slow = 0, group = -1, acc = 0, accL = 0;
        const close = () => { if (group >= 0) { ok = Math.min(ok, acc); slow = Math.max(slow, accL); } };
        if (n.kind !== "queue") for (const e of n.edges) { if (e.group !== group) { close(); group = e.group; acc = accL = 0; } acc += e.share * g[e.node.i]; accL += e.share * L[e.node.i]; } close();
        g[i] = r.ok[t] = n.kind === "queue" ? 1 : r.own[t] * ok;
        const T = val(n, "timeout", t); L[i] = n.kind === "queue" ? 0 : n.kind === "demand" ? slow : Math.min(r.wait[t], T || 1e9) + val(n, "takes", t) + slow;
        if (n.kind === "demand") { wanted[t] += r.arr[t]; answered[t] += r.arr[t] * g[i]; latency[t] = Math.max(latency[t], L[i]); }
      }
      loss[t] = wanted[t] > 0 ? 1 - answered[t] / wanted[t] : 0;
    }
    let sw = 0, sa = 0, sl = 0; for (let t = 0; t < N; t++) { sw += wanted[t]; sa += answered[t]; sl += line[t]; }
    return { r: R, wanted, answered, latency, loss, line, lost: sw ? 1 - sa / sw : 0, meanLine: sl / N };
  }
  return { N, parse, compile, run, pattern, erlangC, LENSES };
})();
if (typeof module !== "undefined") module.exports = FT;
