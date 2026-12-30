/* Drawings of a recording, one at a time, on a page like the experiment page (rewrite/pages/playable). In all of
   them the size is how long each piece of work spent at a place, each place to its own longest time, and the colour
   is how much longer than usual that was, on the base page's scale. */
const TAU = 2 * Math.PI;
const SLICES = last + 1;
const FUTURE = 0.5;  // how bright the slices after the chosen one are
const TURN = 5 / 6;  // the part of a circle that the recording takes; the names stand in the rest
const FILL = 0.84;  // the part of its room that a place takes at its longest time
const LEAST = 2;  // pixels, so that a very short time keeps its colour
const FONT = "11px system-ui, sans-serif";

const LEAST_HATCHED = 6;  // pixels, so that the hatching can be recognised
const LEAST_OPEN = 6;  // pixels, so that a place that opens up in the quiet circle is wider than the thin line

let colours, scale, hatching;

const mix = (a, b, part) => a + (b - a) * part;
const within = (x, low, high) => Math.min(high, Math.max(low, x));
const busiest = highest(facts.links.map(link => highest(link.calls))) || 1;
/** How many pixels of the canvas make one of the page. */
const sharpness = () => Math.min(3, devicePixelRatio);

/** What the drawings need to know, slice by slice: how it looks, and a size from 0 to 1 or null if that is unknown.
    The look is a step on the scale, "unknown", or "empty" if there was nothing to measure. */
function courseOf(times, extra) {
  const most = highest(times) || 1;
  const course = times.map((time, i) => ({
    look: typeof time === "string" ? "empty" : extra[i] === null ? "unknown" : step(extra[i]),
    size: isNumber(time) ? Math.max(0, time) / most : null,  // it can be less than nothing, see shares() in page.py
  }));
  // Where slices share a pixel, what is painted last is seen: the strongest colour, then unknown, then calm.
  const rank = i => course[i].look === "unknown" ? 0.5 : course[i].look;
  const order = [...course.keys()].filter(i => course[i].look !== "empty").sort((a, b) => rank(a) - rank(b));
  return { course, order };
}
const courses = facts.places.map(place => courseOf(place.part, place.extra));
const whole = facts.whole;
const wholeCourse = courseOf(whole.time, whole.extra);
const ink = look => look === "unknown" ? hatching : scale[look];
/** How much of its room a cell takes. If nothing about it is known, that is all of it. */
const sizeOf = ({ size }) => size ?? 1;
/** The links with the numbers of their places. */
const links = facts.links.map(link => {
  const [from, to] = [link.from, link.to].map(name => facts.places.findIndex(place => place.name === name));
  return { from, to, calls: link.calls };
});

/* Room for the course of one place. Time runs from 0 to 1, and heights are pixels from the bottom of the room, or
   from its inner edge in a ring. A block ends `air` pixels early, but is never narrower than a pixel. */

function row(x, y, long, height) {
  return {
    long, height,
    middle: y + height / 2,
    /** On whole pixels of the canvas, so that nothing shines through between two blocks. */
    block(g, from, to, low, high, air = 0) {
      const whole = pixels => Math.round(pixels * sharpness()) / sharpness();
      const left = whole(x + from * long);
      const right = Math.max(left + whole(1), whole(x + to * long) - whole(air));
      g.rect(left, y + height - high, right - left, high - low);
    },
    time: px => (px - x) / long,
    find: (px, py) => px >= x && px < x + long && py >= y && py < y + height ? (px - x) / long : null,
  };
}

const angle = time => TAU * (TURN * time - 0.25);
function ring(cx, cy, inner, height) {
  const at = (time, high) => [cx + Math.cos(angle(time)) * (inner + high), cy + Math.sin(angle(time)) * (inner + high)];
  return {
    long: TAU * TURN * inner, height, inner, at,
    block(g, from, to, low, high, air = 0) {
      const pixels = (count, high) => count / (TAU * TURN * (inner + high));
      // Without air, a block goes on for half a pixel, so that nothing shines through before the next one.
      const end = air ? to - pixels(air, low) : to + pixels(0.5, high);
      g.moveTo(...at(from, high));
      g.arc(cx, cy, inner + high, angle(from), angle(end));
      g.arc(cx, cy, inner + low, angle(end), angle(from), true);
      g.closePath();
    },
    /** From 1 on, the point is in the gap. */
    time: (px, py) => ((Math.atan2(py - cy, px - cx) / TAU + 1.25) % 1) / TURN,
    find(px, py) {
      const [out, time] = [Math.hypot(px - cx, py - cy) - inner, this.time(px, py)];
      return out >= 0 && out < height && time < 1 ? time : null;
    },
  };
}

/** Takes away what others have painted in the room of slice i, so that it doesn't shine through the hatching. */
function clear(g, track, i) {
  g.globalCompositeOperation = "destination-out";
  g.fillStyle = "black";
  g.beginPath();
  track.block(g, i / SLICES, (i + 1) / SLICES, 0, track.height);
  g.fill();
  g.globalCompositeOperation = "source-over";
}

