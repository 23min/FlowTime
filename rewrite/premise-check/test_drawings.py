"""Tests for the page with drawings: a real browser opens it, and its pixels are compared with the base page.

They need a browser; see test_page.py. Run from this folder: uv run pytest
"""

import re
import subprocess
import sys
from collections.abc import Iterator
from dataclasses import dataclass, fields, replace
from datetime import UTC, datetime, timedelta
from itertools import pairwise
from pathlib import Path

import pytest
from playwright.sync_api import Page

from page import HERE, every, main
from tables import Call, Recording, Slice, Visit, save, write
from test_page import (
    clinic_tables,
    cook_known_in,
    incident_tables,
    marked,
    meals,
    picture,
    stuck,
    without,
)

__all__ = ["clinic_tables", "incident_tables"]  # fixtures

DRAWINGS = ("flow", "matrix", "circle", "quiet", "unrolled", "waterfall")
ROUND = ("circle", "quiet")
NOW = datetime(2026, 1, 1, 12, tzinfo=UTC)
NORMAL = (1, 2, 1)  # a meal usually takes 4 seconds, so a place that adds 12 gets the strongest colour


@dataclass(frozen=True)
class Spot:
    """How a place looks in one slice of a drawing: the step on the scale that most of its coloured pixels
    have, "unknown" if it is hatched instead, or "empty", and how far those pixels reach: from the centre in
    the circles, and downwards in the others."""

    look: int | str
    near: float = 0
    far: float = 0

    @property
    def size(self) -> float:
        return self.far - self.near


@dataclass(frozen=True)
class Seen:
    """What the pixels of one drawing show. `now` holds what isn't part of the course over time: the steps
    that are visible at a place there, and how wide they are together. `strongest` is where the strongest
    colour is, from 0 to 1 across and down. `hatched` counts the pixels of the hatching at each place."""

    spots: dict[str, list[Spot]]
    hatched: dict[str, int]
    now: dict[str, tuple[set[int], float]]
    strongest: list[tuple[float, float]]
    strongest_slices: set[tuple[str, int]]
    stray: int

    @property
    def looks(self) -> dict[str, list[int | str]]:
        return {place: [spot.look for spot in row] for place, row in self.spots.items()}


def drawings(view: Page) -> Page:
    """Goes from the base page to the drawings, at the last slice, so that nothing is still to come. The
    browser is told that the pixels will be read, which makes that faster."""
    view.add_init_script(
        """{
          const open = HTMLCanvasElement.prototype.getContext;
          HTMLCanvasElement.prototype.getContext = function (kind) {
            return open.call(this, kind, { willReadFrequently: true });
          };
        }"""
    )
    view.goto(view.url.replace(".html", "-drawings.html"))
    choose(view, view.evaluate("facts.starts.length - 1"))
    return view


def choose(view: Page, i: int) -> None:
    view.locator("#slice").fill(str(i))


def pick(view: Page, drawing: str) -> None:
    view.locator(f"#layouts [data-name={drawing}]").click()


def chosen(view: Page) -> int:
    return int(view.locator("#slice").input_value())


def seen(view: Page, drawing: str, *, dimmed: bool = False) -> Seen:
    """Picks a drawing and reads every pixel of it. The page says which place and slice a pixel belongs to,
    as it does for a reader who points at it. Dimmed colours lie halfway between the scale and the ground they
    are on. The lines at the chosen slice may lie over a few others, whose looks are read without them."""
    pick(view, drawing)
    found = view.evaluate(
        """([name, dimmed]) => {
          const canvas = document.getElementById("drawing");
          const { width, height } = canvas, ratio = width / canvas.clientWidth;
          const read = () => canvas.getContext("2d").getImageData(0, 0, width, height).data;
          const data = read();
          const { over } = plan;  // the hatching is grey, like the names and lines that lie over the courses
          plan.over = () => {};
          draw(chosen());
          const bare = read();
          plan.over = over;
          draw(chosen());
          const look = node => getComputedStyle(node);
          const rgb = node => look(node).backgroundColor.match(/[\\d.]+/g).slice(0, 3).map(Number);
          const under = ["flow", "matrix"].includes(name) ? "--card" : "--patch";
          const parts = name => {
            const hex = look(document.documentElement).getPropertyValue(name);
            return [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16));
          };
          const ground = parts(under);
          const line = parts("--dim").map((part, k) => dimmed ? (part + ground[k]) / 2 : part);
          const hatched = at => [0, 1, 2].every(k => {  // a line of the hatching covers most of the pixel
            const covered = (bare[at + k] - ground[k]) / (line[k] - ground[k]);
            return covered > 0.6 && covered < 1.1;
          });
          const scale = [...document.querySelectorAll("#scale .step")].map(rgb)
            .map(colour => colour.map((part, k) => dimmed ? Math.round((part + ground[k]) / 2) : part));
          // Each colour of the scale as one number, and those next to it, because colours are rounded
          const steps = new Map(), near = [-1, 0, 1];
          const number = (r, g, b) => (r << 16) + (g << 8) + b;
          for (const [step, [r, g, b]] of scale.entries())
            for (const i of near) for (const j of near) for (const k of near)
              steps.set(number(r + i, g + j, b + k), step);
          const none = () => scale.map(() => 0);
          const nothing = () => ({ count: none(), under: none(), grey: 0, near: 1e9, far: -1 });
          const spots = facts.places.map(() => facts.starts.map(nothing));
          const now = facts.places.map(() => ({ steps: new Set(), left: 1e9, right: -1 }));
          const strongest = [], slices = new Set();
          let stray = 0;
          for (let y = 0; y < height; y++) for (let x = 0; x < width; x++) {
            const at = 4 * (y * width + x);
            const step = steps.get(number(data[at], data[at + 1], data[at + 2]));
            const [left, top] = [(x + 0.5) / ratio, (y + 0.5) / ratio];
            if (hatched(at)) {
              const spot = find(left, top);
              if (spot && spot.slice !== null) spots[spot.place][spot.slice].grey++;
            }
            const covered = steps.get(number(bare[at], bare[at + 1], bare[at + 2]));
            if (step === undefined && covered !== undefined) {
              const spot = find(left, top);
              if (spot && spot.slice !== null) spots[spot.place][spot.slice].under[covered]++;
            }
            if (step === undefined) continue;
            const spot = find(left, top);
            if (step === scale.length - 1) strongest.push([x / width, y / height]);
            if (!spot) { stray++; continue; }
            if (spot.slice === null) {
              const place = now[spot.place];
              place.steps.add(step);
              place.left = Math.min(place.left, left);
              place.right = Math.max(place.right, left);
              continue;
            }
            if (step === scale.length - 1) slices.add(`${spot.place} ${spot.slice}`);
            const cell = spots[spot.place][spot.slice];
            const reach = ["circle", "quiet"].includes(name)
              ? Math.hypot(left - canvas.clientWidth / 2, top - canvas.clientHeight / 2) : top;
            cell.count[step]++;
            cell.near = Math.min(cell.near, reach);
            cell.far = Math.max(cell.far, reach);
          }
          const names = facts.places.map(place => place.name);
          return {
            steps: scale.length, names, strongest, stray,
            slices: [...slices].map(text => text.split(" ").map(Number)),
            now: now.map(({ steps, left, right }) => [[...steps], Math.max(0, right - left)]),
            hatched: spots.map(row => row.reduce((sum, { grey }) => sum + grey, 0)),
            covered: spots.flat().filter(({ count, under }) => !Math.max(...count) && Math.max(...under))
              .length,
            spots: spots.map(row => row.map(({ count, under, grey, near, far }) => {
              for (const seen of [count, under]) {
                const most = Math.max(...seen);
                if (most) return [seen.indexOf(most), near, far];
              }
              return [grey > 1 ? "unknown" : "empty", 0, 0];
            })),
          };
        }""",
        [drawing, dimmed],
    )
    assert found["steps"] == 11
    assert found["covered"] <= max(3, 0.02 * sum(map(len, found["spots"]))), "too much is covered"
    names = found["names"]
    return Seen(
        {name: [Spot(*spot) for spot in row] for name, row in zip(names, found["spots"], strict=True)},
        dict(zip(names, found["hatched"], strict=True)),
        {name: (set(steps), wide) for name, (steps, wide) in zip(names, found["now"], strict=True)},
        [(x, y) for x, y in found["strongest"]],
        {(names[place], i) for place, i in found["slices"]},
        found["stray"],
    )


def coloured(view: Page, drawing: str, name: str) -> list[tuple[int, int]]:
    """The pixels of a drawing that have exactly this colour of the scheme, across and down."""
    pick(view, drawing)
    return view.evaluate(
        """name => {
          const canvas = document.getElementById("drawing");
          const { width, height } = canvas;
          const { data } = canvas.getContext("2d").getImageData(0, 0, width, height);
          const hex = getComputedStyle(document.documentElement).getPropertyValue(`--${name}`).trim();
          const colour = [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16));
          const found = [];
          for (let y = 0; y < height; y++) for (let x = 0; x < width; x++)
            if (colour.every((part, k) => part === data[4 * (y * width + x) + k])) found.push([x, y]);
          return found;
        }""",
        name,
    )


def written(view: Page, drawing: str) -> list[tuple[str, int]]:
    """The texts in a drawing, and the number of the place that each belongs to, or -1. No text may be cut
    off."""
    pick(view, drawing)
    return [
        (text, place)
        for text, place in view.evaluate(
            """() => {
              const canvas = document.getElementById("drawing"), found = [];
              const g = canvas.getContext("2d"), ratio = canvas.width / canvas.clientWidth;
              g.fillText = (text, x, y) => {
                const wide = g.measureText(text).width;
                const left = x - wide * { left: 0, center: 0.5, right: 1 }[g.textAlign];
                const on = x => {
                  const at = g.getTransform().transformPoint({ x, y });
                  return [at.x / ratio, at.y / ratio];
                };
                const [start, end] = [on(left), on(left + wide)];
                if (start[0] < 0 || end[0] > canvas.clientWidth || end[1] < 8)
                  found.push([`${text} is cut off`, -1]);
                const places = [0.02, 0.5, 0.98].map(part => {  // wherever on the text the pointer is
                  const [px, py] = on(left + part * wide);
                  const at = find(px, py - 4);
                  return at?.slice === null ? at.place : -1;
                });
                found.push([text, new Set(places).size === 1 ? places[0] : -1]);
              };
              draw(chosen());
              delete g.fillText;
              return found;
            }"""
        )
    ]


def every_drawing(view: Page) -> Iterator[tuple[str, Seen]]:
    for drawing in DRAWINGS:
        yield drawing, seen(view, drawing)


def middle(points: list[tuple[float, float]]) -> tuple[float, float]:
    assert points
    return sum(x for x, _ in points) / len(points), sum(y for _, y in points) / len(points)


def orders(*counts: int) -> Recording:
    """So many orders a minute. The front passes each of them to the kitchen, and both always take as long."""
    visits, calls = [], []
    for minute, count in enumerate(counts):
        for order in range(count):
            t = 60 * minute + order
            visits += [
                Visit("front", t, None, t + 3, "finished", on_calls=2),
                Visit("kitchen", t, None, t + 2, "finished", on_calls=0),
            ]
            calls.append(Call("front", "kitchen", t, 2))
    return Recording(visits, calls, 0, 60 * len(counts))


def errands(*counts: tuple[int, int, int]) -> Recording:
    """So many calls a minute from the front to the bar, from the front to the store, and from the bar to the
    store. The front answers one request a minute."""
    visits, calls = [], []
    for minute, (bar, store, more) in enumerate(counts):
        t = 60 * minute
        visits.append(Visit("front", t, None, t + 30, "finished", on_calls=20))
        for caller, place, count in (
            ("front", "bar", bar),
            ("front", "store", store),
            ("bar", "store", more),
        ):
            for k in range(count):
                calls.append(Call(caller, place, t + k / 10, 1))
                visits.append(Visit(place, t + k / 10, None, t + k / 10 + 1, "finished", on_calls=0))
    return Recording(visits, calls, 0, 60 * len(counts))


def everything(view: Page) -> tuple[object, ...]:
    """All that depends on the chosen slice, the pixels included."""
    texts = [view.locator(part).inner_text() for part in ("#finding", "#now")]
    return numbers(view), *texts, *view.evaluate("[canvas, strip].map(canvas => canvas.toDataURL())")


def without_calls(folder: Path) -> Path:
    """Eleven meals of which nothing says how many calls there were. The baker is slow in the last one."""
    save(meals(*[NORMAL] * 10, (1, 2, 13)), 60, folder / "calls")
    links = folder / "calls" / "links.csv"
    links.write_text(links.read_text().replace("passed", "something else"))
    return folder / "calls"


