"""Tests for page.py: a real browser opens the page, and what it shows is compared with the tables.

They need a browser: uv run playwright install --only-shell chromium, and once, for its system libraries,
uv run playwright install-deps chromium. The tests on the incident also need its recording; see test_shop.py.

Run from this folder: uv run pytest
"""

import re
from collections.abc import Callable, Iterator
from dataclasses import replace
from graphlib import CycleError
from itertools import pairwise
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Error, Locator, Page, sync_playwright

import shop
from page import NOTHING, average, explain, facts, layout, main, usual
from tables import Call, Link, Recording, Slice, Visit, load, save, write

CATALOGUE = "productcatalogservice"  # the place the incident's fault delays
INCIDENT = Path(__file__).parent / "data" / "re2ob_productcatalogservice_delay_1"
LAB = "lab </script>"  # a name may hold anything
MINUTES = 20
START = "the first tenth of the recording, counted from the first finished work"


def clinic() -> Recording:
    """One patient a minute. The desk asks the doctor, who asks a nurse, and then the lab, which keeps no
    records, and the nurse. Halfway, the nurse starts to take 20 seconds longer to notice, and a tenth of a
    second more every minute after that."""
    start, slow_from = 1772438400, MINUTES // 2  # 2 March 2026, 08:00 UTC
    visits, calls = [], []
    for minute in range(MINUTES):
        t, slow = start + 60 * minute, 20 + 0.1 * (minute - slow_from) if minute >= slow_from else 0
        visits += [
            Visit("desk", t, None, t + 16 + 2 * slow, "finished", on_calls=14 + 2 * slow),
            Visit("doctor", t + 2, None, t + 8 + slow, "finished", on_calls=4 + slow),
            Visit("nurse", t + 4 + slow, None, t + 6 + slow, "finished", on_calls=0),
            Visit("nurse", t + 12 + 2 * slow, None, t + 14 + 2 * slow, "finished", on_calls=0),
        ]
        calls += [
            Call("desk", "doctor", t + 1, 8 + slow),
            Call("doctor", "nurse", t + 3, 4 + slow),
            Call("desk", LAB, t + 9 + slow, 2),
            Call("desk", "nurse", t + 11 + slow, 4 + slow),
        ]
    return Recording(visits, calls, start, start + 60 * MINUTES)


USUAL = (4, 6, 2)


def meals(*minutes: tuple[int, int, int] | None) -> Recording:
    """A meal a minute, or none. The waiter asks the cook, who asks the baker, and nothing is lost between
    them. The numbers are the seconds that each of them takes, apart from waiting for the next one."""
    visits, calls = [], []
    for minute, times in enumerate(minutes):
        if times is None:
            continue
        waiter, cook, baker = times
        t = 60 * minute
        visits += [
            Visit("waiter", t, None, t + waiter + cook + baker, "finished", on_calls=cook + baker),
            Visit("cook", t, None, t + cook + baker, "finished", on_calls=baker),
            Visit("baker", t, None, t + baker, "finished", on_calls=0),
        ]
        calls += [Call("waiter", "cook", t, cook + baker), Call("cook", "baker", t, baker)]
    return Recording(visits, calls, 0, 60 * len(minutes))


def stuck(pieces: int, front: int, stock: int = 5) -> Recording:
    """Pieces of work a minute that spend 10 s at the front and then wait for stock. From minute 10 on, one of
    them takes `front` seconds there and the rest get stuck, after stock answered as fast as ever. The parts
    then add up to more than the whole, by what stock takes for each piece that is stuck."""
    visits, calls = [], []
    for minute in range(20):
        for piece in range(pieces):
            t, at_front = 60 * minute + piece, 10 if minute < 10 else 600 if piece else front
            visits += [
                Visit("front", t, None, t + at_front + stock, "finished", on_calls=stock),
                Visit("stock", t, None, t + stock, "finished", on_calls=0),
            ]
            calls.append(Call("front", "stock", t, stock))
    return Recording(visits, calls, 0, 1200)


def without(recording: Recording, place: str, *, calls_too: bool = False) -> Recording:
    """The recording as it would be if a place kept no records, or if nobody asked it either."""
    visits = [visit for visit in recording.visits if visit.place != place]
    calls = [call for call in recording.calls if not (calls_too and call.receiver == place)]
    return replace(recording, visits=visits, calls=calls)


@pytest.fixture(scope="module")
def browser() -> Iterator[Browser]:
    with sync_playwright() as playwright:
        try:
            browser = playwright.chromium.launch()
        except Error as error:
            pytest.skip(f"no browser: {error.message.splitlines()[0]}")
        yield browser
        browser.close()


@pytest.fixture
def show(browser: Browser, tmp_path: Path) -> Iterator[Callable[..., Page]]:
    """Opens the page of a folder of tables, or of a recording. The page may not fail, or ask for anything but
    itself. The reader is far from UTC, where it is often another day."""
    view = browser.new_page(viewport={"width": 1200, "height": 900}, timezone_id="Pacific/Auckland")
    view.set_default_timeout(5000)
    page = tmp_path / "page.html"
    errors: list[str] = []
    requests: list[str] = []
    view.on("pageerror", lambda error: errors.append(str(error)))
    view.on("request", lambda request: requests.append(request.url))

    def folder(name: str, source: Path | Recording) -> Path:
        if isinstance(source, Recording):
            save(source, 60, tmp_path / name)
            return tmp_path / name
        return source

    def open_page(source: Path | Recording, compared_with: Recording | None = None) -> Page:
        second = [folder("second", compared_with)] if compared_with else []
        main(folder("first", source), page, *second)
        view.goto(page.as_uri())
        return view

    yield open_page
    drawn = view.content()
    view.close()
    assert "NaN" not in drawn
    assert (errors, {*requests}) == ([], {page.as_uri()})


@pytest.fixture
def clinic_tables(tmp_path: Path) -> Path:
    """Of the doctor and the nurse it is known how long they worked. The nurse did more than see patients."""
    recording = clinic()
    places = recording.places(60)
    for place, worked in (("doctor", 1), ("nurse", 5)):
        for row in places[place]:
            row.worked = worked
    write(places, recording.links(60), tmp_path / "clinic")
    return tmp_path / "clinic"


@pytest.fixture(scope="module")
def incident_tables(tmp_path_factory: pytest.TempPathFactory) -> Path:
    if not INCIDENT.exists():
        pytest.skip("the recording is not committed")
    folder = tmp_path_factory.mktemp("incident")
    save(shop.read(INCIDENT), shop.SECONDS, folder)
    return folder