/** A block for each slice, as high as `size` says, with some air between them if there is room. */
function blocks(g, track, { course, order }, size, air = track.long / SLICES >= 4 ? 1 : 0) {
  const low = (1 - FILL) / 2 * track.height;
  for (const i of order) {
    const { look } = course[i];
    if (look === "unknown") clear(g, track, i);
    g.fillStyle = ink(look);
    g.beginPath();
    const high = low + Math.max(look === "unknown" ? LEAST_HATCHED : LEAST, size(course[i]) * FILL * track.height);
    track.block(g, i / SLICES, (i + 1) / SLICES, low, high, air);
    g.fill();
  }
}

/** The line that a course stands on, also where nothing happened. */
function ground(g, track) {
  g.fillStyle = colours.faint;
  g.beginPath();
  track.block(g, 0, 1, (1 - FILL) / 2 * track.height - 1, (1 - FILL) / 2 * track.height);
  g.fill();
}

/** A thin line through all slices, dashed where it is unknown. It lies further out when the time is longer. */
function thinLine(g, track, { course, order }) {
  const high = Math.min(9, 0.4 * track.height);
  const level = i => (1 - FILL) / 2 * track.height + 1 + sizeOf(course[i]) * high;
  const over = 0.5 / track.long;  // half a pixel, so that nothing shines through before the next slice
  for (const i of order) {
    const unknown = course[i].look === "unknown";
    if (unknown) clear(g, track, i);
    const edge = j => (course[j]?.look ?? "empty") === "empty" ? level(i) : (level(i) + level(j)) / 2;
    const heights = [edge(i - 1), level(i), edge(i + 1)];
    const parts = 2 * Math.ceil(60 / SLICES);  // an even number, so that one of the points is the middle
    g.strokeStyle = unknown ? colours.dim : scale[course[i].look];
    g.setLineDash(unknown ? [3, 3] : []);
    g.lineDashOffset = i / SLICES * track.long;  // so that the dashes run on from slice to slice
    g.lineWidth = 2;
    g.beginPath();
    for (let k = 0; k <= parts; k++) {
      const along = 2 * k / parts;
      const height = along < 1 ? mix(heights[0], heights[1], along) : mix(heights[1], heights[2], along - 1);
      g.lineTo(...track.at((i + along / 2) / SLICES + (k === parts ? over : 0), height));
    }
    g.stroke();
  }
}

/* What the drawings share */

const thickness = calls => calls ? 0.8 + 2.4 * Math.sqrt(calls / busiest) : 0.4;

function write(g, text, x, y, align, colour) {
  g.font = FONT;
  g.textAlign = align;
  g.fillStyle = colour;
  g.fillText(text, x, y);
}

const ruler = document.createElement("canvas").getContext("2d");
function textWidth(text) {
  ruler.font = FONT;
  return ruler.measureText(text).width;
}
/** The name of a place, marked while most of the extra time goes by there. */
const titleOf = (place, i) => (place.standsOut[i] ? "▲ " : "") + place.name;

/** The text, or as much of its start as there is room for. */
function shorten(text, room) {
  if (textWidth(text) <= room) return text;
  let end = text.length;
  while (end > 1 && textWidth(`${text.slice(0, end)}…`) > room) end--;
  return `${text.slice(0, end)}…`;
}

/** Which place and slice a point belongs to, from the room of each place. The slice is null beside a name. */
const sliceAt = time => time < 1 ? Math.floor(time * SLICES) : null;
function find(x, y) {
  for (const [place, track] of plan.tracks.entries()) {
    const time = track.find(x, y);
    if (time !== null) return { place, slice: sliceAt(time) };
  }
  const at = plan.beside?.(x, y);
  return at?.place in facts.places ? { slice: null, ...at } : null;
}

/** The calls in slice i as lines beside the needle, bent to the side where there is room. */
function callLines(g, i, shown, curve) {
  const side = i / SLICES > 0.8 ? -1 : 1;
  for (const link of links) {
    if (!link.calls[i] || !shown(link)) continue;
    g.strokeStyle = colours.dim;
    g.lineWidth = thickness(link.calls[i]);
    g.beginPath();
    curve(link, side);
    g.stroke();
  }
}

/* The drawings. Each says how large it is in a room this wide and high, where the courses go, and what else it draws:
   `course` paints one of them, once, if they aren't the usual blocks, `under` and `over` paint for each slice, and
   `ground` asks for a line under each course. `beside` says which place a point beside the courses belongs to, and in
   Matrix also which link. */

const BOX = { wide: 156, high: 64, side: 9 };
const boxes = LAY.flow(
  facts.places.map((place, i) => ({ id: `p${i}`, col: place.at[0], h: BOX.high, port: BOX.high / 2 })),
  links.map((link, i) => ({ from: `p${link.from}`, to: `p${link.to}`, key: `l${i}` })),
  20,
);

