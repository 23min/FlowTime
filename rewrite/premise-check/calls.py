"""A bank's phone calls (rewrite/input-tables.md, Sources) as visits to its agents.

Times are seconds from midnight at the start of the month, on the bank's own clock.
"""

import io
import zipfile
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from tables import Visit

DAY = 86400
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
