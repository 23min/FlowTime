"""The lab's rising load, calculated and compared with what was recorded (rewrite/spec.md, Stage A, step A3).

uv run ramp.py LEARNED_FROM CALCULATED, each the folder of one of the lab's recordings.

What a service is like is learned from one recording. From the other come only its arrivals and its limit.
Times are in seconds. A slice's time is a total: that of all the requests that arrived in it, together.
"""

import random
import sys
from collections.abc import Iterator, Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, replace
from pathlib import Path
from statistics import fmean

import lab
from judge import Judgement, judge
from made_up import serve
from service import PERIOD, run_limited
from tables import Links, Places, Recording, Slice, calls_to, each, less

CORES = 6  # of the lab's machine
SPREAD = 0.5  # the standard deviation of a request's work, as a share of its average (M-0076)
JUDGED, LISTED = ("receiver", "storage"), ("encryption",)
RUNS = 400  # random recordings show what is chance; with this many, another set moves the mark by up to 2%
MORE, LESS = ", with 3% more CPU a request", ", with 3% less CPU a request"
SHARES = {"": 1, MORE: 1.03, LESS: 0.97}
HEADER = "  second  a second   recorded   calculated   difference, in ms a request"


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
    """Each slice's time by the made-up service, for requests that come at the given moments.
    A request that needs more work than the average takes that much longer."""
    rng = random.Random(f"work of run {run}")
    works = [rng.gammavariate(1 / SPREAD**2, learned.work * SPREAD**2) for _ in came]
    times = [0.0] * count
    for moment, ended in zip(came, serve(came, works, limit, CORES), strict=True):
        times[int(moment // seconds)] += learned.unhindered + ended - moment - learned.work
    return times


@dataclass(frozen=True)
class Comparison:
    """One service's recorded times beside the calculated ones, each slice's as a total, and how each way of
    calculating does against the mark. Only the formula's result counts."""

    arrived: list[int]
    real: list[float | None]
    times: list[float]  # by the formula
    near: list[int]  # the slices too near the limit to judge
    formula: Judgement
    by_numbers: Judgement  # the made-up service, told how many requests came in each slice
    by_moments: Judgement  # the made-up service, told when each request came


def compare(
    places: Places, links: Links, place: str, came: Sequence[float], learned: Learned, runs: int
) -> Comparison:
    """`came` holds the moments at which the requests came, from the recording's start."""
    rows = places[place]
    count, seconds = len(rows), rows[0].seconds
    [limit] = {row.servers for row in rows if row.arrived and row.servers is not None}  # one, or it stops
    arrived = [row.arrived for row in rows]
    near = [i for i in whole(rows) if 0.9 <= arrived[i] / seconds * learned.work / limit <= 1.1]
    judged = [n if i in whole(rows) and i not in near else 0 for i, n in enumerate(arrived)]
    real = [
        None if time is None or row.servers is None else time * row.arrived
        for time, row in zip(own_time(places, links, place), rows, strict=True)
    ]
    guess = [n * learned.unhindered for n in arrived]
    times = calculate(arrived, seconds, learned, limit)
    numbers = [play(scatter(arrived, seconds, r), count, seconds, learned, limit, r) for r in range(runs)]
    inside = [moment for moment in came if 0 <= moment < count * seconds]
    exact = [play(inside, count, seconds, learned, limit, r) for r in range(runs)]
    simulated = ([fmean(slice) for slice in zip(*played, strict=True)] for played in (numbers, exact))
    judgements = [judge(judged, real, guess, computed, played=numbers) for computed in (times, *simulated)]
    return Comparison(arrived, real, times, near, *judgements)


def error(one: Judgement) -> str:
    """A judgement's average errors, per request."""
    return (
        f"{1000 * one.flowtime:.3f} ms off; the mark is {1000 * one.mark:.3f}, "
        f"a simple guess {1000 * one.guess:.3f}, a perfect model {1000 * one.perfect:.3f}"
    )


def report(learned_from: lab.Tables, calculated: lab.Tables, runs: int) -> Iterator[str]:
    """What the calculation makes of each service in the second recording, having learned from the first."""
    _, first, first_links = learned_from
    recording, places, links = calculated
    services = {place: learn(first, first_links, place) for place in (*JUDGED, *LISTED)}
    with ProcessPoolExecutor() as pool:
        found = {
            (place, tried): pool.submit(
                compare,
                places,
                links,
                place,
                moments(recording, place),
                replace(learned, work=learned.work * share),
                runs,
            )
            for place, learned in services.items()
            for tried, share in SHARES.items()
        }
    for place, learned in services.items():
        one = found[place, ""].result()
        yield (
            f"{place}: {1000 * learned.unhindered:.3f} ms without waiting, "
            f"{1000 * learned.work:.3f} ms of CPU a request"
        )
        for name, judgement in (
            ("the formula", one.formula),
            ("the made-up service, told the numbers", one.by_numbers),
            ("the made-up service, told the moments", one.by_moments),
            *((f"the formula{tried}", found[place, tried].result().formula) for tried in (MORE, LESS)),
        ):
            yield f"  {name}: {f'{judgement.result}, ' if place in JUDGED else ''}{error(judgement)}"
        seconds = places[place][0].seconds
        near = f", from second {', '.join(f'{i * seconds:g}' for i in one.near)}" if one.near else ""
        yield (
            f"  not judged: {len(one.near)} too near the limit{near}; "
            f"{one.formula.left_out} with an unknown value"
        )
        yield HEADER
        rows = []
        for i in one.formula.largest:
            real, computed = (1000 * (times[i] or 0) / one.arrived[i] for times in (one.real, one.times))
            rows.append((i * seconds, one.arrived[i] / seconds, real, computed, computed - real))
        for second, rate, real, computed, difference in sorted(rows, key=lambda row: -abs(row[-1])):
            yield f"  {second:6g} {rate:10.1f} {real:10.2f} {computed:12.2f} {difference:12.2f}"


def main(first: Path, second: Path, runs: int) -> None:
    print(f"learned from {first.name}")
    learned_from = lab.tables(first)
    lab.compare(learned_from[0], first)
    print(f"calculated for {second.name}")
    calculated = lab.tables(second)
    lab.compare(calculated[0], second)
    print("only the formula's result counts; seconds count from the recording's start")
    for line in report(learned_from, calculated, runs):
        print(line)


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]), RUNS)
