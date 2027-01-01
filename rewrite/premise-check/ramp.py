"""The lab's rising load, calculated and compared with what was recorded (rewrite/spec.md, Stage A, step A3).

What a service is like is learned from one recording. From the other come only its arrivals and its limit.
Times are in seconds. A slice's time is a total: that of all the requests that arrived in it, together.
"""

import random
from collections.abc import Sequence
from dataclasses import dataclass

from made_up import serve
from service import PERIOD, run_limited
from tables import Links, Places, Recording, Slice, calls_to, each, less

CORES = 6  # of the lab's machine
SPREAD = 0.5  # the standard deviation of a request's work, as a share of its average (M-0076)


@dataclass(frozen=True)
class Learned:
    """What a service is like, per request."""

    unhindered: float  # its own time when nothing waits
    work: float  # CPU seconds


def whole(rows: Sequence[Slice]) -> list[int]:
    """The slices with work in them, without the first and the last, which can be cut off."""
    return [i for i, row in enumerate(rows) if row.arrived][1:-1]


def own_time(places: Places, links: Links, place: str) -> list[float | None]:
    """A service's mean time per request in each slice, less the calls it makes. It counts from when its
    caller asks, or from when the request arrives if no service calls it."""
    rows = places[place]
    called = calls_to(links).get(place)
    if called:
        times = [each(call.time, call.answered) for call in called]
    else:
        times = [each(row.time_inside, row.finished) for row in rows]
    return [less(time, each(row.time_calls, row.finished)) for time, row in zip(times, rows, strict=True)]


def learn(places: Places, links: Links, place: str) -> Learned:
    """The time without waiting comes from the slices in which the service uses less than half its limit, and
    the work from the others."""
    rows, times = places[place], own_time(places, links, place)
    quiet, busy = [], []
    for i in whole(rows):
        row, time = rows[i], times[i]
        if row.worked is not None and row.servers is not None and time is not None:
            if row.worked / row.seconds < row.servers / 2:
                quiet.append((time * row.finished, row.finished))
            else:
                busy.append((row.worked, row.finished))
    if not quiet or not busy:
        raise ValueError(f"{place} has to be both below half its limit and above it, to learn from")
    (time, calm), (work, rushed) = (map(sum, zip(*part, strict=True)) for part in (quiet, busy))
    return Learned(time / calm, work / rushed)


def limit_of(rows: Sequence[Slice]) -> float:
    """The CPU cores that a service may use."""
    [*limits] = {row.servers for row in rows if row.servers is not None}
    if len(limits) != 1:
        raise ValueError(f"one CPU limit is needed, and the recording has {sorted(limits)}")
    return limits[0]


def calculate(arrived: Sequence[int], seconds: float, learned: Learned, limit: float) -> list[float]:
    """Each slice's time by the formula, with the work left over carried from slice to slice."""
    state, times = [1.0], []
    for requests in arrived:
        stretch = run_limited(
            state, requests / seconds, learned.work, SPREAD, limit, CORES, round(seconds / PERIOD)
        )
        state = stretch.state
        times.append(requests * learned.unhindered + stretch.waiting)
    return times


def scatter(arrived: Sequence[int], seconds: float, run: int) -> list[float]:
    """Exactly the given number of requests in each slice, at random moments."""
    rng = random.Random(f"moments of run {run}")
    return sorted((i + rng.random()) * seconds for i, n in enumerate(arrived) for _ in range(n))


def moments(recording: Recording, place: str) -> list[float]:
    """When each request came to a service, from the recording's start: when its caller asked, or when it
    arrived if no service calls it."""
    asked = [call.made for call in recording.calls if call.receiver == place]
    came = asked or [visit.arrived for visit in recording.visits if visit.place == place]
    return sorted(moment - recording.start for moment in came)


def play(
    came: Sequence[float], count: int, seconds: float, learned: Learned, limit: float, run: int
) -> list[float]:
    """Each slice's time by the made-up service, for requests that come at the given moments."""
    rng = random.Random(f"work of run {run}")
    works = [rng.gammavariate(1 / SPREAD**2, learned.work * SPREAD**2) for _ in came]
    times = [0.0] * count
    for moment, work, ended in zip(came, works, serve(came, works, limit, CORES), strict=True):
        times[int(moment // seconds)] += learned.unhindered + ended - moment - work
    return times