# What the drawings show


@pytest.mark.parametrize(
    ("times", "slow"),
    [
        pytest.param((1, 2, 1), [], id="nothing changed"),
        pytest.param((1, 2, 13), ["baker"], id="one place is slow"),
        pytest.param((13, 2, 13), ["waiter", "baker"], id="two places are slow"),
    ],
)
def test_the_strongest_colour_is_only_at_a_slow_place_and_only_while_it_is_slow(
    show, times: tuple[int, int, int], slow: list[str]
) -> None:
    view = drawings(show(meals(*[NORMAL] * 8, *[times] * 6, *[NORMAL] * 6)))
    calm = [0] * 20
    expected = {name: calm for name in ("waiter", "cook", "baker")} | {
        name: [0] * 8 + [10] * 6 + [0] * 6 for name in slow
    }
    for drawing, shown in every_drawing(view):
        assert (drawing, shown.looks) == (drawing, expected)
        assert (drawing, shown.stray) == (drawing, 0)
        assert (drawing, shown.strongest_slices) == (
            drawing,
            {(name, i) for name in slow for i in range(8, 14)},
        )


@pytest.mark.parametrize(
    ("recording", "looks"),
    [
        pytest.param("clinic", {0, 8, 9}, id="nobody calls the desk, and the lab is not instrumented"),
        pytest.param(range(10), {0, "unknown"}, id="unknown in some slices"),
        pytest.param(range(10, 20), {0, "unknown"}, id="unknown throughout"),
        pytest.param(stuck(6, 28), {0, "unknown"}, id="unknown everywhere at once"),
        pytest.param(without(meals(*[NORMAL] * 10), "waiter"), {"unknown"}, id="nothing is known"),
        pytest.param(meals(*[NORMAL] * 10, None, None, NORMAL), {0, "empty"}, id="no requests"),
        pytest.param(
            meals(*[NORMAL] * 10, (1, 2, 90), NORMAL), {0, 10, "empty"}, id="requests that end a slice later"
        ),
    ],
)
def test_every_slice_looks_as_on_the_base_page(
    show, clinic_tables: Path, tmp_path: Path, recording: Recording | range | str, looks: set[int | str]
) -> None:
    if isinstance(recording, range):
        view = show(cook_known_in(recording, tmp_path))
    else:
        view = show(recording if isinstance(recording, Recording) else clinic_tables)
    expected = picture(view)
    assert {look for row in expected.values() for look in row} == looks
    for drawing, shown in every_drawing(drawings(view)):
        assert (drawing, shown.looks) == (drawing, expected)


def test_the_incident_looks_as_on_the_base_page(show, incident_tables: Path) -> None:
    """The checkout is unknown throughout. In the other drawings a slice is too narrow to be sure of each."""
    view = show(incident_tables)
    expected = picture(view)
    assert set(expected["checkoutservice"]) == {"unknown"}
    drawings(view)
    for drawing in ("unrolled", "waterfall"):
        assert (drawing, seen(view, drawing).looks) == (drawing, expected)
    for drawing in DRAWINGS:
        shown = seen(view, drawing)
        assert set(shown.looks["checkoutservice"]) <= {"unknown", "empty"}, drawing
        assert shown.hatched["checkoutservice"] > 100, drawing


def test_unknown_can_be_told_from_calm_and_empty_in_every_colour_scheme_and_when_dimmed(show) -> None:
    view = drawings(show(stuck(6, 28)))
    for name in view.evaluate("Object.keys(SCHEMES)"):
        view.locator("#scheme").click()
        view.locator(f"#schemes [data-name={name}]").click()
        choose(view, 19)
        for drawing, shown in every_drawing(view):
            assert (name, drawing, shown.looks["stock"]) == (name, drawing, [0] * 10 + ["unknown"] * 10)
    choose(view, 0)
    for drawing in DRAWINGS:
        shown = seen(view, drawing, dimmed=True)
        assert (drawing, shown.looks["stock"][1:]) == (drawing, [0] * 9 + ["unknown"] * 10)


def test_unknown_can_be_seen_where_a_slice_is_narrower_than_a_pixel(show) -> None:
    view = drawings(show(without(meals(*[NORMAL] * 1500), "waiter")))
    for drawing, shown in every_drawing(view):
        for place, row in shown.looks.items():
            assert set(row) <= {"unknown", "empty"} and shown.hatched[place] > 100, (drawing, place)


def test_one_unknown_slice_among_hundreds_never_looks_calm(show, tmp_path: Path) -> None:
    recording = meals(*[NORMAL] * 600)
    places = recording.places(60)
    for i in range(100, 600, 50):
        places["cook"][i].time_calls = None
    write(places, recording.links(60), tmp_path / "now and then")
    view = drawings(show(tmp_path / "now and then"))
    for drawing in DRAWINGS:
        pick(view, drawing)
        calm, hatched = view.evaluate(
            """() => {
              const track = plan.tracks[1], g = course.getContext("2d");
              const start = i => Math.round((i / SLICES - track.time(0)) * track.long);
              const at = (i, high) => track.at ? track.at((i + 0.5) / SLICES, high).map(Math.floor)
                : [start(i), Math.floor(track.middle + track.height / 2 - high)];
              let calm = 0, grey = 0;
              const hatched = new Set();
              for (let i = 100; i < 600; i += 50) for (let high = 1; high < track.height - 1; high++) {
                const { data } = g.getImageData(...at(i, high), 1, 1);
                if (data[3] < 100) continue;
                const green = 2 * data[1] - data[0] - data[2] > 25;  // the hatching is grey
                if (green) calm++;
                else { grey++; hatched.add(i); }
              }
              return [calm / (calm + grey), hatched.size];
            }"""
        )
        assert calm < 0.05, (drawing, calm)
        assert hatched >= (3 if drawing == "quiet" else 10), (drawing, "some lie between two dashes")


def test_where_slices_share_a_pixel_work_is_seen_before_no_work(show) -> None:
    view = drawings(show(meals(*[NORMAL, None] * 750)))
    for drawing in ("flow", "matrix", "unrolled", "waterfall"):
        pick(view, drawing)
        filled = view.evaluate(
            """() => {
              const { middle, height, long, time } = plan.tracks[1], left = -time(0) * long;
              const { data } = course.getContext("2d")
                .getImageData(Math.ceil(left), middle + 0.3 * height, Math.floor(long) - 1, 1);
              return data.filter((part, at) => at % 4 === 3 && part === 255).length / (Math.floor(long) - 1);
            }"""
        )
        assert filled > (0.98 if drawing in ("flow", "matrix") else 0.6), (drawing, filled)


@pytest.mark.parametrize("minutes", [10, 1500])
def test_unknown_is_hatched_and_not_just_grey(show, minutes: int) -> None:
    view = drawings(show(without(meals(*[NORMAL] * minutes), "waiter")))
    for drawing in DRAWINGS:
        pick(view, drawing)
        filled = view.evaluate(
            """name => {  // how much of a course is filled, near the line that it stands on
              const track = plan.tracks[1], g = course.getContext("2d");
              const at = track.at ?? ((time, high) =>
                [(time - track.time(0)) * track.long, track.middle + track.height / 2 - high]);
              const line = 1 + sizeOf(courses[1].course[0]) * Math.min(9, 0.4 * track.height);
              const highs = name === "quiet" ? [line] : [1, 2, 3, 4];
              const found = highs.flatMap(high => Array.from({ length: 2000 }, (_, i) => {
                const [x, y] = at((i + 0.5) / 2000, 0.08 * track.height + high);
                return g.getImageData(x, y, 1, 1).data[3] > 127;
              }));
              return found.filter(yes => yes).length / found.length;
            }""",
            drawing,
        )
        assert 0.15 < filled < 0.75, (drawing, filled)


def test_a_place_about_which_nothing_is_known_takes_all_of_its_room(show) -> None:
    view = drawings(show(without(meals(*[NORMAL] * 10), "waiter")))
    pick(view, "unrolled")
    highs = view.evaluate(
        """() => plan.tracks.map(({ middle, height }) => {
          const g = course.getContext("2d");
          const { width, data } = g.getImageData(0, middle - height / 2, plan.width, height);
          const first = data.findIndex((part, at) => at % 4 === 3 && part > 127);
          return 1 - Math.floor(first / 4 / width) / height;
        })"""
    )
    assert view.evaluate("facts.places[0].calls[5]") is None
    assert highs == pytest.approx([0.92] * 3, abs=0.04)


def chosen_look(view: Page, drawing: str, place: int) -> int | str:
    """How a place looks in the chosen slice where that isn't part of its course: the lights in Flow, the dot
    in Matrix, and the bar in Waterfall."""
    pick(view, drawing)
    return view.evaluate(
        """([name, place]) => {
          const { middle, height } = plan.tracks[place], inside = [];
          for (let x = 0; x < plan.width; x++) {
            const at = find(x, middle);
            if (at?.place === place && at.slice !== null) inside.push(x);
          }
          const [left, right] = [inside[0], inside.at(-1)];
          const caller = links.find(link => link.to === place).from, across = (left + right) / 2;
          const [x, y, wide, high] = {
            flow: [left, middle - 22, right - left, 3],
            matrix: [across - 5, plan.tracks[caller].middle - 5, 10, 10],
            waterfall: [right + 14, middle - 0.2 * height, 10, 0.4 * height],
          }[name];
          const { data } = canvas.getContext("2d").getImageData(x, y, wide, high);
          const ground = parseInt(colours[name === "flow" ? "card" : "patch"].slice(1, 3), 16);
          const line = parseInt(colours.dim.slice(1, 3), 16);
          const steps = new Set();
          let grey = 0;
          for (let at = 0; at < data.length; at += 4) {
            const step = scale.indexOf(`rgb(${data[at]}, ${data[at + 1]}, ${data[at + 2]})`);
            const covered = (data[at] - ground) / (line - ground);
            if (step >= 0) steps.add(step);
            else grey += covered > 0.6 && covered < 1.1;  // the mark of the peak is brighter
          }
          return steps.size ? Math.max(...steps) : grey > data.length / 4 / 10 ? "unknown" : "empty";
        }""",
        [drawing, place],
    )


def test_the_chosen_slice_shows_unknown_and_empty_too(show, tmp_path: Path) -> None:
    drawn = ("flow", "matrix", "waterfall")
    view = drawings(show(cook_known_in(range(10), tmp_path)))
    for i, look in ((9, 0), (10, "unknown")):
        choose(view, i)
        assert [chosen_look(view, drawing, 1) for drawing in drawn] == [look] * 3
    slow = (1, 2, 90)  # it is called in minute 10, and the answer comes in the next one
    view = drawings(show(meals(*[NORMAL] * 10, slow, NORMAL, None)))
    for i, look in ((9, 0), (10, "empty"), (11, 10)):
        choose(view, i)
        assert [chosen_look(view, drawing, 2) for drawing in drawn] == [look] * 3, i


def test_the_table_and_the_legend_show_unknown_and_empty_too(show, tmp_path: Path) -> None:
    def looks(selector: str) -> list[tuple[bool, str]]:
        return [
            (hatching != "none", colour)
            for hatching, colour in view.locator(selector).evaluate_all(
                """nodes => nodes.map(getComputedStyle)
                  .map(style => [style.backgroundImage, style.backgroundColor])"""
            )
        ]

    nothing = "rgba(0, 0, 0, 0)"
    view = drawings(show(cook_known_in(range(10), tmp_path)))
    calm = (False, view.evaluate("scale[0]"))
    assert looks("#scale i:not(.steps, .step)") == [(True, nothing), (False, nothing)]
    outlines = view.locator("#scale span i").evaluate_all(
        "nodes => nodes.map(node => getComputedStyle(node).boxShadow)"
    )
    assert len(outlines) == 2 and "none" not in outlines
    assert looks("#places .swatch") == [calm, (True, nothing), calm]
    drawings(show(meals(*[NORMAL] * 10, None)))
    assert looks("#places .swatch") == [(False, nothing)] * 3
    choose(view, 9)
    assert looks("#places .swatch") == [calm] * 3


@pytest.mark.parametrize("width", [1280, 390])
def test_the_legend_names_both_ends_of_the_scale_where_they_are(show, width: int) -> None:
    """The label for the strongest colour is long when it carries a number."""
    view = drawings(show(meals(*[NORMAL] * 10, (1, 2, 3000))))
    view.set_viewport_size({"width": width, "height": 860})
    steps, calm, strong, unknown = (
        view.locator(f"#scale {part}").bounding_box()
        for part in (".steps", ":text('near or below baseline')", "#strongest", ".hatched")
    )
    assert steps and calm and strong and unknown
    assert calm["x"] == pytest.approx(steps["x"], abs=1)
    assert strong["x"] + strong["width"] == pytest.approx(steps["x"] + steps["width"], abs=1)
    assert calm["y"] == strong["y"] > steps["y"]
    assert calm["x"] + calm["width"] < strong["x"]
    assert unknown["y"] >= strong["y"] + strong["height"]


