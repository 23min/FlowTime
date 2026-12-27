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

from tables import Links, Places, add, calls_to, each, load, lost_per_call

TEMPLATE = Path(__file__).with_name("page.html")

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

    def stands_out(place: str) -> list[bool]:
        """Whether more than half of all the time spent in a slice is lost on the way to this place, on top of
        what was usual at first: the median over a tenth of the slices, the first in which it is known."""
        if place not in calls:
            return [False] * len(rows)
        usual = median([x for x in lost[place] if x is not None][: max(1, len(rows) // 10)] or [0])
        return [
            loss is not None and total is not None and (loss - usual) * call.answered > total / 2
            for loss, call, total in zip(lost[place], calls[place], whole, strict=True)
        ]

    def shown(place: str) -> dict:
        own, asked = places.get(place), calls.get(place)
        return {
            "name": place,
            "at": where[place],
            "records": own is not None,
            "asked": asked is not None,
            "calls": [call.passed for call in asked] if asked else [row.arrived for row in own or []],
            "wait": [each(call.time, call.answered) for call in asked or []],
            "work": [each(row.time_inside, row.finished) for row in own or []],
            "elsewhere": [each(row.time_calls, row.finished) for row in own or []],
            "lost": lost.get(place, []),
            "standsOut": stands_out(place),
        }

    return {
        "starts": [row.start for row in rows],
        "seconds": rows[0].seconds,
        "whole": {
            "arrived": coming_in("arrived"),
            "inside": coming_in("inside"),
            "time": [each(total, n) for total, n in zip(whole, finished, strict=True)],
        },
        "places": [shown(place) for place in where],
        "links": [
            {
                "from": sender,
                "to": receiver,
                "path": paths[sender, receiver],
                "calls": [row.passed for row in link],
                "wait": [each(row.time, row.answered) for row in link],
            }
            for (sender, receiver), link in links.items()
        ],
    }


def main(tables: Path, page: Path) -> None:
    data = json.dumps(facts(*load(tables)), separators=(",", ":")).replace("<", "\\u003c")
    page.write_text(TEMPLATE.read_text().replace("{{FACTS}}", data))


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
