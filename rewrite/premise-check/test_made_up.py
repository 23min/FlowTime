"""Tests for made_up.py: a service under a CPU limit, worked out by hand for a few requests.

A limit of 0.2 cores is an allowance of 20 ms of CPU for every tenth of a second. Times are in seconds.

Run from this folder: uv run pytest
"""

import math
import random
from statistics import fmean

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from made_up import PERIOD, serve
from service import mean_wait_fcfs


def test_a_long_request_gets_its_allowance_period_by_period() -> None:
    """50 ms of work: 20 ms from 0, 20 ms from 100 and the last 10 ms from 200."""
    assert serve([0], [0.050], limit=0.2, cores=4) == pytest.approx([0.210])


def test_requests_running_together_use_up_the_allowance_together() -> None:
    """Four at once use 20 ms in 5 ms. Then all stop, half done, until the next period."""
    assert serve([0] * 4, [0.010] * 4, limit=0.2, cores=4) == pytest.approx([0.105] * 4)


def test_more_requests_than_cores_share_the_cores() -> None:
    assert serve([0] * 4, [0.010] * 4, limit=math.inf, cores=2) == pytest.approx([0.020] * 4)


def test_a_request_that_arrives_while_the_service_is_stopped_waits_for_the_next_period() -> None:
    assert serve([0, 0.050], [0.020, 0.005], limit=0.2, cores=4) == pytest.approx([0.020, 0.105])


def test_an_allowance_that_is_not_used_is_not_saved_up() -> None:
    """Nothing happens in the first period, and a request at 100 still gets only 20 ms before it stops."""
    assert serve([0.100], [0.030], limit=0.2, cores=4) == pytest.approx([0.210])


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
    assert sum(work) <= min(limit * PERIOD * periods, cores * (max(ended) - arrived[0])) + 1e-9
