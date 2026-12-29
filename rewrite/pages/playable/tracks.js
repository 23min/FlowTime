// The model as a drum machine: the window is 16 bars, a bar is 16 steps, and every track has a row.
// Plain numbers. This file knows nothing about sound, and the Tracks layout needs nothing but this file.
const TRK = (() => {
  const BARS = 16, STEPS = 16, MOST = 8, SECONDS = BARS * 4 * 60 / 128; // 128 beats a minute
  const EMPTY = 0, DONE = 1, LATE = 2;
  const SHIFT = [4, 3, 2, 6, 1, 0, 10, 5]; // rows start at different steps, so they don't all strike at once
  // k hits spread as evenly as they go over n steps
  const even = (k, n, shift = 0) => Array.from({ length: n }, (_, i) => (((i - shift + n) % n) * k) % n < k);
  // k of these steps, the ones where it is worst at that moment; where it is equally bad, spread evenly
  const worstOf = (k, bad) => { const ev = even(k, bad.length), v = bad.map((x, i) => Math.round(x * 50) + (ev[i] ? 0.5 : 0)), top = v.map((_, i) => i).sort((a, b) => v[b] - v[a] || a - b).slice(0, k); return bad.map((_, i) => top.includes(i)); };
  const mean = (a, s, e) => { let x = 0; for (let t = s; t < e; t++) x += a[t]; return x / (e - s); };

  // A small system gets a row per module. A big one gets a row per step from the entrance, played by the busiest module there.
  function rows(model) {
    const all = model.order.filter((n) => n.kind !== "demand"); if (all.length <= MOST) return all.map((n) => ({ id: n.name, kind: n.kind, names: [n.name] }));
    const by = {}; for (const n of all) (by[`${n.kind === "queue" ? "queue" : "step"} ${n.depth}`] ??= { depth: n.depth, kind: n.kind, names: [] }).names.push(n.name);
    return Object.entries(by).map(([id, g]) => ({ id, ...g })).sort((a, b) => a.depth - b.depth || (a.kind === "queue") - (b.kind === "queue"));
  }

  function song(model, out) {
    const N = out.wanted.length, cut = (b) => Math.round(b * N / BARS), bars = (f) => Array.from({ length: BARS }, (_, b) => f(cut(b), cut(b + 1), b)), when = (b, i) => Math.floor((b * STEPS + i) * N / (BARS * STEPS));
    // Answers are the ground beat: four to the bar when everybody is answered, fewer when some are lost.
    const kick = { id: "answers", kind: "answers", names: ["answers"], bars: bars((s, e, b) => {
      const w = mean(out.wanted, s, e), load = w > 0 ? mean(out.answered, s, e) / w : 1, lost = worstOf(4 - (load >= 0.98 ? 4 : Math.min(3, Math.round(4 * load))), [0, 4, 8, 12].map((i) => out.loss[when(b, i)]));
      return { name: "answers", load, steps: Array.from({ length: STEPS }, (_, i) => (i % 4 || !(w > 0) ? EMPTY : lost[i / 4] ? LATE : DONE)), again: [] };
    }) };
    let voice = 0; return [kick, ...rows(model).map((tr) => {
      if (tr.kind === "queue") {
        const top = {}; for (const n of tr.names) top[n] = Math.max(1, ...out.r[n].backlog);
        return { ...tr, bars: bars((s, e, b) => { const name = tr.names.reduce((p, q) => (mean(out.r[q].backlog, s, e) / top[q] > mean(out.r[p].backlog, s, e) / top[p] ? q : p)); return { name, level: Array.from({ length: STEPS }, (_, i) => out.r[name].backlog[when(b, i)] / top[name]) }; }) };
      }
      const v = voice++; return { ...tr, voice: v, bars: bars((s, e, b) => {
        const of = tr.names.map((name) => { const r = out.r[name], sv = mean(r.served, s, e), ar = mean(r.arr, s, e); return { name, load: mean(r.busy, s, e), waste: sv > 0 ? mean(r.wasted, s, e) / sv : 0, back: ar > 0 ? mean(r.again, s, e) / ar : 0, open: mean(r.open, s, e) }; });
        const worst = (x) => x.load + (x.waste > 0.5 ? 2 : 0) + x.open, x = of.reduce((p, q) => (worst(q) > worst(p) + 1e-6 ? q : p)), k = x.load > 0.005 ? Math.max(1, Math.round(x.load * STEPS)) : 0;
        const on = even(k, STEPS, SHIFT[v % SHIFT.length]), R = out.r[x.name], at = on.flatMap((y, i) => (y ? [when(b, i)] : [])), of_ = (a, whole) => at.map((t) => (whole[t] > 0 ? a[t] / whole[t] : 0));
        const late = worstOf(Math.round(k * x.waste), of_(R.wasted, R.served)), back = worstOf(Math.round(k * x.back), of_(R.again, R.arr)); let j = 0; const nth = on.map((y) => (y ? j++ : -1));
        return { ...x, hits: k, steps: nth.map((i) => (i < 0 ? EMPTY : late[i] ? LATE : DONE)), again: nth.map((i) => i >= 0 && back[i]) };
      }) };
    })];
  }
  return { BARS, STEPS, SECONDS, EMPTY, DONE, LATE, even, rows, song };
})();
if (typeof module !== "undefined") module.exports = TRK;