function flow(room, tall) {
  const columns = boxes.cols.length;
  const width = Math.max(room, columns * BOX.wide + (columns - 1) * 60 + 24);
  const between = Math.min(280, (width - 24 - columns * BOX.wide) / (columns - 1));
  const start = (width - columns * BOX.wide - (columns - 1) * between) / 2;
  const height = Math.max(tall, boxes.height + 32);
  const above = (height - boxes.height) / 2;
  const left = column => start + column * (BOX.wide + between);
  const corner = i => [left(facts.places[i].at[0]), above + boxes.y[`p${i}`]];
  const inside = BOX.wide - 2 * BOX.side;
  const tracks = facts.places.map((_, i) => {
    const [x, y] = corner(i);
    return row(x + BOX.side, y + 30, inside, 28);
  });
  const paths = links.map((link, i) => {
    const [[ax, ay], [bx, by]] = [corner(link.from), corner(link.to)];
    const slots = boxes.slots[`l${i}`].map(slot => ({
      x0: left(slot.col), x1: left(slot.col) + BOX.wide, y: above + boxes.y[slot.id] + slot.port,
    }));
    return LAY.track({ a: { x: ax + BOX.wide, y: ay + BOX.high / 2 }, b: { x: bx, y: by + BOX.high / 2 } }, slots);
  });
  const tags = tagsOn(paths, facts.places.map((_, i) => [...corner(i), BOX.wide, BOX.high]));
  return {
    width, height, tracks, ground: true,
    under(g, i) {
      for (const [k, { seg }] of paths.entries()) {
        g.strokeStyle = colours.cable;
        g.lineWidth = thickness(links[k].calls[i]);
        g.beginPath();
        g.moveTo(seg[0][0].x, seg[0][0].y);
        for (const [a, b] of seg) {
          const half = (a.x + b.x) / 2;
          if (b.flat) g.lineTo(b.x, b.y);
          else g.bezierCurveTo(half, a.y, half, b.y, b.x, b.y);
        }
        g.stroke();
      }
      for (const [k, tag] of tags.entries()) {
        if (!tag) continue;
        const text = count(links[k].calls[i]);
        const wide = textWidth(text) + 6;
        g.fillStyle = colours.patch;
        g.fillRect(tag.x - wide / 2, tag.y - TAG / 2, wide, TAG);
        write(g, text, tag.x, tag.y + 4, "center", colours.dim);
      }
      for (const [k, place] of facts.places.entries()) {
        const [x, y] = corner(k);
        g.fillStyle = colours.card;
        g.fillRect(x, y, BOX.wide, BOX.high);
        g.strokeStyle = colours.line;
        g.lineWidth = 1;
        g.strokeRect(x, y, BOX.wide, BOX.high);
        const time = duration(place.part[i]);
        write(g, time, x + BOX.wide - BOX.side, y + 15, "right", colours.dim);
        write(g, shorten(titleOf(place, i), inside - textWidth(time) - 8), x + BOX.side, y + 15, "left", colours.text);
        // A light for each step that the place reaches in this slice
        const now = courses[k].course[i].look;
        const light = inside / scale.length;
        scale.forEach((colour, at) => {
          g.fillStyle = now === "unknown" ? hatching : at <= now ? colour : colours.faint;
          g.fillRect(x + BOX.side + at * light, y + 21, light - 1.5, 5);
        });
      }
    },
    over(g, i) {
      for (const track of tracks) needleIn(g, track, i);
    },
    beside(x, y) {
      const inside = ([left, top]) => x >= left && x <= left + BOX.wide && y >= top && y <= top + BOX.high;
      return { place: facts.places.findIndex((_, i) => inside(corner(i))) };
    },
  };
}

/** Where the number of calls goes on each line: near its middle, but not over a box or another number. */
const TAG = 14;
function tagsOn(paths, taken) {
  const apart = ([x, y, wide, high], [left, top, w, h]) => x > left + w || left > x + wide || y > top + h || top > y + high;
  return paths.map((path, k) => {
    const wide = Math.max(...links[k].calls.map(calls => count(calls).length)) * 6.5 + 8;
    for (let away = 0; away <= 0.42; away += 0.03) {
      for (const share of [0.5 + away, 0.5 - away]) {
        const at = LAY.along(path, share);
        const room = [at.x - wide / 2, at.y - TAG / 2, wide, TAG];
        if (!taken.every(other => apart(room, other))) continue;
        taken.push(room);
        return at;
      }
    }
    return null;  // Matrix and the other page still give the number
  });
}

/** Who asks stands in a row, whom it asks in a column, and the calls where they cross. Where a place meets itself is
    its course, so a line runs from there to whom it asks. */
