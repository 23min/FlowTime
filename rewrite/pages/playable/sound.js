// The running model as sound. Same score, same sound: the "chance" is a fixed hash of the step number.
// Synth plays drops over a pad. Beat and Arcade play the rows of the Tracks layout. The page works without this file, only silent.
class Rig {
  constructor(ctx, tune) {
    this.ctx = ctx; this.tune = tune; this.voices = [];
    const g = (v, to) => this.gain(v, to);
    const comp = ctx.createDynamicsCompressor(); comp.threshold.value = -16; comp.ratio.value = 5; const lim = ctx.createDynamicsCompressor(); lim.threshold.value = -5; lim.knee.value = 0; lim.ratio.value = 20; lim.attack.value = 0.002; comp.connect(lim); lim.connect(ctx.destination);
    this.master = g(0.8, comp);
    const len = ctx.sampleRate * 3.2, ir = ctx.createBuffer(2, len, ctx.sampleRate);
    for (let c = 0; c < 2; c++) { const d = ir.getChannelData(c); let lp = 0; for (let i = 0; i < len; i++) { const x = this.hash(i * 2 + c, 7) * 2 - 1; lp += (x - lp) * 0.35; d[i] = lp * Math.pow(1 - i / len, 2.6); } }
    const verb = ctx.createConvolver(); verb.buffer = ir; verb.connect(this.wet = g(0.55, this.master)); this.verb = verb;
  }
  gain(v, to) { const x = this.ctx.createGain(); x.gain.value = v; if (to) x.connect(to); return x; }
  hash(a, b) { let h = Math.imul(a + 1, 374761393) ^ Math.imul(b + 11, 668265263); h = Math.imul(h ^ (h >>> 13), 1274126177); return ((h ^ (h >>> 16)) >>> 0) / 4294967296; }
  hz(m) { return 440 * Math.pow(2, (m - 69) / 12); }
  stop() { this.master.gain.setTargetAtTime(0, this.ctx.currentTime, 0.08); setTimeout(() => { for (const v of this.voices) try { v.stop(); } catch {} this.master.disconnect(); }, 500); }
}
class Synth extends Rig {
  constructor(ctx, tune) {
    super(ctx, tune); const g = (v, to) => this.gain(v, to), verb = this.verb;
    // Retries are a delay line with feedback, so they are played by one: its feedback is the share of calls that are repeats.
    this.delay = ctx.createDelay(2); this.delay.delayTime.value = 0.375; this.fb = g(0.1); const tone = ctx.createBiquadFilter(); tone.type = "bandpass"; tone.frequency.value = 1500; tone.Q.value = 0.5;
    this.delay.connect(tone); tone.connect(this.fb); this.fb.connect(this.delay); this.echo = g(0.5, this.master); tone.connect(this.echo); tone.connect(verb);
    // Bass and pad: the system at rest.
    const osc = (type, f, out, det = 0) => { const o = ctx.createOscillator(); o.type = type; o.frequency.value = f; o.detune.value = det; o.connect(out); o.start(); this.voices.push(o); return o; };
    const f0 = this.hz(tune.root - 12);
    this.bass = g(0, this.master); osc("sine", f0, this.bass); osc("triangle", f0 * 2, g(0.18, this.bass), 4);
    this.padF = ctx.createBiquadFilter(); this.padF.type = "lowpass"; this.padF.frequency.value = 500; this.pad = g(0, this.master); this.padF.connect(this.pad); this.pad.connect(verb);
    [0, tune.scale[2], 12, 12 + tune.scale[1]].forEach((s, i) => { osc("sawtooth", this.hz(tune.root + s), this.padF, i % 2 ? 7 : -7); });
    // The line: a swell that gains weight with every waiting call and turns sour once nobody gets through.
    this.lineF = ctx.createBiquadFilter(); this.lineF.type = "lowpass"; this.lineF.frequency.value = 160; this.lineF.Q.value = 5; this.swell = g(0, this.master); this.lineF.connect(this.swell); this.swell.connect(verb);
    this.l1 = osc("sawtooth", f0, this.lineF, -9); this.l2 = osc("sawtooth", f0, this.lineF, 9); this.sourG = g(0, this.lineF); osc("sawtooth", f0 * Math.pow(2, 1 / 12), this.sourG); osc("sawtooth", f0 * Math.pow(2, 6 / 12), this.sourG);
    this.openWas = {};
  }
  drop(at, midi, vol, pan, echo) {
    const c = this.ctx, o = c.createOscillator(), e = c.createGain(), p = c.createStereoPanner(), f = this.hz(midi);
    o.type = "sine"; o.frequency.setValueAtTime(f * 1.5, at); o.frequency.exponentialRampToValueAtTime(f, at + 0.03);
    e.gain.setValueAtTime(0, at); e.gain.linearRampToValueAtTime(vol, at + 0.004); e.gain.exponentialRampToValueAtTime(0.0004, at + 0.42);
    p.pan.value = pan; o.connect(e); e.connect(p); p.connect(this.master); p.connect(this.verb); if (echo) p.connect(this.delay); o.start(at); o.stop(at + 0.5);
  }
  thud(at) {
    const c = this.ctx, o = c.createOscillator(), e = c.createGain(); o.frequency.setValueAtTime(140, at); o.frequency.exponentialRampToValueAtTime(42, at + 0.18);
    e.gain.setValueAtTime(0.5, at); e.gain.exponentialRampToValueAtTime(0.001, at + 0.5); o.connect(e); e.connect(this.master); o.start(at); o.stop(at + 0.55);
  }
  // One sixteenth note. Returns the modules that made a drop, so the page can flash them.
  step(i, at, model, out, t, max) {
    const hits = [], set = (p, v, tc = 0.25) => p.setTargetAtTime(v, at, tc), svc = model.order.filter((n) => n.kind === "service");
    const ok = 1 - out.loss[t]; let line = 0, rep = 0;
    svc.forEach((n, k) => {
      const r = out.r[n.name], m = max[n.name] || 1, share = r.good[t] / m, again = r.arr[t] > 0 ? r.again[t] / r.arr[t] : 0;
      const T = n.p.timeout ? n.p.timeout.series[t] : model.bin * 6; line = Math.max(line, Math.min(1, r.wait[t] / (2 * T))); rep = Math.max(rep, again);
      const h = this.hash(i, k), pan = svc.length > 1 ? -0.7 + 1.4 * k / (svc.length - 1) : 0, deg = this.tune.scale[Math.floor(this.hash(i, k + 40) * this.tune.scale.length)];
      if (h < 0.45 * share * ok && r.good[t] > 0) { this.drop(at, this.tune.root + 24 + deg + 12 * (k % 2), 0.17 + 0.08 * this.hash(i, k + 80), pan, false); hits.push(n.name); }
      if (again > 0.03 && this.hash(i, k + 120) < again) this.drop(at + 0.06, this.tune.root + 36 + deg + 1, 0.10, -pan, true);
      if (r.open[t] && !this.openWas[n.name]) this.thud(at); this.openWas[n.name] = r.open[t];
    });
    set(this.fb.gain, Math.min(0.86, 0.12 + rep * 1.2)); set(this.echo.gain, 0.15 + rep * 0.5);
    set(this.bass.gain, 0.05 + 0.10 * ok, 0.5); set(this.pad.gain, 0.008 + 0.035 * ok, 0.6); set(this.padF.frequency, 300 + 900 * ok, 0.6);
    set(this.swell.gain, 0.17 * line, 0.4); set(this.lineF.frequency, 130 + 700 * line, 0.4); set(this.l1.detune, -9 + 60 * line, 0.8); set(this.l2.detune, 9 + 90 * line, 0.8); set(this.sourG.gain, (1 - ok) * 0.7, 0.5);
    return hits;
  }
}