def beside_the_strip(view: Page) -> list[str]:
    return view.evaluate(
        """() => {
          const g = strip.getContext("2d"), found = [];
          g.fillText = text => { if (g.textAlign === "right") found.push(text); };
          drawStrip(chosen());
          delete g.fillText;
          return found;
        }"""
    )


def test_the_strip_shows_unknown_and_empty_too(show, tmp_path: Path) -> None:
    def looks() -> list[tuple[str, str]]:
        return [
            tuple(pair)
            for pair in view.evaluate(
                """() => {
                  const g = strip.getContext("2d"), long = (strip.width - PAD) / SLICES;
                  const [ground, line, bar] = ["patch", "dim", "cable"]
                    .map(name => parseInt(colours[name].slice(1, 3), 16));
                  const look = (i, y, high) => {
                    const { data } = g.getImageData(PAD + (i + 0.1) * long, y, 0.3 * long, high);
                    const count = { coloured: 0, bar: 0, grey: 0 };
                    for (let at = 0; at < data.length; at += 4) {
                      const rgb = `rgb(${data[at]}, ${data[at + 1]}, ${data[at + 2]})`;
                      if (scale.includes(rgb)) count.coloured++;
                      else if (data[at] === bar) count.bar++;
                      else if ((data[at] - ground) / (line - ground) > 0.6) count.grey++;
                    }
                    if (count.grey > data.length / 4 / 10) return "unknown";
                    if (count.coloured) return "coloured";
                    return count.bar > data.length / 4 / 2 ? "bar" : "empty";
                  };
                  const [took, came] = [[TOOK - 10, 5], [TOOK + 6 + CAME - 12, 10]];
                  return facts.starts.map((_, i) => [look(i, ...took), look(i, ...came)]);
                }"""
            )
        ]

    view = drawings(show(meals(*[NORMAL] * 4, None)))
    assert looks() == [("coloured", "bar")] * 4 + [("empty", "empty")]
    drawings(show(without(meals(*[NORMAL] * 3), "waiter")))
    assert {took for took, _ in looks()} == {"unknown"}
    save(meals(*[NORMAL] * 3), 60, tmp_path / "arrivals")
    table = tmp_path / "arrivals" / "slices.csv"
    table.write_text(table.read_text().replace("arrived", "something else"))
    drawings(show(tmp_path / "arrivals"))
    assert looks() == [("coloured", "unknown")] * 3
    assert beside_the_strip(view) == ["Average latency", "max 4,000 ms", "Arrivals"]
    # Without a baseline the latency is known, but not how far it is above it.
    drawings(show(meals(NORMAL, NORMAL), Recording([Visit("waiter", 5, None, 500, "finished")], [], 0, 120)))
    assert looks() == [("unknown", "bar")] * 2


def test_a_line_lies_over_the_chosen_slice_and_no_other(show) -> None:
    visits = [Visit("desk", 60 * i, None, 60 * i + 5, "finished", on_calls=0) for i in range(10)]
    view = drawings(show(Recording(visits, [], 0, 600)))
    for drawing in DRAWINGS:
        pick(view, drawing)
        for i in (0, 4, 9):
            choose(view, i)
            under, on_the_strip = view.evaluate(
                """() => {
                  const { width, height } = canvas, g = canvas.getContext("2d");
                  const read = () => g.getImageData(0, 0, width, height).data;
                  const { over } = plan, after = read(), count = {};
                  plan.over = () => {};
                  draw(chosen());
                  const before = read();
                  plan.over = over;
                  draw(chosen());
                  for (let at = 0; at < after.length; at += 4) {
                    if (Math.abs(after[at] - before[at]) < 60) continue;
                    const pixel = at / 4;
                    const spot = find(pixel % width + 0.5, Math.floor(pixel / width) + 0.5);
                    if (spot && spot.slice !== null) count[spot.slice] = (count[spot.slice] ?? 0) + 1;
                  }
                  const { data } = strip.getContext("2d").getImageData(0, 1, strip.width, 1), across = [];
                  const text = parseInt(colours.text.slice(1, 3), 16);
                  for (let x = PAD; x < strip.width; x++) if (data[4 * x] === text) across.push(x + 0.5);
                  const middle = across.reduce((sum, x) => sum + x, 0) / across.length;
                  const slices = Object.keys(count).filter(slice => count[slice] > 5).map(Number);
                  return [slices, (middle - PAD) / (strip.width - PAD) * SLICES];
                }"""
            )
            assert under == [i], drawing
            assert on_the_strip == pytest.approx(i + 0.5, abs=0.1)


def test_three_drawings_show_the_chosen_slice_beside_its_course(show) -> None:
    view = drawings(show(meals(*[NORMAL] * 10, (1, 2, 7), (1, 2, 13))))
    for i, step in ((9, 0), (10, 5), (11, 10)):
        choose(view, i)
        flow, waterfall = seen(view, "flow").now, seen(view, "waterfall").now
        assert {place: steps for place, (steps, _) in flow.items()} == {
            "waiter": {0},
            "cook": {0},
            "baker": {*range(step + 1)},
        }, "a light for each step up to there"
        assert {place: steps for place, (steps, _) in waterfall.items()} == {
            "waiter": {0},
            "cook": {0},
            "baker": {step},
        }
        assert {place: steps for place, (steps, _) in seen(view, "matrix").now.items()} == {
            "waiter": set(),
            "cook": {0},
            "baker": {step},
        }, "where a caller and a place cross; nobody asks the waiter"
        in_table = "scale.indexOf(getComputedStyle(document.querySelectorAll('.swatch')[2]).backgroundColor)"
        assert view.evaluate(in_table) == step or i == 11, "a marked place has a triangle instead"


def test_time_runs_to_the_right_and_around_the_circles_from_the_top_with_the_clock(show) -> None:
    def where(first: int) -> dict[str, tuple[float, float]]:
        minutes = [NORMAL] * 20
        minutes[first : first + 2] = [(1, 2, 13)] * 2
        # The usual time comes from a second recording, so that also the first slices can be slow.
        view = drawings(show(meals(*minutes), compared_with=meals(NORMAL)))
        return {drawing: middle(shown.strongest) for drawing, shown in every_drawing(view)}

    first, last = where(0), where(18)
    for drawing in DRAWINGS:
        (early, high), (late, _) = first[drawing], last[drawing]
        if drawing in ROUND:
            assert early > 0.5 > late, drawing
            assert high < 0.5, drawing
        else:
            assert early < late, drawing


def test_who_asks_stands_before_whom_it_asks(show) -> None:
    def where(*times: tuple[int, int, int]) -> dict[str, Seen]:
        return dict(every_drawing(drawings(show(meals(*[NORMAL] * 10, *times)))))

    waiter, baker = where((13, 2, 1)), where((1, 2, 13))
    for drawing in ("flow", "matrix"):
        assert middle(waiter[drawing].strongest)[0] < middle(baker[drawing].strongest)[0]
    for drawing in ("matrix", "unrolled", "waterfall"):
        assert middle(waiter[drawing].strongest)[1] < middle(baker[drawing].strongest)[1]
    for drawing in ROUND:
        from_the_centre = [spots[-1].near for spots in baker[drawing].spots.values()]
        assert list(baker[drawing].spots) == ["waiter", "cook", "baker"]
        assert from_the_centre == sorted(from_the_centre, reverse=True), drawing
    size = {drawing: baker[drawing].spots["baker"][-1].size for drawing in ROUND}
    assert size["quiet"] > 1.5 * size["circle"], "a place that opens up gets more room"


def test_in_the_quiet_circle_a_place_opens_up_while_the_base_page_marks_it(show) -> None:
    """Work that takes 7 seconds instead of 4 is late, but not late enough to mark a place."""
    late, baker, both = (1, 2, 4), (1, 2, 13), (13, 2, 13)
    minutes = [*[NORMAL] * 10, late, late, baker, baker, NORMAL, both, both, late, NORMAL, NORMAL]
    view = show(meals(*minutes))
    marks = []
    for i in range(len(minutes)):
        choose(view, i)
        marks.append(marked(view)[0])
    assert {frozenset(places) for places in marks} == {
        frozenset(),
        frozenset({"baker"}),
        frozenset({"waiter", "baker"}),
    }

    quiet = seen(drawings(view), "quiet").spots
    assert [{place for place, row in quiet.items() if row[i].size > 8} for i in range(len(minutes))] == marks
    assert all(row[i].size < 4 for row in quiet.values() for i in range(10))


def test_a_place_opens_up_in_the_quiet_circle_even_if_its_self_time_was_once_far_longer(show) -> None:
    view = drawings(show(meals(*[NORMAL] * 10, (1, 2, 13), NORMAL, (1, 2, 400), *[None] * 7)))
    baker = seen(view, "quiet").spots["baker"]
    assert view.evaluate("facts.places[2].standsOut[10]")
    assert baker[9].size < 4 < baker[10].size


def test_the_quiet_circle_has_the_colours_and_heights_of_the_other_drawings(show) -> None:
    view = drawings(show(meals(*[NORMAL] * 10, (1, 2, 4), (1, 2, 13), (1, 2, 26), NORMAL)))
    quiet = seen(view, "quiet")
    assert quiet.looks == seen(view, "unrolled").looks
    assert quiet.looks["baker"][10:] == [3, 10, 10, 0]
    baker = [spot.size for spot in quiet.spots["baker"]]
    assert baker[11] == pytest.approx(baker[12] / 2, abs=2)
    assert baker[12] > 1.5 * seen(view, "circle").spots["baker"][12].size, "it gets more room there"


def test_the_height_is_the_self_time(show) -> None:
    times = [4] * 10 + [2, 4, 6, 8]
    view = drawings(show(meals(*[(1, 2, baker) for baker in times])))
    for drawing in ("flow", "matrix", "circle", "unrolled"):
        spots = seen(view, drawing).spots
        for place, highs in (("cook", [1] * 14), ("baker", [baker / 8 for baker in times])):
            most = spots[place][-1].size
            assert most > 10, (drawing, place)
            assert [spot.size for spot in spots[place]] == pytest.approx(
                [most * high for high in highs], abs=2
            ), (drawing, place)
    waterfall = [spot.size for spot in seen(view, "waterfall").spots["baker"]]
    assert min(waterfall) == max(waterfall) > 10
    line = [spot.near for spot in seen(view, "quiet").spots["baker"]]
    assert line[10] < line[11] < line[12]

    wide = []
    for i in range(10, 14):
        choose(view, i)
        wide.append(seen(view, "waterfall").now["baker"][1])
    assert wide == pytest.approx([wide[-1] * baker / 8 for baker in (2, 4, 6, 8)], abs=6)


def test_a_place_that_takes_no_time_itself_keeps_its_colour(show) -> None:
    view = drawings(show(meals(*[(1, 0, 1)] * 12)))
    assert view.evaluate("facts.places[1].part") == [0] * 12
    for drawing, shown in every_drawing(view):
        assert (drawing, shown.looks["cook"]) == (drawing, [0] * 12)
    drawings(show(meals(*[NORMAL] * 19, (1, 0, 1))))
    assert seen(view, "waterfall").now["cook"][0] == {0}, (
        "its bar isn't gone, as if no requests had completed"
    )


def test_a_place_that_asks_several_at_once_stays_in_its_own_room(show) -> None:
    """It waits for each of them, so its self time comes out below zero."""
    asked = ("a", "b", "c")
    visits, calls = [], []
    for minute in range(20):
        t = 60 * minute
        visits.append(Visit("front", t, None, t + 3, "finished", on_calls=6))
        visits += [Visit(name, t, None, t + 2, "finished", on_calls=0) for name in asked]
        calls += [Call("front", name, t, 2) for name in asked]
    view = drawings(show(Recording(visits, calls, 0, 1200)))
    assert view.evaluate("facts.places[0].part[0]") == -3
    for drawing, shown in every_drawing(view):
        assert (drawing, shown.looks) == (drawing, dict.fromkeys(("front", *asked), [0] * 20))


def test_more_calls_do_not_make_a_course_higher(show) -> None:
    view = drawings(show(orders(*[4] * 10, 1, 4, 8, 16)))
    for drawing in ("flow", "matrix", "circle", "unrolled"):
        for place, row in seen(view, drawing).spots.items():
            assert [spot.size for spot in row] == pytest.approx([row[0].size] * 14, abs=2), (drawing, place)


