"""The made-up service's mean wait at steady load, for every combination in M-0076's second criterion.

uv run steady.py writes steady.csv. A wait is the time a request is inside beyond the CPU time it needs, and
`spread` is the standard deviation of that CPU time as a share of its average.
"""

import csv
import random
from concurrent.futures import ProcessPoolExecutor
from itertools import accumulate, product
from pathlib import Path
from statistics import fmean, stdev

from made_up import serve

TABLE = Path(__file__).parent / "steady.csv"
COLUMNS = ("limit", "cores", "work", "spread", "load", "wait", "error")
CORES = 8
COMBINATIONS = tuple(
    product((0.2, 0.5, 1.0), (0.00125, 0.0024, 0.010), (0.0, 0.5, 1.0), (0.1, 0.3, 0.5, 0.7, 0.8, 0.9))
)
RUNS = 20


def simulate(limit: float, work: float, spread: float, load: float) -> tuple[float, float]:
    """The mean wait and its standard error, from separate runs of requests that arrive at random. The nearer
    the limit, the more the waits differ, and the longer a run is."""
    rng = random.Random(f"{limit} {work} {spread} {load}")
    rate = load * limit / work
    requests = 400_000 if load > 0.8 else 100_000 if load > 0.7 else 10_000
    means = []
    for _ in range(RUNS):
        arrived = list(accumulate(rng.expovariate(rate) for _ in range(requests)))
        works = [
            rng.gammavariate(1 / spread**2, work * spread**2) if spread else work for _ in range(requests)
        ]
        ended = serve(arrived, works, limit, CORES)
        means.append(fmean(e - a - w for e, a, w in zip(ended, arrived, works, strict=True)))
    return fmean(means), stdev(means) / RUNS**0.5


if __name__ == "__main__":
    with ProcessPoolExecutor() as pool, TABLE.open("w", newline="") as file:
        table = csv.writer(file, lineterminator="\n")
        table.writerow(COLUMNS)
        for combination, result in zip(
            COMBINATIONS, pool.map(simulate, *zip(*COMBINATIONS, strict=True)), strict=True
        ):
            limit, work, spread, load = combination
            table.writerow([limit, CORES, work, spread, load, *(f"{x:.7f}" for x in result)])