// The rows as techno. Answers are the kick, and the rest ducks under it. A row plays the steps it fills; work that comes too late
// is a dull thud of noise in place of its note, repeats go to the echo, and a longer line opens the filter.
class Beat extends Rig {
  constructor(ctx, tune) {
    super(ctx, tune); const g = (v, to) => this.gain(v, to); this.solo = null; this.next = 0; this.pads = {}; this.master.gain.value = 0.62; this.wet.gain.value = 0.3;
    this.duck = g(1, this.master); this.room = g(0.2, this.verb); this.duck.connect(this.room);
    const len = ctx.sampleRate, nb = ctx.createBuffer(1, len, len), d = nb.getChannelData(0); for (let i = 0; i < len; i++) d[i] = this.hash(i, 3) * 2 - 1; this.noise = nb;
    this.delay = ctx.createDelay(1); this.delay.delayTime.value = 3 * Beat.STEP; const tone = this.filter("bandpass", 1600, 0.6), fb = g(0.52); this.delay.connect(tone); tone.connect(fb); fb.connect(this.delay); tone.connect(this.duck);
  }
  get grid() { return true; } // plays the 16 steps of a bar
  static STEP = TRK.SECONDS / (TRK.BARS * TRK.STEPS);
  static SOUNDS = ["clap", "bass", "hat", "stab", "bell", "shaker", "tom", "blip"];
  label(tr) { return tr.kind === "answers" ? "kick" : tr.kind === "queue" ? "pad" : Beat.SOUNDS[tr.voice % Beat.SOUNDS.length]; }
  filter(type, f, q = 0.7) { const x = this.ctx.createBiquadFilter(); x.type = type; x.frequency.value = f; x.Q.value = q; return x; }
  // a level that opens at once and dies away
  shape(at, vol, len, to) { const e = this.gain(0, to), p = e.gain; p.setValueAtTime(0, at); p.linearRampToValueAtTime(vol, at + 0.003); p.exponentialRampToValueAtTime(vol * 0.002, at + 0.003 + len); return e; }
  osc(type, f, at, len, to) { const o = this.ctx.createOscillator(); o.type = type; o.frequency.setValueAtTime(f, at); o.connect(to); o.start(at); o.stop(at + len + 0.05); return o; }
  hiss(at, len, to) { const o = this.ctx.createBufferSource(); o.buffer = this.noise; o.loop = true; o.connect(to); o.start(at, this.hash(Math.round(at * 1000), 5) * 0.8); o.stop(at + len + 0.05); }
  kick(at) {
    const e = this.shape(at, 0.95, 0.3, this.master), o = this.osc("sine", 165, at, 0.3, e); o.frequency.exponentialRampToValueAtTime(47, at + 0.09); const f = this.filter("highpass", 2500); f.connect(this.shape(at, 0.14, 0.02, this.master)); this.hiss(at, 0.02, f);
    const p = this.duck.gain; p.setValueAtTime(0.35, at); p.linearRampToValueAtTime(1, at + 0.24);
  }
  play(kind, at, s, line, to) {
    const root = this.tune.root, sc = this.tune.scale, open = 1 + 3.5 * line, via = (f, vol, len) => { f.connect(this.shape(at, vol, len, to)); return f; };
    if (kind === "late") return this.hiss(at, 0.09, via(this.filter("bandpass", 380, 1.1), 2.6, 0.09));
    if (kind === "clap") { for (const [d, v, l] of [[0, 0.22, 0.012], [0.011, 0.22, 0.012], [0.022, 0.34, 0.15]]) { const f = this.filter("bandpass", 1300 * open, 0.9); f.connect(this.shape(at + d, v, l, to)); this.hiss(at + d, l, f); } return; }
    if (kind === "hat") return this.hiss(at, 0.05, via(this.filter("highpass", 7600), 0.16, 0.045 + 0.1 * line));
    if (kind === "shaker") return this.hiss(at, 0.08, via(this.filter("bandpass", 5200, 1.2), 0.16, 0.07));
    if (kind === "bass") { const n = this.hash(s, 21), f = this.hz(root - 12 + (n < 0.2 ? 12 : n < 0.36 ? sc[1] : 0)), l = this.filter("lowpass", 200, 7), v = via(l, 0.42, 0.13); l.frequency.setValueAtTime(700 * open, at); l.frequency.exponentialRampToValueAtTime(150 + 300 * line, at + 0.11); this.osc("sawtooth", f, at, 0.14, v); this.osc("square", f / 2, at, 0.14, v); return; }
    if (kind === "stab") { const l = via(this.filter("lowpass", 1100 * open, 2), 0.11, 0.17); for (const d of [0, sc[1], sc[3]]) this.osc("sawtooth", this.hz(root + 12 + d), at, 0.18, l); return; }
    if (kind === "tom") { const o = this.osc("sine", 190, at, 0.2, this.shape(at, 0.34, 0.2, to)); o.frequency.exponentialRampToValueAtTime(92, at + 0.16); return; }
    const f = this.hz(root + 24 + sc[Math.floor(this.hash(s, 33) * sc.length)]); if (kind === "bell") { this.osc("sine", f, at, 0.45, this.shape(at, 0.1, 0.45, to)); this.osc("sine", f * 2.76, at, 0.2, this.shape(at, 0.035, 0.18, to)); return; }
    this.osc("square", f, at, 0.06, via(this.filter("lowpass", 1800 * open), 0.07, 0.06));
  }
  // The page asks for a step a little early, at times that wobble with the screen. The beat keeps its own steady time and leans towards the page.
  steady(at) { const due = this.next; if (due && Math.abs(at - due) < 0.06) at = due + (at - due) * 0.05; this.next = at + Beat.STEP; return at; }
  step(i, time, list, out, model) {
    const at = this.steady(time), b = Math.floor(i / TRK.STEPS), s = i % TRK.STEPS, t = Math.floor(i * out.wanted.length / (TRK.BARS * TRK.STEPS)), hits = [];
    list.forEach((tr, k) => {
      const bar = tr.bars[b], heard = !this.solo || this.solo === tr.id; if (tr.kind === "queue") return this.hold(tr, k, at, heard ? bar.level[s] : 0); const v = bar.steps[s]; if (!heard || !v) return;
      if (tr.kind === "answers") { if (v === TRK.DONE) this.kick(at); return; }
      const r = out.r[bar.name], T = model.by[bar.name].p.timeout?.series[t] || model.bin * 6, line = Math.min(1, r.wait[t] / T), p = this.ctx.createStereoPanner(), kind = this.label(tr); p.pan.value = kind === "bass" ? 0 : [-0.25, 0, 0.35, -0.4, 0.45, -0.5, 0.2, 0.55][tr.voice % 8]; p.connect(this.duck);
      if (bar.again[s]) p.connect(this.delay); this.play(v === TRK.LATE ? "late" : kind, at, s, line, p); hits.push(bar.name);
    }); return hits;
  }
  // a queue is a held chord that gets louder and brighter as it fills
  hold(tr, k, at, level) {
    const p = (this.pads[tr.id] ??= (() => { const e = this.gain(0, this.duck), f = this.filter("lowpass", 300, 1), up = k % 2 ? 0 : 12; f.connect(e); for (const [d, c] of [[0, -8], [this.tune.scale[3], 8]]) { const o = this.ctx.createOscillator(); o.type = "sawtooth"; o.frequency.value = this.hz(this.tune.root + up + d); o.detune.value = c; o.connect(f); o.start(); this.voices.push(o); } return { e, f }; })());
    p.e.gain.setTargetAtTime(0.07 * level, at, 0.05); p.f.frequency.setTargetAtTime(250 + 1500 * level, at, 0.05);
  }
}

