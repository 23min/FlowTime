"""Tests for page.py: a real browser opens the page, and what it shows is compared with the tables.

They need a browser: uv run playwright install --only-shell chromium, and once, for its system libraries,
uv run playwright install-deps chromium. The tests on the incident also need its recording; see test_shop.py.

Run from this folder: uv run pytest
"""

import re
from collections.abc import Callable, Iterator
from graphlib import CycleError
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Error, Page, sync_playwright

import shop
from page import layout, main
from tables import Call, Recording, Visit, load, save

INCIDENT = Path(__file__).parent / "data" / "re2ob_productcatalogservice_delay_1"
LAB = "lab </script>"  # a name may hold anything
MINUTES = 20


def clinic(slow_from: int = MINUTES // 2) -> Recording:
    """One patient a minute. The desk asks the doctor, who asks a nurse, and then the lab, which keeps no
    records, and the nurse. From minute `slow_from` on the nurse takes 20 seconds longer to notice."""
    start = 1772438400  # 2 March 2026, 08:00 UTC
    visits, calls = [], []
    for minute in range(MINUTES):
        t, slow = start + 60 * minute, 20 if minute >= slow_from else 0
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
def show(browser: Browser, tmp_path: Path) -> Iterator[Callable[[Path], Page]]:
    """Opens the page of a folder of tables. The page may not fail, or ask for anything but itself."""
    view = browser.new_page(viewport={"width": 1200, "height": 900})
    view.set_default_timeout(5000)
    trouble: list[str] = []
    view.on("pageerror", lambda error: trouble.append(str(error)))
    view.on("request", lambda request: trouble.append(request.url) if request.url != view.url else None)

    def open_page(tables: Path) -> Page:
        main(tables, tmp_path / "page.html")
        view.goto((tmp_path / "page.html").as_uri())
        trouble.clear()
        view.reload()
        return view

    yield open_page
    drawn = view.content()
    view.close()
    assert "NaN" not in drawn
    assert trouble == []


@pytest.fixture
def clinic_tables(tmp_path: Path) -> Path:
    save(clinic(), 60, tmp_path / "clinic")
    return tmp_path / "clinic"


@pytest.fixture(scope="module")
def incident_tables(tmp_path_factory: pytest.TempPathFactory) -> Path:
    if not INCIDENT.exists():
        pytest.skip("the recording is not committed")
    folder = tmp_path_factory.mktemp("incident")
    save(shop.read(INCIDENT), shop.SECONDS, folder)
    return folder


@pytest.fixture(params=["clinic", "incident"])
def tables(request: pytest.FixtureRequest) -> Path:
    return request.getfixturevalue(f"{request.param}_tables")


def cell(view: Page, place: str, column: str) -> str:
    row = view.locator("#places tr").filter(has=view.locator(".name", has_text=place))
    return row.locator(f".{column}").inner_text()


def seconds(text: str) -> float | None:
    """A time as the page writes it: "1,170 ms", "30 s", "25 min" or "unknown"."""
    if text == "unknown":
        return None
    number, unit = text.split()
    return float(number.replace(",", "")) * {"ms": 0.001, "s": 1, "min": 60}[unit]


def per_piece(total, pieces) -> float | None:
    return total / pieces if pieces and total is not None else None


def close(value: float | None):
    """The page writes two digits or more."""
    return None if value is None else pytest.approx(value, rel=0.06, abs=1e-9)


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


def test_who_asks_stands_left_of_whom_it_asks_and_no_two_places_overlap(show, tables: Path) -> None:
    view = show(tables)
    box = {}
    for place in view.locator("#map [data-place]").all():
        box[place.get_attribute("data-place")] = place.locator(".box").bounding_box()
    for sender, receiver in load(tables)[1]:
        assert box[sender]["x"] + box[sender]["width"] < box[receiver]["x"]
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


@pytest.mark.parametrize("at", [0.0, 0.3, 0.7, 1.0])
def test_every_number_is_that_of_the_chosen_slice(show, tables: Path, at: float) -> None:
    view = show(tables)
    places, links = load(tables)
    count = len(next(iter(places.values())))
    i = round(at * (count - 1))

    view.locator("#slice").fill(str(i))

    for name in set(places) | {receiver for _, receiver in links}:
        asked = [rows[i] for (_, receiver), rows in links.items() if receiver == name]
        if asked:
            assert cell(view, name, "calls") == f"{sum(row.passed for row in asked):,}"
            wait = per_piece(sum(row.time for row in asked), sum(row.answered for row in asked))
            assert seconds(cell(view, name, "wait")) == close(wait)
        if name in places:
            row = places[name][i]
            took, elsewhere = (
                per_piece(row.time_inside, row.finished),
                per_piece(row.time_calls, row.finished),
            )
            assert seconds(cell(view, name, "elsewhere")) == close(elsewhere)
            own = None if took is None or elsewhere is None else took - elsewhere
            assert seconds(cell(view, name, "own")) == close(own)
            if not cell(view, name, "name").startswith("▲"):
                note = view.locator(f'#map [data-place="{name}"]').text_content() or ""
                assert note == f"{name}own work {cell(view, name, 'own')}"
    for (sender, receiver), rows in links.items():
        arrow = view.locator(f'#map [data-from="{sender}"][data-to="{receiver}"] .count')
        assert arrow.text_content() == f"{rows[i].passed:,}"
    listed = [row.locator("td").all_text_contents() for row in view.locator("#links tbody tr").all()]
    assert [(*pair, calls, seconds(wait)) for *pair, calls, wait in listed] == [
        (*pair, f"{rows[i].passed:,}", close(per_piece(rows[i].time, rows[i].answered)))
        for pair, rows in links.items()
    ]

    (first,) = set(places) - {receiver for _, receiver in links}
    row = places[first][i]
    took, arrived, inside = view.locator("#charts b").all_inner_texts()
    assert seconds(took) == close(per_piece(row.time_inside, row.finished))
    assert (arrived, inside) == (f"{row.arrived:,}", f"{row.inside:,}")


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


# Where time is lost


def test_only_the_place_whose_callers_lose_time_stands_out_and_only_while_they_do(
    show, clinic_tables: Path
) -> None:
    """The doctor and the desk take longer too, but only because the nurse keeps them waiting."""
    view = show(clinic_tables)
    assert view.locator("#now").inner_text() == "08:10:00", "the page opens where something stands out"
    assert marked(view) == ({"nurse"}, {("doctor", "nurse"), ("desk", "nurse")})
    assert view.locator("#finding").inner_text() == (
        "At 08:10:00, work took 56 s from start to finish. Most of that is lost on the way to nurse: "
        "callers wait 24 s for a call, and the work there takes 2,000 ms."
    )
    assert "22 s lost per call" in (view.locator('#map [data-place="nurse"]').text_content() or "")
    assert view.locator("#charts .scale").first.locator("span").all_inner_texts()[1] == "highest 56 s"
    assert view.locator("#charts .plot").first.locator(".span").count() == MINUTES // 2

    view.locator("#slice").fill("9")
    assert marked(view) == (set(), set())
    assert view.locator("#finding").inner_text() == (
        "At 08:09:00, work took 16 s from start to finish. "
        "No place stands out compared with the start of the recording."
    )


def test_time_that_was_lost_from_the_start_does_not_stand_out(show, tmp_path: Path) -> None:
    save(clinic(slow_from=0), 60, tmp_path / "slow")
    view = show(tmp_path / "slow")
    assert view.locator("#now").inner_text() == "08:00:00"
    assert view.locator(".marked, .span").count() == 0


def test_the_incident_points_at_the_catalogue_in_every_slice_of_the_fault_and_never_before(
    show, incident_tables: Path
) -> None:
    view = show(incident_tables)
    fault = 72  # 12 of the 24 minutes
    for i in range(144):
        view.locator("#slice").fill(str(i))
        places, links = marked(view)
        assert places == ({"productcatalogservice"} if i >= fault else set())
        assert {receiver for _, receiver in links} == places
        assert len(links) == (3 if i >= fault else 0)


# What is unknown


def test_a_place_without_records_is_unknown_and_nothing_is_zero(show, clinic_tables: Path) -> None:
    view = show(clinic_tables)
    assert [cell(view, LAB, c) for c in ("own", "elsewhere", "lost")] == ["unknown"] * 3
    assert cell(view, LAB, "wait") == "2,000 ms"
    assert "keeps no records" in (view.locator(f'#map [data-place="{LAB}"]').text_content() or "")
    assert cell(view, "nurse", "elsewhere") == "0 ms"


@pytest.mark.parametrize(
    ("file", "column", "unknown"),
    [
        ("slices", "arrived", {("desk", "calls")}),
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

    columns = ("calls", "wait", "own", "elsewhere", "lost")
    found = {
        (p, c) for p in ("desk", "doctor", "nurse", LAB) for c in columns if cell(view, p, c) == "unknown"
    }
    assert found == unknown | {(LAB, "own"), (LAB, "elsewhere"), (LAB, "lost")}


def test_a_line_follows_its_values_and_breaks_where_one_is_unknown(show, clinic_tables: Path) -> None:
    path = clinic_tables / "slices.csv"
    rows = [line.split(",") for line in path.read_text().splitlines()]
    arrived = rows[0].index("arrived")
    desk = [row for row in rows if row[0] == "desk"]
    for row, value in zip(desk, ["0", "4", "2", "", "2"], strict=False):
        row[arrived] = value
    path.write_text("\n".join(",".join(row) for row in rows))

    view = show(clinic_tables)

    line = view.locator("#charts .series").nth(1).get_attribute("d") or ""
    points = [(c, float(y)) for c, y in re.findall(r"([ML])\S+ ([\d.]+)", line)]
    bottom, top = points[0][1], points[1][1]
    assert top < bottom
    assert points[:4] == [("M", bottom), ("L", top), ("L", (bottom + top) / 2), ("M", (bottom + top) / 2)]
    assert len(points) == MINUTES - 1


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
