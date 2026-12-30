"""Tests for made_up.py: a service under a CPU limit, worked out by hand for a few requests.

A limit of 0.2 cores is an allowance of 20 ms of CPU for every tenth of a second. Times are in seconds.

Run from this folder: uv run pytest
"""

import heapq
import math
import random
from collections.abc import Sequence
from itertools import accumulate
from statistics import fmean

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from made_up import PERIOD, TICK, serve
from service import mean_wait_fcfs


def one_shared_allowance(
    arrived: Sequence[float], work: Sequence[float], limit: float, cores: int
) -> list[float]:
    """The moments requests are done when all cores use one allowance together and nothing is saved."""
    ended = [0.0] * len(arrived)
    inside: list[tuple[float, int]] = []  # each request, and how much `received` is when it is done
    received = 0.0  # CPU seconds that a request inside from the start would have had by now
    now, periods, allowance, coming = 0.0, 1, limit * PERIOD, 0
    while coming < len(arrived) or inside:
        speed = min(1.0, cores / len(inside)) if inside and allowance > 0 else 0.0
        arriving = arrived[coming] if coming < len(arrived) else math.inf
        owed = inside[0][0] - received if inside else math.inf
        done = now if owed < 1e-12 else now + owed / speed if speed else math.inf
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


def test_a_long_request_gets_its_allowance_period_by_period() -> None:
    """50 ms of work: 20 ms from 0, 20 ms from 100 and the last 10 ms from 200."""
    assert serve([0], [0.050], limit=0.2, cores=4) == pytest.approx([0.210])


def test_requests_running_together_use_up_the_allowance_together() -> None:
    """Four at once use 20 ms in 5 ms. Then all stop, half done, until the next period. There three cores
    finish and keep 1 ms each, so the fourth is 3 ms short and gets them in the period after."""
    assert sorted(serve([0] * 4, [0.010] * 4, limit=0.2, cores=4)) == pytest.approx([0.105] * 3 + [0.203])


def test_more_requests_than_cores_share_the_cores() -> None:
    assert serve([0] * 4, [0.010] * 4, limit=math.inf, cores=2) == pytest.approx([0.020] * 4)


def test_a_request_that_arrives_while_the_service_is_stopped_waits_for_the_next_period() -> None:
    assert serve([0, 0.050], [0.020, 0.005], limit=0.2, cores=4) == pytest.approx([0.020, 0.105])


def test_an_allowance_that_is_not_used_is_not_saved_up() -> None:
    """Nothing happens in the first period, and a request at 100 still gets only 20 ms before it stops."""
    assert serve([0.100], [0.030], limit=0.2, cores=4) == pytest.approx([0.210])


@pytest.mark.parametrize("work, done", [(0.021, 0.131), (0.022, 0.201)])
def test_a_core_that_has_nothing_to_do_saves_1_ms_of_what_it_took(work: float, done: float) -> None:
    """The first request needs 1 ms of the 5 that its core takes. In the next period the core has 20 and 1."""
    assert serve([0, 0.110], [0.001, work], limit=0.2, cores=1) == pytest.approx([0.001, done])


def test_a_core_stops_when_the_others_have_taken_the_whole_allowance() -> None:
    """Two cores take 5 ms each of 10, and still have 2 each when the third request comes."""
    ended = serve([0, 0, 0.003], [0.005, 0.005, 0.001], limit=0.1, cores=3)
    assert ended == pytest.approx([0.005, 0.005, 0.101])


def test_a_core_that_has_used_its_time_runs_on_until_the_next_tick() -> None:
    """Its 20 ms are used up at 20.5 ms, which is noticed at 21. The first request is done before, the second
    isn't."""
    assert serve([0.0005], [0.0203], limit=0.2, cores=1) == pytest.approx([0.0208])
    assert serve([0.0005], [0.0210], limit=0.2, cores=1) == pytest.approx([0.1005])


def test_a_core_gives_back_its_time_before_it_takes_over_a_request() -> None:
    """An allowance of 8 ms: one core takes 5 of it and the other 3. The first is done with its request at
    2.5 ms, gives back 1.5 and takes over the longer of the other's two, which needs 1.4 more. At 3 ms the
    other core has used up its own, and that 1.5 is enough for the 0.7 that its request still needs."""
    ended = serve([0, 0, 0], [0.0025, 0.00245, 0.00265], limit=0.08, cores=2)
    assert ended == pytest.approx([0.0025, 0.0037, 0.0039])


def test_a_new_period_comes_before_a_tick_at_the_same_moment() -> None:
    """27 ms of work arrives 94.5 ms into a period. The first 5 ms last until the tick that falls on the new
    period, so the rest comes from the new allowance of 20 ms. 1.5 ms are left for the period after that."""
    for period in range(200):
        [ended] = serve([period * PERIOD + 0.0945], [0.027], limit=0.2, cores=2)
        assert ended == pytest.approx((period + 2) * PERIOD + 0.0015)


