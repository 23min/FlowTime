/* What the base page and the page with drawings have in common: the facts, how they are written, the scale of
   colours, the sentence about a slice, and the slider. */
const facts = JSON.parse(document.getElementById("facts").textContent);
const last = facts.starts.length - 1;
const slider = document.getElementById("slice");
const redraw = [];  // every part of the page adds a function that shows slice i
/** What the address asks for: the slice, the drawing and its colours. The links between the pages pass it on. */
const asked = new URLSearchParams(location.hash.slice(1));

function el(parent, name, attributes = {}, text) {
  const svg = name === "svg" || parent.namespaceURI === "http://www.w3.org/2000/svg";
  const node = svg ? document.createElementNS("http://www.w3.org/2000/svg", name) : document.createElement(name);
  for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value);
  if (text !== undefined) node.textContent = text;
  parent.append(node);
  return node;
}

/* A value that is missing or null is unknown. Where no work ended, an average is a dash instead of a number. */
const [few, rounded] = [{ maximumSignificantDigits: 2 }, { maximumFractionDigits: 0 }].map(style => new Intl.NumberFormat("en", style));
const digits = x => (Math.abs(x) < 10 ? few : rounded).format(x);
const count = n => n?.toLocaleString("en") ?? "unknown";
const duration = s => s == null ? "unknown" : typeof s === "string" ? s
  : Math.abs(s) < 10 ? `${digits(1000 * s)} ms` : Math.abs(s) < 600 ? `${digits(s)} s` : `${digits(s / 60)} min`;
const timeOfDay = moment => new Date(1000 * moment).toISOString().slice(11, 19);
const [longDay, shortDay] = [{ dateStyle: "long" }, { day: "numeric", month: "short" }].map(style => {
  const days = new Intl.DateTimeFormat("en-GB", { ...style, timeZone: "UTC" });
  return moment => days.format(1000 * moment);
});
const [from, to] = [facts.starts[0], facts.starts[last] + facts.seconds];
const severalDays = longDay(from) !== longDay(to);
const period = (from, to) =>
  `${longDay(from)}, ${timeOfDay(from)} to ${longDay(to) === longDay(from) ? "" : `${longDay(to)}, `}${timeOfDay(to)} UTC`;
/** When slice i starts, with the date if the recording covers more than one. */
const clock = i => (severalDays ? `${shortDay(facts.starts[i])}, ` : "") + timeOfDay(facts.starts[i]);
const isNumber = v => typeof v === "number";
/** The highest number among the values, and 0 if there is none. */
const highest = values => values.reduce((most, value) => (value > most ? value : most), 0);
function show(node, text) {
  node.textContent = text;
  node.classList.toggle("unknown", text === "unknown");
}

/* The scale of colours, for how much longer than usual each piece of work spent at a place */
const STEPS = 10;
const LONGEST = 3 * facts.whole.usual;  // adding this much, or more, gets the strongest colour
/** From 0, about as usual or less, to STEPS. */
const step = extra => extra > 0 ? Math.round(STEPS * Math.min(extra / LONGEST, 1)) : 0;
const strongest = facts.whole.usual === null ? "above" : `${duration(LONGEST)} or more above`;

/* Room that stays the same whichever slice is chosen, so that nothing on the page moves with the slider. Texts that
   can't be seen keep it. Digits are equally wide, so one text of each form is enough. */
const form = text => text.replace(/\d/g, "0");
/** Keeps each column of a table as wide as its widest text. A column is a list of values and how they are written. */
function keepWidths(table, columns) {
  const row = el(el(table, "tfoot", { "aria-hidden": true }), "tr");
  for (const [values, format] of columns) {
    const cell = el(row, "td");
    for (const text of new Set(Array.from(new Set(values), value => form(format(value))))) show(el(cell, "div"), text);
  }
}
/** Keeps the sentence as high as the highest one. */
function keepHeight() {
  const sentences = new Map(facts.starts.map((_, i) => {
    const parts = sentence(i).map(([text, tag]) => [form(text), tag]);
    return [parts.join(), parts];
  }));
  for (const parts of sentences.values())
    say(el(document.getElementById("finding").parentNode, "p", { class: "unseen", "aria-hidden": true }), parts);
}

/** Keeps the time of the slice as wide as the widest one: the 9th of a month is shorter than the 10th. Only the date
    makes a difference, so one slice of each day is enough. */
function keepClock() {
  const now = document.getElementById("now");
  const day = Math.max(1, Math.floor(86400 / facts.seconds));
  const slices = [...facts.starts.keys()].filter(i => i % day === 0 || i === last);
  const wide = slices.map(i => {
    now.textContent = form(clock(i));
    return now.getBoundingClientRect().width;
  });
  now.style.minWidth = `${highest(wide)}px`;
}

const names = new Intl.ListFormat("en-GB");
/** The sentence about slice i, at the top of a page: its texts, each with the element that it goes in. */
function sentence(i) {
  const [{ time: times, usual, extra: more, delayed }, at] = [facts.whole, `At ${clock(i)}, `];
  const time = times[i];
  if (time === null) return [[`${at}latency is unknown.`, "span"]];
  if (!isNumber(time)) return [[`${at}no requests completed.`, "span"]];
  const parts = [[`${at}average latency was `, "span"], [duration(time), "strong"]];
  parts.push([usual === null ? ". The baseline is unknown." : `, against a baseline of ${duration(usual)}.`, "span"]);
  if (!delayed[i]) return parts;
  const list = places => names.format(places.map(place => place.name));
  const extra = duration(more[i]);
  const slow = facts.places.filter(place => place.standsOut[i]);
  if (slow.length) parts.push([` Most of the extra ${extra} was self time at `, "span"], [list(slow), "strong"], [".", "span"]);
  else parts.push([` Most of the extra ${extra} can't be attributed to a service.`, "span"]);
  const unknown = facts.places.filter(place => place.part[i] === null || place.usual === null);
  if (unknown.length)
    parts.push([` Some of it can't be attributed, because the self time or its baseline is unknown at ${list(unknown)}.`, "span"]);
  return parts;
}
const say = (node, parts) => parts.forEach(([text, tag]) => el(node, tag, {}, text));
function tell(i) {
  const finding = document.getElementById("finding");
  finding.textContent = "";
  say(finding, sentence(i));
}

function move() {
  const i = Number(slider.value);
  document.getElementById("now").textContent = clock(i);
  slider.setAttribute("aria-valuetext", clock(i));
  asked.set("slice", i);
  document.getElementById("beside").hash = asked;
  for (const draw of redraw) draw(i);
}
/** Shows the slice that the address asks for, or else the slowest one, once every part of the page has added itself
    to redraw. */
function start() {
  document.getElementById("period").textContent = `${period(from, to)}, in bins of ${duration(facts.seconds)}. `
    + `The baseline is the median over ${facts.second ? `a second recording, ${period(...facts.second)}` : "the first tenth of the recording, counted from the first completed request"}.`;
  slider.max = last;
  slider.value = /^\d+$/.test(asked.get("slice")) ? asked.get("slice")
    : facts.whole.time.indexOf(highest(facts.whole.time));  // the start, if no time is known
  slider.addEventListener("input", move);
  keepClock();
  keepHeight();
  move();
}