def test_a_short_time_whose_baseline_is_unknown_can_be_seen(show, tmp_path: Path) -> None:
    recording = meals(*[NORMAL] * 10, (1, 200, 1), *[None] * 4, NORMAL)
    places = recording.places(60)
    for row in places["cook"][:10]:
        row.time_calls = None
    write(places, recording.links(60), tmp_path / "cook")
    view = drawings(show(tmp_path / "cook"))
    pick(view, "waterfall")
    assert view.evaluate("[facts.places[1].part[15], facts.places[1].extra[15]]") == [2, None]
    wide = view.evaluate(
        """() => {
          const { middle } = plan.tracks[1], start = plan.end + 12;
          const { data } = canvas.getContext("2d").getImageData(start, middle - 8, 40, 16);
          const line = parseInt(colours.dim.slice(1, 3), 16), across = new Set();
          for (let at = 0; at < data.length; at += 4)
            if (data[at] > 0.6 * line && data[at] < 1.1 * line) across.add(at / 4 % 40);
          return Math.max(...across) + 1;
        }"""
    )
    assert 4 <= wide <= 8
    for drawing in ("flow", "matrix", "circle", "unrolled"):
        assert seen(view, drawing).looks["cook"][15] == "unknown", drawing


def test_the_page_says_what_its_numbers_are(show) -> None:
    view = drawings(show(meals(*[NORMAL] * 10)))
    abouts: list[str] = []
    for drawing in DRAWINGS:
        pick(view, drawing)
        about = view.locator("#about").inner_text()
        assert "self time" in about and about not in abouts, drawing
        abouts.append(about)
    assert not re.search(r"busy|wait|answered|server", view.evaluate("JSON.stringify(LAYOUTS)")), "toy engine"
    assert view.locator("#places th").all_inner_texts() == ["Service", "Calls", "Self time", "Baseline"]
    assert " ".join(view.locator("#scale").inner_text().split()) == (
        "near or below baseline 12 s or more above unknown no requests completed"
    )
    assert beside_the_strip(view) == ["Average latency", "max 4,000 ms", "Arrivals", "max 1"]


def test_a_recording_of_one_slice_is_drawn_too(show, tmp_path: Path) -> None:
    save(
        Recording([Visit("desk", 5, None, 1505, "finished", on_calls=0)], [], 0, 3600), 3600, tmp_path / "one"
    )
    for drawing, shown in every_drawing(drawings(show(tmp_path / "one"))):
        assert (drawing, shown.looks) == (drawing, {"desk": [0]})


@pytest.mark.parametrize("slow", range(300, 304))
def test_on_a_phone_a_slow_slice_is_painted_over_calm_ones_that_share_its_pixel(show, slow: int) -> None:
    minutes = [NORMAL] * 600
    minutes[slow] = (1, 2, 13)
    view = drawings(show(meals(*minutes)))
    view.set_viewport_size({"width": 390, "height": 800})
    view.wait_for_function("size.startsWith(room.clientWidth) && room.clientWidth < 390")
    for drawing in ("flow", "matrix", "unrolled", "waterfall"):
        assert seen(view, drawing).strongest, drawing
    choose(view, 0)
    colours = view.evaluate(
        """() => {
          const { data } = strip.getContext("2d").getImageData(PAD, TOOK - 8, strip.width - PAD, 1);
          return Array.from({ length: data.length / 4 }, (_, k) => data.slice(4 * k, 4 * k + 3).join(", "));
        }"""
    )
    assert view.evaluate("scale[10]") in [f"rgb({colour})" for colour in colours], "the strip"


def test_the_strongest_colour_lies_over_a_weaker_one_even_where_that_place_is_marked(show) -> None:
    weaker, strongest = (1, 2, 6), (1, 20, 13)  # the baker is marked only in the first of them
    view = drawings(show(meals(*[NORMAL] * 200, *[weaker, strongest] * 100, *[NORMAL] * 200)))
    baker = view.evaluate("[200, 201].map(i => [courses[2].course[i].look, facts.places[2].standsOut[i]])")
    assert baker == [[4, True], [10, False]]
    view.set_viewport_size({"width": 1400, "height": 900})  # room for high blocks
    view.wait_for_function("size.startsWith(room.clientWidth) && room.clientWidth > 900")
    choose(view, 599)  # what comes after the chosen slice is dimmed
    for drawing, shown in every_drawing(view):
        assert sum(place == "baker" for place, _ in shown.strongest_slices) > 10, drawing


def test_a_slow_slice_lies_over_unknown_ones_and_not_under_them(show, tmp_path: Path) -> None:
    recording = meals(*[NORMAL] * 300, (1, 2, 13), *[NORMAL] * 299)
    red = {drawing: len(shown.strongest) for drawing, shown in every_drawing(drawings(show(recording)))}
    assert all(red.values()), "one slow slice among hundreds can be seen"
    places = recording.places(60)
    for i in {*range(60, 600)} - {300, 301}:
        places["baker"][i].time_calls = None
    write(places, recording.links(60), tmp_path / "around")
    view = drawings(show(tmp_path / "around"))
    assert view.evaluate("facts.places[2].extra[299]") is None
    for drawing, shown in every_drawing(view):
        assert {place for place, _ in shown.strongest_slices} == {"baker"}, drawing
        assert len(shown.strongest) == pytest.approx(red[drawing], rel=0.1, abs=3), drawing


def test_slices_that_touch_in_a_ring_have_no_seam_between_them(show) -> None:
    view = drawings(show(meals(*[NORMAL] * 20, *[(1, 2, 13)] * 40)))
    pick(view, "quiet")
    thinnest = view.evaluate(
        """() => {
          const track = plan.tracks[2], g = course.getContext("2d");
          return Math.min(...Array.from({ length: 1000 }, (_, k) => {
            const at = track.at((21 + 38 * k / 1000) / SLICES, 0.3 * track.height);
            return g.getImageData(...at, 1, 1).data[3] / 255;
          }));
        }"""
    )
    assert thinnest > 0.8, "two half-covered pixels would let a quarter of the ground through"


def test_what_is_still_to_come_is_dimmed_and_keeps_its_colours(show) -> None:
    view = drawings(show(meals(*[NORMAL] * 8, *[(1, 2, 13)] * 6, *[NORMAL] * 6)))
    baker = [0] * 8 + [10] * 6 + [0] * 6
    choose(view, 9)
    for drawing in DRAWINGS:
        assert seen(view, drawing).looks["baker"] == baker[:10] + ["empty"] * 10, drawing
        assert seen(view, drawing, dimmed=True).looks["baker"][10:] == baker[10:], drawing


@pytest.mark.parametrize("width", [1200, 390])
def test_every_place_has_its_name_at_its_own_room(show, clinic_tables: Path, width: int) -> None:
    view = drawings(show(clinic_tables))
    view.set_viewport_size({"width": width, "height": 900})
    pick(view, "waterfall")
    view.wait_for_function("canvas.clientWidth === room.clientWidth")
    choose(view, 0)  # later on, the nurse's name is marked
    names = view.evaluate("facts.places.map(place => place.name)")
    assert len(names) == 4
    for drawing in DRAWINGS:
        texts = [(text.rstrip("…"), at) for text, at in written(view, drawing)]
        assert not [text for text, _ in texts if text.endswith("off")], drawing
        found = [
            (i, at) for text, at in texts for i, name in enumerate(names) if text and name.startswith(text)
        ]
        assert found == [(i, i) for i in range(4) for _ in range(2 if drawing == "matrix" else 1)], drawing


def test_every_name_can_be_pointed_at_when_there_are_many_long_ones(show) -> None:
    names = [f"{word}-service-of-the-shop" for word in ("front", "cart", "stock", "mail", "bank", "search")]
    visits = [Visit(names[0], 0, None, 6, "finished", on_calls=5)]
    visits += [Visit(name, 1, None, 2, "finished", on_calls=0) for name in names[1:]]
    view = drawings(show(Recording(visits, [Call(names[0], name, 1, 1) for name in names[1:]], 0, 60)))
    view.set_viewport_size({"width": 1100, "height": 900})
    order = view.evaluate("facts.places.map(place => place.name)")
    for drawing in DRAWINGS:
        texts = [(text, at) for text, at in written(view, drawing) if text.rstrip("…") and "-" in text]
        assert len(texts) == (12 if drawing == "matrix" else 6), drawing
        assert all(order[at].startswith(text.rstrip("…")) for text, at in texts if at >= 0), drawing
        assert all(at >= 0 for _, at in texts), (drawing, texts)
        if drawing in ROUND:
            across = view.evaluate(
                """() => plan.tracks.map(({ inner, height }) =>
                  find(plan.width - 3, plan.height / 2 - inner - height / 2))"""
            )
            assert across == [None] * 6, "only at the names"


def test_a_slow_place_has_a_mark_at_its_name(show) -> None:
    view = drawings(show(meals(*[NORMAL] * 10, (1, 2, 13))))
    for drawing in ("flow", "matrix"):
        for i, name in ((9, "baker"), (10, "▲ baker")):
            choose(view, i)
            names = [text for text, _ in written(view, drawing) if text.endswith("baker")]
            assert names[0] == name, (drawing, i)


def test_a_name_that_is_too_long_for_its_room_is_shortened(show) -> None:
    long = "the-front-desk.of-the-largest-hospital" + "-in-the-country-where-everybody-goes" * 3
    nurses = [f"nurse {i}" for i in range(8)]
    visits = [
        Visit(long, 5, None, 9, "finished", on_calls=2),
        *(Visit(nurse, 6, None, 8, "finished") for nurse in nurses),
    ]
    view = drawings(show(Recording(visits, [Call(long, nurse, 6, 2) for nurse in nurses], 0, 60)))
    for drawing in DRAWINGS:
        texts = [text for text, _ in written(view, drawing)]
        assert not [text for text in texts if text.endswith("off")], drawing
        assert set(nurses) <= set(texts), drawing
        short = [text for text in texts if text.startswith("the-front")]
        assert short and all(text[-1] == "…" and long.startswith(text[:-1]) for text in short), drawing
        if drawing in ("flow", "matrix"):
            boxes = view.evaluate(
                """() => {
                  const g = canvas.getContext("2d"), found = [];
                  g.fillText = (text, x, y) => {
                    const wide = g.measureText(text).width;
                    if (g.textAlign === "left") found.push([x, x + wide, y]);
                    if (g.textAlign === "right") found.push([x - wide, x, y]);
                  };
                  draw(chosen());
                  delete g.fillText;
                  return found.filter(([left]) => left > 0);
                }"""
            )
            for left, right, y in boxes:
                beside = [box for box in boxes if box[2] == y and box[0] < right and left < box[1]]
                assert len(beside) == 1, (drawing, "a name lies over a number")


def test_names_in_a_circle_never_lie_over_each_other(show) -> None:
    names = [f"place {i}" for i in range(40)]
    visits = [Visit(name, 0, None, 50 - i, "finished", on_calls=0) for i, name in enumerate(names)]
    view = drawings(show(Recording(visits, [], 0, 60)))
    for drawing in ROUND:
        shown = [i for _, i in written(view, drawing)]
        assert 10 < len(shown) < 40
        spots = seen(view, drawing).spots
        rings = [spots[names[i]][0].near for i in shown]
        assert all(a - b > 9 for a, b in pairwise(rings)), drawing


def test_a_line_between_places_is_thicker_when_more_is_asked(show) -> None:
    view = drawings(show(orders(*[4] * 10, 0, 1, 4, 8)))
    for drawing in ("flow", "matrix"):
        pick(view, drawing)
        thick = []
        for i in range(10, 14):
            choose(view, i)
            thick.append(
                view.evaluate(
                    """() => {  // the light across the line, just behind the room of the place that asks
                      const { middle } = plan.tracks[0], y = Math.round(middle) - 20;
                      let x = 0;
                      while (find(x, middle)?.place !== 0 || find(x, middle).slice === null) x++;
                      while (find(x, middle)?.place === 0) x++;
                      const { data } = canvas.getContext("2d").getImageData(x + 6, y, 1, 40);
                      const red = hex => parseInt(hex.slice(1, 3), 16);
                      const [line, patch] = [red(colours.cable), red(colours.patch)];
                      let light = 0;
                      for (let at = 0; at < data.length; at += 4)
                        light += (data[at] - patch) / (line - patch);
                      return light;
                    }"""
                )
            )
        assert thick == pytest.approx([0.4, 0.8 + 2.4 / 8**0.5, 0.8 + 2.4 / 2**0.5, 3.2], abs=0.25), drawing
    for drawing in ("circle", "unrolled"):
        ink = []
        for i in range(10, 14):
            choose(view, i)
            ink.append(len(coloured(view, drawing, "dim")))
        assert ink == sorted(ink) and ink[1] < ink[2] < ink[3], (drawing, ink)


