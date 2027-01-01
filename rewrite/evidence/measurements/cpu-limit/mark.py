"""How often would a calculation pass step A3's mark, if the lab did exactly what the made-up service does?

uv run ../evidence/measurements/cpu-limit/mark.py      (from rewrite/premise-check)

The recordings are made up, with the lab's load: a minute each at 10 to 100 requests a second, spread evenly,
each request then held back by 0 to 2 seconds. made_up.py serves them with the lab's CPU limit, and the CPU
time per request is that of the recording loadtest-20261231T094413Z. Times leave out what an average request
takes when nothing waits, so the simple guess is 0. What is learned is taken to be exactly right.
"""

import random
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from statistics import fmean

sys.path.insert(0, str(Path(__file__).parents[3] / "premise-check"))
from judge import judge  # noqa: E402
from ramp import RUNS, Learned, calculate, play, scatter  # noqa: E402

LIMIT, SECONDS, MINUTE = 0.2, 10, 60
RATES = (10, 20, 40, 60, 80, 90, 100)
COUNT = len(RATES) * MINUTE // SECONDS + 1  # the last requests are held back into one more slice
WORK = {"receiver": 0.001559, "storage": 0.001417}
RECORDINGS = 200


def made_up(work: float, seed: int) -> tuple[list[int], list[float], list[float]]:
    """A recording's arrivals and waits in each slice, and the waits by the formula."""
    rng, learned = random.Random(f"recording {seed}"), Learned(0, work)
    came = sorted(
        minute * MINUTE + request / rate + rng.uniform(0, 2)
        for minute, rate in enumerate(RATES)
        for request in range(rate * MINUTE)
    )
    counts = Counter(int(moment // SECONDS) for moment in came)
    arrived = [counts[i] for i in range(COUNT)]
    # The runs that show what is chance have the numbers below RUNS.
    waits = play(came, COUNT, SECONDS, learned, LIMIT, RUNS + seed)
    return arrived, waits, calculate(arrived, SECONDS, learned, LIMIT)


def at_random(work: float, arrived: list[int], run: int) -> list[float]:
    return play(scatter(arrived, SECONDS, run), COUNT, SECONDS, Learned(0, work), LIMIT, run)


if __name__ == "__main__":
    with ProcessPoolExecutor() as pool:
        for name, work in WORK.items():
            recordings = list(pool.map(made_up, [work] * RECORDINGS, range(RECORDINGS)))
            # They differ by a few requests a slice, so one recording's numbers do for all.
            numbers = recordings[0][0]
            played = list(pool.map(at_random, [work] * RUNS, [numbers] * RUNS, range(RUNS)))
            simulated = [fmean(waits) for waits in zip(*played, strict=True)]
            results: dict[str, Counter[str]] = {"formula": Counter(), "made-up service": Counter()}
            for arrived, waits, formula in recordings:
                judged = [0, *arrived[1:-1], 0]
                for way, computed in zip(results, (formula, simulated), strict=True):
                    results[way][judge(judged, waits, [0.0] * COUNT, computed, played).result] += 1
            print(name)
            for way, found in results.items():
                shares = (f"{result} {n / RECORDINGS:.1%}" for result, n in sorted(found.items()))
                print(f"  {way}: {', '.join(shares)}", flush=True)
