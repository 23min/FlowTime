"""A made-up service under a CPU limit, whose every setting is known (rewrite/spec.md, Stage A, step A2).

Linux gives a limited service an allowance of CPU time for every period. All its requests use it up together,
and once it is gone they stop until the next period. What isn't used is lost.
Kernel documentation: https://docs.kernel.org/scheduler/sched-bwc.html

Times are in seconds. The first period starts at 0.
"""

import heapq
import math
from collections.abc import Sequence

PERIOD = 0.1  # Linux's default
ROUNDING = 1e-12  # a request that is owed less than this has had all its work


def serve(arrived: Sequence[float], work: Sequence[float], limit: float, cores: int) -> list[float]:
    """The moment each request is done, given when it arrives, in order, and the CPU seconds it needs.

    A request runs on one core. When there are more requests than cores, they share the cores equally.
    """
    ended = [0.0] * len(arrived)
    inside: list[tuple[float, int]] = []  # each request, and how much `received` is when it is done
    received = 0.0  # CPU seconds that a request inside from the start would have had by now
    now, periods, allowance, coming = 0.0, 1, limit * PERIOD, 0
    while coming < len(arrived) or inside:
        speed = min(1.0, cores / len(inside)) if inside and allowance > 0 else 0.0
        arriving = arrived[coming] if coming < len(arrived) else math.inf
        owed = inside[0][0] - received if inside else math.inf
        done = now if owed < ROUNDING else now + owed / speed if speed else math.inf
        used_up = now + allowance / (speed * len(inside)) if speed else math.inf
        moment = min(arriving, done, used_up, periods * PERIOD)
        received += speed * (moment - now)
        allowance -= speed * len(inside) * (moment - now)
        now = moment
        if moment == arriving:
            heapq.heappush(inside, (received + work[coming], coming))
            coming += 1
        elif moment == done:
            ended[heapq.heappop(inside)[1]] = moment
        elif moment == used_up:
            allowance = 0.0
        else:
            allowance = limit * PERIOD
            periods += 1
    return ended