def test_the_rows_of_the_matrix_stay_low_when_there_is_room(show) -> None:
    view = drawings(show(meals(*[NORMAL] * 10)))
    view.set_viewport_size({"width": 1400, "height": 1200})
    pick(view, "matrix")
    middles = view.evaluate("plan.tracks.map(track => track.middle)")
    assert [low - high for high, low in pairwise(middles)] == [40, 40]


def test_a_dot_in_the_matrix_has_room_for_the_calls(show) -> None:
    view = drawings(show(orders(*[4] * 10, 1, 15, 30, 60)))
    wide = []
    for i in range(10, 14):
        choose(view, i)
        wide.append(seen(view, "matrix").now["kitchen"][1])
    assert wide == pytest.approx([4, 9, 11, 14], abs=1), "well within its row of 40 pixels"
    drawings(show(errands(*[(16, 1, 4)] * 9, (3, 3, 3))))
    pick(view, "matrix")
    one, four, all_of_them = view.evaluate(
        """() => {
          const g = canvas.getContext("2d"), radius = {}, arc = g.arc;
          g.arc = (x, y, r, ...rest) => {
            const calls = links[find(x, y).link].calls[5];
            radius[calls] = Math.max(radius[calls] ?? 0, r);
            arc.call(g, x, y, r, ...rest);
          };
          draw(5);
          delete g.arc;
          return [radius[1], radius[4], radius[16]];
        }"""
    )
    assert one < four and all_of_them - four == pytest.approx(2 * (four - one)), "one scale for all dots"


def test_each_line_joins_a_caller_and_whom_it_calls_and_is_as_thick_as_there_are_calls(show) -> None:
    view = drawings(show(errands(*[(16, 1, 4)] * 9, (3, 3, 3))))
    choose(view, 5)
    expected = [("bar", "store", 4), ("front", "bar", 16), ("front", "store", 1)]
    assert (
        sorted(map(tuple, view.evaluate("facts.links.map(at => [at.from, at.to, at.calls[5]])"))) == expected
    )
    for drawing in ("flow", "matrix", "circle", "unrolled"):
        pick(view, drawing)
        lines = view.evaluate(
            """() => {
              const g = canvas.getContext("2d"), found = [], real = {};
              let ends = [];
              const curves = ["quadraticCurveTo", "bezierCurveTo"];
              for (const kind of ["beginPath", "moveTo", "lineTo", ...curves, "stroke"]) {
                real[kind] = g[kind];
                g[kind] = (...at) => {
                  if (kind === "beginPath") ends = [];
                  else if (kind !== "stroke") ends.push(at.slice(-2));
                  else if (g.strokeStyle !== colours.text) found.push([ends[0], ends.at(-1), g.lineWidth]);
                  real[kind].apply(g, at);
                };
              }
              draw(5);
              for (const kind in real) delete g[kind];
              const beside = ([x, y]) => [[0, 0], [-3, 0], [3, 0], [0, 3]]
                .map(([right, down]) => find(x + right, y + down)).find(at => at && at.link === undefined);
              return found.map(([from, to, wide]) =>
                [...[from, to].map(at => facts.places[beside(at)?.place]?.name), wide]);
            }"""
        )
        assert sorted(lines) == [
            [caller, place, pytest.approx(0.8 + 2.4 * (calls / 16) ** 0.5)]
            for caller, place, calls in expected
        ], drawing


def test_only_links_that_were_used_in_the_chosen_slice_have_a_line_beside_the_needle(show) -> None:
    view = drawings(show(orders(4, 0, 4)))
    pick(view, "unrolled")
    for i, lines in ((0, 1), (1, 0), (2, 1)):
        drawn = view.evaluate(
            """i => {
              const g = document.getElementById("drawing").getContext("2d");
              let lines = 0;
              g.stroke = () => lines++;
              draw(i);
              delete g.stroke;
              return lines;
            }""",
            i,
        )
        assert drawn == lines, i


def test_the_calls_of_the_chosen_slice_bend_to_the_side_where_there_is_room(show) -> None:
    view = drawings(show(orders(*[4] * 200)))
    for i, side in ((0, 1), (100, 1), (199, -1)):
        choose(view, i)
        needle = {x for x, y in coloured(view, "unrolled", "text") if y < 10}
        assert len(needle) == 1
        beside = [x - max(needle) for x, _ in coloured(view, "unrolled", "dim") if abs(x - max(needle)) < 40]
        assert min(x * side for x in beside) >= -1 and max(x * side for x in beside) > 20, i


def test_the_quiet_circle_shows_only_the_calls_to_the_places_it_opens(show) -> None:
    view = drawings(show(meals(*[NORMAL] * 10, (1, 2, 13), NORMAL)))
    lines = {}
    for i in (9, 10, 11):
        choose(view, i)
        lines[i] = len(coloured(view, "quiet", "dim"))
    assert lines[10] > lines[9] + 20
    assert lines[11] == pytest.approx(lines[9], abs=15), "only the names"


def test_the_waterfall_marks_the_longest_self_time_in_the_last_tenth_of_the_recording(show) -> None:
    view = drawings(show(meals(*[(1, 2, baker) for baker in [4] * 16 + [8, 2, 1, 1]])))
    pick(view, "waterfall")
    top, bottom = view.evaluate(
        "[plan.tracks[1], plan.tracks[2]].map(track => track.middle + track.height / 2)"
    )

    marks = []
    for i in (15, 16, 17, 18, 19):
        choose(view, i)
        marks.append(max(x for x, y in coloured(view, "waterfall", "text") if top < y < bottom))
    half, full = marks[:2]
    none = 2 * half - full
    assert marks == pytest.approx([none + most / 8 * (full - none) for most in (4, 8, 8, 2, 1)], abs=2)
    assert full - none > 100


def test_the_waterfall_marks_nothing_when_no_work_was_finished_in_the_last_tenth(show) -> None:
    view = drawings(show(meals(*[NORMAL] * 10, None, None, *[NORMAL] * 3)))  # a tenth is two slices
    marked = {}
    for i in (10, 11, 12):
        choose(view, i)
        marked[i] = any(x > view.evaluate("plan.end") + 5 for x, _ in coloured(view, "waterfall", "text"))
    assert marked == {10: True, 11: False, 12: True}


def test_the_waterfall_marks_nothing_when_a_self_time_in_the_last_tenth_is_unknown(
    show, tmp_path: Path
) -> None:
    recording = meals(*[NORMAL] * 20)  # a tenth is two slices
    places = recording.places(60)
    places["cook"][15].time_calls = None
    write(places, recording.links(60), tmp_path / "once")
    view = drawings(show(tmp_path / "once"))
    pick(view, "waterfall")
    top, bottom = view.evaluate(
        "[-1, 1].map(side => plan.tracks[1].middle + side * plan.tracks[1].height / 2)"
    )
    marked = {}
    for i in (14, 15, 16, 17):
        choose(view, i)
        marks = [x for x, y in coloured(view, "waterfall", "text") if top < y < bottom]
        marked[i] = max(marks) > view.evaluate("plan.end") + 5
    assert marked == {14: True, 15: False, 16: False, 17: True}


def test_a_slice_in_which_no_work_was_finished_is_empty(show) -> None:
    row = [0] * 10 + ["empty"] * 2 + [0] * 3
    view = drawings(show(meals(*[NORMAL] * 10, None, None, *[NORMAL] * 3)))
    for drawing, shown in every_drawing(view):
        assert (drawing, shown.looks) == (drawing, dict.fromkeys(("waiter", "cook", "baker"), row))
    choose(view, 10)
    for drawing in ("flow", "waterfall"):
        assert all(steps == set() for steps, _ in seen(view, drawing).now.values()), drawing
    assert view.evaluate(
        """() => {
          const at = [plan.end + 12, plan.tracks[1].middle, 1, 1];
          const [red] = canvas.getContext("2d").getImageData(...at).data;
          return red === parseInt(colours.patch.slice(1, 3), 16);
        }"""
    ), "not even a thin bar"


def test_a_place_that_gets_no_calls_keeps_its_colour(show, tmp_path: Path) -> None:
    """The store is never asked anything, and the kitchen not in every slice."""
    recording = orders(*[2] * 10, 0, 0)
    walk_in = [Visit("front", t, None, t + 1, "finished", on_calls=0) for t in (605, 665)]
    recording = Recording([*recording.visits, *walk_in], recording.calls, 0, 720)
    places = recording.places(60) | {"store": [Slice(60.0 * i, 60) for i in range(12)]}
    write(places, recording.links(60), tmp_path / "store")
    view = drawings(show(tmp_path / "store"))
    for drawing, shown in every_drawing(view):
        assert shown.looks == {name: [0] * 12 for name in ("front", "kitchen", "store")}, drawing
    for i, steps in ((9, {0}), (10, set())):
        choose(view, i)
        assert seen(view, "matrix").now["kitchen"][0] == steps, "a dot has a colour if there were calls"


def test_a_place_keeps_its_course_when_nothing_says_how_many_calls_it_got(show, tmp_path: Path) -> None:
    view = drawings(show(without_calls(tmp_path)))
    assert view.evaluate("facts.places.map(place => place.calls[0])") == [1, None, None]
    for drawing, shown in every_drawing(view):
        baker = shown.spots["baker"]
        assert (drawing, shown.looks["baker"]) == (drawing, [0] * 10 + [10])
        if drawing in ("circle", "unrolled"):
            assert baker[0].size < baker[-1].size / 5 and baker[-1].size > 10
    assert seen(view, "matrix").now["baker"][0] == {10}


def test_the_drawings_follow_the_width_of_the_window(show, clinic_tables: Path) -> None:
    view = show(clinic_tables)
    expected = picture(view)
    drawings(view)
    for width in (360, 1200):
        view.set_viewport_size({"width": width, "height": 800})
        view.wait_for_function("size.startsWith(room.clientWidth)")
        assert view.evaluate("canvas.getContext('2d').getImageData(2, 2, 1, 1).data[3]") == 255, (
            "it is drawn anew"
        )
        pick(view, "waterfall")
        view.wait_for_function("canvas.clientWidth === room.clientWidth")
        assert view.evaluate("document.documentElement.scrollWidth") <= width
        assert view.evaluate("canvas.style.touchAction") == "pan-y", "a finger can still scroll the page"
        swatches = [swatch.bounding_box() for swatch in view.locator("#scale .step").all()]
        assert len(swatches) == 11 and all(
            box and box["width"] > 5 and box["height"] >= 10 for box in swatches
        )
        for drawing, shown in every_drawing(view):
            assert (width, drawing, shown.looks) == (width, drawing, expected)
            if drawing not in ("flow", "matrix"):
                assert view.evaluate("room.scrollWidth <= room.clientWidth"), drawing


def test_every_number_in_the_table_is_in_sight_when_a_name_is_long(show) -> None:
    long = "payment-service.shop.svc.cluster.local"
    view = drawings(show(Recording([Visit(long, 0, None, 9.999, "finished", on_calls=0)], [], 0, 60)))
    for width in (1280, 390):
        view.set_viewport_size({"width": width, "height": 800})
        wide, seen_wide = view.evaluate(
            "(({ scrollWidth, clientWidth }) => [scrollWidth, clientWidth])(document.querySelector('.table'))"
        )
        assert wide <= seen_wide, width
        numbers = view.locator("#places tbody td:not(:first-child)")
        heights = numbers.evaluate_all(
            """cells => cells.map(cell => {
              const text = document.createRange();
              text.selectNodeContents(cell);
              return text.getBoundingClientRect().height;
            })"""
        )
        assert len(heights) == 3 and max(heights) < 20, "each is on one line"


@pytest.mark.parametrize("ratio", [1.25, 1.5, 2.2])
def test_slices_in_a_row_have_no_seam_between_them_on_any_screen(show, ratio: float) -> None:
    view = show(meals(*[NORMAL] * 200))
    view.add_init_script(f"Object.defineProperty(window, 'devicePixelRatio', {{ value: {ratio} }})")
    drawings(view)
    pick(view, "waterfall")
    assert view.evaluate("canvas.width / canvas.clientWidth") == pytest.approx(ratio, abs=0.01)
    thinnest = view.evaluate(
        """ratio => {
          const { middle, long, time } = plan.tracks[1], left = -time(0) * long;
          const { data } = course.getContext("2d")
            .getImageData(Math.ceil(left * ratio) + 1, middle * ratio, Math.floor(long * ratio) - 3, 1);
          return Math.min(...data.filter((_, at) => at % 4 === 3));
        }""",
        ratio,
    )
    assert thinnest > 250
    assert seen(view, "waterfall").looks["cook"] == [0] * 200, "and everything is where it should be"