function matrix(room, tall) {
  const places = facts.places.length;
  const names = within(0.17 * room, 70, 150);
  const label = names + 46;
  const longest = Math.min(130, Math.max(...facts.places.map(place => textWidth(place.name))));
  const space = (room - label - 8) / places;
  const turned = longest > Math.min(space, 130) - 10;
  const wide = within((room - label - (turned ? 0.72 * longest : 8)) / places, 48, 130);
  const top = turned ? 22 + 0.72 * longest : 30;
  const high = within((tall - top - 12) / places, 26, 40);
  const [x, y] = [column => label + (column + 0.5) * wide, line => top + (line + 0.5) * high];
  const tracks = facts.places.map((_, i) => row(label + i * wide + 3, top + i * high + 3, wide - 6, high - 6));
  const most = high / 5;
  return {
    width: Math.max(room, label + places * wide + (turned ? 0.72 * longest : 8)), height: Math.max(tall, top + places * high + 12),
    tracks, ground: true,
    under(g, i) {
      g.fillStyle = colours.line;
      for (let line = 0; line < places; line++)
        for (let column = line + 1; column < places; column++) g.fillRect(x(column) - 1, y(line) - 1, 2, 2);
      for (const link of links) {
        g.strokeStyle = colours.cable;
        g.lineWidth = thickness(link.calls[i]);
        g.beginPath();
        g.moveTo(x(link.from) + wide / 2 - 2, y(link.from));
        g.lineTo(x(link.to), y(link.from));
        g.lineTo(x(link.to), y(link.to) - high / 2 + 2);
        g.stroke();
      }
      g.fillStyle = colours.card;
      for (let k = 0; k < places; k++) g.fillRect(x(k) - wide / 2 + 2, y(k) - high / 2 + 2, wide - 4, high - 4);
    },
    over(g, i) {
      for (const track of tracks) needleIn(g, track, i);
      for (const link of links) {
        const { look } = courses[link.to].course[i];
        const size = mix(2.5, most, Math.sqrt((link.calls[i] ?? 0) / busiest));
        const dot = (radius, colour) => {
          g.fillStyle = colour;
          g.beginPath();
          g.arc(x(link.to), y(link.from), radius, 0, TAU);
          g.fill();
        };
        dot(size + 1.5, colours.patch);
        if (link.calls[i] === 0) dot(size, colours.cable);
        else if (isNumber(look)) dot(size, scale[look]);
        else {
          dot(size, colours.dim);
          dot(size - 1, colours.patch);
          if (look === "unknown") dot(size - 1, hatching);
        }
      }
      write(g, "calls", label - 10, top - 10, "right", colours.dim);
      for (const [k, place] of facts.places.entries()) {
        write(g, shorten(titleOf(place, i), names - 14), 10, y(k) + 4, "left", colours.text);
        write(g, count(place.calls[i]), label - 10, y(k) + 4, "right", colours.dim);
        g.save();
        g.translate(x(k) - (turned ? 3 : 0), top - 10);
        if (turned) g.rotate(-TAU / 8);
        write(g, shorten(place.name, 130), 0, 0, turned ? "left" : "center", colours.dim);
        g.restore();
      }
    },
    beside(px, py) {
      const line = Math.floor((py - top) / high);
      const slant = turned && line < 0 ? top - 10 - py : 0;  // a turned name goes as far to the right as it goes up
      const column = Math.floor((px - slant - label) / wide);
      if (line < 0) return { place: column };
      if (column < 0 || column === line) return { place: line };
      const link = links.findIndex(({ from, to }) => from === line && to === column);
      return link < 0 ? null : { place: column, link };
    },
  };
}

/** The chosen slice in one room, as a line across it. */
function needleIn(g, track, i) {
  const at = (i + 0.5) / SLICES;
  g.fillStyle = colours.text;
  g.beginPath();
  track.block(g, at, at, 0, track.height);
  g.fill();
}

/** Rings from the outside inwards, each with its part of the room, and the names in the gap before the top. */
function rings(room, tall, parts) {
  const width = room;
  const height = Math.max(tall, Math.min(room, 540));
  const [cx, cy] = [width / 2, height / 2];
  const outer = Math.min(width, height) / 2 - 16;
  const inner = 0.24 * outer;
  const all = parts.reduce((sum, part) => sum + part, 0);
  let edge = outer;
  const tracks = parts.map(part => {
    const thick = part / all * (outer - inner);
    edge -= thick;
    return ring(cx, cy, edge, thick);
  });
  const nameAt = track => cy - track.inner - track.height / 2;
  return {
    width, height, tracks,
    beside(x, y) {
      if (tracks[0].time(x, y) < 1) return null;
      return { place: tracks.findIndex(track => Math.abs(nameAt(track) - y) < track.height / 2) };
    },
    over(g, i, shown) {
      const at = (i + 0.5) / SLICES;
      g.strokeStyle = colours.text;
      g.lineWidth = 1.2;
      g.beginPath();
      g.moveTo(...tracks.at(-1).at(at, 0));
      g.lineTo(...tracks[0].at(at, tracks[0].height));
      g.stroke();
      callLines(g, i, shown, (link, side) => {
        const [a, b] = [link.from, link.to].map(place => tracks[place].at(at, tracks[place].height / 2));
        const bend = side * (0.45 * Math.hypot(a[0] - b[0], a[1] - b[1]) + 4);
        const [x, y] = [(a[0] + b[0]) / 2 - Math.sin(angle(at)) * bend, (a[1] + b[1]) / 2 + Math.cos(angle(at)) * bend];
        g.moveTo(...a);
        g.quadraticCurveTo(x, y, ...b);
      });
      let above = -Infinity;
      for (const [k, track] of tracks.entries()) {
        const y = nameAt(track) + 4;
        if (y - above < 10) continue;
        above = y;
        write(g, shorten(facts.places[k].name, Math.min(1.7 * track.inner, cx) - 16), cx - 8, y, "right", colours.dim);
      }
    },
  };
}