@pytest.fixture
def chain_tables(tmp_path: Path) -> Path:
    """Seven places in a row, each asking the next one."""
    names = "abcdefg"
    visits = [Visit(name, i, None, 20 - i, "finished", on_calls=18 - 2 * i) for i, name in enumerate(names)]
    calls = [Call(a, b, i + 0.5, 19 - 2 * i) for i, (a, b) in enumerate(pairwise(names))]
    save(Recording(visits, calls, 0, 60), 60, tmp_path / "chain")
    return tmp_path / "chain"


@pytest.fixture(params=["clinic", "incident"])
def tables(request: pytest.FixtureRequest) -> Path:
    return request.getfixturevalue(f"{request.param}_tables")


def cell(view: Page, place: str, column: str) -> str:
    row = view.locator("#places tr").filter(has=view.locator(".name", has_text=place))
    return row.locator(f".{column}").inner_text()


def seconds(text: str) -> float | str | None:
    """A time as the page writes it: "1,170 ms", "30 s", "25 min", a dash or "unknown"."""
    if text in ("unknown", NOTHING):
        return None if text == "unknown" else text
    number, unit = text.split()
    return float(number.replace(",", "")) * {"ms": 0.001, "s": 1, "min": 60}[unit]


def per_piece(total, pieces) -> float | str | None:
    return NOTHING if pieces == 0 else None if total is None else total / pieces


def difference(a: float | str | None, b: float | str | None) -> float | str | None:
    if NOTHING in (a, b):
        return NOTHING
    return a - b if isinstance(a, float) and isinstance(b, float) else None


def close(value: float | str | None):
    """The page writes two digits or more."""
    return pytest.approx(value, rel=0.06, abs=1e-9) if isinstance(value, float) else value


def points(chart: Locator, count: int) -> list[tuple[str, int, float]]:
    """A chart's line: whether each point starts a piece (M) or goes on (L), its slice, and its height."""
    line = chart.locator(".series").get_attribute("d") or ""
    width = float((chart.get_attribute("viewBox") or "").split()[2])
    found = re.findall(r"([ML])([\d.]+) ([\d.]+)", line)
    return [(c, round(float(x) / width * (count - 1)), float(y)) for c, x, y in found]


def shaded(chart: Locator, count: int) -> list[int]:
    """The slices a chart shades."""
    width = float((chart.get_attribute("viewBox") or "").split()[2])
    left = [float(span.get_attribute("x") or 0) for span in chart.locator(".span").all()]
    return [round(x / width * (count - 1) + 0.5) for x in left]


def picture(view: Page) -> dict[str, list[int | str]]:
    """How each cell of the picture looks: its step on the scale from calm to strongest, "empty" or "unknown".

    It takes what is on top in the middle of the cell, as a reader sees it."""
    scale, rows = view.evaluate(
        """() => {
          const colour = node => getComputedStyle(node).fill;
          const scale = [...document.querySelectorAll("#scale rect")].map(colour);
          const rows = [...document.querySelectorAll("#picture [data-place]")];
          return [scale, rows.map(row => {
            const cells = row.querySelector(".cells");
            cells.scrollIntoView({ block: "center" });
            const box = cells.getBoundingClientRect();
            return [row.dataset.place, facts.starts.map((_, i) => {
              const x = box.left + (i + 0.5) / facts.starts.length * box.width;
              const top = document.elementFromPoint(x, box.top + box.height / 2);
              return getComputedStyle(top).backgroundImage !== "none" ? "unknown" : colour(top);
            })];
          })];
        }"""
    )
    surface = view.locator(".panel").first.evaluate("panel => getComputedStyle(panel).backgroundColor")
    names = {"unknown": "unknown", surface: "empty"} | {colour: i for i, colour in enumerate(scale)}
    assert len(names) == 13, "eleven colours, no work and unknown all look different"
    return {place: [names[look] for look in row] for place, row in rows}


def outlined(view: Page) -> list[int]:
    """The slice that each row of the picture outlines, by where the outline is on the screen."""
    return view.locator("#picture .cells").evaluate_all(
        """all => all.map(cells => {
          const outline = cells.querySelector(".chosen"), look = getComputedStyle(outline);
          const [room, line] = [cells, outline].map(x => x.getBoundingClientRect());
          const cell = room.width / facts.starts.length;
          if (look.stroke === "none" || !parseFloat(look.strokeWidth)) return "invisible";
          if (Math.abs(line.width - cell) > 3) return "not one cell";
          return Math.floor((line.left + line.width / 2 - room.left) / cell);
        })"""
    )


def beside(view: Page) -> dict[str, tuple[str, str]]:
    """The numbers beside each row of the picture: the place's part in the chosen slice, and what is usual."""
    return {
        str(row.get_attribute("data-place")): (
            row.locator(".part").inner_text(),
            row.locator(".usual").inner_text(),
        )
        for row in view.locator("#picture [data-place]").all()
    }


def marked(view: Page) -> tuple[set[str], set[tuple[str, str]]]:
    """The places and the links that stand out on the map."""
    places = {str(p.get_attribute("data-place")) for p in view.locator("#map [data-place].marked").all()}
    links = view.locator("#map [data-to].marked").all()
    return places, {(str(x.get_attribute("data-from")), str(x.get_attribute("data-to"))) for x in links}


# The places and the work between them


def test_the_map_shows_every_place_and_link_of_the_tables_and_nothing_else(show, tables: Path) -> None:
    view = show(tables)
    places, links = load(tables)

    drawn = {str(p.get_attribute("data-place")): p for p in view.locator("#map [data-place]").all()}
    assert set(drawn) == set(places) | {name for pair in links for name in pair}
    assert all(name in (drawn[name].text_content() or "") for name in drawn)
    arrows = [
        (x.get_attribute("data-from"), x.get_attribute("data-to"))
        for x in view.locator("#map [data-to]").all()
    ]
    assert sorted(arrows) == sorted(links)


def test_an_arrow_is_thicker_when_more_is_asked(show, incident_tables: Path) -> None:
    view = show(incident_tables)
    view.locator("#slice").fill("20")
    arrows = view.locator("#map [data-to]").all()
    width = [float(x.locator(".link").get_attribute("stroke-width") or 0) for x in arrows]
    calls = [int((x.locator(".count").text_content() or "").replace(",", "")) for x in arrows]
    assert len(set(calls)) > 5
    assert max(width) <= 6, "however much is asked"
    assert all(
        (a > b) == (v > w)
        for a, v in zip(calls, width, strict=True)
        for b, w in zip(calls, width, strict=True)
    )


def test_arrows_into_one_place_arrive_apart(show, tables: Path) -> None:
    view = show(tables)
    for place in {receiver for _, receiver in load(tables)[1]}:
        counts = view.locator(f'#map [data-to="{place}"] .count').all()
        heights = sorted(float(count.get_attribute("y") or 0) for count in counts)
        assert all(b - a > 8 for a, b in zip(heights, heights[1:], strict=False))


