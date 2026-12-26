"""Tests for replay.py: working a month out from its arrivals and agents, and from habits learned elsewhere.

Run from this folder: uv run pytest
"""

import math

import pytest

from replay import FEW, Habits, learn, replay
from service import run_queue
from tables import Visit

HOUR = 3600


def finished(arrived: float, started: float, ended: float) -> Visit:
    return Visit("agents", arrived, started, ended, "finished", "ANAT")


def test_the_usual_time_work_takes_is_learned_per_hour_of_the_day() -> None:
    """The hour is the one a piece arrives in; the time is the work itself, without the wait before it."""
    mornings = [10 * HOUR - 40 + day * 24 * HOUR + i / FEW for day in range(2) for i in range(FEW // 2)]
    visits = [finished(t, t + 50, t + 250) for t in mornings]
    visits += [finished(20 * HOUR + i, 20 * HOUR + i + 50, 20 * HOUR + i + 130) for i in range(FEW)]

    habits = learn(visits, pause=10)

    assert habits.service_time[9] == pytest.approx(210)
    assert habits.service_time[20] == 90


def test_an_hour_with_too_few_calls_gets_the_overall_average() -> None:
    many = [finished(9 * HOUR + i, 9 * HOUR + i, 9 * HOUR + i + 100) for i in range(FEW)]
    few = [finished(3 * HOUR + i, 3 * HOUR + i, 3 * HOUR + i + 1000) for i in range(FEW - 1)]

    habits = learn(many + few, pause=0)

    overall = (100 * FEW + 1000 * (FEW - 1)) / (2 * FEW - 1)
    assert habits.service_time[3] == habits.service_time[15] == pytest.approx(overall)
    assert habits.service_time[9] == 100


def test_patience_is_all_the_waiting_shared_among_those_who_gave_up() -> None:
    """Those who were answered count too: they show that people wait at least that long."""
    visits = [
        finished(0, 50, 60),
        finished(0, 0, 60),
        Visit("agents", 0, None, 30, "left"),
        Visit("agents", 0, None, 20, "left"),
    ]

    assert learn(visits, pause=0).patience == (50 + 0 + 30 + 20) / 2


def test_if_nobody_gave_up_patience_is_endless() -> None:
    assert learn([finished(0, 50, 60)], pause=0).patience == math.inf


def test_each_slice_uses_its_own_arrivals_agents_and_hour_and_carries_the_queue_on() -> None:
    habits = Habits(service_time=(100.0, 300.0, *[1.0] * 22), patience=200)
    arrived, servers = [9, 12, 3], [1, 2, 1]

    result = replay(arrived, servers, 1800, habits)

    state = [1.0]
    for row, (calls, agents, talk) in zip(result, ((9, 1, 100), (12, 2, 100), (3, 1, 300)), strict=True):
        expected = run_queue(state, calls / 1800, agents, talk, 200, 1800)
        assert row == expected
        state = expected.state


def test_the_hours_start_again_every_day() -> None:
    habits = Habits(service_time=(100.0, *[300.0] * 23), patience=200)

    day = replay([5] * 25, [1] * 25, HOUR, habits)

    alone = run_queue(day[23].state, 5 / HOUR, 1, 100, 200, HOUR)
    assert day[24] == alone