def test_each_pixel_on_the_screen_has_the_colour_that_it_was_painted_in(show) -> None:
    names = [f"{word}-service-of-the-shop" for word in ("front", "cart", "stock", "mail", "bank", "search")]
    visits = [Visit(names[0], 60 * i, None, 60 * i + 6, "finished", on_calls=5) for i in range(40)]
    visits += [
        Visit(n, 60 * i, None, 60 * i + 1, "finished", on_calls=0) for n in names[1:] for i in range(40)
    ]
    calls = [Call(names[0], name, 60 * i, 1) for name in names[1:] for i in range(40)]
    view = drawings(show(Recording(visits, calls, 0, 2400)))
    view.set_viewport_size({"width": 390, "height": 800})
    view.wait_for_function("size.startsWith(room.clientWidth) && room.clientWidth < 390")
    choose(view, 39)
    sizes = []
    for drawing in DRAWINGS:
        pick(view, drawing)
        width, painted, same = view.evaluate(
            """() => {
              const read = ({ width, height }, g) => g.getImageData(0, 0, width, height).data;
              const { over } = plan;
              plan.over = () => {};
              draw(last);
              plan.over = over;
              const [before, after] = [course, canvas].map(at => read(at, at.getContext("2d")));
              let painted = 0, same = 0;
              for (let at = 0; at < before.length; at += 4) {
                if (before[at + 3] < 255) continue;
                painted++;
                same += [0, 1, 2].every(k => Math.abs(before[at + k] - after[at + k]) < 3);
              }
              return [plan.width, painted, same];
            }"""
        )
        sizes.append(width)
        assert painted > 500 and same > 0.99 * painted, (drawing, same / painted)
    assert any(width % 1 for width in sizes), "the names make one of them a broken number of pixels wide"


@pytest.mark.parametrize("ratio", [1, 2])
def test_the_hatching_is_as_wide_on_a_sharp_screen(show, ratio: int) -> None:
    view = show(without(meals(*[NORMAL] * 10), "waiter"))
    view.add_init_script(f"Object.defineProperty(window, 'devicePixelRatio', {{ value: {ratio} }})")
    drawings(view)
    pick(view, "waterfall")
    lines = view.evaluate(
        """ratio => {
          const { middle, long, time } = plan.tracks[1], left = -time(0) * long;
          const { data } = course.getContext("2d")
            .getImageData((left + 10) * ratio, middle * ratio, 240 * ratio, 1);
          const dark = [...data].filter((_, at) => at % 4 === 3).map(part => part > 127);
          return dark.filter((yes, k) => yes && !dark[k - 1]).length;
        }""",
        ratio,
    )
    assert lines == pytest.approx(240 / 6, abs=1)


def test_the_lines_of_the_calls_stay_in_the_drawing_on_a_phone(show, incident_tables: Path) -> None:
    view = drawings(show(incident_tables))
    view.set_viewport_size({"width": 390, "height": 800})
    pick(view, "unrolled")
    view.wait_for_function("canvas.clientWidth === room.clientWidth")
    for i in (0, 20, 100, 115, 116, 143):
        choose(view, i)
        across = {x for x, _ in coloured(view, "unrolled", "dim")}
        assert max(across) < view.evaluate("canvas.width") - 1, i


def test_a_thin_line_is_as_bright_with_many_slices_as_with_few(show) -> None:
    bright = []
    for minutes in (20, 1500):
        view = drawings(show(meals(*[NORMAL] * minutes)))
        pick(view, "quiet")
        bright.append(
            view.evaluate(
                """() => {
                  const track = plan.tracks[1], g = course.getContext("2d");
                  const size = sizeOf(courses[1].course[0]);
                  const high = 0.08 * track.height + 1 + size * Math.min(9, 0.4 * track.height);
                  const seen = Array.from({ length: 1000 }, (_, k) => {
                    const [x, y] = track.at((k + 0.5) / 1000, high).map(Math.floor);
                    const { data } = g.getImageData(x - 1, y - 1, 3, 3);  // the line is 2 pixels wide
                    return data.filter((_, at) => at % 4 === 3).reduce((sum, part) => sum + part / 255, 0);
                  });
                  return seen.reduce((sum, part) => sum + part, 0) / seen.length;
                }"""
            )
        )
    assert bright[1] > 0.93 * bright[0]


def test_a_window_without_any_room_does_no_harm(show, clinic_tables: Path) -> None:
    view = drawings(show(clinic_tables))
    for drawing in DRAWINGS:
        pick(view, drawing)
        view.set_viewport_size({"width": 1, "height": 1})
        view.wait_for_function("room.clientWidth === 0 && size.startsWith('0 ')")
        view.set_viewport_size({"width": 1200, "height": 900})
        view.wait_for_function("room.clientWidth > 700 && size.startsWith(room.clientWidth)")


def test_on_a_large_screen_the_whole_page_can_be_seen_at_once(show, clinic_tables: Path) -> None:
    view = drawings(show(clinic_tables))
    for height in (860, 1200):
        view.set_viewport_size({"width": 1400, "height": height})
        view.wait_for_function("canvas.clientHeight === room.clientHeight")
        for drawing in DRAWINGS:
            pick(view, drawing)
            assert view.evaluate("document.documentElement.scrollHeight") <= height, drawing
            assert view.evaluate("room.clientHeight") > height - 330, drawing


# The words and numbers


def numbers(view: Page) -> dict[str, tuple[str, ...]]:
    """The calls, the part of the time and the usual part of each place, from the table of either page."""
    base = view.locator("#picture").count()
    found = view.evaluate(
        """base => facts.places.map(({ name }) => {
          const cells = (table, columns) => {
            const rows = [...document.querySelectorAll(`#${table} [data-place]`)];
            const row = rows.find(row => row.dataset.place === name);
            return columns.map(column => row.children[column].textContent);
          };
          return [...cells("places", [0, 1]), ...(base ? cells("picture", [2, 3]) : cells("places", [2, 3]))];
        })""",
        bool(base),
    )
    return {name: tuple(rest) for name, *rest in found}


def test_the_numbers_and_the_sentence_are_those_of_the_base_page(show) -> None:
    view = show(meals(*[NORMAL] * 10, (1, 2, 13), None))
    expected = {}
    for i in (3, 10, 11):
        choose(view, i)
        expected[i] = numbers(view), view.locator("#finding").inner_text(), view.locator("#now").inner_text()
    assert list(expected[10][0]) == ["waiter", "cook", "▲ baker"]
    assert expected[10][0]["▲ baker"] == ("1", "13 s", "1,000 ms") and "▲ baker" not in expected[3][0]
    assert expected[11][0]["cook"] == ("0", "–", "2,000 ms")
    drawings(view)
    for i, shown in expected.items():
        choose(view, i)
        assert (
            numbers(view),
            view.locator("#finding").inner_text(),
            view.locator("#now").inner_text(),
        ) == shown


def test_a_number_that_the_recording_does_not_give_is_unknown_on_both_pages(show, tmp_path: Path) -> None:
    view = show(without_calls(tmp_path))
    choose(view, 5)
    expected = numbers(view)
    assert expected["baker"] == ("unknown", "1,000 ms", "1,000 ms")
    styles = """() => [...document.querySelectorAll("#places tbody tr:last-child td")]
      .filter(cell => cell.textContent === "unknown")
      .map(cell => [getComputedStyle(cell).color, getComputedStyle(cell.previousSibling).color])"""
    assert all(unknown != name for unknown, name in view.evaluate(styles)[:1])
    choose(drawings(view), 5)
    assert numbers(view) == expected
    assert all(unknown != name for unknown, name in view.evaluate(styles)[:1])
    for drawing in ("flow", "matrix"):
        assert [text for text, _ in written(view, drawing)].count("unknown") == 2, drawing
    view.mouse.move(*spot_in(view, 2, 5))
    assert "unknown calls" in view.locator("#tip").inner_text()


def test_flow_and_matrix_say_how_many_calls_there_were(show) -> None:
    view = drawings(show(errands(*[(16, 1, 4)] * 9, (9, 2, 7), (3, 3, 3))))
    for i, on_lines, at_places in (
        (5, ["1", "4", "16"], ["1", "16", "5"]),
        (9, ["2", "7", "9"], ["1", "9", "9"]),
    ):
        choose(view, i)
        texts = [text for text, _ in written(view, "flow") if text.isdigit()]
        assert sorted(texts, key=int) == on_lines
        assert [text for text, _ in written(view, "matrix") if text.isdigit()] == at_places


def test_the_number_on_a_line_is_that_of_the_line(show) -> None:
    view = drawings(show(errands(*[(16, 1, 4)] * 9, (3, 3, 3))))
    choose(view, 5)
    pick(view, "flow")
    found = view.evaluate(
        """() => {
          const g = canvas.getContext("2d"), tags = [], on = [], { stroke } = g;
          g.fillText = (text, x, y) => { if (g.textAlign === "center") tags.push([text, x, y - 4]); };
          draw(5);
          delete g.fillText;
          g.stroke = () => {
            on.push(tags.filter(([, x, y]) => g.isPointInStroke(x, y)).map(([text]) => text));
            stroke.call(g);
          };
          draw(5);
          delete g.stroke;
          return [on, links.map(link => [String(link.calls[5])])];
        }"""
    )
    assert found[0] == found[1]


def test_flow_gives_the_self_time_in_the_chosen_slice(show) -> None:
    view = drawings(show(meals(*[NORMAL] * 5, (1, 2, 13), NORMAL)))
    choose(view, 5)
    assert sorted(text for text, _ in written(view, "flow") if text.endswith("s")) == [
        "1,000 ms",
        "13 s",
        "2,000 ms",
    ]


def test_the_number_on_a_line_never_lies_over_a_box_or_another_number(show, incident_tables: Path) -> None:
    numbers_on_lines(drawings(show(incident_tables)), everywhere=True)


def test_where_there_is_no_room_for_a_number_on_a_line_it_is_left_out(show) -> None:
    chefs, dishes = [f"chef {i}" for i in range(14)], [f"dish {i}" for i in range(14)]
    visits = [Visit(chef, 1, None, 9, "finished", on_calls=14) for chef in chefs]
    visits += [Visit(dish, 2, None, 3, "finished", on_calls=0) for dish in dishes for _ in chefs]
    calls = [Call(chef, dish, 2, 1) for chef in chefs for dish in dishes]
    view = drawings(show(Recording(visits, calls, 0, 60)))
    view.set_viewport_size({"width": 390, "height": 800})
    shown = numbers_on_lines(view, everywhere=False)
    assert 20 < shown < 14 * 14


def numbers_on_lines(view: Page, *, everywhere: bool) -> int:
    """How many lines in Flow have a number. None lies over a box or another number."""
    pick(view, "flow")
    tags, covered = view.evaluate(
        """() => {
          const g = canvas.getContext("2d"), tags = [];
          g.fillText = (text, x, y) => {
            const wide = g.measureText(text).width;
            if (g.textAlign === "center") tags.push([x - wide / 2, y - 9, wide, 11]);
          };
          draw(chosen());
          delete g.fillText;
          const corners = ([x, y, wide, high]) =>
            [[x, y], [x + wide, y], [x, y + high], [x + wide, y + high]];
          return [tags, tags.map(tag => corners(tag).some(at => find(...at)))];
        }"""
    )
    assert not any(covered)
    assert (len(tags) == view.evaluate("facts.links.length")) == everywhere
    for i, (x, y, wide, high) in enumerate(tags):
        for left, top, w, h in tags[:i]:
            assert x > left + w or left > x + wide or y > top + h or top > y + high
    return len(tags)


# Time


def along_the_strip(view: Page, share: float) -> tuple[float, float]:
    """The point on the page that is this far along the recording in the strip."""
    return tuple(
        view.evaluate(
            """share => {
              const box = strip.getBoundingClientRect();
              return [box.left + PAD + share * (box.width - PAD), box.top + 30];
            }""",
            share,
        )
    )