// An early-eighties sound chip in plain numbers: 32-step waves, 16 volume levels, and pitch that changes 60 times a second.
// bend (0 to 1) is what happens when you open it up and short its wires. The same note always breaks in the same way.
const CHIP = (() => {
  const R = 44100, FRAME = 60, hash = Rig.prototype.hash, pulse = (n) => Array.from({ length: 32 }, (_, i) => (i < n ? 15 : 0));
  const WAVES = { p12: pulse(4), p25: pulse(8), p50: pulse(16), tri: Array.from({ length: 32 }, (_, i) => (i < 16 ? i : 31 - i)), saw: Array.from({ length: 32 }, (_, i) => i >> 1) };
  function note({ wave, midi, semis = () => 0, len, bend = 0, seed = 0, hold = false }) {
    const n = Math.ceil(len * R), a = new Float32Array(n), w = WAVES[wave], frames = len * FRAME, loop = hash(seed, 900) < bend ? 2 + Math.floor(hash(seed, 901) * 3) : 0; let ph = 0, reg = 1 + (seed * 7919 & 0x3ffe), v = 0, was = -1, f = 0, mask = 0, slow = 1, vol = 0;
    for (let i = 0; i < n; i++) {
      const frame = Math.floor(i * FRAME / R); if (frame !== was) {
        was = frame; const k = loop ? frame % loop : frame, h = (j) => hash(seed * 64 + k, j); // stuck: the same few frames over and over
        const sag = bend * (2 + 9 * frame / frames), jump = h(5) < bend * 0.45 ? [-12, 7, 19, -24][Math.floor(h(15) * 4)] : 0; // the battery runs down, and a wire slips
        f = 440 * Math.pow(2, (midi + semis(k, frames) - sag + jump - 69) / 12); mask = h(6) < bend ? 1 + Math.floor(h(7) * 30) : 0; slow = 1 + Math.floor(bend * 20 * h(8)); // two address lines touch, the clock drags
        vol = h(9) < bend * 0.22 ? 0 : Math.ceil(15 * (hold ? 1 : 1 - frame / frames)) / 15;
      }
      if (w) { ph += f / R; ph -= Math.floor(ph); if (i % slow === 0) v = w[(Math.floor(ph * 32) ^ mask) & 31] / 7.5 - 1; }
      else for (ph += f * 8 / R; ph >= 1; ph--) { reg = (reg >> 1) | (((reg ^ (reg >> (wave === "metal" ? 6 : 1))) & 1) << 14); v = reg & 1 ? 1 : -1; }
      a[i] = v * vol * Math.min(1, (n - i) / 60);
    }
    return a;
  }
  return { R, WAVES, note };
})();

