// Ways to draw the same run, to choose from by looking. To drop them all, delete this file, its script tag and the "sketches" entries in app.js.
WORLDS.sketches = (() => {
  const { hash, clamp, mix, ease, blend, plan, health, calls } = WORLDS.kit, TAU = Math.PI * 2, FONT = '"Instrument Sans", system-ui, sans-serif', LIMIT = 0.8, FUTURE = 0.5; // over LIMIT busy a service opens up; FUTURE is how bright what is still to come is
  const V = {}, M = {}; let time = 0; // eased values per service, and how far the calls on each connection have moved
  const lv = (k, u) => k.C.level[u < 0.6 ? 0 : u < 0.85 ? 1 : 2], hot = (k, u) => k.C.level[u < 0.3 ? 0 : u < 0.6 ? 1 : u <= 1 ? 2 : 3];
  const poly = (g, p) => { g.beginPath(); for (let i = 0; i < p.length; i++) i ? g.lineTo(p[i][0], p[i][1]) : g.moveTo(p[i][0], p[i][1]); };
  const name = (k, s, x, y, al = "center") => { const { g } = k; g.font = `500 10.5px ${FONT}`; g.textAlign = al; g.lineJoin = "round"; g.strokeStyle = k.C.patch; g.lineWidth = 4; g.strokeText(s, x, y); g.fillStyle = k.hover === s ? k.C.text : k.C.dim; g.fillText(s, x, y); };
  const small = (k, s, x, y, al = "center") => { const { g } = k; g.font = `400 9.5px ${FONT}`; g.textAlign = al; g.fillStyle = k.C.dim; g.fillText(s, x, y); };
  const slim = (g, big) => { g.lineWidth = big ? 0.75 : 0.55; g.lineJoin = "round"; g.lineCap = "butt"; };

  // Every module over the whole window: how much it did (u), how long calls waited against their patience, whether the work was wasted,
  // whether it was over its limit, and how far open that makes it.
  let past, pastOf; function history(k) {
    if (pastOf === k.out) return past; pastOf = k.out; past = {}; const N = k.out.wanted.length; for (const n of k.model.order) {
      const r = k.out.r[n.name], top = n.kind === "demand" ? Math.max(1e-9, ...n.rate) : n.kind === "queue" ? Math.max(1, ...r.backlog) : 1, h = (past[n.name] = { kind: n.kind, u: [], wait: [], bad: [], over: [], open: [] }), works = n.kind === "service";
      for (let t = 0; t < N; t++) { h.u.push(clamp((n.kind === "demand" ? r.arr[t] : n.kind === "queue" ? r.backlog[t] : r.busy[t]) / top, 0, 1)); h.wait.push(works && r.backlog[t] > 0.5 ? r.wait[t] / (n.p.timeout?.series[t] || k.model.bin * 6) : 0); h.bad.push(works && r.served[t] > 0 && r.wasted[t] / r.served[t] > 0.5); h.over.push(works && (h.bad[t] || h.wait[t] >= 0.03 || h.u[t] >= LIMIT)); }
      const z = 7; for (let t = 0; t < N; t++) { let a = 0; for (let i = -z; i <= z; i++) a += h.over[clamp(t + i, 0, N - 1)] ? 1 : 0; a /= 2 * z + 1; h.open.push(a * a * (3 - 2 * a)); } h.ever = h.over.some(Boolean);
    } return past;
  }
  const ink = (k, h, t) => (h.bad[t] ? k.C.level[3] : h.kind === "demand" ? k.C.cable : h.kind === "queue" ? k.C.dim : h.wait[t] > 0.02 ? hot(k, 0.6 + h.wait[t] * 0.41) : lv(k, h.u[t] * 0.99));
  // room for each module: those that were over their limit get much more of it
  const shares = (k, H, most, calm = 1) => { const w = k.model.order.map((n) => (H[n.name].ever ? most : calm)), all = w.reduce((a, b) => a + b, 0); let at = 0; return k.model.order.map((n, i) => { const o = [at / all, w[i] / all]; at += w[i]; return o; }); };
  // a picture of the whole window, painted once per run
  function plate(k, S, x, y, w, h, paint) { const id = [k.run, k.C.title, k.dpr].join(); if (S.id !== id) { S.id = id; S.pic ??= document.createElement("canvas"); S.pic.width = Math.ceil(w * k.dpr); S.pic.height = Math.ceil(h * k.dpr); const g = S.pic.getContext("2d"); g.setTransform(k.dpr, 0, 0, k.dpr, -x * k.dpr, -y * k.dpr); g.lineCap = "butt"; g.lineJoin = "round"; paint(g); } return (g = k.g) => g.drawImage(S.pic, x, y, S.pic.width / k.dpr, S.pic.height / k.dpr); }

  // places from left to right inside a rectangle, and the connections between them
  function lay(k, R, edge = 0, slot = 20) {
    const { f, links } = plan(k, 60, 30), cols = f.cols.length, X = (c) => R.x + R.w * (c + 0.5) / cols, Y = (v) => R.y + R.h * v / f.height, at = {}, roads = {}; for (const n of k.model.order) at[n.name] = { x: X(n.depth), y: Y(f.y[n.name] + 30), a: 0 };
    for (const l of links) { const a = at[l.from], b = at[l.to]; roads[l.key] = LAY.track({ a: { x: a.x + edge, y: a.y }, b: { x: b.x - edge, y: b.y } }, f.slots[l.key].map((q) => ({ x0: X(q.col) - slot, x1: X(q.col) + slot, y: Y(f.y[q.id] + q.port) }))); }
    return { f, links, cols, at, roads, step: Math.min(R.w / cols, R.h * 90 / f.height), roots: k.model.order.filter((n) => n.kind === "demand").length };
  }

  // ---- a band per service, in any shape: put(t, share of the thickness) says where
  function bars(g, k, h, id, th, put, step = 2, only) { const N = h.u.length, { C } = k; for (let t = 0; t < N; t += step) { const u = h.u[t]; if (!(u > 0.004) || only && !(h.open[t] > 0.02)) continue; const e = t + step * 0.8, f = only ? h.open[t] : 1; if (h.bad[t]) { g.strokeStyle = C.level[3]; g.lineWidth = clamp(th * 0.08, 0.6, 2.4); g.globalAlpha = 0.9; for (let i = 0; i < Math.max(4, th / 9); i++) { const z = (0.12 + 0.8 * hash(`${id}${t}`, i)) * f; g.beginPath(); g.moveTo(...put(t, z)); g.lineTo(...put(e - step * 0.16, z)); g.stroke(); } g.globalAlpha = 1; continue; } const z = Math.max(0.8 / th, u * f); g.fillStyle = ink(k, h, t); g.beginPath(); g.moveTo(...put(t, 0)); g.lineTo(...put(e, 0)); g.lineTo(...put(e, z)); g.lineTo(...put(t, z)); g.closePath(); g.fill(); } }
  const score = (k, x, y, big) => { const { g } = k; if (big) small(k, "answered", x, y + 13); g.fillStyle = k.C.text; g.font = `400 ${big ? 22 : 11}px ${FONT}`; g.textAlign = "center"; g.fillText(`${Math.round(100 - k.out.loss[k.ti] * 100)}%`, x, y); };
  const stretch = (r1, r0, sh, list) => Object.fromEntries(list.map((n, i) => [n.name, { base: r1 - (sh[i][0] + sh[i][1]) * (r1 - r0), th: sh[i][1] * (r1 - r0) }]));
  // the calls of this moment, as lines from ring to ring at the needle, always from the outer one to the inner one; quiet: only what touches trouble
  function hops(k, S, big, { a, on }, quiet) { const { g, C } = k, mid = (n) => S.ring[n].base + S.ring[n].th * 0.42, H = history(k); for (const c of calls(k)) { if (quiet && !H[c.e.to].over[k.ti] && !(c.bad > 0.5)) continue; const p = mid(c.n.name), q = mid(c.e.to), A = on(p), B = on(q), z = Math.abs(p - q) * 0.45 + 4; g.strokeStyle = c.bad > 0.5 ? C.level[3] : C.dim; g.lineWidth = (big ? 0.7 : 0.5) + (big ? 2.2 : 1.1) * Math.sqrt(Math.min(1, c.rate)); g.globalAlpha = 0.75; g.beginPath(); g.moveTo(...A); g.quadraticCurveTo((A[0] + B[0]) / 2 - Math.sin(a) * z, (A[1] + B[1]) / 2 + Math.cos(a) * z, ...B); g.stroke(); } g.globalAlpha = 1; }
  const needle = (k, S, big, a) => { const { g } = k, on = (r) => [S.cx + Math.cos(a) * r, S.cy + Math.sin(a) * r]; g.strokeStyle = k.C.text; g.lineWidth = big ? 1.2 : 0.9; g.beginPath(); g.moveTo(...on(S.r0 * 0.94)); g.lineTo(...on(S.r1 + 2)); g.stroke(); return { a, on }; };
  // a full turn: what lies behind the needle fades slowly, what is still to come is dimmed
  let film; function lap(k, S, show) {
    const { g } = k, a = -TAU / 4 + TAU * k.T / k.out.wanted.length, R = S.r1 + 4, W = Math.ceil(2 * R * k.dpr); if (!g.createConicGradient) { g.globalAlpha = FUTURE; show(g); g.globalAlpha = 1; g.save(); g.beginPath(); g.moveTo(S.cx, S.cy); g.arc(S.cx, S.cy, R, -TAU / 4, a); g.closePath(); g.clip(); show(g); g.restore(); return a; }
    film ??= document.createElement("canvas"); if (film.width < W || film.height < W) film.width = film.height = W; const f = film.getContext("2d"); f.setTransform(1, 0, 0, 1, 0, 0); f.globalCompositeOperation = "source-over"; f.clearRect(0, 0, film.width, film.height); f.setTransform(k.dpr, 0, 0, k.dpr, -(S.cx - R) * k.dpr, -(S.cy - R) * k.dpr); show(f); const u = clamp(k.T / k.out.wanted.length, 0.0001, 0.9999), c = f.createConicGradient(-TAU / 4, S.cx, S.cy), dark = (x) => `rgba(0,0,0,${x})`; c.addColorStop(0, dark(1 - 0.35 * u)); c.addColorStop(u, dark(1)); c.addColorStop(u, dark(FUTURE)); c.addColorStop(1, dark(FUTURE)); f.globalCompositeOperation = "destination-in"; f.fillStyle = c; f.fillRect(S.cx - R, S.cy - R, 2 * R, 2 * R); g.drawImage(film, 0, 0, W, W, S.cx - R, S.cy - R, W / k.dpr, W / k.dpr); return a;
  }
  const round = (R, big) => { const r1 = Math.min(R.w, R.h) / 2 - (big ? 16 : 4); return { cx: R.x + R.w / 2, cy: R.y + R.h / 2, r1, r0: r1 * 0.24 }; };
  const quarters = (k, S) => [0, 1, 2, 3].forEach((i) => small(k, k.clock(k.out.wanted.length * i / 4), S.cx + [0, S.r1 + 6, 0, -S.r1 - 6][i], S.cy + [-S.r1 - 5, 3, S.r1 + 12, 3][i], ["center", "left", "center", "right"][i]));
  // names around a circle: on the ring where there is room, in two columns where there isn't
  const around = (k, S, R) => (n, i) => { const q = S.ring[n], all = k.model.order.length, half = Math.ceil(all / 2), left = i < half, x = left ? S.cx - S.r1 - 64 : S.cx + S.r1 + 64; if (q.th >= 13) return { x: S.cx - 6, y: S.cy - q.base - q.th / 2 + 3.5, al: "right" }; if (x < 60 || x > k.w - 60) return null; return { x, y: R.y + 14 + (i % half) * (R.h - 20) / half, al: left ? "right" : "left", mark: true }; };

  // ---- straight ones: rows from top to bottom, time from left to right; side: room kept free on the right
  const rows = (k, R, big, side = 0) => { const left = big ? 66 : 2, h = R.h - (big ? 18 : 2), n = k.model.order.length; return { x: R.x + left, w: R.w - left - (big ? 14 : 2) - side, h, row: Object.fromEntries(k.model.order.map((m, i) => [m.name, { y: R.y + i * h / n, h: h / n }])) }; };
  const ticks = (k, S, R) => { for (let i = 0; i <= 4; i++) small(k, k.clock(k.out.wanted.length * i / 4), S.x + S.w * i / 4, R.y + R.h - 1); };
  const beside = (S, R) => (n) => { const q = S.row[n]; return { x: R.x + 58, y: q.y + q.h / 2 + 3.5, al: "right", box: { x: R.x - 14, y: q.y, w: 74, h: q.h } }; };
  // the whole window dimmed, up to now bright, and the needle in between
  function upto(k, S, R, big, show, dim) { const { g } = k, x = S.x + S.w * k.T / k.out.wanted.length; g.globalAlpha = dim; show(); g.globalAlpha = 1; g.save(); g.beginPath(); g.rect(S.x - 1, R.y - 2, x - S.x + 1, R.h + 4); g.clip(); g.fillStyle = k.C.patch; g.fillRect(S.x - 1, R.y - 2, x - S.x + 1, S.h + 4); show(); g.restore(); g.strokeStyle = k.C.text; g.lineWidth = big ? 1.2 : 0.9; g.beginPath(); g.moveTo(x, R.y - 2); g.lineTo(x, R.y + S.h + 1); g.stroke(); return x; }
  // amplitude as a colour, for the waterfalls
  const shade = (k, h, t) => { const { C } = k, u = h.u[t]; if (!(u > 0.004)) return C.patch; if (h.kind !== "service") return blend(C.patch, C.dim, 0.12 + 0.75 * u); if (h.bad[t]) return C.level[3]; if (h.wait[t] > 0.02) return hot(k, 0.6 + h.wait[t] * 0.41); return u < 0.6 ? blend(C.patch, C.level[0], 0.14 + 1.2 * u) : u < 0.85 ? blend(C.level[0], C.level[1], (u - 0.6) / 0.2 > 1 ? 1 : (u - 0.6) / 0.2) : C.level[2]; };
  // the highest it has been in the last stretch of time, as an analyzer holds its peaks
  const height = (h, t) => (h.kind === "service" ? 0.74 * h.u[t] + 0.26 * Math.min(1, h.wait[t] + (h.bad[t] ? 1 : 0)) : 0.74 * h.u[t]), peak = (h, t) => { let p = 0; for (let i = 0; i < 36; i++) if (t - i >= 0) p = Math.max(p, height(h, t - i) - i * 0.004); return p; };

  const A = {
    comb: {
      id: "S3", title: "Comb", hint: "A tooth per server. Where calls wait, the threads fold into pleats.",
      make: (k, R, big) => lay(k, { x: R.x + (big ? 20 : 4), y: R.y, w: R.w - (big ? 30 : 8), h: R.h }, 0, big ? 22 : 8),
      draw(k, S, R, big) {
        const { g, C } = k, all = calls(k), n0 = (c) => (c.v > 0 ? Math.max(1, Math.round((big ? 40 : 17) * Math.sqrt(Math.min(1.1, c.rate)))) : 1), into = {}, out = {}; for (const c of all) { c.m = n0(c); (out[c.n.name] ??= []).push(c); (into[c.e.to] ??= []).push(c); } const sum = (l) => (l || []).reduce((a, c) => a + c.m, 0), tall = Math.max(1, ...k.model.order.map((n) => Math.max(sum(into[n.name]), sum(out[n.name])))), gap = Math.min(big ? 3 : 1.7, S.step * 0.82 / tall), wide = (n) => { const v = V[n.name]; return !v ? 0 : v.queue ? (big ? 22 : 9) : Math.max(big ? 6 : 3, Math.min(v.n * (big ? 3 : 1.5), R.w / S.cols * 0.42)); };
        for (const n of k.model.order) { const y = S.at[n.name].y; let o = -sum(out[n.name]) / 2; for (const c of (out[n.name] || []).sort((a, b) => S.at[a.e.to].y - S.at[b.e.to].y)) { c.y0 = y + o * gap; o += c.m; } o = -sum(into[n.name]) / 2; for (const c of (into[n.name] || []).sort((a, b) => S.at[a.n.name].y - S.at[b.n.name].y)) { c.y1 = y + o * gap; o += c.m; } }
        slim(g, big); for (const c of all) {
          const a = S.at[c.n.name], b = S.at[c.e.to], x0 = a.x + wide(c.n) / 2, x1 = b.x - wide(c.e.node || k.model.by[c.e.to]) / 2, v = V[c.e.to], w = v && !v.queue ? v.wait : 0, len = x1 - x0, L = Math.min(len * 0.66, len * 0.62 * Math.min(1, w)), pitch = big ? 15 : 6.5, amp = (big ? 11 : 4.4) * Math.sqrt(Math.min(1, w)), via = S.f.slots[c.key], my = via.length ? S.roads[c.key].seg.find(([, q]) => q.flat)?.[1].y : null, Y = (u, ya, yb) => { const s = (z) => z * z * (3 - 2 * z); return my == null ? mix(ya, yb, s(u)) : u < 0.5 ? mix(ya, my + (ya - c.y0), s(u * 2)) : mix(my + (ya - c.y0), yb, s(u * 2 - 1)); };
          for (let i = 0; i < c.m; i++) { const ya = c.y0 + (i + 0.5) * gap, yb = c.y1 + (i + 0.5) * gap, lost = i < c.bad * c.m - 0.01, col = lost ? C.level[3] : C.cable, flat = Math.max(0, len - L), m = big ? 26 : 14; g.beginPath(); g.moveTo(x0, ya); for (let j = 1; j <= m; j++) g.lineTo(x0 + flat * j / m, Y(Math.min(1, j / m), ya, yb)); g.strokeStyle = col; g.globalAlpha = 0.85; g.stroke(); if (c.v > 0) { g.setLineDash([big ? 10 : 5, big ? 80 : 44]); g.lineDashOffset = -M[c.key] * (big ? 1 : 0.55) - (i % 5) * 17; g.strokeStyle = lost ? col : C.dot; g.stroke(); g.setLineDash([]); } g.globalAlpha = 1; if (L > 2) { let old = null, X = x0 + flat, Yo = yb; for (let s = 0; s <= L; s += pitch / 8) { const u = s / L, x = x0 + flat + s, y = yb + amp * (0.35 + 0.65 * u) * Math.min(1, s / pitch) * Math.sin(s / pitch * TAU - time * 1.2), h = hot(k, w * u); if (h !== old) { if (old) g.stroke(); g.beginPath(); g.moveTo(X, Yo); g.strokeStyle = h; old = h; } g.lineTo(x, y); X = x; Yo = y; } g.lineTo(x1, yb); g.stroke(); } }
        }
        for (const n of k.model.order) { const p = S.at[n.name], v = V[n.name], h = Math.max(big ? 14 : 6, Math.max(sum(into[n.name]), sum(out[n.name])) * gap + (big ? 10 : 4)), w = wide(n); if (!v) { const m = sum(out[n.name]); g.beginPath(); for (let i = 0; i < m; i++) { const y = p.y + (i - m / 2 + 0.5) * gap; g.moveTo(R.x, y); g.lineTo(p.x, y); } g.strokeStyle = C.cable; g.globalAlpha = 0.85; g.stroke(); g.globalAlpha = 1; continue; } if (v.queue) { g.fillStyle = C.patch; g.fillRect(p.x - w / 2, p.y - h / 2, w, h); g.strokeStyle = C.dim; g.strokeRect(p.x - w / 2, p.y - h / 2, w, h); g.fillStyle = C.dim; g.globalAlpha = 0.55; g.fillRect(p.x - w / 2, p.y + h / 2 - h * v.fill, w, h * v.fill); g.globalAlpha = 1; continue; } const N = Math.round(v.n), z = w / Math.max(1, N); if (!N) { g.strokeStyle = C.line; g.strokeRect(p.x - 3, p.y - h / 2, 6, h); } for (let i = 0; i < N; i++) { const on = i < v.busy * N - 0.01, x = p.x - w / 2 + (i + 0.5) * z, l = on ? h : h * 0.62; g.strokeStyle = !on ? C.cable : v.waste > 0.5 ? C.level[3] : lv(k, (i + 0.5) / N); g.lineWidth = Math.max(0.7, z * (on ? 0.5 : 0.3)); if (on && v.waste > 0.5) g.setLineDash([2, 2]); g.beginPath(); g.moveTo(x, p.y - l / 2); g.lineTo(x, p.y + l / 2); g.stroke(); g.setLineDash([]); } slim(g, big); }
        return { at: S.at, up: (n) => Math.max(14, Math.max(sum(into[n.name]), sum(out[n.name])) * gap + 10) / 2 + 7 };
      },
    },
    circle: {
      id: "A5", title: "Circle", hint: "A ring per service, and one turn is the whole window. What has passed slowly fades.",
      make(k, R, big) { const S = round(R, big), n = k.model.order.length; return { ...S, ring: stretch(S.r1, S.r0, k.model.order.map((_, i) => [i / n, 1 / n]), k.model.order) }; },
      draw(k, S, R, big) {
        const { C } = k, H = history(k), N = k.out.wanted.length, z0 = S.r1 + 2, show = plate(k, S, S.cx - z0, S.cy - z0, 2 * z0, 2 * z0, (g) => { for (const n of k.model.order) { const q = S.ring[n.name]; g.strokeStyle = C.faint; g.lineWidth = 0.7; g.beginPath(); g.arc(S.cx, S.cy, q.base, 0, TAU); g.stroke(); bars(g, k, H[n.name], n.name, q.th, (t, z) => { const a = -TAU / 4 + TAU * t / N, r = q.base + z * q.th * 0.84; return [S.cx + Math.cos(a) * r, S.cy + Math.sin(a) * r]; }); } });
        hops(k, S, big, needle(k, S, big, lap(k, S, show))); if (S.r0 > 15) score(k, S.cx, S.cy + (big ? 8 : 4), big); if (big) quarters(k, S); return { label: around(k, S, R) };
      },
    },
    quiet: {
      id: "A6", title: "Quiet circle", hint: "One thin line within limits. Above 80% busy, or with calls waiting, it opens up.",
      make(k, R, big) { const S = round(R, big), H = history(k); S.r0 = S.r1 * 0.2; return { ...S, ring: stretch(S.r1, S.r0, shares(k, H, k.model.order.length > 12 ? 8 : 4), k.model.order) }; },
      sign: (k) => k.model.order.map((n) => +history(k)[n.name].ever).join(""),
      draw(k, S, R, big) {
        const { g, C } = k, H = history(k), N = k.out.wanted.length, z0 = S.r1 + 2, at = (t, r) => { const a = -TAU / 4 + TAU * t / N; return [S.cx + Math.cos(a) * r, S.cy + Math.sin(a) * r]; }, line = (q, h, t) => q.base + Math.min(q.th * 0.4, big ? 9 : 4) * (0.25 + h.u[t] * 0.75) * (1 - h.open[t]), show = plate(k, S, S.cx - z0, S.cy - z0, 2 * z0, 2 * z0, (g) => { for (const n of k.model.order) { const q = S.ring[n.name], h = H[n.name]; if (h.ever) bars(g, k, h, n.name, q.th, (t, z) => at(t, q.base + z * q.th * 0.86), 2, true); poly(g, Array.from({ length: N + 1 }, (_, t) => at(t, line(q, h, Math.min(N - 1, t))))); g.strokeStyle = h.kind === "service" ? C.dim : C.cable; g.lineWidth = big ? 1 : 0.7; g.stroke(); } });
        hops(k, S, big, needle(k, S, big, lap(k, S, show)), true); if (S.r0 > 15) score(k, S.cx, S.cy + (big ? 8 : 4), big); if (big) quarters(k, S); return { label: around(k, S, R) };
      },
    },
    unrolled: {
      id: "W1", title: "Unrolled", hint: "A row per service, thick where it works. The lines at the needle are the calls, now.",
      make: (k, R, big) => rows(k, R, big),
      draw(k, S, R, big) {
        const { g, C } = k, H = history(k), N = k.out.wanted.length, show = plate(k, S, R.x, R.y - 2, R.w, R.h + 4, (g) => { for (const n of k.model.order) { const q = S.row[n.name], y = q.y + q.h * 0.92; g.strokeStyle = C.faint; g.lineWidth = 0.7; g.beginPath(); g.moveTo(S.x, y); g.lineTo(S.x + S.w, y); g.stroke(); bars(g, k, H[n.name], n.name, q.h, (t, z) => [S.x + S.w * t / N, y - z * q.h * 0.84]); } }), x = upto(k, S, R, big, show, 0.28), mid = (n) => S.row[n].y + S.row[n].h * 0.5;
        for (const c of calls(k)) { const a = mid(c.n.name), b = mid(c.e.to), z = 6 + Math.abs(a - b) * 0.34, bad = c.bad > 0.5; g.beginPath(); g.moveTo(x, a); g.bezierCurveTo(x + z, a, x + z, b, x, b); g.strokeStyle = bad ? C.level[3] : C.dim; g.lineWidth = (big ? 0.7 : 0.5) + (big ? 2.2 : 1.1) * Math.sqrt(Math.min(1, c.rate)); g.globalAlpha = 0.75; g.stroke(); g.globalAlpha = 1; }
        if (big) ticks(k, S, R); return { label: beside(S, R) };
      },
    },
    waterfall: {
      id: "W2", title: "Waterfall", hint: "Colour is how hard a service works. The bars on the right are now, and hold their peaks.",
      make: (k, R, big) => { const live = big ? 160 : Math.min(110, R.w * 0.2); return { ...rows(k, R, big, live), live }; },
      draw(k, S, R, big) {
        const { g, C } = k, H = history(k), N = k.out.wanted.length, show = plate(k, S, S.x, R.y, S.w, S.h, (g) => { for (const n of k.model.order) { const q = S.row[n.name], h = H[n.name], gap = q.h > 14 ? 3 : q.h > 7 ? 1.4 : 0.8; for (let t = 0; t < N; t++) { g.fillStyle = shade(k, h, t); g.fillRect(S.x + S.w * t / N, q.y + gap / 2, S.w / N + 1, q.h - gap); if (h.bad[t] && t % 3 === 0) { g.fillStyle = C.patch; g.fillRect(S.x + S.w * t / N, q.y + gap / 2 + (q.h - gap) * hash(n.name, t) * 0.8, S.w / N * 2.2, Math.max(0.8, q.h * 0.09)); } } } }); upto(k, S, R, big, show, FUTURE);
        const x = S.x + S.w + (big ? 16 : 8), L = S.live - (big ? 24 : 12), full = x + 0.74 * L, seg = big ? 5 : 3; for (const n of k.model.order) { const q = S.row[n.name], h = H[n.name], y = q.y + q.h * 0.2, z = q.h * 0.6, l = height(h, k.ti) * L; g.fillStyle = h.u[k.ti] > 0.004 ? (h.kind === "service" ? ink(k, h, k.ti) : C.dim) : C.faint; for (let i = 0; i < l - 1; i += seg) g.fillRect(x + i, y, seg * 0.64, z); const p = peak(h, k.ti); if (p > 0.01) { g.fillStyle = C.dot; g.fillRect(x + p * L, y, big ? 1.6 : 1, z); } }
        g.strokeStyle = C.line; g.lineWidth = 0.8; g.beginPath(); g.moveTo(full, R.y); g.lineTo(full, R.y + S.h); g.stroke(); if (big) { ticks(k, S, R); small(k, "100%", full, R.y + R.h - 1); } return { label: beside(S, R) };
      },
    },
  };
  // the straight ones are wide, so they share a row of their own; narrower pages get fewer in a row
  const KEYS = Object.keys(A), SHEET = { 3: [["comb", "circle", "quiet"], ["unrolled", "waterfall"]], 2: [["comb"], ["circle", "quiet"], ["unrolled", "waterfall"]], 1: KEYS.map((id) => [id]) }, geo = {};
  // same structure and same room: keep the places
  const made = (k, id, R, big) => { const n = k.model.order.map((n) => `${n.name}${n.kind}${n.edges.map((e) => e.to)}`).join(";"), sig = [n, A[id].sign?.(k), ...[R.x, R.y, R.w, R.h].map(Math.round)].join("|"), slot = `${id}${big}`; if (geo[slot]?.sig !== sig) geo[slot] = { sig, S: A[id].make(k, R, big) }; return geo[slot].S; };
  const wrap = (g, s, w) => { const out = [""]; for (const x of s.split(" ")) { const t = out[out.length - 1], n = t ? `${t} ${x}` : x; if (t && g.measureText(n).width > w) out.push(x); else out[out.length - 1] = n; } return out; };
  return {
    title: "Sketches", plain: true, big: null, box: {}, KEYS, A, V, history, geo,
    place(k, w, tall) { const n = w >= 900 ? 3 : w >= 560 ? 2 : 1; this.sheet = SHEET[n]; this.th = n === 3 ? Math.max(260, tall / 2) : 270; this.H = this.big ? (n === 3 ? Math.max(tall, 420) : 440) : Math.ceil(this.sheet.length * this.th); return { w, h: this.H, card: null }; },
    draw(k, dt, real) {
      const { g, w, C } = k; time += real; const q = k.still ? 1 : ease(real, 6), t = k.ti; for (const x in V) if (!k.model.by[x]) delete V[x];
      for (const n of k.model.order) { if (n.kind === "demand") { delete V[n.name]; continue; } const h = health(k, n), v = (V[n.name] ??= { n: h.servers || 0, busy: 0, waste: 0, wait: 0, fill: 0 }); v.queue = n.kind === "queue"; v.flow = h.flow; v.fill = mix(v.fill, h.r.backlog[t] / Math.max(1, ...h.r.backlog), q); if (!v.queue) { v.n = mix(v.n, h.servers, q); if (Math.abs(v.n - h.servers) < 0.02) v.n = h.servers; v.busy = mix(v.busy, h.busy, q); v.waste = mix(v.waste, h.waste, q); v.wait = mix(v.wait, h.wait, q); } }
      for (const c of calls(k)) M[c.key] = (M[c.key] || 0) + dt * (34 + 60 * Math.sqrt(Math.min(1, c.rate))); this.areas = []; this.box = {}; g.fillStyle = C.patch; g.fillRect(0, 0, w, this.H);
      if (this.big) {
        const a = A[this.big], low = w < 700, top = low ? 72 : 46, R = { x: 14, y: top, w: w - 28, h: this.H - top - 14 }, S = made(k, this.big, R, true), o = a.draw(k, S, R, true); g.globalAlpha = 1; g.setLineDash([]); this.areas.push({ x: 0, y: 0, w, h: this.H, id: null });
        const H = history(k), put = []; k.model.order.forEach((n, i) => {
          const p = o.label ? o.label(n.name, i) : { x: o.at[n.name].x, y: o.at[n.name].y - o.up(n), al: "center" }; if (!p) return; const c = o.at?.[n.name]; this.box[n.name] = p.box || (c ? { x: c.x - 26, y: c.y - 26, w: 52, h: 52 } : { x: p.x - (p.al === "right" ? 70 : p.al === "left" ? 0 : 35), y: p.y - 11, w: 70, h: 16 });
          g.font = `500 10.5px ${FONT}`; const z = g.measureText(n.name).width, x0 = p.al === "right" ? p.x - z : p.al === "left" ? p.x : p.x - z / 2; if (k.hover !== n.name && put.some((q) => x0 < q.x + q.w + 3 && q.x < x0 + z + 3 && Math.abs(q.y - p.y) < 9.5)) return; put.push({ x: x0, y: p.y, w: z }); name(k, n.name, p.x, p.y, p.al); if (p.mark && H[n.name].over[k.ti]) { g.fillStyle = ink(k, H[n.name], k.ti); g.beginPath(); g.arc(p.x + (p.al === "right" ? 8 : -8), p.y - 3.5, 2.5, 0, TAU); g.fill(); }
        });
        g.textAlign = "left"; g.fillStyle = C.text; g.font = `500 13px ${FONT}`; const head = `${a.id}  ${a.title}`; g.fillText(head, 14, 22); const tw = g.measureText(head).width; g.font = `400 11px ${FONT}`; g.fillStyle = C.dim; wrap(g, a.hint, low ? w - 28 : w - tw - 190).slice(0, 2).forEach((s, i) => g.fillText(s, low ? 14 : 14 + tw + 10, (low ? 40 : 22) + i * 14)); g.textAlign = "right"; g.fillText("Back to all", w - 14, 22); return;
      }
      this.sheet.forEach((line, r) => line.forEach((id, i) => {
        const W = w / line.length, H = this.th, x = i * W, y = r * H, on = k.mouse.x >= x && k.mouse.x < x + W && k.mouse.y >= y && k.mouse.y < y + H, a = A[id], R = { x: x + 10, y: y + 52, w: W - 20, h: H - 60 }; this.areas.push({ x, y, w: W, h: H, id }); g.save(); g.beginPath(); g.rect(x, y, W, H); g.clip(); if (on) { g.fillStyle = C.grid; g.fillRect(x, y, W, H); }
        a.draw(k, made(k, id, R, false), R, false); g.restore(); g.globalAlpha = 1; g.setLineDash([]); g.strokeStyle = C.line; g.lineWidth = 1; g.strokeRect(x + 0.5, y + 0.5, W, H); g.textAlign = "left"; g.font = `500 12px ${FONT}`; g.fillStyle = C.text; g.fillText(`${a.id}  ${a.title}`, x + 10, y + 18); g.font = `400 10px ${FONT}`; g.fillStyle = C.dim; wrap(g, a.hint, W - 18).slice(0, 2).forEach((l, j) => g.fillText(l, x + 10, y + 32 + j * 12));
      }));
    },
  };
})();
