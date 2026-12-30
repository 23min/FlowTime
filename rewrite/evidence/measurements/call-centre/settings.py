"""Do the call centre's verdicts depend on the two settings that were chosen on January?

uv run settings.py CALLS_ZIP      (rewrite/input-tables.md, Sources: the calls of January 1999)

Judges each half of January with the other half's habits for 25 combinations of how long a silence counts as a
break and how long an agent needs between two calls, each against 20 random recordings.
"""

import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[3] / "premise-check"))
import calls  # noqa: E402

BREAKS = (10, 15, 20, 30, 60)  # minutes
PAUSES = (0, 5, 10, 15, 20)  # seconds


def verdicts(setting: tuple[int, int]) -> tuple[str, str]:
    calls.SILENCE, calls.PAUSE, calls.MONTHS = setting[0] * 60, setting[1], 20
    january = calls.read_month(Path(sys.argv[1])).visits
    first, second = calls.part(january, 1, 16), calls.part(january, 17, 31)
    results = [
        [c.judgement.result for c in calls.compare(*pair)] for pair in ((second, first), (first, second))
    ]
    return "/".join(r[0] for r in results), "/".join(r[1] for r in results)


if __name__ == "__main__":
    settings = [(silence, pause) for silence in BREAKS for pause in PAUSES]
    with ProcessPoolExecutor() as pool:
        found = dict(zip(settings, pool.map(verdicts, settings), strict=True))
    for measure, name in enumerate(("Wait", "Give up")):
        print(
            f"\n{name}, days 1-16/days 17-31\n| Break after | " + " | ".join(f"{p} s" for p in PAUSES) + " |"
        )
        for silence in BREAKS:
            print(f"| {silence} min | " + " | ".join(found[silence, p][measure] for p in PAUSES) + " |")
