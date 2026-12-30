"""A bank's phone calls (rewrite/input-tables.md, Sources) as visits to its agents.

Times are seconds from midnight at the start of the month, on the bank's own clock.
"""

import io
import random
import sys
import zipfile
from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path

from judge import Judgement, judge, play, simple_guess, waiting
from replay import Habits, learn, replay
from tables import Visit, slices

DAY = 86400
SLICE = 300
HALF_HOUR = 1800
MONTHS = 100  # played out at random, for a perfect model's error
# Both were set so that January's average waits come out right, learned on either half and tried on the other.
SILENCE = 1200  # an agent silent for longer than this many seconds was on a break
PAUSE = 10  # seconds an agent needs between two calls
NEVER = "0:00:00"
COLUMNS = ("date", "vru_entry", "q_start", "q_exit", "outcome", "ser_start", "ser_exit", "server")


class CallsError(Exception):
    """A file that does not have the columns the bank's calls have; the message names the file."""


@dataclass
class Month:
    """A month's visits to the agents, and how many records are not among them and why."""

    visits: list[Visit] = field(default_factory=list)
    left_out: Counter[str] = field(default_factory=Counter)


def moment(date: str, clock: str) -> float:
    hours, minutes, seconds = clock.split(":")
    return (int(date[-2:]) - 1) * DAY + int(hours) * 3600 + int(minutes) * 60 + int(seconds)


def after(earlier: float, later: float) -> float:
    """The later moment of a call: past midnight if the clock jumped back, never before the earlier one."""
    if earlier - later > DAY / 2:
        later += DAY
    return max(earlier, later)


def read_month(path: Path) -> Month:
    with zipfile.ZipFile(path) as archive:
        name = archive.namelist()[0]
        lines = io.TextIOWrapper(archive.open(name), encoding="latin-1").read().splitlines()
    header = ["row", *(h.strip('"') for h in lines[0].split("\t"))]
    for column in COLUMNS:
        if column not in header:
            raise CallsError(f"{name}: missing column {column}")
    month = Month()
    for line in lines[1:]:
        call = dict(zip(header, (cell.strip('"') for cell in line.split("\t")), strict=True))
        visit = to_visit(call)
        if isinstance(visit, str):
            month.left_out[visit] += 1
        else:
            month.visits.append(visit)
    return month


def to_visit(call: dict[str, str]) -> Visit | str:
    """The call as a visit to the agents, or the reason it is not one."""
    queued = call["q_start"] != NEVER
    entered = moment(call["date"], call["vru_entry"])  # the date is the day of this moment
    if call["outcome"] == "PHANTOM":
        return "phantom call"
    if call["outcome"] == "HANG":
        if not queued:
            return "hung up in the phone menu"
        arrived = after(entered, moment(call["date"], call["q_start"]))
        return Visit("agents", arrived, None, after(arrived, moment(call["date"], call["q_exit"])), "left")
    if call["ser_start"] == NEVER and call["ser_exit"] == NEVER:
        return "answered, but no times recorded"
    answered = after(entered, moment(call["date"], call["ser_start"]))
    arrived = after(entered, moment(call["date"], call["q_start"])) if queued else answered
    started = after(arrived, answered)
    ended = after(started, moment(call["date"], call["ser_exit"]))
    server = None if call["server"] == "NO_SERVER" else call["server"]
    return Visit("agents", arrived, started, ended, "finished", server)


