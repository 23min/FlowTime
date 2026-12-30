"""A made-up service under a CPU limit, whose every setting is known (rewrite/spec.md, Stage A, step A2).

Linux gives a limited service an allowance of CPU time for every period. Its cores take that in pieces, and
a core that has used up its own while the allowance is gone stops until the next period. What the allowance
has left at the end of a period is lost, but a core keeps a little of the piece it took last.
Left out: what a core gives back can reach stopped cores within the period, by a timer. Here it can't.
Kernel documentation: https://docs.kernel.org/scheduler/sched-bwc.html
Kernel code: https://github.com/torvalds/linux/blob/v6.12/kernel/sched/fair.c

Times are in seconds. The first period starts at 0.
"""

import heapq
import math
import random
from collections.abc import Sequence
from dataclasses import dataclass, field

PERIOD = 0.1  # Linux's default
PIECE = 0.005  # how much of the allowance a core takes at a time: Linux's default
SAVED = 0.001  # how much a core with nothing to do keeps, at most: min_cfs_rq_runtime
TICK = 0.001  # how often a running core's use is counted, on a kernel with 1000 ticks a second
ROUNDING = 1e-9  # less than this is nothing


@dataclass
class Core:
    # Each request, and what `received` is when it is done.
    inside: list[tuple[float, int]] = field(default_factory=list)
    received: float = 0.0  # CPU seconds that a request here from the start would have had by now
    own: float = 0.0  # what it has left of the pieces it took, less than 0 if it ran on until a tick
    counted: float = 0.0  # when its use was last taken off that
    stopped: bool = False

    @property
    def running(self) -> bool:
        return bool(self.inside) and not self.stopped


def serve(
    arrived: Sequence[float],
    work: Sequence[float],
    limit: float,
    cores: int,
    piece: float = PIECE,
    saved: float = SAVED,
    tick: float = TICK,
) -> list[float]:
    """The moment each request is done, given when it arrives, in order, and the CPU seconds it needs.

    A request starts on a core that isn't running, picked at random. When all are, it joins the one with the
    fewest requests, which share that core equally until another core has nothing to do and takes one over.
    """
    rng = random.Random(0)
    machine = [Core() for _ in range(cores)]
    stopped: list[Core] = []  # in the order in which they stopped
    ended = [0.0] * len(arrived)
    now, periods, allowance, coming, done = 0.0, 1, limit * PERIOD, 0, 0

    def count(core: Core) -> None:
        """Take off what the core has used. When it has nothing left it takes another piece, or stops."""
        nonlocal allowance
        core.own -= now - core.counted
        core.counted = now
        if core.own < ROUNDING:
            taken = min(allowance, piece - core.own)
            allowance -= taken
            core.own += taken
            if core.own < ROUNDING:
                core.stopped = True
                stopped.append(core)

    while done < len(arrived):
        moment, event, at = periods * PERIOD, "period", machine[0]
        if coming < len(arrived) and arrived[coming] < moment:
            moment, event = arrived[coming], "arrival"
        for core in machine:
            if core.running:
                finish = now + max(0.0, core.inside[0][0] - core.received) * len(core.inside)
                if finish <= moment:
                    moment, event, at = finish, "done", core
                # Its use is counted at every tick, but only matters at the first one after it is used up.
                used_up = math.ceil((core.counted + core.own) / tick - 1e-6)
                noticed = max(used_up, math.floor(core.counted / tick + 1e-6) + 1) * tick
                if noticed < moment:
                    moment, event, at = noticed, "tick", core
        for core in machine:
            if core.running:
                core.received += (moment - now) / len(core.inside)
        now = moment

        if event == "period":
            periods += 1
            allowance = limit * PERIOD
            while stopped and allowance > 0:  # each core first makes up for what it used beyond its own
                core = stopped[0]
                paid = min(allowance, 2 * ROUNDING - core.own)
                allowance -= paid
                core.own += paid
                if core.own < ROUNDING:
                    break
                core.stopped, core.counted = False, now
                stopped.pop(0)
        elif event == "arrival":
            free = [core for core in machine if not core.running]
            core = rng.choice(free) if free else min(machine, key=lambda core: len(core.inside))
            if not core.inside:
                core.counted = now
            heapq.heappush(core.inside, (core.received + work[coming], coming))
            coming += 1
            if not core.stopped:
                count(core)
        elif event == "done":
            ended[heapq.heappop(at.inside)[1]] = now
            done += 1
            count(at)
            busiest = max(machine, key=lambda core: len(core.inside) if core.running else 0)
            if not at.inside and not at.stopped and len(busiest.inside) > 1 and busiest.running:
                until, request = busiest.inside.pop()
                at.inside.append((at.received + until - busiest.received, request))
            elif not at.inside and at.own > saved:
                allowance += at.own - saved
                at.own = saved
        else:
            count(at)
    return ended