def test_a_request_that_starts_on_a_stopped_core_waits_while_another_goes_on() -> None:
    """An allowance of 8 ms: one core takes 5 of it and the other 3. That one stops at 3 ms, and the third
    request starts there because the first core is running. The first core is done at 4.5 ms and takes nothing
    over from a stopped one. The other two need 1 ms each and share their core in the next period."""
    ended = serve([0, 0, 0.0035], [0.0045, 0.004, 0.001], limit=0.08, cores=2)
    assert ended == pytest.approx([0.0045, 0.102, 0.102])


def test_a_core_that_has_used_more_than_its_own_when_it_is_done_takes_nothing_over() -> None:
    """The same allowance, from 0.5 ms on, and two requests on each core. The core with 3 ms is done with both
    at 3.7 ms, has used 0.2 ms too much and stops. The other one goes on with its own two and is done first
    with the one that needs 2 ms."""
    ended = serve([0.0005] * 4, [0.002, 0.001, 0.0022, 0.0025], limit=0.08, cores=2)
    assert ended == pytest.approx([0.0045, 0.0025, 0.0037, 0.005])


def test_a_request_that_starts_on_a_running_core_has_its_use_counted() -> None:
    """The one core uses its allowance of 2 ms from 0.5 ms on. At 2.7 ms, when the second request starts, that
    is used up, so the core stops then and not at the tick at 3 ms. The first request still needs 0.5 ms and
    the second 1 ms, and they share the core from the next period on."""
    ended = serve([0.0005, 0.0027], [0.0027, 0.001], limit=0.02, cores=1)
    assert ended == pytest.approx([0.101, 0.1015])


def test_a_core_gives_nothing_back_while_it_still_has_a_request() -> None:
    """Two requests on each core, and an allowance of 8 ms. The core that took 5 ms of it is done with its
    first request at 2.4 ms and keeps the rest for its second. So the core that took the other 3 ms stops at
    3 ms, with 1.2 ms of work to go."""
    ended = serve([0, 0, 0, 0], [0.0012, 0.0012, 0.003, 0.003], limit=0.08, cores=2)
    assert ended == pytest.approx([0.0024, 0.0024, 0.1012, 0.0042])


def test_what_a_core_gives_back_is_there_for_the_others() -> None:
    """The first core takes 5 ms of the 6, needs 1, keeps 1 and gives back 3, so the second one gets 4."""
    ended = serve([0, 0.002], [0.001, 0.004], limit=0.06, cores=2)
    assert ended == pytest.approx([0.001, 0.006])


def test_with_tiny_pieces_and_nothing_saved_the_cores_share_one_allowance() -> None:
    rng = random.Random(1)
    work = 0.0018
    arrived = list(accumulate(rng.expovariate(90) for _ in range(40_000)))
    works = [rng.gammavariate(4, work / 4) for _ in arrived]

    ended = serve(arrived, works, limit=0.2, cores=6, piece=0.0001, saved=0, tick=0.0001)
    shared = one_shared_allowance(arrived, works, limit=0.2, cores=6)

    waits, expected = (
        fmean(e - a - w for e, a, w in zip(x, arrived, works, strict=True)) for x in (ended, shared)
    )
    assert expected > 0.002
    assert waits == pytest.approx(expected, rel=0.03)


def test_a_new_period_brings_a_new_allowance_to_a_request_that_is_running() -> None:
    assert serve([0.090], [0.030], limit=0.2, cores=4) == pytest.approx([0.120])


def test_a_short_request_is_done_before_a_longer_one_that_came_first() -> None:
    """Both run for 10 ms and then stop. The long one has 20 ms to go."""
    assert serve([0, 0], [0.030, 0.010], limit=0.2, cores=2) == pytest.approx([0.120, 0.010])


def test_without_a_limit_the_mean_wait_is_the_formulas_for_several_servers() -> None:
    rng = random.Random(1)
    rate, work, cores = 240, 0.010, 3
    arrived, works, now = [], [], 0.0
    for _ in range(200_000):
        now += rng.expovariate(rate)
        arrived.append(now)
        works.append(rng.expovariate(1 / work))

    ended = serve(arrived, works, limit=math.inf, cores=cores)

    waits = [e - a - w for e, a, w in zip(ended, arrived, works, strict=True)]
    assert fmean(waits) == pytest.approx(mean_wait_fcfs(rate, work, cores, 1, 1), rel=0.05)


@settings(deadline=None)  # a busy machine is not a failure
@given(
    requests=st.lists(st.tuples(st.floats(0, 1), st.floats(0.0001, 0.3)), min_size=1, max_size=20),
    limit=st.floats(0.05, 3),
    cores=st.integers(1, 8),
)
def test_nobody_gets_more_than_a_core_and_together_never_more_than_the_limit(requests, limit, cores) -> None:
    arrived, work = zip(*sorted(requests), strict=True)

    ended = serve(arrived, work, limit, cores)

    assert all(e >= a + w - 1e-9 for e, a, w in zip(ended, arrived, work, strict=True))
    periods = math.ceil(max(ended) / PERIOD - 1e-9) - math.floor(arrived[0] / PERIOD)
    allowed = limit * PERIOD * periods + cores * TICK  # a core may run on for a tick before it is noticed
    assert sum(work) <= min(allowed, cores * (max(ended) - arrived[0])) + 1e-9