def test_one_place_in_one_slice_is_a_page_too(show, tmp_path: Path) -> None:
    save(
        Recording([Visit("desk", 5, None, 1505, "finished", on_calls=0)], [], 0, 3600), 3600, tmp_path / "one"
    )
    view = show(tmp_path / "one")
    box, room = (view.locator(x).bounding_box() for x in ("#map .box", "#map"))
    assert box and room and room["x"] < box["x"] < room["x"] + room["width"]
    assert view.locator("#charts .cursor").first.get_attribute("x1") == "0"
    assert (cell(view, "desk", "own"), cell(view, "desk", "wait")) == ("25 min", "nobody asks it")
    assert (
        view.locator("#period").inner_text()
        == "1 January 1970, 00:00:00 to 01:00:00 UTC, in slices of 60 min. "
        f"Usual is the middle value over {START}."
    )


def test_a_longer_recording_says_which_day_it_is(show, tmp_path: Path) -> None:
    visits = [Visit("desk", 5, None, 1505, "finished", on_calls=0)]
    save(Recording(visits, [], 0, 2 * 86400), 3600, tmp_path / "days")
    view = show(tmp_path / "days")
    assert view.locator("#period").inner_text() == (
        "1 January 1970, 00:00:00 to 3 January 1970, 00:00:00 UTC, in slices of 60 min. "
        f"Usual is the middle value over {START}."
    )
    view.locator("#slice").fill("40")
    assert view.locator("#now").inner_text() == "2 Jan, 16:00:00", "in UTC, also where it is the third by now"


def test_a_recording_of_a_day_and_a_half_in_slices_of_a_second_is_drawn(show, tmp_path: Path) -> None:
    seconds = 36 * 3600
    recording = Recording([Visit("lab", 7, None, 9, "finished")], [Call("desk", "lab", 7, 2)], 0, seconds)
    save(recording, 1, tmp_path / "long")
    view = show(tmp_path / "long")
    view.locator("#slice").fill("7")
    assert view.locator("#now").inner_text() == "1 Jan, 00:00:07"
    assert (cell(view, "lab", "calls"), view.locator("#map .count").text_content()) == ("1", "1")


def test_coming_back_to_the_page_shows_one_moment(show, clinic_tables: Path) -> None:
    view = show(clinic_tables)
    first = view.locator("#slice").input_value()
    view.locator("#slice").fill("5")
    view.goto("about:blank")
    view.go_back()
    view.wait_for_load_state()
    assert (view.locator("#slice").input_value(), view.locator("#now").inner_text()) == (first, "08:19:00")


@pytest.mark.parametrize("tables", ["clinic", "incident", "chain"], indirect=True)
def test_who_asks_stands_left_of_whom_it_asks_and_no_two_places_overlap(show, tables: Path) -> None:
    view = show(tables)
    box = {}
    for place in view.locator("#map [data-place]").all():
        box[place.get_attribute("data-place")] = place.locator(".box").bounding_box()
    for sender, receiver in load(tables)[1]:
        assert box[sender]["x"] + box[sender]["width"] + 40 < box[receiver]["x"], "there is room for an arrow"
    listed = [name.removeprefix("▲ ") for name in view.locator("#places .name").all_inner_texts()]
    assert listed == sorted(box, key=lambda name: (round(box[name]["x"]), box[name]["y"])), (
        "in the map's order"
    )
    for a, one in box.items():
        for b, other in box.items():
            apart = abs(one["x"] - other["x"]) >= one["width"] or abs(one["y"] - other["y"]) >= one["height"]
            assert a == b or apart


def test_a_link_that_skips_a_column_passes_between_its_places() -> None:
    places, paths = layout(["a", "b", "c"], [("a", "b"), ("b", "c"), ("a", "c")])
    start, between, end = paths["a", "c"]
    assert (start, end) == (places["a"], places["c"])
    assert between[0] == places["b"][0]
    assert between[1] != places["b"][1]


def test_places_that_ask_each_other_in_a_circle_are_refused() -> None:
    with pytest.raises(CycleError):
        layout([], [("a", "b"), ("b", "a")])


# Moving through time


@pytest.mark.parametrize("at", [0.0, 0.3, 0.5664, 1.0])
def test_every_number_is_that_of_the_chosen_slice(show, tables: Path, at: float) -> None:
    """In the incident's slice at 0.5664 nobody asks the checkout service, and the catalogue stands out."""
    view = show(tables)
    places, links = load(tables)
    count = len(next(iter(places.values())))
    i = round(at * (count - 1))
    (first,) = set(places) - {receiver for _, receiver in links}
    finished = places[first][i].finished

    view.locator("#slice").fill(str(i))

    for name in set(places) | {receiver for _, receiver in links}:
        asked = [rows[i] for (_, receiver), rows in links.items() if receiver == name]
        came = sum(row.time for row in asked) if asked else places[name][i].time_inside
        waited = places[name][i].time_calls if name in places else 0
        part = per_piece(None if waited is None else came - waited, finished)
        note = view.locator(f'#map [data-place="{name}"] .quiet').text_content() or ""
        shown = re.sub("^▲ |, .*", "", note)
        assert seconds(shown) == close(part)
        assert view.locator(f'#picture [data-place="{name}"] .part').inner_text() == shown
        assert note.startswith("▲") == cell(view, name, "name").startswith("▲") == (", usually " in note)
        assert note.endswith(", keeps no records") == (name not in places)
        if asked:
            assert cell(view, name, "calls") == f"{sum(row.passed for row in asked):,}"
            wait = per_piece(sum(row.time for row in asked), sum(row.answered for row in asked))
            assert seconds(cell(view, name, "wait")) == close(wait)
        if name in places:
            row = places[name][i]
            took = per_piece(row.time_inside, row.finished)
            elsewhere = per_piece(row.time_calls, row.finished)
            assert seconds(cell(view, name, "elsewhere")) == close(elsewhere)
            assert seconds(cell(view, name, "own")) == close(difference(took, elsewhere))
            assert seconds(cell(view, name, "worked")) == close(per_piece(row.worked, row.finished))
            if asked:
                assert seconds(cell(view, name, "lost")) == close(difference(wait, took))
        else:
            assert {cell(view, name, c) for c in ("own", "worked", "elsewhere")} == {"unknown"}
    for (sender, receiver), rows in links.items():
        arrow = view.locator(f'#map [data-from="{sender}"][data-to="{receiver}"] .count')
        assert arrow.text_content() == f"{rows[i].passed:,}"
    listed = [row.locator("td").all_text_contents() for row in view.locator("#links tbody tr").all()]
    assert [(*pair, calls, seconds(wait)) for *pair, calls, wait in listed] == [
        (*pair, f"{rows[i].passed:,}", close(per_piece(rows[i].time, rows[i].answered)))
        for pair, rows in links.items()
    ]

    row = places[first][i]
    took, arrived, inside = view.locator("#charts b").all_inner_texts()
    assert seconds(took) == close(per_piece(row.time_inside, row.finished))
    assert (arrived, inside) == (f"{row.arrived:,}", f"{row.inside:,}")
    assert view.locator("#charts .scale").nth(1).locator("span").all_inner_texts()[1] == (
        f"highest {max(row.arrived or 0 for row in places[first])}"
    )