// The rows as an arcade machine adrift in space. Healthy rows are clean and far away. The row in trouble comes close, gets loud and
// breaks up, and the others step back. Pitch is how busy a row is, loudness how much it is asked, the siren how long its line is.
class Arcade extends Rig {
  constructor(ctx, tune) {
    super(ctx, tune); const g = (v, to) => this.gain(v, to), filter = (type, f, q, to) => { const x = ctx.createBiquadFilter(); x.type = type; x.frequency.value = f; x.Q.value = q; x.connect(to); return x; }; this.solo = null; this.next = 0; this.master.gain.value = 0.7; this.wet.gain.value = 0.75;
    this.near = filter("highpass", 45, 0.7, this.master); this.far = filter("lowpass", 3200, 0.6, g(0.5, this.near)); this.far.connect(this.verb);
    // echoes that cross from side to side, on a tape that wobbles
    const wob = ctx.createOscillator(), depth = g(0.0022); wob.frequency.value = 0.21; wob.connect(depth); wob.start(); this.voices.push(wob); const side = (time, pan) => { const d = ctx.createDelay(1), p = ctx.createStereoPanner(); d.delayTime.value = time; depth.connect(d.delayTime); p.pan.value = pan; d.connect(p); p.connect(this.near); p.connect(this.verb); return d; };
    const l = side(3 * Beat.STEP, -0.8), r = side(3 * Beat.STEP, 0.8); this.echo = g(0.5, l); const a = g(0.55, r), b = g(0.55, l); l.connect(a); r.connect(b); this.far.connect(g(0.35, this.echo));
    // the ship's hum: it loses power when answers stop
    this.hum = g(0, this.near); this.hum.connect(this.verb); const lp = filter("lowpass", 420, 2, this.hum); this.power = [[-12, 0], [-5, 5], [0, -6]].map(([d, c]) => { const o = ctx.createOscillator(); o.type = "triangle"; o.frequency.value = this.hz(tune.root + d); o.detune.value = c; o.connect(lp); o.start(); this.voices.push(o); return [o, d, c]; });
  }
  get grid() { return true; }
  static VOICES = [
    { name: "blip", wave: "p25", up: 12, len: 0.08 }, { name: "engine", wave: "p50", up: 0, len: 0.12, semis: (k) => (k % 2) * 12 }, { name: "coin", wave: "p12", up: 17, len: 0.2, semis: (k) => (k < 3 ? 0 : 5) }, { name: "warble", wave: "tri", up: 12, len: 0.22, semis: (k) => Math.sin(k * 1.3) * 0.7 },
    { name: "zap", wave: "p25", up: 12, len: 0.11, semis: (k) => 14 - k * 3 }, { name: "cricket", wave: "metal", up: 24, len: 0.06 }, { name: "bubble", wave: "tri", up: 12, len: 0.1, semis: (k) => k * 2 }, { name: "star", wave: "saw", up: 24, len: 0.2, semis: (k) => [0, 7, 12, 19][k % 4] },
  ];
  label(tr) { return tr.kind === "answers" ? "march" : tr.kind === "queue" ? "charge" : Arcade.VOICES[tr.voice % 8].name; }
  degree(k) { const s = this.tune.scale; return s[((k % s.length) + s.length) % s.length] + 12 * Math.floor(k / s.length); }
  // trouble moves a sound from far away to right in front of you
  play(at, o, vol, pan, close, echo = 0) {
    const c = this.ctx, a = CHIP.note(o), b = c.createBuffer(1, a.length, CHIP.R), s = c.createBufferSource(), p = c.createStereoPanner(); b.copyToChannel(a, 0); s.buffer = b; p.pan.value = pan; s.connect(p);
    p.connect(this.gain(vol * (0.12 + 0.88 * close), this.near)); p.connect(this.gain(vol * (1 - 0.85 * close), this.far)); if (echo) p.connect(this.gain(vol * echo, this.echo)); s.start(at);
  }
  steady(at) { return Beat.prototype.steady.call(this, at); }
  // how one service is doing at bin t
  state(tr, b, t, out, model) {
    const name = tr.bars[b].name, r = out.r[name], T = model.by[name].p.timeout?.series[t] || model.bin * 6, line = Math.min(1, r.wait[t] / T), bend = r.served[t] > 0 ? r.wasted[t] / r.served[t] : 0;
    return { tr, name, r, line, bend, trouble: Math.max(bend, r.open[t], line > 0.15 ? line * 0.75 : 0), flow: Math.sqrt(Math.min(1.5, r.arr[t] / this.peak)) };
  }
  step(i, time, list, out, model) {
    const at = this.steady(time), b = Math.floor(i / TRK.STEPS), s = i % TRK.STEPS, bin = (j) => Math.floor(j * out.wanted.length / (TRK.BARS * TRK.STEPS)), t = bin(i), t0 = i ? bin(i - 1) : t, root = this.tune.root + (this.tune.scale.includes(3) ? [0, 0, -4, -2] : [0, -3, -7, -5])[b >> 2], heard = (id) => !this.solo || this.solo === id, hits = [];
    this.peak ??= Math.max(1e-6, ...list.flatMap((tr) => (tr.kind === "service" ? tr.names.map((n) => Math.max(...out.r[n].arr)) : [])));
    const svc = list.filter((tr) => tr.kind === "service").map((tr) => this.state(tr, b, t, out, model)), worst = Math.max(0, ...svc.map((x) => x.trouble)), ok = 1 - out.loss[t], ok0 = 1 - out.loss[t0], say = (k, n, o, v) => { for (let j = 0; j < n; j++) this.play(at + j * k, { ...o(j), seed: 7000 + j }, v, 0, 0.7, 0.4); };
    this.hum.gain.setTargetAtTime(this.solo ? 0 : 0.02 + 0.05 * ok, at, 0.4); for (const [o, d, c] of this.power) { o.frequency.setTargetAtTime(this.hz(root + d), at, 0.05); o.detune.setTargetAtTime(c - 1500 * (1 - ok), at, 0.7); }
    if (!this.solo && ok < 0.5 && ok0 >= 0.5) say(0.11, 7, (j) => ({ wave: "p50", midi: root + 24 - j * 3, len: 0.13, bend: j / 8, hold: true }), 0.24); // game over
    if (!this.solo && ok >= 0.5 && ok0 < 0.5) say(0.055, 10, (j) => ({ wave: "p25", midi: root + 12 + this.degree(j), len: 0.07, hold: true }), 0.2); // power up
    list.forEach((tr, k) => {
      const bar = tr.bars[b], pan = list.length > 2 ? -0.75 + 1.5 * (k - 1) / (list.length - 2) : 0; if (!heard(tr.id)) return;
      if (tr.kind === "answers") {
        if (bar.steps[s] === TRK.DONE) this.play(at, { wave: "p50", midi: root - 12 + [0, -2, -4, -5][s / 4], len: 0.15 }, 0.13 * (1 - 0.4 * worst), 0, 0.7);
        else if (bar.steps[s] === TRK.LATE) this.play(at, { wave: "noise", midi: 45, semis: (q) => -q * 1.5, len: 0.3, seed: i }, 0.13, 0, 0.6); return;
      }
      if (tr.kind === "queue") { if (s % 2 === 0 && bar.level[s] > 0.01) this.play(at, { wave: "p12", midi: root + 12 + Math.round(24 * bar.level[s]), semis: (q) => q % 3 * 4, len: 0.06 + 0.1 * bar.level[s] }, 0.03 + 0.07 * bar.level[s], pan, 0.1); return; }
      const x = svc.find((q) => q.tr === tr), v = Arcade.VOICES[tr.voice % 8], { trouble, bend, line, flow, r } = x, back = 1 - 0.7 * worst * (1 - trouble);
      if (r.open[t] && !r.open[t0]) this.play(at, { wave: "metal", midi: root + 24, semis: (q) => -q, len: 0.35, hold: false }, 0.28, pan, 1, 0.5); // the breaker slams
      if (bar.steps[s]) {
        const midi = root + v.up + this.degree(Math.round(r.busy[t] * 7) + [0, 2, 0, 4, 1, 0, 3, 2][(s * 5 + tr.voice * 3) % 8]), vol = (0.12 + 0.2 * flow) * back * (1 + 0.25 * trouble) * [1.25, 0.5, 0.85, 0.6][(s + tr.voice) % 4]; hits.push(x.name);
        this.play(at, { wave: v.wave, semis: v.semis, midi, len: v.len * (1 + 0.15 * bend), bend, seed: i * 8 + tr.voice }, vol, pan, trouble); if (bar.again[s]) this.play(at + Beat.STEP / 2, { wave: v.wave, midi: midi + 12, len: 0.05, bend: bend * 0.6, seed: i * 8 + tr.voice + 4000 }, vol * 0.5, -pan, trouble, 0.8);
      }
      // the siren belongs to the longest line: more often and higher as it grows, and once nobody gets through it breaks up too
      const every = bend > 0.5 ? 8 : line > 0.85 ? 2 : line > 0.5 ? 4 : 8; if (line > 0.15 && x.line >= Math.max(...svc.map((q) => q.line)) && s % every === 0) this.play(at, { wave: "p25", midi: root + 12, semis: (q, n) => (5 + 14 * line) * q / n, len: Beat.STEP * Math.min(4, every) * 0.8, bend: bend * 0.8, seed: i, hold: true }, 0.05 + 0.1 * line, pan, 0.4 + 0.5 * line);
    });
    return hits;
  }
}

// What the sound button offers, newest first. Take this file away and the button goes with it.
const SOUNDS = {
  arcade: { title: "Arcade", note: "8-bit, in space. Trouble comes close and breaks up.", make: Arcade },
  beat: { title: "Beat", note: "Techno. The answers are the kick drum.", make: Beat },
  drops: { title: "Drops", note: "The first version. Each drop is an answer.", make: Synth },
};
