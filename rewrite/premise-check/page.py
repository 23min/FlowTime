"""Draw FlowTime's tables (rewrite/input-tables.md) as a page: who asks whom, and where the time goes. A
second page beside it shows the same in drawings.

uv run page.py TABLES_FOLDER PAGE_FILE [SECOND_TABLES_FOLDER]
uv run page.py RECORDINGS_FILE PAGES_FOLDER

TABLES_FOLDER holds slices.csv and links.csv. PAGE_FILE is one HTML file that needs nothing else. The page
with the drawings is another one, with "-drawings" added to the name. The second folder, if given, holds the
tables of a recording that shows what is usual.

RECORDINGS_FILE is a CSV file with a row for each recording: its `name`, the folder with its `tables`, and
in `usual` the folder of a recording that shows what is usual, or nothing. Folders are looked up from where
the file is. Each recording gets its pages, and the drawings get a button for each recording.
"""

import csv
import json
import re
import sys
from collections import defaultdict
from collections.abc import Iterable
from functools import reduce
from graphlib import TopologicalSorter
from html import escape
from pathlib import Path
from statistics import mean, median
from urllib.parse import quote

from tables import Links, Places, add, calls_to, each, less, load, lost_per_call

HERE = Path(__file__).parent
NOTHING = "–"

type Point = tuple[int, float]  # a column, counted from the left, and a height from 0 at the top to 1
type Pair = tuple[str, str]
type Average = float | str | None  # None is unknown, and NOTHING means that there was no work to ask about


def layout(places: list[str], pairs: list[Pair]) -> tuple[dict[str, Point], dict[Pair, list[Point]]]:
    """Where each place stands, and the points each link passes through.

    A place stands one column to the right of the last place that asks it. A link that skips a column gets a
    spot there like a place, so that it passes between the places. Raises graphlib.CycleError if places ask
    each other in a circle.
    """
    callers: dict[str, set[str]] = {place: set() for place in places}
    for sender, receiver in pairs:
        callers.setdefault(sender, set())
        callers.setdefault(receiver, set()).add(sender)
    column: dict = {}
    for place in TopologicalSorter(callers).static_order():
        column[place] = max((column[caller] + 1 for caller in callers[place]), default=0)

    paths = {}
    beside = defaultdict(list)
    for sender, receiver in pairs:
        spots = {(sender, receiver, i): i for i in range(column[sender] + 1, column[receiver])}
        column |= spots
        path = paths[sender, receiver] = [sender, *spots, receiver]
        for left, right in zip(path, path[1:], strict=False):
            beside[left].append(right)
            beside[right].append(left)

    height = {}
    stacks = [[x for x in column if column[x] == i] for i in range(max(column.values()) + 1)]
    for _ in range(20):  # moves everything towards what it is linked to, which untangles most crossings
        for stack in stacks:
            stack.sort(key=lambda x: mean([height.get(y, 0.5) for y in beside[x]] or [0.5]))
            height |= {x: (i + 0.5) / len(stack) for i, x in enumerate(stack)}
    at = {x: (column[x], height[x]) for x in column}
    return {place: at[place] for place in callers}, {
        pair: [at[x] for x in path] for pair, path in paths.items()
    }


def average(total: float | None, pieces: int | None) -> Average:
    """What one piece of work took."""
    if pieces == 0:
        return NOTHING
    value = each(total, pieces)
    # Rounding drops what adding fractions leaves behind, and adding 0.0 turns -0 into 0.
    return None if value is None else round(value, 9) + 0.0


def names(places: Places, links: Links) -> list[str]:
    """Every place, also one that is only known from the calls to it."""
    return list(dict.fromkeys([*places, *(name for pair in links for name in pair)]))


def coming_in(places: Places, links: Links, column: str) -> list:
    """The total of a column over the places that nobody asks, which is where work comes in."""
    count = len(next(iter((places | links).values())))
    asked = {receiver for _, receiver in links}
    parts = [
        [getattr(row, column) for row in places.get(place, [])] or [None] * count
        for place in names(places, links)
        if place not in asked
    ]
    return [reduce(add, now, 0) for now in zip(*parts, strict=True)]


