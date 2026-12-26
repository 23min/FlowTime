"""The made-up service's mean wait at steady load, for every combination in M-0076's second criterion.

uv run steady.py writes steady.csv. A wait is the time a request is inside beyond the CPU time it needs.
"""

import csv
import random
from concurrent.futures import ProcessPoolExecutor
from itertools import product
from pathlib import Path
from statistics import fmean, stdev

from made_up import serve

TABLE = Path(__file__).parent / "steady.csv"
COLUMNS = ("limit", "cores", "work", "varies", "load", "wait", "error")
CORES = 8
COMBINATIONS = tuple(
    product((0.2, 0.5, 1.0), (0.00125, 0.0024, 0.010), (False, True), (0.1, 0.3, 0.5, 0.7, 0.8, 0.9))
)
BATCHES = 20


def simulate(limit: float, work: float, varies: bool, load: float) -> tuple[float, float]:
    """The mean wait and its standard error, from batches of requests that arrive at random."""
    rng = random.Random(f"{limit} {work} {varies} {load}")
    rate = load * limit / work
    arrived, works, now = [], [], 0.0
    for _ in range(800_000 if load >= 0.8 else 200_000):
        now += rng.expovariate(rate)
        arrived.append(now)
        works.append(rng.expovariate(1 / work) if varies else work)
    ended = serve(arrived, works, limit, CORES)
    waits = [e - a - w for e, a, w in zip(ended, arrived, works, strict=True)]
    size = len(waits) // BATCHES
    means = [fmean(waits[i : i + size]) for i in range(0, len(waits), size)]
    return fmean(means), stdev(means) / BATCHES**0.5


if __name__ == "__main__":
    with ProcessPoolExecutor() as pool, TABLE.open("w", newline="") as file:
        table = csv.writer(file, lineterminator="\n")
        table.writerow(COLUMNS)
        for combination, result in zip(
            COMBINATIONS, pool.map(simulate, *zip(*COMBINATIONS, strict=True)), strict=True
        ):
            limit, work, varies, load = combination
            table.writerow([limit, CORES, work, varies, load, *(f"{x:.7f}" for x in result)])
