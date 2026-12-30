"""Could a calculation reach step A3's pass mark on the recordings that the lab will make?

uv run ../evidence/measurements/cpu-limit/mark.py      (from rewrite/premise-check)

The recordings are made up: the load that the lab is asked for, a minute each at 10 to 100 requests a second,
in slices of ten seconds, through made_up.py's imitation of Linux with the lab's CPU limit. Each service needs
the CPU time per request of the lab's first recording. The mark is halfway from the simple guess, the wait in
the quietest slices, to a perfect model, here the average of other made-up recordings. Slices at 90% of the
limit or more don't count.
"""

import random
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from statistics import fmean

sys.path.insert(0, str(Path(__file__).parents[3] / "premise-check"))
from made_up import serve  # noqa: E402
from service import PERIOD, run_limited  # noqa: E402

LIMIT, CORES, SPREAD, SECONDS = 0.2, 6, 0.5, 10
RATES = [rate for rate in (10, 20, 40, 60, 80, 90, 100) for _ in range(6)]
WORK = {"receiver": 0.00178, "storage": 0.0016, "encryption": 0.00132}
RECORDINGS = 200


def record(work: float, seed: int) -> list[float]:
    """The mean wait of the requests that arrive in each slice."""
    rng = random.Random(seed)
    arrived = [
        SECONDS * i + second
        for i, rate in enumerate(RATES)
        for second in sorted(rng.uniform(0, SECONDS) for _ in range(rate * SECONDS))
    ]
    works = [rng.gammavariate(1 / SPREAD**2, work * SPREAD**2) for _ in arrived]
    waits = [e - a - w for e, a, w in zip(serve(arrived, works, LIMIT, CORES), arrived, works, strict=True)]
    return [
        fmean(w for w, a in zip(waits, arrived, strict=True) if a // SECONDS == i) for i in range(len(RATES))
    ]


def formula(work: float) -> list[float]:
    state, waits = [1.0], []
    for rate in RATES:
        stretch = run_limited(state, rate, work, SPREAD, LIMIT, CORES, round(SECONDS / PERIOD))
        state = stretch.state
        waits.append(stretch.waiting / (rate * SECONDS))
    return waits


def reached(work: float) -> str:
    counted = [i for i, rate in enumerate(RATES) if rate * work < 0.9 * LIMIT]

    def error(one: list[float], other: list[float]) -> float:
        return sum(RATES[i] * abs(one[i] - other[i]) for i in counted) / sum(RATES[i] for i in counted)

    with ProcessPoolExecutor() as pool:
        made = list(pool.map(record, [work] * RECORDINGS, range(RECORDINGS)))
    learned, judged = made[: RECORDINGS // 2], made[RECORDINGS // 2 :]
    simulated = [fmean(slices) for slices in zip(*learned, strict=True)]
    perfect = fmean(error(recording, simulated) for recording in learned)
    shares = []
    for answer in simulated, formula(work):
        passes = 0
        for recording in judged:
            guess = fmean(recording[i] for i, rate in enumerate(RATES) if rate == min(RATES))
            passes += error(recording, answer) <= (error(recording, [guess] * len(RATES)) + perfect) / 2
        shares.append(f"{passes / len(judged):4.0%}")
    return f"the simulation {shares[0]}, the formula {shares[1]}"


if __name__ == "__main__":
    for name, work in WORK.items():
        print(f"{name:10} reaches the mark: {reached(work)}", flush=True)