def shares(places: Places, links: Links) -> tuple[list[Average], dict[str, list[Average]]]:
    """How long work took on average from start to finish, slice by slice, and each place's part of that.

    A place's part is how long its callers wait for it, less the time it waits for others itself. Where work
    comes in, it is the time work spends there, less the same. The parts add up to the whole, apart from work
    that crosses the edge of a slice. A place without records gets all of its callers' wait, because nothing
    says whom it asked.

    The parts are wrong for a place that asks several others at once or doesn't wait for their answer, and
    for one that others ask while it also takes in work of its own.
    """
    finished, inside = (coming_in(places, links, column) for column in ("finished", "time_inside"))
    unknown, nothing = [None] * len(finished), [0] * len(finished)
    calls = calls_to(links)
    parts = {}
    for place in names(places, links):
        rows = places.get(place, [])
        took = [call.time for call in calls.get(place, [])] or [row.time_inside for row in rows] or unknown
        waited = [row.time_calls for row in rows] or nothing
        parts[place] = [average(less(a, b), n) for a, b, n in zip(took, waited, finished, strict=True)]
    return [average(total, n) for total, n in zip(inside, finished, strict=True)], parts


def number(value: Average) -> float | None:
    return value if isinstance(value, float) else None


def usual(values: list[Average], slices: Iterable[int]) -> float | None:
    """The middle value of the numbers in these slices."""
    known = [x for x in (number(values[i]) for i in slices) if x is not None]
    return median(known) if known else None


def explain(extra: float, more: dict[str, float | None]) -> set[str]:
    """The fewest places that together took more than half of the extra time, from how much more than usual
    each place took. It is nobody if all the places of which that is known didn't take so much."""
    known = {place: x for place, x in more.items() if x is not None}
    found: set[str] = set()
    explained = 0.0
    for place in sorted(known, key=lambda place: -known[place]):
        found.add(place)
        explained += known[place]
        if explained > extra / 2:
            return found
    return set()


def period(tables: tuple[Places, Links]) -> tuple[float, float]:
    """When a recording starts, and when it ends."""
    rows = next(iter((tables[0] | tables[1]).values()))
    return rows[0].start, rows[-1].start + rows[-1].seconds