def test_the_strip_below_the_drawing_is_a_slider(show) -> None:
    for slices in (3, 20):
        view = drawings(show(meals(*[NORMAL] * slices)))
        for i in (0, slices // 3, slices - 1):
            for part in (0.1, 0.9):
                view.mouse.click(*along_the_strip(view, (i + part) / slices))
                assert chosen(view) == i, (slices, part)
    view.mouse.move(*along_the_strip(view, 0.5))
    view.mouse.down()
    view.mouse.move(*along_the_strip(view, 0.26))
    assert chosen(view) == 5
    assert view.locator("#now").inner_text() == "00:05:00"
    view.mouse.up()
    view.keyboard.press("ArrowRight")
    assert chosen(view) == 6
    assert view.evaluate("strip.getBoundingClientRect().top >= canvas.getBoundingClientRect().bottom")


def test_the_strip_shows_when_work_took_longer_and_how_much_came_in(show) -> None:
    minutes = [NORMAL] * 14 + [None] * 2 + [NORMAL] * 4
    minutes[8:10] = [(1, 2, 13)] * 2
    minutes[12] = (1, 2, 5)
    view = drawings(show(meals(*minutes)))
    choose(view, 0)
    took, came = view.evaluate(
        """() => {
          const g = strip.getContext("2d"), long = strip.width - PAD;
          const at = (i, y) => {
            const x = PAD + (i + 0.5) / SLICES * long + 6;  // beside the line at the chosen slice
            return [...g.getImageData(x, y, 1, 1).data].slice(0, 3).join(", ");
          };
          const patch = at(14, 20);
          const height = (i, from, to) => {
            let count = 0;
            for (let y = from; y < to; y++) count += at(i, y) !== patch;
            return count;
          };
          const came = TOOK + 6;
          return [
            facts.starts.map((_, i) => [scale.indexOf(`rgb(${at(i, TOOK - 6)})`), height(i, 0, TOOK)]),
            facts.starts.map((_, i) => height(i, came, came + CAME)),
          ];
        }"""
    )
    assert [step for step, _ in took] == [0] * 8 + [10] * 2 + [0] * 2 + [3, 0] + [-1] * 2 + [0] * 4
    assert took[8][1] == pytest.approx(4 * took[0][1], abs=4), "16 seconds against 4"
    assert [height > 0 for height in came] == [i not in (14, 15) for i in range(20)]
    view = drawings(show(orders(4, 8, 2)))
    highs = view.evaluate(
        """() => {
          const g = strip.getContext("2d"), long = strip.width - PAD;
          const bar = parseInt(colours.cable.slice(1, 3), 16);
          return facts.starts.map((_, i) => {
            const { data } = g.getImageData(PAD + (i + 0.2) / SLICES * long, TOOK + 6, 1, CAME);
            return data.filter((part, at) => at % 4 === 0 && part === bar).length;
          });
        }"""
    )
    assert highs == pytest.approx([highs[1] / 2, highs[1], highs[1] / 4], abs=1) and highs[1] > 20


def test_the_strip_says_what_time_it_is(show) -> None:
    def ticks(minutes: int) -> list[tuple[str, float]]:
        view = drawings(show(meals(*[NORMAL] * minutes)))
        return view.evaluate(
            """() => {
              const g = strip.getContext("2d"), found = [];
              g.fillText = (text, x) => {
                if (g.textAlign === "center") found.push([text, (x - PAD) / (strip.clientWidth - PAD)]);
              };
              drawStrip(chosen());
              delete g.fillText;
              return found;
            }"""
        )

    for minutes in (2, 45, 600):
        shown = ticks(minutes)
        assert 2 < len(shown) < 16, minutes
        for text, share in shown:
            hours, minute, *seconds = map(int, text.split(":"))
            assert (hours * 60 + minute + sum(seconds) / 60) / minutes == pytest.approx(share), text
    two_days = [text for text, _ in ticks(2 * 1440)]
    assert "2 Jan" in two_days and "12:00" in two_days and "00:00" not in two_days
    assert [text for text, _ in ticks(6 * 1440)] == [f"{day} Jan" for day in range(2, 7)]


def test_the_play_button_runs_through_the_recording_and_stops_at_the_end(show) -> None:
    view = show(meals(*[NORMAL] * 5, (1, 2, 13), *[NORMAL] * 4))
    view.clock.install(time=NOW)
    drawings(view)
    view.clock.pause_at(NOW + timedelta(minutes=1))
    button = view.locator("#play")
    choose(view, 5)
    view.clock.run_for(2000)
    assert chosen(view) == 5, "nothing moves before the reader asks for it"
    button.click()
    assert button.inner_text() == "Pause"
    assert view.locator("#finding").get_attribute("aria-live") == "off", "it would never stop talking"
    view.clock.run_for(1000)
    assert chosen(view) == 7
    button.click()
    assert view.locator("#finding").get_attribute("aria-live") == "polite"
    view.clock.run_for(2000)
    assert (chosen(view), button.inner_text()) == (7, "Play")
    button.click()
    view.clock.run_for(5000)
    assert (chosen(view), button.inner_text()) == (9, "Play")
    button.click()
    assert chosen(view) == 0, "from the end it starts over"


def spot_in(view: Page, place: int, i: int) -> tuple[float, float]:
    """A point on the page that belongs to this place and slice of the drawing."""
    return tuple(
        view.evaluate(
            """([place, slice]) => {
              const box = canvas.getBoundingClientRect(), found = [];
              for (let y = 0; y < box.height; y += 2) for (let x = 0; x < box.width; x += 2) {
                const at = find(x, y);
                if (at?.place === place && at.slice === slice) found.push([box.left + x, box.top + y]);
              }
              return found[Math.floor(found.length / 2)];
            }""",
            [place, i],
        )
    )


def test_the_whole_page_follows_however_a_slice_is_chosen(show) -> None:
    view = show(meals(*[NORMAL] * 5, (1, 2, 13), NORMAL, (1, 2, 7), *[NORMAL] * 2))
    view.clock.install(time=NOW)
    drawings(view)
    view.clock.pause_at(NOW + timedelta(minutes=1))
    choose(view, 5)
    expected = everything(view)
    choose(view, 4)
    assert everything(view) != expected
    view.mouse.click(*spot_in(view, 1, 5))
    view.mouse.move(3, 3)
    assert everything(view) == expected, "a click"
    choose(view, 4)
    view.locator("#play").click()
    view.clock.run_for(600)
    view.locator("#play").click()
    assert everything(view) == expected, "the play button"


def test_a_click_in_a_drawing_chooses_the_slice_and_a_drag_goes_on_outside_the_place(show) -> None:
    view = drawings(show(meals(*[NORMAL] * 10)))
    for drawing in DRAWINGS:
        pick(view, drawing)
        view.mouse.click(*spot_in(view, 1, 3))
        assert chosen(view) == 3, drawing
        x, y = spot_in(view, 1, 6)
        view.mouse.move(*spot_in(view, 1, 3))
        view.mouse.down()
        view.mouse.move(x, y)
        assert chosen(view) == 6, drawing
        view.mouse.move(3, 3 if drawing in ROUND else y)
        assert chosen(view) == (9 if drawing in ROUND else 0), drawing
        view.mouse.up()
        view.mouse.move(x, y)
        assert chosen(view) == (9 if drawing in ROUND else 0), f"{drawing}: the drag is over"
        if drawing not in ROUND:
            view.mouse.down()
            view.mouse.move(1198, y)
            assert chosen(view) == 9, f"{drawing}: past the right end"
            view.evaluate("canvas.dispatchEvent(new PointerEvent('pointercancel'))")
            view.mouse.move(x, y)
            assert chosen(view) == 9, f"{drawing}: the browser scrolls instead"
            view.mouse.up()


def test_a_drag_into_the_gap_of_a_circle_stops_at_the_nearest_end(show) -> None:
    view = drawings(show(meals(*[NORMAL] * 10)))
    pick(view, "circle")
    box = view.locator("#drawing").bounding_box()
    assert box
    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    view.mouse.move(*spot_in(view, 0, 5))
    view.mouse.down()
    view.mouse.move(x - 20, y - 200)
    assert chosen(view) == 0
    view.mouse.move(x - 200, y - 20)
    assert chosen(view) == 9


def test_a_click_beside_the_courses_changes_nothing(show) -> None:
    view = drawings(show(meals(*[NORMAL] * 10)))
    choose(view, 4)
    for drawing in DRAWINGS:
        pick(view, drawing)
        box = view.locator("#drawing").bounding_box()
        assert box
        corners = [(x, y) for x in (2, box["width"] - 3) for y in (2, box["height"] - 3)]
        name = view.evaluate(
            """() => {
              for (let y = 0; y < plan.height; y += 3) for (let x = 0; x < plan.width; x += 3) {
                const at = find(x, y);
                if (at && at.slice === null) return [x, y];
              }
              return null;
            }"""
        )
        assert name or drawing in ROUND, drawing
        for x, y in [*corners, *([name] if name else [])]:
            view.mouse.click(box["x"] + x, box["y"] + y)
            assert chosen(view) == 4, (drawing, x, y)


# Places


def test_pointing_at_a_place_gives_its_whole_name_and_its_numbers(show) -> None:
    long = "baker.of-the-largest-kitchen-in-the-country-where-everybody-goes"
    recording = meals(*[NORMAL] * 10, (1, 2, 13))
    visits = [
        replace(visit, place=long if visit.place == "baker" else visit.place) for visit in recording.visits
    ]
    calls = [
        replace(call, receiver=long if call.receiver == "baker" else call.receiver)
        for call in recording.calls
    ]
    view = drawings(show(Recording(visits, calls, 0, recording.end)))
    tip, linked = view.locator("#tip"), view.locator("#places .linked")
    for drawing in DRAWINGS:
        pick(view, drawing)
        view.mouse.move(*spot_in(view, 2, 10))
        assert tip.inner_text().split("\n") == [
            long,
            "00:10:00: 1 call. Self time: 13 s, baseline 1,000 ms.",
        ], drawing
        assert linked.count() == 1 and long in linked.inner_text(), drawing
        view.mouse.move(*spot_in(view, 2, 4))
        assert "00:04:00: 1 call. Self time: 1,000 ms," in tip.inner_text(), drawing
        view.mouse.move(3, 3)
        assert tip.is_hidden() and linked.count() == 0, drawing


def test_the_note_gives_the_calls_of_the_slice_that_it_names(show) -> None:
    view = drawings(show(orders(*[4] * 10, 7, 2)))
    pick(view, "matrix")
    choose(view, 10)
    tip = view.locator("#tip")
    view.mouse.move(*spot_in(view, 1, 3))
    assert "00:03:00: 4 calls." in tip.inner_text()
    for what, note in (
        ("at.link === 0", "00:10:00: 7 calls"),
        ("at.place === 1 && at.slice === null", "7 calls."),
    ):
        x, y = view.evaluate(
            f"""() => {{
              const box = canvas.getBoundingClientRect();
              for (let y = 0; y < box.height; y += 5) for (let x = 0; x < box.width; x += 5) {{
                const at = find(x, y);
                if (at && {what}) return [box.left + x, box.top + y];
              }}
            }}"""
        )
        view.mouse.move(x, y)
        assert note in tip.inner_text() and "00:10:00" in tip.inner_text(), what


def test_the_note_at_the_pointer_stays_on_the_screen(show) -> None:
    view = drawings(show(meals(*[NORMAL] * 10)))
    view.set_viewport_size({"width": 360, "height": 640})
    pick(view, "waterfall")
    view.locator("#drawing").scroll_into_view_if_needed()
    for i in (0, 9):
        view.mouse.move(*spot_in(view, 2, i))
        box = view.locator("#tip").bounding_box()
        assert box and box["x"] >= 0 and box["x"] + box["width"] <= 360
        assert box["y"] >= 0 and box["y"] + box["height"] <= 640
    _, y = spot_in(view, 2, 4)
    view.mouse.wheel(0, y - 630)
    view.wait_for_function("y => scrollY >= y", arg=view.evaluate("scrollY") or 0)
    x, y = spot_in(view, 2, 4)
    view.set_viewport_size({"width": 360, "height": round(y) + 6})
    x, y = spot_in(view, 2, 4)
    view.mouse.move(x, y)
    box = view.locator("#tip").bounding_box()
    assert box and box["y"] + box["height"] <= y, "above the pointer"


def test_pointing_at_a_crossing_in_the_matrix_says_who_asks_whom(show) -> None:
    view = drawings(show(orders(*[4] * 10, 7)))
    pick(view, "matrix")
    x, y = view.evaluate(
        """() => {
          const box = canvas.getBoundingClientRect();
          for (let y = 0; y < box.height; y += 5) for (let x = 0; x < box.width; x += 5)
            if (find(x, y)?.link === 0) return [box.left + x, box.top + y];
        }"""
    )
    view.mouse.move(x, y)
    assert view.locator("#tip").inner_text().split("\n") == ["front calls kitchen", "00:10:00: 7 calls"]
    assert "kitchen" in view.locator("#places .linked").inner_text()
    edges = view.evaluate(
        """() => plan.tracks.map(({ middle, height, time, long }) =>
          find(2 - time(0) * long, middle + height / 2 + 1)?.place)"""
    )
    assert edges == [0, 1], "all of the room of a place belongs to it"
    drawings(show(meals(*[NORMAL] * 10)))
    pick(view, "matrix")
    box = view.locator("#drawing").bounding_box()
    x, y = view.evaluate("[2, 0].map(k => plan.tracks[k]).map((track, i) => i ? track.middle : 0)")
    x = view.evaluate("(0.5 - plan.tracks[2].time(0)) * plan.tracks[2].long")
    assert box
    view.mouse.move(box["x"] + x, box["y"] + y)
    assert view.locator("#tip").is_hidden(), "the waiter never calls the baker"


# The colours, and the way to other pages


def test_every_colour_scheme_shows_the_same_slow_places(show) -> None:
    view = drawings(show(meals(*[NORMAL] * 8, *[(1, 2, 13)] * 2)))
    scheme, menu = view.locator("#scheme"), view.locator("#schemes")
    grounds = set()
    names = view.evaluate("Object.keys(SCHEMES)")
    assert len(names) == 6
    for name in names:
        scheme.click()
        menu.locator(f"[data-name={name}]").click()
        assert menu.is_hidden()
        assert menu.locator("[aria-pressed=true]").get_attribute("data-name") == name
        assert scheme.inner_text() == f"Colours: {view.evaluate('name => SCHEMES[name].title', name)}"
        ground, kind = view.evaluate(
            "[getComputedStyle(document.body).backgroundColor, getComputedStyle(document.body).colorScheme]"
        )
        grounds.add(ground)
        assert kind == ("light" if name == "paper" else "dark")
        if view.evaluate("layout") == "waterfall":  # the drawing on the screen has the new colours at once
            slow = view.evaluate(
                """() => {
                  const track = plan.tracks[2], x = (0.92 - track.time(0)) * track.long;
                  const { data } = canvas.getContext("2d").getImageData(x, track.middle, 1, 1);
                  return scale.indexOf(`rgb(${data[0]}, ${data[1]}, ${data[2]})`);
                }"""
            )
            assert slow == 10, name
        for drawing, shown in every_drawing(view):
            assert (name, drawing, shown.looks["baker"]) == (name, drawing, [0] * 8 + [10] * 2)
            assert (name, drawing, shown.looks["cook"]) == (name, drawing, [0] * 10)
    assert len(grounds) == 6


def test_the_menu_of_colours_closes_without_a_choice(show) -> None:
    view = drawings(show(meals(NORMAL)))
    scheme, menu = view.locator("#scheme"), view.locator("#schemes")
    for close in (
        scheme.click,
        lambda: view.keyboard.press("Escape"),
        lambda: view.mouse.click(300, 300),
    ):
        scheme.click()
        assert menu.is_visible() and scheme.get_attribute("aria-expanded") == "true"
        close()
        assert menu.is_hidden() and scheme.get_attribute("aria-expanded") == "false"


def test_the_link_between_the_pages_keeps_the_slice_the_drawing_and_the_colours(show) -> None:
    view = show(meals(*[NORMAL] * 10, (1, 2, 13)))
    beside = view.locator("#beside")
    choose(view, 4)
    beside.click()
    assert view.url.partition("#")[0].endswith("-drawings.html")
    assert (chosen(view), view.locator("#now").inner_text()) == (4, "00:04:00")
    pick(view, "circle")
    view.locator("#scheme").click()
    view.locator("#schemes [data-name=paper]").click()
    choose(view, 7)
    beside.click()
    assert view.locator("#picture").is_visible() and chosen(view) == 7
    choose(view, 0)
    beside.click()
    assert chosen(view) == 0
    assert view.locator("#layouts [aria-pressed=true]").inner_text() == "Circle"
    assert view.locator("#scheme").inner_text() == "Colours: Paper"


def uneven(folder: Path) -> Path:
    """Tables whose numbers, sentences and dates are short in one slice and long in another. They start on
    9 January, and from minute 15 on it is the 10th."""
    recording = meals(
        *[NORMAL] * 10, (1, 2, 40), None, (1, 2, 500), *[NORMAL] * 8, (30, 2, 30), NORMAL, NORMAL
    )
    places, links = recording.places(60), recording.links(60)
    for i in (12, 20):
        places["cook"][i].time_calls = None
    for rows in (*places.values(), *links.values()):
        for row in rows:
            row.start += 8 * 86400 + 23.75 * 3600
        for part in fields(rows[15]):  # three thousand times as many meals, which take as long as the others
            value = getattr(rows[15], part.name)
            if part.name not in ("start", "seconds") and value is not None:
                setattr(rows[15], part.name, 3000 * value)
    baker = "the-baker-next-door.shop.svc.cluster.local"  # too long for a phone
    places[baker] = places.pop("baker")
    links["cook", baker] = links.pop(("cook", "baker"))
    write(places, links, folder / "uneven")
    return folder / "uneven"


@pytest.mark.parametrize("width", [1200, 390])
@pytest.mark.parametrize("page", ["base page", "drawings"])
def test_nothing_moves_or_changes_its_size_while_the_slice_changes(
    show, tmp_path: Path, page: str, width: int
) -> None:
    view = show(uneven(tmp_path))
    if page == "drawings":
        drawings(view)
    view.set_viewport_size({"width": width, "height": 900})
    view.evaluate("document.querySelectorAll('details').forEach(details => { details.open = true; })")
    moved, texts = view.evaluate(
        """() => {
          const parts = document.querySelectorAll(
            "h2, .panel, th, svg, canvas, #slice, #now, .finding, #places tr, dl"
          );
          const start = part => part.outerHTML.slice(0, 60);
          const box = part => {
            const { x, y, width, height } = part.getBoundingClientRect();
            return [x, y + scrollY, width, height].map(Math.round).join(" ");
          };
          const seen = [...parts].map(part => [part, new Set()]), texts = new Set();
          for (let i = 0; i <= last; i++) {
            slider.value = i;
            move();
            for (const [part, boxes] of seen) boxes.add(box(part));
            texts.add(document.getElementById("finding").innerText);
          }
          return [
            seen.filter(([, boxes]) => boxes.size > 1).map(([part, boxes]) => [start(part), ...boxes]),
            [...texts],
          ];
        }"""
    )
    assert max(map(len, texts)) > 4 * min(map(len, texts)), "the sentences are short and long"
    assert moved == []
    assert view.locator(".finding").inner_text().strip() == view.locator("#finding").inner_text()
    for table in view.locator("table").all():
        kept, last_row = table.locator("tfoot"), table.locator("tbody tr").last
        assert kept.count() == 1 and kept.inner_text().strip() == ""
        box, above = kept.bounding_box(), last_row.bounding_box()
        assert box and above and box["height"] <= 1
    weights = view.evaluate(
        """() => {
          slider.value = 15;
          while (slider.value > 0 && !document.querySelector("#places tr.marked")) { slider.value--; move(); }
          return ["#places tr.marked", "#places tfoot"].map(row =>
            getComputedStyle(document.querySelector(`${row} td`)).fontWeight);
        }"""
    )
    assert weights[0] == weights[1] != "400"
    if page == "drawings":
        starts = view.evaluate(
            """() => facts.starts.map((_, i) => {
              go(i);
              return [...document.querySelectorAll("#places td span:last-child")]
                .map(name => Math.round(name.getClientRects()[0].left)).join(" ");
            })"""
        )
        assert len(set(starts)) == 1, "a name doesn't move when it gets a mark"


def test_the_time_is_as_wide_in_every_slice_of_a_recording_of_weeks(show, tmp_path: Path) -> None:
    day = 86400
    visits = [Visit("desk", at * day, None, at * day + 5, "finished", on_calls=0) for at in range(8, 32)]
    save(Recording(visits, [], 8 * day, 32 * day), day, tmp_path / "weeks")
    texts, wide = show(tmp_path / "weeks").evaluate(
        """() => {
          const now = document.getElementById("now"), texts = [], wide = new Set();
          for (let i = 0; i <= last; i++) {
            slider.value = i;
            move();
            texts.push(now.textContent.split(",")[0]);
            wide.add(now.getBoundingClientRect().width);
          }
          return [texts, [...wide]];
        }"""
    )
    assert (texts[0], texts[1], texts[-1]) == ("9 Jan", "10 Jan", "1 Feb"), "the longest are in between"
    assert len(wide) == 1


def test_an_address_that_asks_for_something_unknown_opens_the_page_as_usual(show) -> None:
    view = show(meals(*[NORMAL] * 10, (1, 2, 13)))
    view.goto(view.url.replace(".html", "-drawings.html#slice=soon&layout=constructor&colours=constructor"))
    assert chosen(view) == 10
    assert view.locator("#layouts [aria-pressed=true]").inner_text() == "Flow"
    assert view.locator("#scheme").inner_text() == "Colours: Graphite"


def test_there_is_a_button_for_each_recording_and_no_other(show, tmp_path: Path) -> None:
    view = show(meals(NORMAL))
    save(meals(*[NORMAL] * 5), 60, tmp_path / "calm")
    (tmp_path / "one.csv").write_text("name,tables,usual\nLab,calm,\n")
    every(tmp_path / "one.csv", tmp_path / "alone")
    for alone in ("page.html", "alone/lab.html"):
        view.goto((tmp_path / alone).as_uri())
        drawings(view)
        assert view.locator("#recordings").is_hidden(), "with one recording there is nothing to choose"

    save(meals(*[(1, 2, 13)] * 8), 60, tmp_path / "busy")
    (tmp_path / "list.csv").write_text('name,tables,usual\n"Lab, <calm>",calm,\nLab & busy,busy,calm\n')
    every(tmp_path / "list.csv", tmp_path / "pages")
    assert sorted(page.name for page in (tmp_path / "pages").iterdir()) == [
        "lab-busy-drawings.html",
        "lab-busy.html",
        "lab-calm-drawings.html",
        "lab-calm.html",
    ]
    view.goto((tmp_path / "pages" / "lab-calm-drawings.html").as_uri())
    buttons = view.locator("#recordings a")
    assert buttons.all_inner_texts() == ["Lab, <calm>", "Lab & busy"]
    assert view.locator("#recordings [aria-current]").inner_text() == "Lab, <calm>"
    pick(view, "matrix")
    choose(view, 2)
    view.locator("#scheme").click()
    view.locator("#schemes [data-name=paper]").click()
    buttons.nth(1).click()
    assert view.locator("#scheme").inner_text() == "Colours: Paper"
    assert view.locator("#recordings [aria-current]").inner_text() == "Lab & busy"
    assert view.locator("#layouts [aria-pressed=true]").inner_text() == "Matrix"
    assert view.evaluate("facts.starts.length") == 8 and chosen(view) == 0, "the slowest, not the second"
    assert "a second recording" in view.locator("#period").inner_text()


def test_recordings_whose_pages_would_overwrite_each_other_are_refused(tmp_path: Path) -> None:
    for names in ("Lab 1\nLab-1", "Lab\nLab", "Shop\nShop drawings"):
        rows = "".join(f"{name},tables,\n" for name in names.split("\n"))
        (tmp_path / "list.csv").write_text(f"name,tables,usual\n{rows}")
        with pytest.raises(ValueError, match="same file"):
            every(tmp_path / "list.csv", tmp_path / "pages")
        assert not (tmp_path / "pages").exists()


def test_recordings_whose_names_make_no_file_name_are_refused(tmp_path: Path) -> None:
    (tmp_path / "list.csv").write_text("name,tables,usual\n+++,tables,\nLab,tables,\n")
    with pytest.raises(ValueError, match="neither a letter nor a digit"):
        every(tmp_path / "list.csv", tmp_path / "pages")


def test_the_links_work_for_any_file_name(show, tmp_path: Path) -> None:
    view = show(meals(*[NORMAL] * 3))
    save(meals(*[NORMAL] * 4), 60, tmp_path / "four")
    page = tmp_path / "50% of #1, or more?.html"
    main(tmp_path / "four", page)
    view.goto(page.as_uri())
    drawings(view)
    assert view.evaluate("facts.starts.length") == 4
    view.locator("#beside").click()
    assert view.locator("#picture").is_visible() and view.evaluate("facts.starts.length") == 4


def test_the_command_makes_the_pages_of_one_recording_or_of_several(tmp_path: Path) -> None:
    def run(*arguments: Path) -> None:
        subprocess.run([sys.executable, HERE / "page.py", *arguments], check=True)

    save(meals(*[NORMAL] * 3), 60, tmp_path / "tables")
    run(tmp_path / "tables", tmp_path / "one.html")
    assert '"second":null' in (tmp_path / "one.html").read_text()
    run(tmp_path / "tables", tmp_path / "two.html", tmp_path / "tables")
    assert '"second":null' not in (tmp_path / "two.html").read_text()
    (tmp_path / "list.csv").write_text("name,tables,usual\nLab,tables,\n")
    for _ in range(2):  # the second time, the folder is there
        run(tmp_path / "list.csv", tmp_path / "pages")
    assert {page.name for page in (tmp_path / "pages").iterdir()} == {"lab.html", "lab-drawings.html"}
