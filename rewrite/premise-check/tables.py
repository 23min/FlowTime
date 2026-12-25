"""FlowTime's input tables (rewrite/input-tables.md): visits, and the slices built from them.

Times are seconds from a moment the source chooses. None means the source does not say; 0 means none.
"""

import math
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class Visit:
    """One piece of work at one place: when it arrived, when work on it began, and when it ended."""

    place: str
    arrived: float
    started: float | None
    ended: float
    outcome: Literal["finished", "failed", "left"]
    server: str | None = None
    on_calls: float | None = None


@dataclass
class Slice:
    """What happened at one place in one slice of time; rewrite/input-tables.md defines each column."""

    start: float
    seconds: float
    arrived: int = 0
    finished: int = 0
    failed: int = 0
    left: int = 0
    inside: int = 0
    time_inside: float = 0
    time_waiting: float | None = 0
    time_calls: float | None = 0
    worked: float | None = 0
    servers: int | None = 0


def add(total: float | None, part: float | None) -> float | None:
    """A total is unknown as soon as one of its parts is."""
    return None if total is None or part is None else total + part


def slices(visits: Iterable[Visit], start: float, seconds: float, count: int) -> list[Slice]:
    """One place's visits as `count` equal slices. A moment on a boundary belongs to the later slice."""
    visits = list(visits)
    table = [Slice(start + i * seconds, seconds) for i in range(count)]
    busy: list[set[str]] = [set() for _ in table]

    def index(moment: float) -> int:
        return math.floor((moment - start) / seconds)

    def between(first: int, last: int) -> range:
        return range(max(first, 0), min(last, count))

    for v in visits:
        arriving, ending = index(v.arrived), index(v.ended)
        for i in between(arriving, arriving + 1):
            table[i].arrived += 1
        for i in between(arriving, ending):
            table[i].inside += 1
        if v.outcome == "left":
            for i in between(ending, ending + 1):
                table[i].left += 1
            continue
        for i in between(ending, ending + 1):
            row = table[i]
            row.finished += 1
            row.failed += v.outcome == "failed"
            row.time_inside += v.ended - v.arrived
            row.time_waiting = add(row.time_waiting, None if v.started is None else v.started - v.arrived)
            row.time_calls = add(row.time_calls, v.on_calls)
        for i in between(arriving if v.started is None else index(v.started), ending + 1):
            row = table[i]
            if v.started is None:
                row.worked = None
                continue
            part = min(v.ended, row.start + seconds) - max(v.started, row.start)
            row.worked = add(row.worked, part)
            if part > 0 and v.server is not None:
                busy[i].add(v.server)

    named = any(v.server is not None for v in visits)
    for row, servers in zip(table, busy, strict=True):
        row.servers = len(servers) if named else None
    return table