def facts(places: Places, links: Links, second: tuple[Places, Links] | None = None) -> dict:
    """What the page shows, slice by slice. None is unknown.

    Places stand out while work takes more than twice as long as usual. What is usual comes from the first
    tenth of the recording, counted from the first slice in which work finished, or from a second one. Nobody
    stands out in a slice where the places' parts add up to far more than the whole: calls ended there whose
    work did not, so the parts say little about the work that did."""
    rows = next(iter((places | links).values()))
    where, paths = layout(list(places), list(links))
    calls, lost = calls_to(links), lost_per_call(places, links)

    whole, parts = shares(places, links)
    normal_whole, normal_parts = shares(*second) if second else (whole, parts)
    ended = [i for i, time in enumerate(normal_whole) if number(time) is not None]
    first = ended if second else [i for i in ended if i < ended[0] + max(1, len(rows) // 10)]
    normal = usual(normal_whole, first)
    normally = {
        place: usual(normal_parts[place], first) if place in normal_parts else None for place in where
    }
    extra = [less(number(time), normal) for time in whole]
    delayed = [x is not None and normal is not None and x > normal for x in extra]

    def added(i: int) -> dict[str, float | None]:
        """How much longer than usual each place took in slice i. It is unknown for all of them if their parts
        add up to more than the whole by over half of the extra time, or of the usual time if that is more."""
        time, part = number(whole[i]), {place: number(parts[place][i]) for place in where}
        known = sum(x for x in part.values() if x is not None)
        # The averages are rounded, and to a millionth of a second their errors don't add up to anything.
        if time is None or normal is None or round(known - time - max(time - normal, normal) / 2, 6) > 0:
            return dict.fromkeys(where)
        return {place: less(part[place], normally[place]) for place in where}

    more = [added(i) for i in range(len(rows))]
    slow = [
        explain(x, now) if x and late else set() for x, now, late in zip(extra, more, delayed, strict=True)
    ]

    def shown(place: str) -> dict:
        own, asked = places.get(place, []), calls.get(place, [])
        ended = [row.finished for row in own] or [None] * len(rows)
        return {
            "name": place,
            "at": where[place],
            "records": place in places,
            "asked": place in calls,
            "calls": [call.passed for call in asked] or [row.arrived for row in own],
            "part": parts[place],
            "usual": normally[place],
            "extra": [now[place] for now in more],
            "standsOut": [place in now for now in slow],
            "wait": [average(call.time, call.answered) for call in asked],
            "own": [average(less(row.time_inside, row.time_calls), row.finished) for row in own],
            "worked": [average(row.worked, row.finished) for row in own],
            "elsewhere": [average(row.time_calls, row.finished) for row in own],
            "lost": [
                NOTHING if 0 in (call.answered, n) else average(loss, 1)
                for loss, call, n in zip(lost.get(place, []), asked, ended, strict=False)
            ],
        }

    return {
        "starts": [row.start for row in rows],
        "seconds": rows[0].seconds,
        "whole": {
            "arrived": coming_in(places, links, "arrived"),
            "inside": coming_in(places, links, "inside"),
            "time": whole,
            "usual": normal,
            "extra": extra,
            "delayed": delayed,
        },
        "second": second and period(second),
        "places": [shown(place) for place in sorted(where, key=lambda place: where[place])],
        "links": [
            {
                "from": sender,
                "to": receiver,
                "path": paths[sender, receiver],
                "calls": [row.passed for row in link],
                "wait": [average(row.time, row.answered) for row in link],
            }
            for (sender, receiver), link in links.items()
        ],
    }


def drawings_beside(page: Path) -> Path:
    """Where the page with the drawings goes."""
    return page.with_stem(f"{page.stem}-drawings")


def filled(template: str, **values: str) -> str:
    """A page that needs nothing else: its template, with these values and the scripts it names put in."""

    def value(name: re.Match[str]) -> str:
        return values[name[1]] if name[1] in values else (HERE / name[1]).read_text()

    return re.sub(r"{{([\w./]+)}}", value, (HERE / template).read_text())


def button(name: str, page: Path, here: bool) -> str:
    """A link to the drawings of a recording."""
    current = ' aria-current="page"' if here else ""
    return f'<a href="{drawings_beside(page).name}"{current}>{escape(name)}</a>'


def main(
    tables: Path, page: Path, second: Path | None = None, *, recordings: dict[str, Path] | None = None
) -> None:
    """Writes the pages of one recording. `recordings` says where the base page of each recording goes."""
    shown = facts(*load(tables), load(second) if second else None)
    data = json.dumps(shown, separators=(",", ":"), allow_nan=False).replace("<", "\\u003c")
    drawings = drawings_beside(page)
    buttons = "".join(button(name, other, other == page) for name, other in (recordings or {}).items())
    page.write_text(filled("page.html", FACTS=data, BESIDE=quote(drawings.name)))
    drawings.write_text(filled("drawings.html", FACTS=data, BESIDE=quote(page.name), RECORDINGS=buttons))


def every(recordings: Path, folder: Path) -> None:
    """Writes the pages of every recording in the file."""
    with recordings.open(newline="") as file:
        rows = list(csv.DictReader(file))
    stems = {row["name"]: re.sub(r"\W+", "-", row["name"].lower()).strip("-") for row in rows}
    if not all(stems.values()):
        raise ValueError("a recording has a name with neither a letter nor a digit")
    pages = {name: folder / f"{stem}.html" for name, stem in stems.items()}
    if len({*pages.values(), *map(drawings_beside, pages.values())}) < 2 * len(rows):
        raise ValueError("two recordings have names that would give the same file")
    folder.mkdir(parents=True, exist_ok=True)
    beside = recordings.parent
    for row in rows:
        second = beside / row["usual"] if row["usual"] else None
        main(beside / row["tables"], pages[row["name"]], second, recordings=pages if len(rows) > 1 else None)


if __name__ == "__main__":
    first, *others = map(Path, sys.argv[1:])
    (every if first.is_file() else main)(first, *others)