def test_every_number_says_what_it_is(show, clinic_tables: Path) -> None:
    view = show(clinic_tables)
    assert view.locator("#charts h3").all_inner_texts() == [
        "Average time from start to finish",
        "Work coming in during the slice",
        "In progress at the end of the slice",
    ]
    heads = [" ".join(head.split()) for head in view.locator("#places th").all_inner_texts()]
    assert heads[:7] == [
        "Place",
        "Calls in the slice",
        "Callers wait",
        "At the place itself",
        "Worked on it",
        "Waiting for other places",
        "Lost on the way",
    ]


def test_each_chart_draws_its_place_s_wait_and_shades_where_that_place_stands_out(show, tables: Path) -> None:
    view = show(tables)
    _, links = load(tables)
    for place in {receiver for _, receiver in links}:
        now = zip(*(rows for (_, receiver), rows in links.items() if receiver == place), strict=True)
        waits = [per_piece(sum(x.time for x in rows), sum(x.answered for x in rows)) for rows in now]
        known = [wait for wait in waits if isinstance(wait, float)]
        chart = view.locator("#places tr").filter(has=view.locator(".name", has_text=place)).locator(".plot")
        line = [
            ("L" if i and isinstance(waits[i - 1], float) else "M", i, close(28 - 26 * wait / max(known)))
            for i, wait in enumerate(waits)
            if isinstance(wait, float)
        ]
        assert points(chart, len(waits)) == line
        slow = list(range(len(waits) // 2, len(waits)))
        blip = [30] if tables.name.startswith("incident") else []  # ten seconds, long before the fault
        expected = {"nurse": slow, CATALOGUE: slow, "cartservice": blip}
        assert shaded(chart, len(waits)) == expected.get(place, [])
        assert shaded(view.locator("#charts .plot").first, len(waits)) == blip + slow


def test_the_mark_on_every_chart_and_the_clock_follow_the_slider(show, clinic_tables: Path) -> None:
    view = show(clinic_tables)
    for i, clock in ((0, "08:00:00"), (5, "08:05:00"), (MINUTES - 1, "08:19:00")):
        view.locator("#slice").fill(str(i))
        assert view.locator("#now").inner_text() == clock
        assert view.locator("#slice").get_attribute("aria-valuetext") == clock
        marks = view.locator(".plot").evaluate_all(
            "plots => plots.map(p => p.querySelector('.cursor').getAttribute('x1') / p.viewBox.baseVal.width)"
        )
        assert len(marks) == 6  # three for the whole, and one for each place that is asked
        assert marks == [pytest.approx(i / (MINUTES - 1))] * 6


def test_the_arrow_keys_and_dragging_over_a_chart_move_through_time_too(show, clinic_tables: Path) -> None:
    view = show(clinic_tables)
    view.locator("#slice").fill("5")
    view.locator("#slice").press("ArrowRight")
    assert view.locator("#now").inner_text() == "08:06:00"

    chart = view.locator("#charts .plot").first.bounding_box()
    view.mouse.move(chart["x"] + 1, chart["y"] + 10)
    assert view.locator("#now").inner_text() == "08:06:00"
    view.mouse.down()
    view.mouse.move(chart["x"] + chart["width"] - 1, chart["y"] + 10)
    view.mouse.up()
    assert view.locator("#now").inner_text() == "08:19:00"


# Where the extra time goes


def test_only_the_place_that_slows_the_rest_down_stands_out_and_only_while_it_does(
    show, clinic_tables: Path
) -> None:
    """The doctor and the desk take longer too, but only because the nurse keeps them waiting."""
    view = show(clinic_tables)
    assert view.locator("#now").inner_text() == "08:19:00", "the page opens where work took longest"
    view.locator("#slice").fill("10")
    assert marked(view) == ({"nurse"}, {("doctor", "nurse"), ("desk", "nurse")})
    assert view.locator("#finding").inner_text() == (
        "At 08:10:00, work took 56 s on average from start to finish. Usual is 16 s. "
        "Most of the extra 40 s went by at nurse."
    )
    colours = {
        view.locator(f'#map [data-to="{place}"] .link').first.evaluate(
            "line => getComputedStyle(line).stroke"
        )
        for place in ("nurse", "doctor")
    }
    assert len(colours) == 2, "only their colour marks the arrows"
    assert view.locator('#map [data-place="nurse"] .quiet').text_content() == "▲ 48 s, usually 8,000 ms"
    assert view.locator("#charts .scale").first.locator("span").all_inner_texts()[1] == "highest 58 s"

    view.locator("#slice").fill("9")
    assert marked(view) == (set(), set())
    assert view.locator("#finding").inner_text() == (
        "At 08:09:00, work took 16 s on average from start to finish. Usual is 16 s."
    )


@pytest.mark.parametrize(
    ("times", "slow", "rest"),
    [
        pytest.param(USUAL, set(), "", id="nothing changed"),
        pytest.param((8, 10, 6), set(), "", id="exactly twice the usual"),
        pytest.param(
            (4, 26, 2), {"cook"}, " Most of the extra 20 s went by at cook.", id="one place is slow"
        ),
        pytest.param(
            (16, 18, 2),
            {"waiter", "cook"},
            " Most of the extra 24 s went by at waiter and cook.",
            id="two places are slow, and each explains just half",
        ),
        pytest.param(
            (16, 30, 7),
            {"cook"},
            " Most of the extra 41 s went by at cook.",
            id="all are slower, and one explains more than half",
        ),
    ],
)
def test_the_fewest_places_that_explain_more_than_half_of_the_extra_time_stand_out(
    show, times: tuple[int, int, int], slow: set[str], rest: str
) -> None:
    view = show(meals(*[USUAL] * 10, *[times] * 10))
    view.locator("#slice").fill("15")
    assert marked(view)[0] == slow
    listed = view.locator("#places .marked .name").all_inner_texts()
    assert {name.removeprefix("▲ ") for name in listed} == slow
    assert view.locator("#finding").inner_text() == (
        f"At 00:15:00, work took {sum(times)} s on average from start to finish. Usual is 12 s.{rest}"
    )


def test_the_parts_of_all_places_add_up_to_the_time_from_start_to_finish(show, clinic_tables: Path) -> None:
    view = show(clinic_tables)
    for i in ("3", "19"):
        view.locator("#slice").fill(i)
        parts = [
            re.sub("^▲ |, .*", "", x) for x in view.locator("#map .quiet:not(.count)").all_text_contents()
        ]
        whole = view.locator("#charts b").first.inner_text()
        assert sum(float(seconds(part) or 0) for part in parts) == pytest.approx(seconds(whole), abs=1)


def test_a_recording_that_is_slow_throughout_needs_a_second_one_to_say_what_is_usual(show) -> None:
    slow, normal = meals(*[(4, 26, 2)] * 20), meals(*[USUAL] * 5, *[(4, 7, 2)] * 6)
    view = show(slow)
    assert view.locator(".marked, .span").count() == 0
    assert f"Usual is the middle value over {START}." in view.locator("#period").inner_text()

    view = show(slow, compared_with=normal)
    assert marked(view)[0] == {"cook"}
    assert view.locator('#map [data-place="cook"] .quiet').text_content() == "▲ 26 s, usually 7,000 ms"
    assert view.locator("#finding").inner_text() == (
        "At 00:00:00, work took 32 s on average from start to finish. Usual is 13 s. "
        "Most of the extra 19 s went by at cook."
    )
    assert (
        "Usual is the middle value over a second recording, 1 January 1970, 00:00:00 to 00:11:00 UTC."
        in view.locator("#period").inner_text()
    )


def test_usual_is_the_middle_value_over_the_chosen_slices() -> None:
    assert usual([None, NOTHING, 1.0, 9.0, 2.0, 50.0, 50.0], range(5)) == 2
    assert usual([None, NOTHING, 1.0], range(2)) is None


@pytest.mark.parametrize(
    "minutes",
    [
        pytest.param(
            [None] * 5 + [(4, 26, 2)] + [USUAL] * 2 + [(4, 26, 2)] * 22, id="a tenth, once work came in"
        ),
        pytest.param([USUAL, (4, 26, 2)], id="one slice, if there are fewer than ten"),
        pytest.param([USUAL] * 2 + [None] * 10 + [(4, 46, 2)] * 28, id="not what comes after a pause"),
    ],
)
def test_a_recording_s_own_start_says_what_is_usual(show, minutes: list[tuple[int, int, int] | None]) -> None:
    view = show(meals(*minutes))
    view.locator("#slice").fill(str(len(minutes) - 1))
    assert marked(view)[0] == {"cook"}


def test_a_place_that_got_much_faster_explains_no_delay() -> None:
    assert explain(14, {"a": 9, "b": 8, "c": 7, "d": -10}) == {"a"}


def test_what_is_usual_comes_from_the_same_slices_for_every_place(show, tmp_path: Path) -> None:
    """The cook's part is unknown until the cook is slow, so nothing says what is usual there."""
    recording = meals(*[USUAL] * 10, *[(4, 30, 2)] * 10)
    places = recording.places(60)
    for row in places["cook"][:10]:
        row.time_calls = None
    write(places, recording.links(60), tmp_path / "cook")
    view = show(tmp_path / "cook")
    view.locator("#slice").fill("15")
    assert view.locator('#map [data-place="cook"] .quiet').text_content() == "30 s"
    assert view.locator("#finding").inner_text() == (
        "At 00:15:00, work took 36 s on average from start to finish. Usual is 12 s. "
        "Where most of the extra 24 s went by can't be said. "
        "Some of it can't be placed, because nothing says how much longer than usual it was at cook."
    )


@pytest.mark.parametrize(
    ("pieces", "front", "slow", "rest"),
    [
        pytest.param(6, 28, set(), "Where most of the extra 18 s went by can't be said.", id="far too much"),
        pytest.param(3, 29, set(), "Where most of the extra 19 s went by can't be said.", id="over half"),
        pytest.param(3, 30, {"front"}, "Most of the extra 20 s went by at front.", id="just half"),
    ],
)
def test_a_place_is_not_blamed_for_calls_whose_work_is_still_going_on(
    show, pieces: int, front: int, slow: set[str], rest: str
) -> None:
    """Nobody is marked if the parts add up to more than the whole by over half of the extra time."""
    view = show(stuck(pieces, front))
    view.locator("#slice").fill("10")
    assert marked(view)[0] == slow
    assert view.locator("#finding").inner_text() == (
        f"At 00:10:00, work took {front + 5} s on average from start to finish. Usual is 15 s. {rest}"
    )
    late = shaded(view.locator("#charts .plot").first, 20)
    assert late == list(range(10, 20)), "the charts at the top say when work was slow, whoever is marked"


def test_a_place_without_records_stands_out_with_all_of_its_callers_wait(show) -> None:
    view = show(without(meals(*[USUAL] * 10, *[(4, 6, 40)] * 10), "baker"))
    view.locator("#slice").fill("15")
    assert marked(view) == ({"baker"}, {("cook", "baker")})
    assert view.locator('#map [data-place="baker"] .quiet').text_content() == (
        "▲ 40 s, usually 2,000 ms, keeps no records"
    )


@pytest.mark.parametrize(
    ("times", "slow", "rest"),
    [
        ((4, 6, 26), {"baker"}, "Most of the extra 24 s went by at baker."),
        ((4, 30, 2), set(), "Where most of the extra 24 s went by can't be said."),
    ],
)
def test_a_place_whose_part_is_unknown_never_stands_out_and_the_page_says_so(
    show, tmp_path: Path, times: tuple[int, int, int], slow: set[str], rest: str
) -> None:
    recording = meals(*[USUAL] * 10, *[times] * 10)
    places = recording.places(60)
    for row in places["cook"][10:]:
        row.time_calls = None
    write(places, recording.links(60), tmp_path / "cook")
    view = show(tmp_path / "cook")
    view.locator("#slice").fill("15")
    assert marked(view)[0] == slow
    assert view.locator('#map [data-place="cook"] .quiet').text_content() == "unknown"
    assert view.locator("#finding").inner_text() == (
        f"At 00:15:00, work took 36 s on average from start to finish. Usual is 12 s. {rest} "
        "Some of it can't be placed, because nothing says how much longer than usual it was at cook."
    )
    view.locator("#slice").fill("5")
    assert "can't be placed" not in view.locator("#finding").inner_text(), "nothing has to be explained"


def test_a_place_that_the_second_recording_does_not_have_never_stands_out(show) -> None:
    second = without(meals(*[USUAL] * 5), "baker", calls_too=True)
    view = show(meals(*[(4, 6, 40)] * 5), compared_with=second)
    assert marked(view)[0] == set()
    assert (
        view.locator("#finding")
        .inner_text()
        .endswith(
            "Where most of the extra 38 s went by can't be said. "
            "Some of it can't be placed, because nothing says how much longer than usual it was at baker."
        )
    )


def test_the_incident_points_at_the_catalogue_alone_in_every_slice_of_the_fault(
    show, incident_tables: Path
) -> None:
    """Before the fault, only one slice took more than twice the usual, and the cart caused that."""
    view = show(incident_tables)
    fault = 72  # 12 of the 24 minutes
    for i in range(144):
        view.locator("#slice").fill(str(i))
        places, links = marked(view)
        assert places == ({CATALOGUE} if i >= fault else {"cartservice"} if i == 30 else set())
        assert {receiver for _, receiver in links} == places


# The whole recording in one picture


@pytest.mark.parametrize(
    ("times", "waiter", "cook", "baker"),
    [
        pytest.param((1, 2, 1), 0, 0, 0, id="nothing changed"),
        pytest.param((1, 1, 1), 0, 0, 0, id="less than usual is as calm as usual"),
        pytest.param((1, 2, 13), 0, 0, 10, id="who waits for a slow place stays calm"),
        pytest.param((1, 2, 40), 0, 0, 10, id="there is nothing stronger than the strongest"),
        pytest.param((13, 2, 13), 10, 0, 10, id="two places are slow"),
        pytest.param((1, 8, 1), 0, 5, 0, id="halfway"),
    ],
)
def test_the_picture_colours_the_time_that_each_place_adds(
    show, times: tuple[int, int, int], waiter: int, cook: int, baker: int
) -> None:
    """A meal usually takes 4 seconds, so a place that adds 12 gets the strongest colour."""
    view = show(meals(*[(1, 2, 1)] * 10, *[times] * 10))
    calm = [0] * 10
    assert picture(view) == {
        "waiter": calm + [waiter] * 10,
        "cook": calm + [cook] * 10,
        "baker": calm + [baker] * 10,
    }


def test_the_picture_of_a_recording_that_is_slow_throughout_needs_a_second_one(show) -> None:
    slow, normal = meals(*[(4, 6, 38)] * 5), meals(*[USUAL] * 5)
    assert picture(show(slow)) == {"waiter": [0] * 5, "cook": [0] * 5, "baker": [0] * 5}
    view = show(slow, compared_with=normal)
    assert beside(view)["baker"] == ("38 s", "2,000 ms")
    assert picture(view) == {
        "waiter": [0] * 5,
        "cook": [0] * 5,
        "baker": [10] * 5,
    }


def test_the_picture_leaves_a_slice_empty_in_which_no_work_was_finished(show) -> None:
    row = [0] * 10 + ["empty"] * 2 + [0] * 3
    assert picture(show(meals(*[USUAL] * 10, None, None, *[USUAL] * 3))) == dict.fromkeys(
        ("waiter", "cook", "baker"), row
    )


@pytest.mark.parametrize(
    ("known", "cook"),
    [
        pytest.param(range(10), [0] * 10 + ["unknown"] * 10, id="in some slices"),
        pytest.param(range(10, 20), ["unknown"] * 20, id="where nothing says what is usual"),
    ],
)
def test_the_picture_hatches_a_place_where_the_time_it_adds_is_unknown(
    show, tmp_path: Path, known: range, cook: list[int | str]
) -> None:
    recording = meals(*[USUAL] * 20)
    places = recording.places(60)
    for i, row in enumerate(places["cook"]):
        row.time_calls = row.time_calls if i in known else None
    write(places, recording.links(60), tmp_path / "cook")
    assert picture(show(tmp_path / "cook")) == {"waiter": [0] * 20, "cook": cook, "baker": [0] * 20}


@pytest.mark.parametrize(
    ("recording", "front", "stock"),
    [
        pytest.param(stuck(6, 28), "unknown", "unknown", id="work is slow"),
        pytest.param(stuck(3, 10), "unknown", "unknown", id="work takes as long as usual"),
        pytest.param(stuck(3, 30), 4, 2, id="slow, and just at the limit"),
        pytest.param(stuck(2, 10, stock=10), 0, 2, id="as usual, and just at the limit"),
    ],
)
def test_the_picture_hatches_every_place_where_the_parts_add_up_to_far_more_than_the_whole(
    show, recording: Recording, front: int | str, stock: int | str
) -> None:
    """The limit is half of the extra time above the whole, or half of the usual time if that is more."""
    assert picture(show(recording)) == {"front": [0] * 10 + [front] * 10, "stock": [0] * 10 + [stock] * 10}


@pytest.mark.parametrize(
    ("calls", "pack", "known"),
    [
        pytest.param(7, 6.5, True, id="just at the limit"),
        pytest.param(7, 6.5003, False, id="a tenth of a millisecond over it"),
        pytest.param(None, 10, False, id="over it by the known parts alone"),
    ],
)
def test_the_limit_is_exact_when_the_averages_are_fractions(
    calls: float | None, pack: float, known: bool
) -> None:
    """Three pieces finish in the second slice, so each average is rounded, and what that adds stays out."""
    front = [
        Slice(0, 60, finished=1, time_inside=3, time_calls=2),
        Slice(60, 60, finished=3, time_inside=9, time_calls=calls),
    ]
    links = {
        ("front", "stock"): [Link(0, 60, 1, 1, 1), Link(60, 60, 3, 3, 5)],
        ("front", "pack"): [Link(0, 60, 1, 1, 1), Link(60, 60, 3, 3, pack)],
    }
    extra = [place["extra"][1] for place in facts({"front": front}, links)["places"]]
    assert [x is not None for x in extra] == [known] * 3


@pytest.mark.parametrize("compared_with", [None, meals(*[USUAL] * 10)], ids=["by itself", "with a second"])
def test_the_picture_hatches_every_place_where_nothing_says_how_long_the_whole_took(
    show, compared_with: Recording | None
) -> None:
    """Then nothing says whether the parts add up either, also when a second recording says what is usual."""
    unknown = ["unknown"] * 10
    view = show(without(meals(*[USUAL] * 10), "waiter"), compared_with)
    assert picture(view) == {"waiter": unknown, "cook": unknown, "baker": unknown}


@pytest.mark.parametrize(("width", "edge"), [(1200, 0.02), (360, 0.98)])
def test_choosing_a_cell_of_the_picture_moves_the_whole_page(show, width: int, edge: float) -> None:
    """From minute 10 on the baker takes a second more every minute, so every slice has its own numbers."""
    view = show(meals(*[USUAL] * 10, *[(4, 6, 20 + minute) for minute in range(10)]))
    view.set_viewport_size({"width": width, "height": 700})
    row = view.locator('#picture [data-place="cook"] .cells')
    row.scroll_into_view_if_needed()
    room = row.bounding_box()
    assert room and room["width"] > width * 2 / 3, (
        "the cells get the width that the text leaves, also in a short recording"
    )
    panel = view.locator(".panel:has(#picture)")
    assert panel.evaluate("panel => panel.scrollWidth <= panel.clientWidth"), "nothing sticks out"

    def at(i: int) -> tuple[float, float]:
        return room["x"] + (i + edge) / 20 * room["width"], room["y"] + 5

    def shows(i: int, baker: str) -> None:
        assert view.locator("#slice").input_value() == str(i)
        assert view.locator("#now").inner_text() == f"00:{i:02}:00"
        assert view.locator("#finding").inner_text().startswith(f"At 00:{i:02}:00, ")
        assert view.locator('#map [data-place="baker"] .quiet').text_content().startswith(baker)
        assert beside(view) == {
            "waiter": ("4,000 ms", "4,000 ms"),
            "cook": ("6,000 ms", "6,000 ms"),
            "baker": (baker.removeprefix("▲ "), "2,000 ms"),
        }
        assert outlined(view) == [i] * 3

    view.mouse.click(*at(12))
    shows(12, "▲ 22 s")
    view.mouse.click(*at(0))
    shows(0, "2,000 ms")
    view.mouse.down()
    view.mouse.move(*at(19))
    view.mouse.up()
    shows(19, "▲ 29 s")
    view.locator("#slice").fill("15")
    shows(15, "▲ 25 s")


def test_dragging_over_the_picture_goes_on_when_the_page_moves_under_it(show) -> None:
    """The sentence at the top gets longer when work is slow, which pushes the picture down."""
    view = show(meals(*[USUAL] * 10, *[(4, 6, 20)] * 10))
    view.set_viewport_size({"width": 360, "height": 3000})
    view.locator("#slice").fill("0")
    row = view.locator("#picture .cells").first
    before = row.bounding_box()
    assert before
    y = before["y"] + 5
    view.mouse.move(before["x"] + 1, y)
    view.mouse.down()
    view.mouse.move(before["x"] + before["width"] - 1, y, steps=40)
    view.mouse.up()
    after = row.bounding_box()
    assert after and after["y"] > y, "the picture moved from under the mouse"
    assert view.locator("#slice").input_value() == "19"
    assert view.evaluate("String(getSelection())") == "", "no text gets selected on the way"


def test_the_picture_says_what_its_numbers_and_colours_mean(show) -> None:
    view = show(meals(*[USUAL] * 20))
    heads = [" ".join(head.split()) for head in view.locator("#picture th").all_inner_texts()]
    assert heads == ["Place", "00:00:00 00:19:00", "In this slice", "Usual"]
    assert view.locator("#picture tbody td:first-child").all_inner_texts() == ["waiter", "cook", "baker"]
    for scheme in ("light", "dark"):
        view.emulate_media(color_scheme=scheme)
        assert picture(view) == {"waiter": [0] * 20, "cook": [0] * 20, "baker": [0] * 20}
        redness = view.evaluate(
            """() => {
              const dot = document.createElement("canvas").getContext("2d");
              const swatches = [...document.querySelectorAll("#scale rect")]
                .map(swatch => [swatch.getBoundingClientRect().left, getComputedStyle(swatch).fill]);
              return swatches.sort(([a], [b]) => a - b).map(([, colour]) => {
                dot.fillStyle = colour;
                dot.fillRect(0, 0, 1, 1);
                const [red, green, blue] = dot.getImageData(0, 0, 1, 1).data;
                return red - Math.max(green, blue);
              });
            }"""
        )
        bar = view.locator("#scale svg").bounding_box()
        assert bar and bar["width"] > 30 and bar["height"] > 5, "the colours can be seen"
        assert redness == sorted({*redness}), "every step to the right is redder"
        assert redness[0] <= 0 and redness[-1] > 100, "from grey to red"
        meanings = view.locator("#scale span").all()
        assert [" ".join(meaning.inner_text().split()) for meaning in meanings] == [
            "about as usual or less 36 s longer or more",
            "unknown",
            "no work finished",
        ]
        unknown, nothing = (meaning.locator("i") for meaning in meanings[1:])
        hatching = view.locator(".cells").first.evaluate("x => getComputedStyle(x).backgroundImage")
        looks = [x.evaluate("x => getComputedStyle(x).backgroundImage") for x in (unknown, nothing)]
        assert looks == [hatching, "none"]
        hatched = unknown.screenshot()
        unknown.evaluate("x => { x.style.background = 'none'; }")
        assert unknown.screenshot() != hatched, "the hatching can be seen"
        unknown.evaluate("x => { x.style.background = ''; }")


# What is unknown, and what is nothing


def test_the_whole_adds_up_every_place_that_nobody_asks() -> None:
    visits = [
        Visit("front", 0, None, 4, "finished", on_calls=0),
        Visit("back", 1, None, 9, "finished", on_calls=0),
    ]
    recording = Recording(visits, [], 0, 10)
    shown = facts(recording.places(5), recording.links(5))
    assert [shown["whole"][c] for c in ("arrived", "inside", "time")] == [[2, 0], [1, 0], [4, 8]]
    assert [place["own"] for place in shown["places"]] == [[4, NOTHING], [NOTHING, 8]]


def test_a_slice_in_which_nothing_happened_shows_dashes_and_zeros(show, tmp_path: Path) -> None:
    save(Recording([Visit("desk", 5, None, 8, "finished", on_calls=0)], [], 0, 120), 60, tmp_path / "quiet")
    view = show(tmp_path / "quiet")
    view.locator("#slice").fill("1")
    assert [cell(view, "desk", c) for c in ("calls", "own", "elsewhere")] == ["0", NOTHING, NOTHING]
    assert view.locator("#charts b").all_inner_texts() == [NOTHING, "0", "0"]
    assert view.locator("#finding").inner_text() == "At 00:01:00, no work was finished."


def test_a_recording_in_which_no_work_ends_has_no_highest_average(show, tmp_path: Path) -> None:
    save(Recording([Visit("desk", 5, None, 500, "finished")], [], 0, 120), 60, tmp_path / "open")
    view = show(tmp_path / "open")
    assert view.locator("#charts .scale").first.locator("span").all_inner_texts() == [
        "00:00:00",
        "",
        "00:01:00",
    ]
    assert view.locator("#scale span").first.inner_text().split() == "about as usual or less longer".split()
    assert picture(view) == {"desk": ["empty"] * 2}


def test_an_average_of_nothing_is_not_an_unknown_one_and_fractions_leave_nothing_behind() -> None:
    assert [average(3, 0), average(None, 0), average(None, 2), average(3, None)] == [
        NOTHING,
        NOTHING,
        None,
        None,
    ]
    assert average(0.3 - 0.1 - 0.2, 1) == 0


def test_what_a_call_loses_needs_both_a_call_and_work_that_ended() -> None:
    """In the first slice a call is answered before its work is done, in the second only the work ends."""
    recording = Recording(
        [Visit("lab", 0, None, 7, "finished", on_calls=0)], [Call("desk", "lab", 0, 2)], 0, 15
    )
    (lab,) = [p for p in facts(recording.places(5), recording.links(5))["places"] if p["name"] == "lab"]
    assert (lab["wait"], lab["own"], lab["lost"]) == (
        [2, NOTHING, NOTHING],
        [NOTHING, 7, NOTHING],
        [NOTHING] * 3,
    )


def test_a_loss_of_nothing_is_zero_however_its_fractions_add_up() -> None:
    visits = [Visit("lab", at, None, at + 0.2, "finished", on_calls=0.2) for at in (0, 1, 2)]
    recording = Recording(visits, [Call("desk", "lab", at, 0.2) for at in (0, 1)], 0, 5)
    (lab,) = [p for p in facts(recording.places(5), recording.links(5))["places"] if p["name"] == "lab"]
    assert (str(lab["lost"]), str(lab["own"])) == ("[0.0]", "[0.0]")


def test_a_cell_that_is_not_a_number_is_refused(clinic_tables: Path) -> None:
    path = clinic_tables / "links.csv"
    path.write_text(re.sub(r",[\d.]+\n", ",NaN\n", path.read_text(), count=1))
    with pytest.raises(ValueError, match="JSON"):
        main(clinic_tables, clinic_tables / "page.html")


def test_a_place_without_records_is_unknown_and_nothing_is_zero(show, clinic_tables: Path) -> None:
    view = show(clinic_tables)
    assert [cell(view, LAB, c) for c in ("own", "elsewhere", "lost")] == ["unknown"] * 3
    assert cell(view, LAB, "wait") == "2,000 ms"
    assert "keeps no records" in (view.locator(f'#map [data-place="{LAB}"]').text_content() or "")
    assert cell(view, "nurse", "elsewhere") == "0 ms"


def test_work_that_is_longer_than_the_time_at_the_place_is_shown_as_it_is(show, clinic_tables: Path) -> None:
    view = show(clinic_tables)
    assert [cell(view, "nurse", c) for c in ("own", "worked")] == ["2,000 ms", "2,500 ms"]
    assert cell(view, "desk", "worked") == "unknown"


@pytest.mark.parametrize(
    ("file", "column", "unknown"),
    [
        ("slices", "arrived", {("desk", "calls")}),
        ("slices", "worked", {("doctor", "worked"), ("nurse", "worked")}),
        ("slices", "time_calls", {(p, c) for p in ("desk", "doctor", "nurse") for c in ("own", "elsewhere")}),
        (
            "slices",
            "time_inside",
            {("desk", "own"), ("doctor", "own"), ("nurse", "own"), ("doctor", "lost"), ("nurse", "lost")},
        ),
        ("links", "passed", {(p, "calls") for p in ("doctor", "nurse", LAB)}),
        ("links", "time", {(p, c) for p in ("doctor", "nurse") for c in ("wait", "lost")} | {(LAB, "wait")}),
    ],
)
def test_a_column_the_source_does_not_have_is_unknown_and_the_rest_is_shown(
    show, clinic_tables: Path, file: str, column: str, unknown: set[tuple[str, str]]
) -> None:
    path = clinic_tables / f"{file}.csv"
    path.write_text(path.read_text().replace(f",{column}", ",not_known", 1))

    view = show(clinic_tables)

    columns = ("calls", "wait", "own", "worked", "elsewhere", "lost")
    found = {
        (p, c) for p in ("desk", "doctor", "nurse", LAB) for c in columns if cell(view, p, c) == "unknown"
    }
    assert found == unknown | {(LAB, c) for c in ("own", "worked", "elsewhere", "lost")} | {
        ("desk", "worked")
    }
    arrows = set(view.locator("#map .count").all_text_contents())
    listed = {row.locator("td").all_text_contents()[2] for row in view.locator("#links tbody tr").all()}
    assert arrows == listed == ({"unknown"} if column == "passed" else {"1"})


def test_a_line_follows_its_values_and_breaks_where_one_is_unknown(show, clinic_tables: Path) -> None:
    path = clinic_tables / "slices.csv"
    rows = [line.split(",") for line in path.read_text().splitlines()]
    arrived = rows[0].index("arrived")
    desk = [row for row in rows if row[0] == "desk"]
    for row, value in zip(desk, ["0", "4", "2", "", "2"], strict=False):
        row[arrived] = value
    path.write_text("\n".join(",".join(row) for row in rows))

    view = show(clinic_tables)

    line = points(view.locator("#charts .plot").nth(1), MINUTES)
    bottom, top = line[0][2], line[1][2]
    middle = (bottom + top) / 2
    assert top < bottom
    assert line[:4] == [("M", 0, bottom), ("L", 1, top), ("L", 2, middle), ("M", 4, middle)]
    assert len(line) == MINUTES - 1


def test_work_that_takes_longer_than_its_call_loses_less_than_nothing(show, tmp_path: Path) -> None:
    visits = [
        Visit("desk", 0, None, 6, "finished", on_calls=5),
        Visit("lab", 1, None, 21, "finished", on_calls=0),
    ]
    save(Recording(visits, [Call("desk", "lab", 1, 5)], 0, 60), 60, tmp_path / "early")
    assert cell(show(tmp_path / "early"), "lab", "lost") == "-15 s"


def test_links_alone_are_a_page_too(show, clinic_tables: Path) -> None:
    path = clinic_tables / "slices.csv"
    path.write_text(path.read_text().splitlines()[0] + "\n")
    view = show(clinic_tables)
    assert view.locator("#map .silent").count() == 4
    assert cell(view, "nurse", "calls") == "2"


def test_the_whole_is_unknown_when_the_place_where_work_comes_in_keeps_no_records(
    show, clinic_tables: Path
) -> None:
    path = clinic_tables / "slices.csv"
    path.write_text(re.sub("^desk,.*\n", "", path.read_text(), flags=re.MULTILINE))
    view = show(clinic_tables)
    assert view.locator("#charts b").all_inner_texts() == ["unknown"] * 3
    assert view.locator("#charts .scale").first.locator("span").all_inner_texts() == [
        "08:00:00",
        "",
        "08:19:00",
    ]
    assert (
        view.locator("#finding").inner_text() == "At 08:00:00, the recording doesn't say how long work took."
    )