function circle(room, tall) {
  const drawn = rings(room, tall, facts.places.map(() => 1));
  return {
    ...drawn, ground: true,
    over: (g, i) => drawn.over(g, i, () => true),
  };
}

function quiet(room, tall) {
  const drawn = rings(room, tall, facts.places.map(place => place.standsOut.includes(true) ? 4 : 1));
  return {
    ...drawn,
    course(g, track, i) {
      const { course, order } = courses[i];
      const least = LEAST_OPEN / (FILL * track.height);
      for (const k of order) {  // line and block together, so that no weaker block lies over a stronger line
        const one = { course, order: [k] };
        thinLine(g, track, one);
        if (facts.places[i].standsOut[k]) blocks(g, track, one, cell => Math.max(least, sizeOf(cell)), 0);
      }
    },
    over: (g, i) => drawn.over(g, i, link => facts.places[link.to].standsOut[i]),
  };
}

/** Rows of at least `low` pixels high, with the names in front and `aside` pixels kept free behind them. */
function rows(room, tall, low, aside) {
  const names = within(0.18 * room, 60, 170);
  const high = within((tall - 16) / facts.places.length, low, 90);
  const height = high * facts.places.length;
  const long = room - names - aside;
  const tracks = facts.places.map((_, i) => row(names, 8 + i * high, long, high));
  return {
    width: room, height: Math.max(tall, height + 16), tracks, ground: true, end: names + long,
    beside: (x, y) => ({ place: Math.floor((y - 8) / high) }),
    over(g, i) {
      for (const track of tracks) needleIn(g, track, i);
      for (const [k, place] of facts.places.entries())
        write(g, shorten(place.name, names - 20), names - 8, tracks[k].middle + 4, "right", colours.dim);
    },
    needle: i => names + (i + 0.5) / SLICES * long,
  };
}

function unrolled(room, tall) {
  const drawn = rows(room, tall, 26, 16);
  return {
    ...drawn,
    over(g, i) {
      drawn.over(g, i);
      const x = drawn.needle(i);
      callLines(g, i, () => true, (link, side) => {
        const [a, b] = [link.from, link.to].map(place => drawn.tracks[place].middle);
        const free = (side > 0 ? room - x : x) - 2;  // the curve gets three quarters as far as its bend
        const bend = side * Math.min(6 + 0.34 * Math.abs(a - b), free / 0.75);
        g.moveTo(x, a);
        g.bezierCurveTo(x + bend, a, x + bend, b, x, b);
      });
    },
  };
}

function waterfall(room, tall) {
  const aside = within(0.16 * room, 70, 170);
  const drawn = rows(room, tall, 20, aside);
  const [left, long] = [drawn.end + 12, aside - 24];
  return {
    ...drawn,
    course: (g, track, i) => blocks(g, track, courses[i], () => 1, 0),
    over(g, i) {
      drawn.over(g, i);
      for (const [k, track] of drawn.tracks.entries()) {
        const cell = courses[k].course[i];
        const [top, high] = [track.middle - 0.3 * track.height, 0.6 * track.height];
        g.fillStyle = colours.faint;
        g.fillRect(left, top + high, long, 1);
        if (cell.look !== "empty") {
          g.fillStyle = ink(cell.look);
          g.fillRect(left, top, Math.max(cell.look === "unknown" ? LEAST_HATCHED : LEAST, sizeOf(cell) * long), high);
        }
        const recent = courses[k].course.slice(Math.max(0, i + 1 - Math.ceil(SLICES / 10)), i + 1)
          .filter(({ look }) => look !== "empty").map(({ size }) => size);
        if (!recent.length || recent.includes(null)) continue;
        g.fillStyle = colours.text;
        g.fillRect(Math.round(left + highest(recent) * long), top, 2, high);
      }
    },
  };
}

/* The page: one drawing at a time in the room, the numbers beside it, and the whole recording below it */

