"""Tests for ramp.py: small tables worked out by hand, and the made-up service.

The lab's recordings are not committed, and no test needs them.
"""

import csv
import random
from collections import Counter
from dataclasses import replace
from itertools import accumulate

import pytest

import climb
from ramp import CORES, SPREAD, Learned, calculate, learn, limit_of, moments, play, scatter, whole
from service import run_limited
from tables import Call, Link, Links, Places, Recording, Slice, Visit


def row(
    arrived: int,
    seconds_each: float,
    worked: float | None,
    calls_each: float = 0,
    servers: float | None = 0.2,
) -> Slice:
    """Ten seconds in which everything that arrived also finished. Half the limit is 1 second of `worked`."""
    return Slice(
        start=0,
        seconds=10,
        arrived=arrived,
        finished=arrived,
        time_inside=arrived * seconds_each,
        time_waiting=None,
        time_calls=arrived * calls_each,
        worked=worked,
        servers=servers,
    )


# The first and the last slice with work in them are cut off, and say something else than the rest.
IDLE, CUT = row(0, 0, None, servers=None), row(10, 0.9, 0.01)
QUIET = [row(100, 0.005, 0.3), row(300, 0.003, 0.9)]
BUSY = [row(400, 0.006, 1.0), row(600, 0.009, 1.2)]


def test_time_without_waiting_comes_from_below_half_the_limit_and_work_from_half_up() -> None:
    places: Places = {"receiver": [IDLE, CUT, *QUIET, *BUSY, CUT, IDLE]}
    learned = learn(places, {}, "receiver")
    assert learned.unhindered == pytest.approx((0.5 + 0.9) / 400)
    assert learned.work == pytest.approx(2.2 / 1000)


def test_a_called_services_time_is_what_its_callers_wait_less_the_calls_it_makes() -> None:
    """Its own records say 3 ms, but its callers wait 5 ms, and it spends 2 ms of that on calls."""
    rows = [CUT, row(100, 0.003, 0.3, calls_each=0.002), row(500, 0.003, 1.5, calls_each=0.002), CUT]
    links: Links = {
        ("receiver", "storage"): [Link(0, 10, r.arrived, r.finished, r.finished * 0.005) for r in rows],
        ("storage", "fake"): [Link(0, 10, r.arrived, r.finished, r.finished * 0.002) for r in rows],
    }
    assert learn({"storage": rows}, links, "storage").unhindered == pytest.approx(0.003)


@pytest.mark.parametrize("missing", ["worked", "servers", "time_calls"])
def test_a_slice_with_an_unknown_value_teaches_nothing(missing: str) -> None:
    unknown = replace(row(700, 0.5, 0.4), **{missing: None})
    known: Places = {"receiver": [CUT, *QUIET, *BUSY, CUT]}
    places: Places = {"receiver": [CUT, *QUIET, unknown, *BUSY, CUT]}
    assert learn(places, {}, "receiver") == learn(known, {}, "receiver")


@pytest.mark.parametrize("rows", [QUIET, BUSY], ids=["never busy", "never quiet"])
def test_a_recording_that_never_comes_to_one_side_of_half_the_limit_is_refused(rows: list[Slice]) -> None:
    with pytest.raises(ValueError, match="storage"):
        learn({"storage": [CUT, *rows, CUT]}, {}, "storage")


def test_the_first_and_last_slices_with_work_are_left_out() -> None:
    assert whole([IDLE, CUT, *QUIET, CUT, IDLE]) == [2, 3]


def test_the_limit_is_the_one_that_a_recording_names() -> None:
    assert limit_of([IDLE, *QUIET, IDLE]) == 0.2


def test_a_limit_that_changes_is_refused() -> None:
    with pytest.raises(ValueError, match="limit"):
        limit_of([*QUIET, row(100, 0.005, 0.3, servers=0.4)])


def test_each_slice_takes_the_time_without_waiting_and_the_calculated_wait() -> None:
    """The second slice brings more work than the limit allows, so the third starts with a backlog."""
    learned = Learned(unhindered=0.002, work=0.0016)
    arrived = [600, 1500, 900, 0, 900]
    found = calculate(arrived, 10, learned, limit=0.2)

    state = [1.0]
    for n, seconds in zip(arrived, found, strict=True):
        stretch = run_limited(state, n / 10, 0.0016, SPREAD, 0.2, CORES, periods=100)
        state = stretch.state
        assert seconds == pytest.approx(n * 0.002 + stretch.waiting)
    assert found[2] > 2 * found[4]


def test_requests_wait_in_the_slice_they_arrive_in() -> None:
    """30 requests at once need more than twice the 20 ms that the limit allows in a tenth of a second. The
    rest come one by one."""
    learned = Learned(unhindered=0.002, work=0.0016)
    came = [1.0, 2.0, 3.0, *[12.0] * 30, 21.0, 22.0]
    seconds = play(came, 3, 10, learned, limit=0.2, run=1)
    assert seconds[0] == pytest.approx(3 * 0.002)
    assert seconds[1] > 30 * 0.002 + 10 * 0.05
    assert seconds[2] == pytest.approx(2 * 0.002)


def test_random_requests_wait_as_long_as_in_the_made_up_services_own_table() -> None:
    """At 80% of the limit, for a service like the lab's receiver. By chance, the average of this many runs is
    off by about 6%."""
    with climb.TABLE.open(newline="") as file:
        expected = next(float(line["wait"]) for line in csv.DictReader(file) if line["load"] == "0.8")
    rate, learned = 0.8 * climb.LIMIT / climb.WORK, Learned(unhindered=0, work=climb.WORK)
    rng, waited, requests = random.Random(1), 0.0, 0
    for run in range(64):
        came = list(accumulate(rng.expovariate(rate) for _ in range(4000)))
        waited += sum(play(came, 10, 10, learned, climb.LIMIT, run))
        requests += len(came)
    assert waited / requests == pytest.approx(expected, rel=0.2)


def test_a_run_can_be_played_again_and_another_one_differs() -> None:
    learned = Learned(unhindered=0, work=0.0018)
    came = scatter([900, 900], 10, run=1)
    assert came == scatter([900, 900], 10, run=1) != scatter([900, 900], 10, run=2)
    first, again, other = (play(came, 2, 10, learned, limit=0.2, run=run) for run in (1, 1, 2))
    assert first == again != other


def test_exactly_the_given_number_comes_in_every_slice_in_order() -> None:
    came = scatter([3, 0, 2], 10, run=1)
    assert [int(moment // 10) for moment in came] == [0, 0, 0, 2, 2]
    assert came == sorted(came)


def test_requests_are_scattered_evenly_over_a_slice() -> None:
    came = scatter([0, 20_000], 10, run=1)
    in_each_second = Counter(int(moment) for moment in came)
    assert [in_each_second[second] for second in range(10, 20)] == pytest.approx([2000] * 10, rel=0.1)


def test_a_request_comes_when_its_caller_asks_or_else_when_it_arrives() -> None:
    recording = Recording(
        visits=[
            Visit("storage", 101.5, None, 101.6, "finished"),
            Visit("receiver", 102.0, None, 102.4, "finished"),
            Visit("receiver", 101.0, None, 101.9, "finished"),
        ],
        calls=[Call("receiver", "storage", 101.4, 0.2), Call("storage", "fake", 101.5, 0.05)],
        start=100,
        end=110,
    )
    assert moments(recording, "receiver") == [1.0, 2.0]
    assert moments(recording, "storage") == [pytest.approx(1.4)]
