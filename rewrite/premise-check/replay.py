"""Work out what should have happened at one place, slice by slice, from its arrivals and servers.

Everything else comes from habits learned on another part of the recording (rewrite/spec.md, step A3).
Slices start at midnight.
"""

import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from service import Stretch, run_queue
from tables import Visit

HOUR = 3600
FEW = 100  # with fewer pieces of work than this, an hour of the day has no usual time of its own


@dataclass(frozen=True)
class Habits:
    """The usual seconds a server is taken up by one piece, per hour of the day, and how long people wait."""

    service_time: tuple[float, ...]
    patience: float

    def work_at(self, moment: float) -> float:
        return self.service_time[int(moment // HOUR) % 24]


def learn(visits: Iterable[Visit], pause: float) -> Habits:
    """The habits of a recording. After each piece a server needs `pause` seconds before the next."""
    work: list[list[float]] = [[] for _ in range(24)]
    waited, gave_up = 0.0, 0
    for v in visits:
        if v.started is None:
            waited += v.ended - v.arrived
            gave_up += 1
        else:
            waited += v.started - v.arrived
            work[int(v.arrived // HOUR) % 24].append(v.ended - v.started)
    overall = sum(map(sum, work)) / sum(map(len, work))
    usual = [sum(times) / len(times) if len(times) >= FEW else overall for times in work]
    return Habits(tuple(time + pause for time in usual), waited / gave_up if gave_up else math.inf)


def replay(arrived: Sequence[int], servers: Sequence[int], seconds: float, habits: Habits) -> list[Stretch]:
    """What is expected to happen in each slice, the queue carrying over from one to the next."""
    result: list[Stretch] = []
    state = [1.0]
    for i, (pieces, on_duty) in enumerate(zip(arrived, servers, strict=True)):
        usual = habits.work_at(i * seconds)
        result.append(run_queue(state, pieces / seconds, on_duty, usual, habits.patience, seconds))
        state = result[-1].state
    return result