const LAYOUTS = {
  flow: ["Flow", flow, "The call graph from left to right, with the number of calls on each line. In a box, the lights show the chosen bin, and below them is the self time over the whole recording."],
  matrix: ["Matrix", matrix, "Callers are rows and callees are columns. The larger the dot where they cross, the more calls. The diagonal has the self time of each service over the whole recording."],
  circle: ["Circle", circle, "A ring for each service, with callers outside callees. Time runs clockwise. The height is the self time, each service relative to its own maximum."],
  quiet: ["Quiet circle", quiet, "A ring for each service. It is a thin line, dashed where the extra time is unknown, and widens while most of the extra latency is self time there."],
  unrolled: ["Unrolled", unrolled, "A row for each service, with callers above callees. The height is the self time, each service relative to its own maximum. The lines are the calls in the chosen bin."],
  waterfall: ["Waterfall", waterfall, "The colour over time, a row for each service. The bars on the right are the self time in the chosen bin, each service relative to its own maximum. The mark on each is the peak over the tenth of the recording up to then."],
};
const byId = id => document.getElementById(id);
const chosen = () => Number(slider.value);
const canvas = byId("drawing");
const room = canvas.parentNode;
const strip = byId("strip");
const course = document.createElement("canvas");
let layout, plan;  // the name of the drawing, and where everything in it goes

function resize(canvas, width, height) {
  const ratio = sharpness();
  canvas.width = Math.round(width * ratio);
  canvas.height = Math.round(height * ratio);
  canvas.style.width = `${width}px`;
  canvas.style.height = `${height}px`;
  const g = canvas.getContext("2d");
  g.scale(ratio, ratio);
  return g;
}

/** Slanted lines, for what is unknown. They run on from block to block, so that narrow ones are hatched too. */
function hatch() {
  const size = 6;
  const tile = document.createElement("canvas");
  const g = resize(tile, size, size);
  g.setTransform(tile.width / size, 0, 0, tile.width / size, 0, 0);  // a whole number of pixels, so that tiles meet
  g.strokeStyle = colours.dim;
  g.lineWidth = 1.5;
  for (const shift of [-size, 0, size]) {  // the corners belong to the lines beside this one
    g.moveTo(shift - 1, size + 1);
    g.lineTo(shift + size + 1, -1);
  }
  g.stroke();
  const pattern = g.createPattern(tile, "repeat");
  pattern.setTransform(new DOMMatrix().scale(size / tile.width));
  return pattern;
}

/** Works out where everything goes in the room as it is now, and paints the courses once. */
function fit() {
  hatching = hatch();
  const tall = parseFloat(getComputedStyle(room).minHeight) - 2;  // without the borders
  plan = LAYOUTS[layout][1](Math.max(200, room.clientWidth), Math.max(200, tall));
  resize(canvas, plan.width, plan.height);
  const { tracks, course: paint = (g, track, i) => blocks(g, track, courses[i], sizeOf) } = plan;
  const g = resize(course, plan.width, plan.height);
  tracks.forEach((track, i) => paint(g, track, i));
  canvas.style.touchAction = plan.width > room.clientWidth ? "pan-x pan-y" : "pan-y";
}

function draw(i) {
  const g = canvas.getContext("2d");
  /** The courses where `from` to `to` is, as bright as `alpha`. */
  const show = (from, to, alpha) => {
    g.save();
    g.beginPath();
    for (const track of plan.tracks) track.block(g, from, to, 0, track.height);
    g.clip();
    g.globalAlpha = alpha;
    g.resetTransform();  // pixel by pixel, also where the drawing isn't a whole number of pixels wide
    g.drawImage(course, 0, 0);
    g.restore();
  };
  g.fillStyle = colours.patch;
  g.fillRect(0, 0, plan.width, plan.height);
  plan.under?.(g, i);
  if (plan.ground) for (const track of plan.tracks) ground(g, track);
  show(0, (i + 1) / SLICES, 1);
  show((i + 1) / SLICES, 1, FUTURE);
  plan.over(g, i);
}

/* The strip below the drawing: the average latency and the arrivals. The slider lies over it. */
const PAD = 98;
const [TOOK, CAME, AXIS] = [52, 30, 20];
const EVERY = [10, 30, 60, 120, 300, 600, 900, 1800, 3600, 7200, 10800, 21600, 43200, 86400, 172800, 604800, 2592000];

