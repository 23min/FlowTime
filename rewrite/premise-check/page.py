"""Draw FlowTime's tables (rewrite/input-tables.md) as one page: who asks whom, and where the time goes.

uv run page.py TABLES_FOLDER PAGE_FILE

TABLES_FOLDER holds slices.csv and links.csv. PAGE_FILE is one HTML file that needs nothing else.
"""

import json
import sys
from collections import defaultdict
from functools import reduce
from graphlib import TopologicalSorter
from pathlib import Path
from statistics import mean, median

from tables import Link, Links, Places, add, calls_to, each, less, load, lost_per_call

TEMPLATE = Path(__file__).with_name("page.html")
NOTHING = "–"

type Point = tuple[int, float]  # a column, counted from the left, and a height from 0 at the top to 1
type Pair = tuple[str, str]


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


def average(total: float | None, pieces: int | None) -> float | str | None:
    """What one piece of work took. None is unknown, and NOTHING means that there was no work to ask about."""
    if pieces == 0:
        return NOTHING
    value = each(total, pieces)
    # Rounding drops what adding fractions leaves behind, and adding 0.0 turns -0 into 0.
    return None if value is None else round(value, 9) + 0.0


def stands_out(lost: list[float | None], calls: list[Link], whole: list[float | None]) -> list[bool]:
    """In which slices more than half of `whole`, the time that all finished work had taken, is lost on the
    way to one place, on top of what was usual at first: the median over a tenth of the slices, the first in
    which it is known.

    Where callers don't wait for all the work, less than nothing is lost; that counts as nothing.
    It goes wrong where work often finishes in a later slice than its calls, or makes several calls at once,
    and where a place that others ask also takes in work of its own.
    """
    usual = max(0, median([x for x in lost if x is not None][: max(1, len(lost) // 10)] or [0]))
    return [
        loss is not None and bool(total) and (loss - usual) * call.answered > total / 2
        for loss, call, total in zip(lost, calls, whole, strict=True)
    ]


def facts(places: Places, links: Links) -> dict:
    """What the page shows, slice by slice. None is unknown."""
    rows = next(iter((places | links).values()))
    where, paths = layout(list(places), list(links))
    calls, lost = calls_to(links), lost_per_call(places, links)
    first = [place for place in where if place not in calls]

    def coming_in(column: str) -> list:
        """The total of a column over the places that nobody asks, which is where work enters."""
        parts = [
            [getattr(row, column) for row in places.get(place, [])] or [None] * len(rows) for place in first
        ]
        return [reduce(add, now, 0) for now in zip(*parts, strict=True)]

    whole, finished = coming_in("time_inside"), coming_in("finished")

    def shown(place: str) -> dict:
        own, asked = places.get(place, []), calls.get(place, [])
        ended = [row.finished for row in own] or [None] * len(rows)
        return {
            "name": place,
            "at": where[place],
            "records": place in places,
            "asked": place in calls,
            "calls": [call.passed for call in asked] or [row.arrived for row in own],
            "wait": [average(call.time, call.answered) for call in asked],
            "work": [average(row.time_inside, row.finished) for row in own],
            "own": [average(less(row.time_inside, row.time_calls), row.finished) for row in own],
            "elsewhere": [average(row.time_calls, row.finished) for row in own],
            "lost": [
                NOTHING if 0 in (call.answered, n) else average(loss, 1)
                for loss, call, n in zip(lost.get(place, []), asked, ended, strict=False)
            ],
            "standsOut": stands_out(lost[place], asked, whole) if asked else [False] * len(rows),
        }

    return {
        "starts": [row.start for row in rows],
        "seconds": rows[0].seconds,
        "whole": {
            "arrived": coming_in("arrived"),
            "inside": coming_in("inside"),
            "time": [average(total, n) for total, n in zip(whole, finished, strict=True)],
        },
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


def main(tables: Path, page: Path) -> None:
    data = json.dumps(facts(*load(tables)), separators=(",", ":"), allow_nan=False).replace("<", "\\u003c")
    page.write_text(TEMPLATE.read_text().replace("{{FACTS}}", data))


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
