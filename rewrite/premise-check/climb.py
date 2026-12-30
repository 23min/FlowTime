"""The made-up service's mean wait while its load climbs past the CPU limit and falls again (M-0076/AC-3).

uv run climb.py writes climb.csv. The service is like the lab's receiver. A slice's wait is the seconds that
everyone spent waiting in it, per request that arrived in it, as judge.waiting counts them.
"""

import csv
import random
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from statistics import fmean, stdev

from judge import waiting
from made_up import serve
from tables import Visit

TABLE = Path(__file__).parent / "climb.csv"
COLUMNS = ("load", "wait", "error", "first_run")
LIMIT, CORES, WORK, SPREAD = 0.2, 6, 0.0018, 0.5
SECONDS = 30  # the length of a slice
LOADS = tuple(percent / 100 for percent in (*range(20, 130, 10), *range(130, 10, -10)))
RUNS = 2000


def play(run: int) -> list[float]:
    """The mean wait in each slice, for requests that arrive and need work at random."""
    rng = random.Random(run)
    arrived: list[float] = []
    for i, load in enumerate(LOADS):
        now = i * SECONDS + rng.expovariate(load * LIMIT / WORK)
        while now < (i + 1) * SECONDS:
            arrived.append(now)
            now += rng.expovariate(load * LIMIT / WORK)
    works = [rng.gammavariate(1 / SPREAD**2, WORK * SPREAD**2) for _ in arrived]
    ended = serve(arrived, works, LIMIT, CORES)
    # All the work comes last here, which moves a wait to another slice by at most the work of one request.
    visits = [Visit("", a, e - w, e, "finished") for a, e, w in zip(arrived, ended, works, strict=True)]
    waits = waiting(visits, SECONDS, len(LOADS))
    return [
        w / (load * LIMIT / WORK * SECONDS) for w, load in zip(waits, LOADS, strict=True) if w is not None
    ]


if __name__ == "__main__":
    with ProcessPoolExecutor() as pool:
        runs = list(pool.map(play, range(RUNS)))
    with TABLE.open("w", newline="") as file:
        table = csv.writer(file, lineterminator="\n")
        table.writerow(COLUMNS)
        for load, waits in zip(LOADS, zip(*runs, strict=True), strict=True):
            columns = fmean(waits), stdev(waits) / RUNS**0.5, waits[0]
            table.writerow([load, *(f"{x:.7f}" for x in columns)])
