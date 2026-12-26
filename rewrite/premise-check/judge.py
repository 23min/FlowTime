"""Judge a replay: its error beside those of a simple guess and of a perfect model (rewrite/spec.md, step A3).

Even a perfect model misses, because part of what happens in one slice is chance. How much is found by
playing the same arrivals and servers out at random, many times, with FlowTime's own rules as the truth. A
perfect model answers with the average of those random recordings, and its error is how far they are from it.

Values are totals per slice, such as the seconds everyone who waited spent waiting in it. An error is the
summed difference shared among all the work that arrived, so a slice counts by its arrivals.
"""

import math
import random
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import Literal

from replay import Habits
from service import Stretch
from tables import Visit, slices


def play(
    arrived: Sequence[int], servers: Sequence[int], seconds: float, habits: Habits, rng: random.Random
) -> list[Stretch]:
    """The slices of replay.replay, played out once at random by the same rules. Each slice gets exactly its
    number of arrivals, at random moments, because FlowTime is told that number."""
    result: list[Stretch] = []
    inside = 0
    for i, (pieces, on_duty) in enumerate(zip(arrived, servers, strict=True)):
        arrivals = sorted((rng.random() * seconds for _ in range(pieces)), reverse=True)
        now, waiting, finished, left = 0.0, 0.0, 0, 0
        while now < seconds:
            queue = max(inside - on_duty, 0)
            finishing = min(inside, on_duty) / habits.work_at(i * seconds)
            if habits.patience == 0 and queue:
                inside, left = on_duty, left + queue
                continue
            leaving = queue / habits.patience if queue else 0.0
            ending = now + rng.expovariate(finishing + leaving) if finishing + leaving > 0 else math.inf
            arriving = arrivals[-1] if arrivals else seconds
            waiting += queue * (min(ending, arriving) - now)
            now = min(ending, arriving)
            if ending < arriving:
                inside -= 1
                if rng.random() * (finishing + leaving) < finishing:
                    finished += 1
                else:
                    left += 1
            elif arrivals:
                arrivals.pop()
                inside += 1
        result.append(Stretch(waiting, finished, left, [0.0] * inside + [1.0]))
    return result


def waiting(visits: Iterable[Visit], seconds: float, count: int) -> list[float | None]:
    """The seconds spent waiting in each slice: `worked`, with every wait in the place of the work."""
    waits = []
    for v in visits:
        end = v.ended if v.outcome == "left" else v.started
        if end is None:
            waits.append(v)
        else:
            waits.append(Visit(v.place, v.arrived, v.arrived, end, "finished"))
    return [row.worked for row in slices(waits, 0, seconds, count)]


def simple_guess(
    tuned: Sequence[float | None], tuned_arrived: Sequence[int], arrived: Sequence[int], day: int
) -> list[float | None]:
    """The tuning part's average per piece for the same time of day, for the pieces that arrived; unknown
    where the tuning part has none. There are `day` slices in a day."""
    average: list[float | None] = []
    for time in range(day):
        same_time = zip(tuned[time::day], tuned_arrived[time::day], strict=True)
        known = [(value, n) for value, n in same_time if value is not None]
        pieces = sum(n for _, n in known)
        average.append(sum(value for value, _ in known) / pieces if pieces else None)
    usual = (average[i % day] for i in range(len(arrived)))
    return [None if u is None else u * n for u, n in zip(usual, arrived, strict=True)]


@dataclass(frozen=True)
class Judgement:
    """Average errors per piece of work, the slices judged, FlowTime's largest difference first, and how
    many slices with work an unknown value left out."""

    guess: float
    flowtime: float
    perfect: float
    largest: list[int]
    left_out: int

    @property
    def mark(self) -> float:
        return (self.guess + self.perfect) / 2

    @property
    def result(self) -> Literal["pass", "fail", "untested"]:
        if self.guess <= self.perfect:
            return "untested"
        return "pass" if self.flowtime <= self.mark else "fail"


def judge(
    arrived: Sequence[int],
    real: Sequence[float | None],
    guess: Sequence[float | None],
    computed: Sequence[float],
    played: Sequence[Sequence[float]],
) -> Judgement:
    """FlowTime's computed values against the real ones; `played` holds each random recording's."""
    rows = [
        (i, r, g)
        for i, (n, r, g) in enumerate(zip(arrived, real, guess, strict=True))
        if n and r is not None and g is not None
    ]
    pieces = sum(arrived[i] for i, _, _ in rows)
    average = [sum(values) / len(played) for values in zip(*played, strict=True)]
    chance = [sum(abs(month[i] - average[i]) for i, _, _ in rows) / pieces for month in played]
    return Judgement(
        guess=sum(abs(g - r) for _, r, g in rows) / pieces,
        flowtime=sum(abs(computed[i] - r) for i, r, _ in rows) / pieces,
        perfect=sum(chance) / len(chance),
        largest=[i for i, r, _ in sorted(rows, key=lambda row: -abs(computed[row[0]] - row[1]))],
        left_out=sum(n > 0 for n in arrived) - len(rows),
    )