def on_duty(visits: Iterable[Visit], seconds: float, count: int) -> list[int]:
    """Agents on duty per slice. The records don't say, so an agent counts from the first call to the last,
    except for breaks: silences longer than SILENCE."""
    shifts: dict[str, list[list[float]]] = defaultdict(list)
    talks = [(v.started, v.ended, v.server) for v in visits if v.started is not None and v.server is not None]
    for start, end, agent in sorted(talks):
        shift = shifts[agent]
        if shift and start - shift[-1][1] <= SILENCE:
            shift[-1][1] = max(shift[-1][1], end)
        else:
            shift.append([start, end])
    present = [0.0] * count
    for start, end in (span for spans in shifts.values() for span in spans):
        for i in range(max(int(start // seconds), 0), min(int(end // seconds) + 1, count)):
            present[i] += max(min(end, (i + 1) * seconds) - max(start, i * seconds), 0)
    return [round(p / seconds) for p in present]


def days_in(visits: Iterable[Visit]) -> int:
    return int(max(v.arrived for v in visits) // DAY) + 1


def part(visits: Iterable[Visit], first: int, last: int) -> list[Visit]:
    """The visits that arrived from day `first` to day `last`."""
    return [v for v in visits if first <= v.arrived // DAY + 1 <= last]


def given(tuning: list[Visit], judged: list[Visit]) -> tuple[list[int], list[int], int, Habits]:
    """All FlowTime is given: the judged part's arrivals and agents, and the tuning part's habits."""
    count = days_in(judged) * DAY // SLICE
    arrived = [row.arrived for row in slices(judged, 0, SLICE, count)]
    return arrived, on_duty(judged, SLICE, count), SLICE, learn(tuning, PAUSE)


@dataclass(frozen=True)
class Comparison:
    """One measure's totals per half hour, and the judge's verdict on them."""

    arrived: list[int]
    real: list[float | None]
    guess: list[float | None]
    computed: list[float]
    judgement: Judgement


def compare(tuning: list[Visit], judged: list[Visit]) -> tuple[Comparison, Comparison]:
    """The seconds of waiting, and the callers who gave up."""

    def happened(visits: list[Visit]) -> tuple[list[int], list[float | None], list[float | None]]:
        count = days_in(visits) * DAY // HALF_HOUR
        table = slices(visits, 0, HALF_HOUR, count)
        return [r.arrived for r in table], waiting(visits, HALF_HOUR, count), [r.left for r in table]

    def half_hours(values: list[float]) -> list[float]:
        size = HALF_HOUR // SLICE
        return [sum(values[i : i + size]) for i in range(0, len(values), size)]

    told = given(tuning, judged)
    computed = replay(*told)
    months = [play(*told, random.Random(seed)) for seed in range(MONTHS)]
    tuned_arrived, *tuned = happened(tuning)
    arrived, *real = happened(judged)

    def one(measure: int, values: list[float], played: list[list[float]]) -> Comparison:
        guess = simple_guess(tuned[measure], tuned_arrived, arrived, DAY // HALF_HOUR)
        verdict = judge(arrived, real[measure], guess, values, played)
        return Comparison(arrived, real[measure], guess, values, verdict)

    return (
        one(
            0, half_hours([r.waiting for r in computed]), [half_hours([r.waiting for r in m]) for m in months]
        ),
        one(1, half_hours([r.left for r in computed]), [half_hours([r.left for r in m]) for m in months]),
    )


def show(tuning: list[Visit], judged: list[Visit]) -> None:
    for name, unit, c in zip(
        ("seconds of waiting per call", "callers who give up, per 100"),
        (1, 100),
        compare(tuning, judged),
        strict=True,
    ):
        j = c.judgement
        columns = (("real", c.real), ("simple guess", c.guess), ("FlowTime", c.computed))
        calls = sum(c.arrived[i] for i in j.largest)
        averages = ", ".join(
            f"{label} {unit * sum(values[i] or 0 for i in j.largest) / calls:.1f}"
            for label, values in columns
        )
        print(f"\n{name}: {averages}")
        print(
            f"  average miss per half hour: simple guess {unit * j.guess:.2f}, a perfect model "
            f"{unit * j.perfect:.2f}, halfway {unit * j.mark:.2f}, FlowTime {unit * j.flowtime:.2f}: "
            f"{j.result}"
        )
        print(f"  half hours judged {len(j.largest)}, left out {j.left_out}; the largest differences:")
        for i in j.largest[:10]:
            day, time = divmod(i, DAY // HALF_HOUR)
            print(
                f"    day {day + 1:2} {time // 2:02}:{time % 2 * 30:02} {c.arrived[i]:4} calls"
                f"  real {unit * (c.real[i] or 0) / c.arrived[i]:6.1f}"
                f"  guess {unit * (c.guess[i] or 0) / c.arrived[i]:6.1f}"
                f"  FlowTime {unit * c.computed[i] / c.arrived[i]:6.1f}"
            )


def main(files: list[str]) -> None:
    """Judge the second month with habits from the first. One month alone is judged half by half."""
    months = []
    for file in files:
        month = read_month(Path(file))
        months.append(month.visits)
        print(f"{file}: not counted: {', '.join(f'{n} {why}' for why, n in month.left_out.items())}")
    if len(months) == 1:
        halves = [("days 1-16", part(months[0], 1, 16)), ("days 17-31", part(months[0], 17, 31))]
        pairs = [halves, halves[::-1]]
    else:
        pairs = [list(zip(files, months, strict=True))]
    for (tuned_on, tuning), (judged_on, judged) in pairs:
        print(f"\nHabits from {tuned_on}, judged on {judged_on}: {len(judged)} calls")
        show(tuning, judged)


if __name__ == "__main__":
    main(sys.argv[1:])
