"""Tests for calls.py: a month of the bank's calls as visits.

The rows of 3 January 1999 need the real file, which is not committed: data/calls-1999-01.zip, from the
source named in rewrite/input-tables.md.

Run from this folder: uv run pytest
"""

import re
import zipfile
from pathlib import Path

import pytest

from calls import SILENCE, CallsError, on_duty, read_month, replay_calls
from tables import Visit, slices

JANUARY = Path(__file__).parent / "data" / "calls-1999-01.zip"
HEADER = (
    '"vru.line" "call_id" "customer_id" "priority" "type" "date" "vru_entry" "vru_exit" "vru_time" "q_start" '
    '"q_exit" "q_time" "outcome" "ser_start" "ser_exit" "ser_time" "server" "day.of.week"'
).replace(" ", "\t")
NEVER = "0:00:00"
DAY = 86400


def call(
    outcome: str,
    date="990102",
    menu="10:00:00",
    queue=(NEVER, NEVER),
    service=(NEVER, NEVER),
    server="NO_SERVER",
):
    fields = [
        "AA0101",
        "7",
        "0",
        "2",
        "PS",
        date,
        menu,
        menu,
        "0",
        *queue,
        "0",
        outcome,
        *service,
        "0",
        server,
        "sunday",
    ]
    return fields


def month(folder: Path, *calls: list[str], header: str = HEADER) -> Path:
    lines = [header, *("\t".join([f'"{i}"', *(f'"{f}"' for f in c)]) for i, c in enumerate(calls, 1))]
    path = folder / "month.zip"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("month.txt", "\n".join(lines) + "\n")
    return path


def at(day: int, hours: int, minutes: int, seconds: int = 0) -> float:
    return (day - 1) * DAY + hours * 3600 + minutes * 60 + seconds


def test_a_call_that_queued_waits_until_an_agent_answers(tmp_path: Path) -> None:
    path = month(
        tmp_path,
        call("AGENT", queue=("10:00:00", "10:01:10"), service=("10:01:10", "10:05:00"), server="VICKY"),
    )

    assert read_month(path).visits == [
        Visit("agents", at(2, 10, 0), at(2, 10, 1, 10), at(2, 10, 5), "finished", "VICKY")
    ]


def test_a_call_answered_at_once_does_not_wait(tmp_path: Path) -> None:
    path = month(tmp_path, call("AGENT", service=("10:00:02", "10:05:00"), server="VICKY"))

    assert read_month(path).visits == [
        Visit("agents", at(2, 10, 0, 2), at(2, 10, 0, 2), at(2, 10, 5), "finished", "VICKY")
    ]


def test_a_caller_who_hangs_up_in_the_queue_leaves(tmp_path: Path) -> None:
    path = month(tmp_path, call("HANG", queue=("10:00:00", "10:02:00")))

    assert read_month(path).visits == [Visit("agents", at(2, 10, 0), None, at(2, 10, 2), "left")]


def test_calls_that_never_reached_the_agents_are_left_out_and_counted(tmp_path: Path) -> None:
    path = month(
        tmp_path,
        call("HANG"),
        call("PHANTOM", queue=("10:00:00", "10:00:16"), service=("10:00:16", "10:00:43")),
        call("PHANTOM"),
    )

    read = read_month(path)

    assert read.visits == []
    assert read.left_out == {"hung up in the phone menu": 1, "phantom call": 2}


def test_an_answered_call_without_times_is_left_out_and_counted(tmp_path: Path) -> None:
    path = month(tmp_path, call("AGENT", queue=("10:00:00", "10:02:17"), server="IDIT"))

    read = read_month(path)

    assert read.visits == []
    assert read.left_out == {"answered, but no times recorded": 1}


def test_an_answered_call_without_a_name_has_an_unknown_server(tmp_path: Path) -> None:
    path = month(tmp_path, call("AGENT", service=("10:00:02", "10:05:00")))

    assert read_month(path).visits[0].server is None


def test_a_call_that_runs_past_midnight_ends_the_next_day(tmp_path: Path) -> None:
    path = month(
        tmp_path,
        call("AGENT", queue=("23:58:00", "23:59:40"), service=("23:59:39", "0:03:40"), server="BENSION"),
        call("AGENT", queue=("23:59:00", "0:01:00"), service=("0:01:00", "0:02:00"), server="BENSION"),
        call("HANG", queue=("23:59:00", "0:00:30")),
        call("AGENT", service=("23:50:00", "0:00:00"), server="BENSION"),
    )

    assert [(v.arrived, v.started, v.ended) for v in read_month(path).visits] == [
        (at(2, 23, 58), at(2, 23, 59, 39), at(3, 0, 3, 40)),
        (at(2, 23, 59), at(3, 0, 1), at(3, 0, 2)),
        (at(2, 23, 59), None, at(3, 0, 0, 30)),
        (at(2, 23, 50), at(2, 23, 50), at(3, 0, 0)),
    ]