function drawStrip(i) {
  const aside = 2 * parseFloat(getComputedStyle(strip.parentNode).paddingLeft) + PAD;
  const long = Math.max(100, strip.parentNode.clientWidth - aside);
  const height = TOOK + CAME + AXIS + 6;
  const g = resize(strip, PAD + long, height);
  const [took, came] = [row(PAD, 0, long, TOOK), row(PAD, TOOK + 6, long, CAME)];
  blocks(g, took, wholeCourse, sizeOf, 0);
  g.globalCompositeOperation = "destination-over";
  const every = EVERY.find(seconds => (to - from) / seconds <= Math.max(2, long / 90));
  for (let time = Math.ceil(from / every) * every; time <= to; time += every) {
    const x = PAD + (time - from) / (to - from) * long;
    g.fillStyle = colours.faint;
    g.fillRect(Math.round(x), 0, 1, TOOK + CAME + 6);
    const text = time % 86400 === 0 ? shortDay(time) : timeOfDay(time).slice(0, every < 60 ? 8 : 5);
    if (x > PAD + textWidth(text) / 2 && x < PAD + long - textWidth(text) / 2) write(g, text, x, height - 5, "center", colours.dim);
  }
  g.fillStyle = colours.patch;
  g.beginPath();
  for (const track of [took, came]) track.block(g, 0, 1, 0, track.height);
  g.fill();
  g.globalCompositeOperation = "source-over";
  const most = highest(whole.arrived) || 1;
  for (const [colour, height] of [
    [colours.cable, n => n && Math.max(1, n / most * 0.9 * CAME)],
    [hatching, n => n === null && 0.9 * CAME],
  ]) {
    g.fillStyle = colour;
    g.beginPath();
    whole.arrived.forEach((n, k) => { if (height(n)) came.block(g, k / SLICES, (k + 1) / SLICES, 0, height(n)); });
    g.fill();
  }
  for (const [name, track, values, format] of [["Average latency", took, whole.time, duration], ["Arrivals", came, whole.arrived, count]]) {
    write(g, name, PAD - 8, track.middle - 1, "right", colours.text);
    if (values.some(isNumber)) write(g, `max ${format(highest(values))}`, PAD - 8, track.middle + 12, "right", colours.dim);
  }
  const x = PAD + (i + 0.5) / SLICES * long;
  g.fillStyle = colours.text;
  g.fillRect(x - 0.5, 0, 1, TOOK + CAME + 6);
  g.beginPath();
  g.moveTo(x - 4, 0);
  g.lineTo(x + 4, 0);
  g.lineTo(x, 6);
  g.fill();
  Object.assign(slider.style, {
    left: `${strip.offsetLeft + PAD}px`, width: `${long}px`, top: `${strip.offsetTop}px`, height: `${height}px`,
  });
  slider.style.setProperty("--thumb", `${Math.max(1, long / SLICES)}px`);
}

/* The numbers of the chosen slice */
const lines = facts.places.map(place => {
  const line = el(document.querySelector("#places tbody"), "tr", { "data-place": place.name });
  const [name, calls, part, usual] = Array.from({ length: 4 }, () => el(line, "td"));
  const [swatch, mark] = [el(name, "i", { class: "swatch" }), el(name, "span", { class: "mark" })];
  el(name, "span", {}, place.name);
  show(usual, duration(place.usual));
  redraw.push(i => {
    const { look } = courses[facts.places.indexOf(place)].course[i];
    swatch.classList.toggle("hatched", look === "unknown");
    swatch.style.backgroundColor = mark.style.color = isNumber(look) ? scale[look] : "";
    mark.textContent = place.standsOut[i] ? "▲ " : "";
    line.classList.toggle("marked", place.standsOut[i]);
    show(calls, count(place.calls[i]));
    show(part, duration(place.part[i]));
  });
  return line;
});
keepWidths(byId("places"), [
  [facts.places, place => place.name], [facts.places.flatMap(place => place.calls), count],
  [facts.places.flatMap(place => place.part), duration], [facts.places.map(place => place.usual), duration],
]);

/* Choosing a drawing, and the colours */
function pick(name) {
  layout = name;
  asked.set("layout", name);
  for (const button of byId("layouts").children) button.setAttribute("aria-pressed", button.dataset.name === name);
  const [title, , about] = LAYOUTS[name];
  canvas.setAttribute("aria-label", `${title}: every service over the recording`);
  byId("about").textContent = about;
  fit();
}
for (const [name, [title]] of Object.entries(LAYOUTS))
  el(byId("layouts"), "button", { "data-name": name }, title).addEventListener("click", () => { pick(name); move(); });

