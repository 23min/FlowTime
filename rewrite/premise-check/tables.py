"""FlowTime's input tables (rewrite/input-tables.md): visits, and the slices built from them.

Times are seconds from a moment the source chooses. None means the source does not say; 0 means none.
"""

import csv
import json
import math
from collections import defaultdict
from collections.abc import Iterable, Iterator
from dataclasses import astuple, dataclass, fields, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

type Outcome = Literal["finished", "failed", "left"]


@dataclass(frozen=True)
class Visit:
    """One piece of work at one place: when it arrived, when work on it began, and when it ended."""

    place: str
    arrived: float
    started: float | None
    ended: float
    outcome: Outcome | None  # None: it ended, and how is unknown
    server: str | None = None
    on_calls: float | None = None


@dataclass
class Slice:
    """What happened at one place in one slice of time; rewrite/input-tables.md defines each column."""

    start: float
    seconds: float
    arrived: int = 0
    finished: int = 0
    failed: int | None = 0
    left: int = 0
    inside: int = 0
    time_inside: float = 0
    time_waiting: float | None = 0
    time_calls: float | None = 0
    worked: float | None = 0
    servers: float | None = 0


def add[T: (int, float)](total: T | None, part: T | None) -> T | None:
    """A total is unknown as soon as one of its parts is."""
    return None if total is None or part is None else total + part


def less(total: float | None, part: float | None) -> float | None:
    """What is left of a total is unknown as soon as either is."""
    return None if total is None or part is None else total - part


def each(total: float | None, pieces: int | None) -> float | None:
    """The average per piece: unknown if either is, or if there are no pieces."""
    return total / pieces if total is not None and pieces else None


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
            row.failed = add(row.failed, None if v.outcome is None else v.outcome == "failed")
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


@dataclass(frozen=True)
class Call:
    """One place asking another for work: when it asked, and for how long it waited for the answer."""

    sender: str
    receiver: str
    made: float
    seconds: float


@dataclass
class Link:
    """What one place passed to another in one slice of time; rewrite/input-tables.md defines each column."""

    start: float
    seconds: float
    passed: int = 0
    answered: int = 0
    time: float = 0


@dataclass(frozen=True)
class Recording:
    """What a source recorded between two moments, before it is counted per slice."""

    visits: list[Visit]
    calls: list[Call]
    start: float
    end: float

    def places(self, seconds: float) -> dict[str, list[Slice]]:
        """Each place's slices, as many as fit in the recording."""
        by_place = defaultdict(list)
        for visit in self.visits:
            by_place[visit.place].append(visit)
        return {
            place: slices(visits, self.start, seconds, self.whole(seconds))
            for place, visits in by_place.items()
        }

    def links(self, seconds: float) -> dict[tuple[str, str], list[Link]]:
        """What each place passed to each other place, in the same slices."""
        count = self.whole(seconds)
        table: dict[tuple[str, str], list[Link]] = defaultdict(
            lambda: [Link(self.start + i * seconds, seconds) for i in range(count)]
        )
        for call in self.calls:
            rows = table[call.sender, call.receiver]
            made = math.floor((call.made - self.start) / seconds)
            answered = math.floor((call.made + call.seconds - self.start) / seconds)
            if 0 <= made < count:
                rows[made].passed += 1
            if 0 <= answered < count:
                rows[answered].answered += 1
                rows[answered].time += call.seconds
        return dict(table)

    def whole(self, seconds: float) -> int:
        return int((self.end - self.start) // seconds)


type Places = dict[str, list[Slice]]
type Links = dict[tuple[str, str], list[Link]]


def save(recording: Recording, seconds: float, folder: Path) -> None:
    """Count a recording per slice and write the tables."""
    write(recording.places(seconds), recording.links(seconds), folder)


def write(places: Places, links: Links, folder: Path) -> None:
    """Write slices.csv and links.csv. Each slice's start is in seconds since 1970, in UTC."""

    def table(
        name: str, keys: tuple[str, ...], row_type: type[Slice] | type[Link], rows: Iterable[tuple]
    ) -> None:
        with (folder / name).open("w", newline="") as file:
            lines = csv.writer(file, lineterminator="\n")
            lines.writerow([*keys, *(field.name for field in fields(row_type))])
            for key, row in rows:
                start, *values = astuple(row)
                moment = datetime.fromtimestamp(start, UTC).isoformat().replace("+00:00", "Z")
                lines.writerow([*key, moment, *(v if v is None else round(v, 6) for v in values)])

    folder.mkdir(parents=True, exist_ok=True)
    table(
        "slices.csv", ("place",), Slice, (((place,), row) for place, rows in places.items() for row in rows)
    )
    table("links.csv", ("from", "to"), Link, ((pair, row) for pair, rows in links.items() for row in rows))


def load(folder: Path) -> tuple[Places, Links]:
    """Read slices.csv and links.csv. An empty cell and a missing column are None, also where the types above
    promise a number: they describe what `Recording` counts, and another source may know less."""

    def read[T: (Slice, Link)](
        name: str, keys: tuple[str, ...], row_type: type[T]
    ) -> Iterator[tuple[list[str], T]]:
        names = [field.name for field in fields(row_type) if field.name != "start"]
        with (folder / name).open(newline="") as file:
            for row in csv.DictReader(file):
                values: dict[str, Any] = {n: json.loads(row[n]) if row.get(n) else None for n in names}
                yield (
                    [row[k] for k in keys],
                    row_type(datetime.fromisoformat(row["start"]).timestamp(), **values),
                )

    places: Places = defaultdict(list)
    for (place,), row in read("slices.csv", ("place",), Slice):
        places[place].append(row)
    links: Links = defaultdict(list)
    for (sender, receiver), row in read("links.csv", ("from", "to"), Link):
        links[sender, receiver].append(row)
    return dict(places), dict(links)


def calls_to(links: Links) -> dict[str, list[Link]]:
    """For each place that is called, all its callers' links added up."""
    together: dict[str, list[Link]] = {}
    for (_, receiver), rows in links.items():
        so_far = together.get(receiver, [Link(row.start, row.seconds) for row in rows])
        together[receiver] = [
            replace(
                a,
                passed=add(a.passed, b.passed),
                answered=add(a.answered, b.answered),
                time=add(a.time, b.time),
            )
            for a, b in zip(so_far, rows, strict=True)
        ]
    return together


def lost_per_call(places: Places, links: Links) -> dict[str, list[float | None]]:
    """For each place that is called, slice by slice: how much longer its callers wait for a call than its
    work takes. That time goes by on the way there and back, or before the place notices the call. These are
    averages, so a few callers who lose much look like many who lose little."""
    lost = {}
    for place, calls in calls_to(links).items():
        waits = [each(call.time, call.answered) for call in calls]
        works = [each(row.time_inside, row.finished) for row in places.get(place, [])] or [None] * len(calls)
        lost[place] = [less(wait, work) for wait, work in zip(waits, works, strict=True)]
    return lost
