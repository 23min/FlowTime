"""Tests for judge.py: is a replay's error closer to a perfect model's than to a simple guess's?

Run from this folder: uv run pytest
"""

import math
import random
from statistics import fmean, stdev

import pytest

from judge import judge, play, simple_guess, waiting
from replay import Habits, replay
from tables import Visit


def around(rng: random.Random, count: int) -> int:
    """How many arrivals a slice gets when they come at random at a rate of `count` a slice."""
    arrivals, moment = 0, rng.expovariate(1)
    while moment < count:
        arrivals, moment = arrivals + 1, moment + rng.expovariate(1)
    return arrivals


def test_months_played_at_random_have_on_average_what_flowtime_computes() -> None:
    """FlowTime takes the number of arrivals as uncertain, so here it varies from month to month too. Agents
    come and go, nobody is on duty for a while, a slice has no calls, and the hours differ."""
    habits = Habits(service_time=(200.0, 500.0, 300.0, *[1.0] * 21), patience=400)
    arrived, servers = [9, 24, 12, 0, 15, 6], [1, 2, 0, 1, 1, 3]
    rng = random.Random(1)

    months = [play([around(rng, n) for n in arrived], servers, 1800, habits, rng) for _ in range(4000)]

    for i, expected in enumerate(replay(arrived, servers, 1800, habits)):
        rows = [month[i] for month in months]
        inside = sum(k * p for k, p in enumerate(expected.state))
        for played, computed in (
            ([row.waiting for row in rows], expected.waiting),
            ([row.left for row in rows], expected.left),
            ([row.finished for row in rows], expected.finished),
            ([len(row.state) - 1 for row in rows], inside),
        ):
            assert fmean(played) == pytest.approx(computed, abs=4 * stdev(played) / math.sqrt(len(played)))


def test_exactly_the_given_number_arrives_in_every_slice() -> None:
    """A perfect model is told the number, so the number is not chance."""
    arrived = [9, 24, 0, 15]

    month = play(arrived, [1, 2, 0, 1], 1800, Habits((300.0,) * 24, 400), random.Random(1))

    inside = 0
    for number, row in zip(arrived, month, strict=True):
        inside += number - row.finished - row.left
        assert len(row.state) - 1 == inside


def test_a_month_played_at_random_can_be_played_again() -> None:
    habits = Habits(service_time=(200.0,) * 24, patience=400)

    first, again, other = (play([20], [2], 1800, habits, random.Random(seed)) for seed in (1, 1, 2))

    assert first == again != other


def test_without_agents_and_with_endless_patience_everyone_keeps_waiting() -> None:
    first, second = play([50, 0], [0, 0], 1800, Habits((200.0,) * 24, math.inf), random.Random(1))

    assert len(first.state) - 1 == 50
    assert second.waiting == 50 * 1800
    assert second.state == first.state
    assert first.left == first.finished == second.left == second.finished == 0


def test_waiting_is_counted_in_the_slices_it_happens_in() -> None:
    visits = [
        Visit("agents", 50, 250, 900, "finished", "ANAT"),
        Visit("agents", 150, None, 210, "left"),
        Visit("agents", 160, 160, 300, "finished", "ROTH"),
    ]

    assert waiting(visits, seconds=100, count=4) == [50, 100 + 50, 50 + 10, 0]


def test_waiting_is_unknown_while_a_visit_may_have_been_waiting() -> None:
    """Without the moment work began, the wait may have ended at any time before the visit did."""
    visits = [Visit("agents", 150, None, 250, "finished"), Visit("agents", 0, 30, 40, "finished")]

    assert waiting(visits, seconds=100, count=4) == [30, None, None, 0]


def test_the_simple_guess_repeats_the_average_for_that_time_of_day() -> None:
    """Two days of three slices. Calls count, not days: 2 calls waited 10 s in all and 8 waited 90 s."""
    guess = simple_guess(
        tuned=[10, 7, 0, 90, 7, 0], tuned_arrived=[2, 1, 0, 8, 1, 0], arrived=[5, 0, 4], day=3
    )

    assert guess == [5 * (10 + 90) / 10, 0, None]


def test_the_simple_guess_leaves_out_slices_whose_value_is_unknown() -> None:
    guess = simple_guess(tuned=[None, 90], tuned_arrived=[2, 9], arrived=[1, 1, 1], day=1)

    assert guess == [10, 10, 10]


def test_an_error_exactly_midway_passes_and_one_just_above_fails() -> None:
    """The guess misses by 3 and a perfect model by 1."""
    midway = judge(arrived=[1], real=[0], guess=[3], computed=[2], played=[[1], [3]])
    above = judge(arrived=[1], real=[0], guess=[3], computed=[2.001], played=[[1.001], [3.001]])

    assert (midway.guess, midway.flowtime, midway.perfect, midway.result) == (3, 2, 1, "pass")
    assert (above.guess, above.flowtime, above.result) == (3, 2.001, "fail")
    assert above.perfect == pytest.approx(1)


def test_a_perfect_models_error_is_the_average_over_the_random_months() -> None:
    result = judge(
        arrived=[1, 1], real=[0, 0], guess=[9, 9], computed=[4, 4], played=[[4, 6], [0, 4], [3, 3]]
    )

    assert result.perfect == (1 + 2 + 1) / 3


def test_slices_count_by_the_work_that_arrived_in_them() -> None:
    """Ten calls whose average wait is off by 1 s and one whose wait is off by 12 s: 22 s over 11 calls.
    A slice without arrivals doesn't count, whatever happened in it."""
    result = judge(
        arrived=[10, 1, 0], real=[50, 3, 0], guess=[0, 0, 0], computed=[60, 15, 99], played=[[0, 0, 0]]
    )

    assert result.flowtime == 22 / 11
    assert result.left_out == 0


@pytest.mark.parametrize(("real", "guess"), [([8, None, 8], [9, 9, 9]), ([8, 8, 8], [9, None, 9])])
def test_a_slice_with_an_unknown_value_is_left_out_and_counted(real, guess) -> None:
    result = judge(arrived=[1, 100, 1], real=real, guess=guess, computed=[8, 0, 9], played=[[8, 5, 9]])

    assert (result.guess, result.flowtime, result.perfect, result.left_out) == (1, 0.5, 0, 1)
    assert result.largest == [2, 0]


@pytest.mark.parametrize("played", [[2], [2.5]])
def test_a_guess_no_worse_than_a_perfect_model_leaves_the_question_open(played) -> None:
    """The guess misses by 2 and FlowTime by nothing, but so much is chance that it proves nothing."""
    assert judge(arrived=[1], real=[0], guess=[2], computed=[0], played=[played]).result == "untested"
