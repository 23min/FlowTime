"""Do computed waits grow with load the way the bank's real waits did?

uv run by_load.py CALLS_ZIP      (rewrite/input-tables.md, Sources: the calls of January 1999)

Each half of January is worked out with habits from the other half. Its half hours are grouped by load, the
share of the agents' time that the calls needed: calls x the usual call's length / agents on duty. Load uses
only what FlowTime is told.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[3] / "premise-check"))
from calls import HALF_HOUR, PAUSE, SLICE, compare, given, part, read_month  # noqa: E402

EDGES = (0, 0.5, 0.65, 0.8, 0.95, 1.1, float("inf"))

if __name__ == "__main__":
    january = read_month(Path(sys.argv[1])).visits
    halves = (part(january, 1, 16), "days 1-16"), (part(january, 17, 31), "days 17-31")
    for (tuning, _), (judged, name) in (halves[::-1], halves):
        _, servers, _, habits = given(tuning, judged)
        measures = compare(tuning, judged)
        size = HALF_HOUR // SLICE
        agents = [sum(servers[i : i + size]) / size for i in range(0, len(servers), size)]
        arrived = measures[0].arrived
        load = {
            i: arrived[i] * (habits.work_at(i * HALF_HOUR) - PAUSE) / HALF_HOUR / agents[i]
            if agents[i]
            else float("inf")
            for i in measures[0].judgement.largest
        }
        print(
            f"\n{name}\n| Load | Calls | Wait: real | FlowTime | guess | Give up: real | FlowTime | guess |"
        )
        for low, high in zip(EDGES, EDGES[1:], strict=False):
            group = [i for i, x in load.items() if low <= x < high or x == high]
            calls = sum(arrived[i] for i in group)
            cells = [
                f"{unit * sum(values[i] or 0 for i in group) / calls:.1f}{sign}"
                for c, unit, sign in zip(measures, (1, 100), (" s", "%"), strict=True)
                for values in (c.real, c.computed, c.guess)
            ]
            label = f"{low:.0%} to {high:.0%}" if high < float("inf") else f"over {low:.0%}"
            print(f"| {label} | {calls} | {' | '.join(cells)} |")
