"""Tests for climb.py, and of service.run_limited against its table.

Run from this folder: uv run pytest
"""

import csv
from concurrent.futures import ProcessPoolExecutor
from statistics import fmean

import pytest

from climb import CORES, LIMIT, LOADS, RUNS, SECONDS, SPREAD, TABLE, WORK, play
from service import PERIOD, run_limited


def table() -> list[tuple[float, float, float]]:
    """The load of each slice, with the made-up service's wait and that wait's standard error."""
    with TABLE.open(newline="") as file:
        return [(float(r["load"]), float(r["wait"]), float(r["error"])) for r in csv.DictReader(file)]


def test_the_computed_wait_follows_a_load_that_passes_the_limit_and_falls_again() -> None:
    """Within 25%, or 1 ms where the made-up service's wait is under 4 ms, in every slice whose load is not
    between 90% and 110% of the limit, except one: at 80% on the way up the computed wait is too short.
    `uv run pytest -k passes_the_limit -rP` prints every slice."""
    state, misses = [1.0], []
    for i, (load, wait, _) in enumerate(table()):
        rate = load * LIMIT / WORK
        stretch = run_limited(state, rate, WORK, SPREAD, LIMIT, CORES, periods=round(SECONDS / PERIOD))
        state, computed = stretch.state, stretch.waiting / (rate * SECONDS)
        within = abs(computed - wait) <= (0.001 if wait < 0.004 else 0.25 * wait)
        judged = not 0.9 <= load <= 1.1
        print(i, load, f"made-up {wait:.7f}, computed {computed:.7f}", within if judged else "not judged")
        if judged and not within:
            misses.append(i)
    assert misses == [6]


def test_the_table_of_a_climbing_load_is_what_climb_py_makes() -> None:
    """Other runs than most of the table's, so each slice may differ by a few times its standard error."""
    with ProcessPoolExecutor() as pool:
        runs = list(pool.map(play, range(16)))
    rows = table()
    assert [load for load, _, _ in rows] == list(LOADS)
    for (_, wait, error), waits in zip(rows, zip(*runs, strict=True), strict=True):
        assert fmean(waits) == pytest.approx(wait, abs=4 * error * (RUNS / 16) ** 0.5 + 1e-5)