/** Puts a colour scheme on the page. The scale runs through the four levels of the scheme. */
function dress(name) {
  colours = SCHEMES[name];
  asked.set("colours", name);
  const root = document.documentElement;
  for (const part of ["ground", "patch", "text", "dim", "line", "faint", "card", "cardOn"]) root.style.setProperty(`--${part}`, colours[part]);
  root.style.colorScheme = colours.dark ? "dark" : "light";
  const levels = colours.level.map(hex => [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16)));
  scale = Array.from({ length: STEPS + 1 }, (_, i) => {
    const at = i / STEPS * (levels.length - 1);
    const level = Math.min(levels.length - 2, Math.floor(at));
    return `rgb(${levels[level].map((part, k) => Math.round(mix(part, levels[level + 1][k], at - level))).join(", ")})`;
  });
  const steps = document.querySelector("#scale .steps");
  steps.textContent = "";
  for (const colour of scale) el(steps, "i", { class: "step", style: `background: ${colour}` });
  byId("scheme").textContent = `Colours: ${colours.title}`;
  for (const button of byId("schemes").children) button.setAttribute("aria-pressed", button.dataset.name === name);
}
function menu(open) {
  byId("schemes").hidden = !open;
  byId("scheme").setAttribute("aria-expanded", open);
}
for (const [name, { title, note, ground, line, level }] of Object.entries(SCHEMES)) {
  const button = el(byId("schemes"), "button", { "data-name": name });
  const chip = el(button, "span", { class: "chip", style: `background: ${ground}; border-color: ${line}` });
  level.forEach((colour, i) => el(chip, "i", { style: `background: ${colour}; height: ${6 + 5 * i}px` }));
  el(el(button, "span", {}, title), "small", {}, note);
  button.addEventListener("click", () => { dress(name); fit(); move(); menu(false); byId("scheme").focus(); });
}
byId("scheme").addEventListener("click", () => menu(byId("schemes").hidden));
document.addEventListener("pointerdown", event => { if (!event.target.closest("#schemes, #scheme")) menu(false); });
document.addEventListener("keydown", event => { if (event.key === "Escape") menu(false); });

/* Time: the slider, a drag over a course, and the play button */
function go(i) {
  slider.value = i;
  move();
}
const PACE = within(30000 / SLICES, 40, 500);  // milliseconds for a slice, so that most recordings take half a minute
let playing = null;
function play(on) {
  clearInterval(playing);
  playing = on ? setInterval(() => (chosen() < last ? go(chosen() + 1) : play(false)), PACE) : null;
  if (on && chosen() === last) go(0);
  byId("play").textContent = on ? "Pause" : "Play";
  byId("play").setAttribute("aria-pressed", on);
  byId("finding").setAttribute("aria-live", on ? "off" : "polite");
}
byId("play").addEventListener("click", () => play(playing === null));

const spot = event => { const box = canvas.getBoundingClientRect(); return [event.clientX - box.left, event.clientY - box.top]; };
let held = null;  // the course that is being dragged over
canvas.addEventListener("pointerdown", event => {
  const at = find(...spot(event));
  if (!at || at.slice === null) return;
  held = plan.tracks[at.place];
  canvas.setPointerCapture(event.pointerId);
  go(at.slice);
});
for (const end of ["pointerup", "pointercancel"]) canvas.addEventListener(end, () => { held = null; });
canvas.addEventListener("pointermove", event => {
  const at = spot(event);
  if (held) {
    const time = held.time(...at);
    // In a circle, the end and the start are on either side of the gap.
    go(sliceAt(time) ?? (held.at && time > (1 + 1 / TURN) / 2 ? 0 : last));
  }
  point(find(...at), event);
});
canvas.addEventListener("pointerleave", () => point(null));

/* What is pointed at: its line of numbers lights up, and a note gives the numbers of the slice under the pointer */
const tip = byId("tip");
const calls = n => `${count(n)} ${n === 1 ? "call" : "calls"}`;
function point(at, event) {
  lines.forEach((line, i) => line.classList.toggle("linked", i === at?.place));
  canvas.style.cursor = at && at.slice !== null ? "crosshair" : "default";
  tip.hidden = !at;
  if (!at) return;
  const place = facts.places[at.place];
  const i = at.slice ?? chosen();
  const link = facts.links[at.link];
  tip.textContent = "";
  el(tip, "b", {}, link ? `${link.from} calls ${link.to}` : place.name);
  el(tip, "span", {}, link ? `${clock(i)}: ${calls(link.calls[i])}`
    : `${clock(i)}: ${calls(place.calls[i])}. Self time: ${duration(place.part[i])}, baseline ${duration(place.usual)}.`);
  const { width, height } = tip.getBoundingClientRect();
  const x = event.clientX + 14 + width > innerWidth - 8 ? event.clientX - width - 12 : event.clientX + 14;
  const y = event.clientY + 16 + height > innerHeight - 8 ? event.clientY - height - 12 : event.clientY + 16;
  tip.style.transform = `translate(${Math.max(8, x)}px, ${Math.max(8, y)}px)`;
}

byId("strongest").textContent = strongest;
dress(Object.hasOwn(SCHEMES, asked.get("colours")) ? asked.get("colours") : "graphite");
pick(Object.hasOwn(LAYOUTS, asked.get("layout")) ? asked.get("layout") : "flow");
// Another recording has other slices, so its button passes on only the drawing and the colours.
redraw.push(draw, drawStrip, tell, () => {
  const kept = new URLSearchParams(asked);
  kept.delete("slice");
  for (const link of byId("recordings").children) link.hash = kept;
});
start();
let size = "";
new ResizeObserver(() => {
  const now = `${room.clientWidth} ${getComputedStyle(room).minHeight}`;
  if (now === size) return;
  size = now;
  fit();
  move();
}).observe(room);
