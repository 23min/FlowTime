"""A bank's phone calls (rewrite/input-tables.md, Sources) as visits to its agents.

Times are seconds from midnight at the start of the month, on the bank's own clock.
"""

import io
import zipfile
from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path

from replay import learn, replay
from service import Stretch
from tables import Visit, slices

DAY = 86400
SLICE = 300
# Both fit January best, learned on either half and tried on the other.
SILENCE = 1200  # an agent silent for longer than this many seconds was on a break
PAUSE = 10  # seconds an agent needs between two calls
NEVER = "0:00:00"
COLUMNS = ("date", "q_start", "q_exit", "outcome", "ser_start", "ser_exit", "server")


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
    if call["outcome"] == "PHANTOM":
        return "phantom call"
    if call["outcome"] == "HANG":
        if not queued:
            return "hung up in the phone menu"
        arrived = moment(call["date"], call["q_start"])
        return Visit("agents", arrived, None, after(arrived, moment(call["date"], call["q_exit"])), "left")
    if call["ser_start"] == NEVER and call["ser_exit"] == NEVER:
        return "answered, but no times recorded"
    answered = moment(call["date"], call["ser_start"])
    arrived = moment(call["date"], call["q_start"]) if queued else answered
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


def replay_calls(tuning: Iterable[Visit], judged: Iterable[Visit], days: int) -> list[Stretch]:
    """The judged days, worked out from their arrivals and agents alone and the tuning visits' habits."""
    judged = list(judged)
    count = days * DAY // SLICE
    arrived = [row.arrived for row in slices(judged, 0, SLICE, count)]
    return replay(arrived, on_duty(judged, SLICE, count), SLICE, learn(tuning, PAUSE))
