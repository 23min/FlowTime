// Where things go, worked out from the calls alone. No drawing here, so it can be tested on its own.
const LAY = (() => {
  // Closest positions to the wanted ones that keep the order and the distances in off (pool adjacent violators).
  function settle(want, weight, off) {
    const B = [], out = [];
    want.forEach((v, i) => { let b = { s: (v - off[i]) * weight[i], w: weight[i], n: 1 }; while (B.length && B[B.length - 1].s / B[B.length - 1].w > b.s / b.w) { const p = B.pop(); b = { s: p.s + b.s, w: p.w + b.w, n: p.n + b.n }; } B.push(b); });
    for (const b of B) for (let j = 0; j < b.n; j++) out.push(b.s / b.w + off[out.length]);
    return out;
  }
  const apart = (a, b, gap) => (a.slot && b.slot ? 6 : a.slot || b.slot ? gap * 0.6 : gap);
  const offsets = (list, gap, h = (n) => n.h) => { const o = [0]; for (let i = 1; i < list.length; i++) o.push(o[i - 1] + h(list[i - 1]) + apart(list[i - 1], list[i], gap)); return o; };

  // Left to right: one column per step, and a slot in every column a cable passes through, so cables go between modules.
  // nodes {id, col, h, port, last}, links {from, to, key}. With prev, modules that keep their column keep their place.
  function flow(nodes, links, gap, prev) {
    const by = {}, cols = []; for (const n of nodes) { by[n.id] = { ...n, nb: [] }; (cols[n.col] ??= []).push(by[n.id]); }
    const slots = {}, segs = [];
    const join = (a, b, w) => { a.nb.push({ n: b, w }); b.nb.push({ n: a, w }); (segs[a.col] ??= []).push([a, b]); };
    for (const l of links) {
      const a = by[l.from], b = by[l.to]; slots[l.key] = []; let p = a;
      for (let c = a.col + 1; c < b.col; c++) { const s = { id: `${l.key}#${c}`, col: c, h: 8, port: 4, slot: true, nb: [] }; by[s.id] = s; cols[c].push(s); slots[l.key].push(s); join(p, s, p.slot ? 6 : 2); p = s; }
      join(p, b, p.slot ? 2 : 1);
    }
    const stays = (n) => !!prev && prev.y[n.id] !== undefined && prev.col[n.id] === n.col && !n.slot;
    const index = (list) => list.forEach((n, i) => { n.i = i; });
    const cross = (c) => { let x = 0; const S = segs[c] || []; for (let i = 0; i < S.length; i++) for (let j = i + 1; j < S.length; j++) if ((S[i][0].i - S[j][0].i) * (S[i][1].i - S[j][1].i) < 0) x++; return x; };
    const near = (c) => (c > 0 ? cross(c - 1) : 0) + cross(c), all = () => cols.reduce((s, _, c) => s + cross(c), 0);
    const mid = (n, side) => { const q = n.nb.filter((e) => !side || Math.sign(e.n.col - n.col) === side); return q.length ? q.reduce((s, e) => s + e.n.i / Math.max(1, cols[e.n.col].length - 1), 0) / q.length : n.i / Math.max(1, cols[n.col].length - 1); };
    const lastly = (list) => [...list.filter((n) => !n.last), ...list.filter((n) => n.last)];
    // move the free ones, one at a time, to the place in their column with the fewest crossings
    const sift = (free) => { for (let c = 0; c < cols.length; c++) for (const n of cols[c].filter((m) => free(m) && !m.last)) { const rest = cols[c].filter((m) => m !== n), end = rest.filter((m) => !m.last).length; let best = null; for (let i = 0; i <= end; i++) { const l = [...rest.slice(0, i), n, ...rest.slice(i)]; index(l); const x = near(c) + Math.abs(mid(n) - i / Math.max(1, end)) * 0.1; if (!best || x < best.x - 1e-9) best = { x, l }; } cols[c] = best.l; index(best.l); } };
    if (prev) {
      for (let c = 0; c < cols.length; c++) { cols[c] = lastly(cols[c]); const kept = cols[c].filter(stays).sort((a, b) => prev.y[a.id] - prev.y[b.id]); cols[c] = lastly([...kept, ...cols[c].filter((n) => !stays(n))]); index(cols[c]); }
      for (let k = 0; k < 3; k++) sift((n) => !stays(n));
    } else {
      cols.forEach((l, c) => { cols[c] = lastly(l); index(cols[c]); }); let best = { x: Infinity };
      for (let k = 0; k < 12; k++) { const side = k % 2 ? 1 : -1, seq = cols.map((_, c) => c); if (side > 0) seq.reverse(); for (const c of seq) { const m = new Map(cols[c].map((n) => [n, mid(n, side)])); cols[c] = lastly([...cols[c]].sort((a, b) => m.get(a) - m.get(b) || a.i - b.i)); index(cols[c]); } sift(() => true); const x = all(); if (x < best.x) best = { x, cols: cols.map((l) => [...l]) }; }
      best.cols.forEach((l, c) => { cols[c] = l; index(l); });
    }
    for (const l of cols) { const o = offsets(l, gap); l.forEach((n, i) => { n.y = stays(n) ? prev.y[n.id] : o[i]; }); }
    for (let k = 0; k < 40; k++) for (let j = 0; j < cols.length; j++) {
      const l = cols[k % 2 ? cols.length - 1 - j : j], want = l.map((n, i) => { if (stays(n)) return prev.y[n.id]; let s = 0, w = 0; for (const e of n.nb) { s += (e.n.y + e.n.port) * e.w; w += e.w; } return w ? s / w - n.port : i ? l[i - 1].y : n.y; });
      settle(want, l.map((n) => (stays(n) ? 60 : n.nb.length ? 1 : 1e-3)), offsets(l, gap)).forEach((y, i) => { l[i].y = y; });
    }
    const top = Math.min(...Object.values(by).map((n) => n.y)), shift = !prev || top < 0 ? -top : 0, y = {}, col = {}; for (const k in by) { y[k] = by[k].y + shift; col[k] = by[k].col; }
    return { cols, slots, y, col, gap, crossings: all(), height: Math.max(...Object.values(by).map((n) => y[n.id] + n.h)) };
  }
  // The same columns with other heights, for when one module is open: the others make room and go back afterwards.
  function room(f, height, stretch) {
    const y = {}; for (const l of f.cols) settle(l.map((n) => f.y[n.id] * stretch), l.map((n) => (height(n) > n.h ? 4 : 1)), offsets(l, f.gap, height)).forEach((v, i) => { y[l[i].id] = v; });
    const top = Math.min(0, ...Object.values(y)); let h = 0; for (const l of f.cols) for (const n of l) { y[n.id] -= top; h = Math.max(h, y[n.id] + height(n)); } return { y, height: h };
  }
  // Callers before the called, and each chain kept together, so the connections stay close to the diagonal.
  function chain(nodes) {
    const seen = new Set(), out = [], go = (n) => { if (seen.has(n)) return; seen.add(n); for (const e of [...n.edges].reverse()) go(e.node); out.push(n); };
    for (const n of [...nodes].reverse()) go(n); out.reverse(); return [...out.filter((n) => n.kind === "demand"), ...out.filter((n) => n.kind !== "demand")];
  }
  const reaches = (a, b) => a === b || a.edges.some((e) => reaches(e.node, b));
  // A connection through its slots, as even points with their distance along it.
  const clamp = (x, a, b) => Math.min(b, Math.max(a, x)), mix = (a, b, k) => a + (b - a) * k;
  function track(c, via) {
    const seg = []; let p = c.a; for (const v of [...via.flatMap((v) => [{ x: v.x0, y: v.y }, { x: v.x1, y: v.y, flat: true }]), c.b]) { seg.push([p, v]); p = v; }
    const Q = [p = c.a]; let len = 0; const L = [0]; for (const [a, b] of seg) { const n = b.flat ? 1 : 14, m = (a.x + b.x) / 2; for (let i = 1; i <= n; i++) { const u = i / n, v = 1 - u, q = b.flat ? b : { x: v * v * v * a.x + 3 * v * v * u * m + 3 * v * u * u * m + u * u * u * b.x, y: (v * v * v + 3 * v * v * u) * a.y + (3 * v * u * u + u * u * u) * b.y }; len += Math.hypot(q.x - p.x, q.y - p.y); Q.push(q); L.push(len); p = q; } }
    return { seg, Q, L, len };
  }
  function along(t, u) { const d = u * t.len; let i = 1; while (i < t.L.length - 1 && t.L[i] < d) i++; const k = clamp((d - t.L[i - 1]) / Math.max(1e-6, t.L[i] - t.L[i - 1]), 0, 1); return { x: mix(t.Q[i - 1].x, t.Q[i].x, k), y: mix(t.Q[i - 1].y, t.Q[i].y, k) }; }
  return { settle, flow, room, chain, reaches, track, along };
})();