def test_clocks_a_second_apart_never_give_a_negative_time(tmp_path: Path) -> None:
    path = month(
        tmp_path,
        call("AGENT", queue=("10:00:01", "10:00:01"), service=("10:00:00", "9:59:59"), server="ROTH"),
    )

    (visit,) = read_month(path).visits

    assert visit.arrived == visit.started == visit.ended == at(2, 10, 0, 1)


def test_a_file_with_other_columns_is_refused(tmp_path: Path) -> None:
    path = month(tmp_path, header=HEADER.replace("ser_start", "service_start"))

    with pytest.raises(CallsError, match=re.escape("month.txt: missing column ser_start")):
        read_month(path)


@pytest.mark.skipif(
    not JANUARY.exists(), reason="the bank's calls are not committed; see rewrite/input-tables.md"
)
def test_the_third_of_january_gives_the_rows_in_the_plan() -> None:
    table = slices(read_month(JANUARY).visits, start=at(3, 10, 0), seconds=300, count=4)

    assert [
        (
            r.arrived,
            r.finished,
            r.failed,
            r.left,
            r.inside,
            r.time_inside,
            r.time_waiting,
            r.worked,
            r.servers,
        )
        for r in table
    ] == [
        (17, 12, 0, 2, 12, 1804, 141, 2649, 11),
        (13, 14, 0, 0, 11, 3109, 244, 2815, 11),
        (21, 15, 0, 2, 15, 3129, 504, 2698, 11),
        (12, 17, 0, 0, 10, 3402, 746, 3138, 11),
    ]


def answered(start: float, end: float, server: str | None = "ANAT") -> Visit:
    return Visit("agents", start, start, end, "finished", server)


def test_an_agent_is_on_duty_from_the_first_call_to_the_last() -> None:
    calls = [answered(0, 100), answered(100 + SILENCE, 1500), answered(290, 400, "ROTH")]

    assert on_duty(calls, seconds=300, count=6) == [1, 1, 1, 1, 1, 0]


def test_a_long_silence_is_a_break() -> None:
    calls = [answered(0, 600), answered(601 + SILENCE, 2400)]

    assert on_duty(calls, seconds=600, count=5) == [1, 0, 0, 1, 0]


def test_calls_that_overlap_do_not_shorten_a_shift() -> None:
    assert on_duty([answered(0, 1200), answered(300, 400)], seconds=600, count=3) == [1, 1, 0]


def test_agents_present_for_part_of_a_slice_are_added_up_and_rounded() -> None:
    calls = [answered(0, 200, "A"), answered(200, 600, "B"), answered(0, 140, "C")]

    assert on_duty(calls, seconds=600, count=1) == [1]
    assert on_duty([*calls, answered(0, 400, "D")], seconds=600, count=1) == [2]


def test_callers_who_gave_up_and_unnamed_agents_say_nothing_about_who_is_on_duty() -> None:
    assert on_duty([Visit("agents", 0, None, 600, "left"), answered(0, 600, None)], seconds=600, count=1) == [
        0
    ]


def test_the_replay_does_not_see_the_waits_talks_and_hang_ups_of_the_judged_month() -> None:
    january = [answered(9 * 3600 + 60 * i, 9 * 3600 + 60 * i + 100) for i in range(200)]
    shift = [answered(9 * 3600, 9 * 3600 + 5), answered(11 * 3600, 11 * 3600 + 5)]
    arrivals = [9 * 3600 + 400 * i for i in range(1, 17)]
    calm = [Visit("agents", t, t + 1, t + 60, "finished", "ANAT") for t in arrivals]
    awful = [
        Visit("agents", t, None, t + 900, "left")
        if i % 4 == 3
        else Visit("agents", t, t + 300, t + 390, "finished", "ANAT")
        for i, t in enumerate(arrivals)
    ]

    computed = replay_calls(january, [*shift, *calm], days=1)

    assert computed == replay_calls(january, [*shift, *awful], days=1)
    assert sum(row.waiting for row in computed) > 0
    assert len(computed) == 24 * 12
