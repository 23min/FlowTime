"""Tests for calls.py: a month of the bank's calls as visits.

The rows of 3 January 1999 need the real file, which is not committed: data/calls-1999-01.zip, from the
source named in rewrite/input-tables.md.

Run from this folder: uv run pytest
"""

import random
import re
import zipfile
from pathlib import Path
from statistics import fmean

import pytest

from calls import MONTHS, PAUSE, SILENCE, CallsError, compare, given, main, on_duty, part, read_month
from judge import play
from replay import learn, replay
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
        call("AGENT", "990102", "23:57:00", ("23:58:00", "23:59:40"), ("23:59:39", "0:03:40")),
        call("AGENT", "990102", "23:58:00", ("23:59:00", "0:01:00"), ("0:01:00", "0:02:00")),
        call("HANG", "990102", "23:58:00", ("23:59:00", "0:00:30")),
        call("AGENT", "990102", "23:49:00", service=("23:50:00", "0:00:00")),
    )

    assert [(v.arrived, v.started, v.ended) for v in read_month(path).visits] == [
        (at(2, 23, 58), at(2, 23, 59, 39), at(3, 0, 3, 40)),
        (at(2, 23, 59), at(3, 0, 1), at(3, 0, 2)),
        (at(2, 23, 59), None, at(3, 0, 0, 30)),
        (at(2, 23, 50), at(2, 23, 50), at(3, 0, 0)),
    ]


def test_a_call_that_reaches_the_agents_after_midnight_arrives_the_next_day(tmp_path: Path) -> None:
    path = month(
        tmp_path,
        call("AGENT", menu="23:59:57", queue=("0:00:05", "0:01:00"), service=("0:01:00", "0:02:00")),
        call("AGENT", menu="23:59:48", service=("0:00:02", "0:02:00")),
        call("HANG", menu="23:59:50", queue=("0:00:05", "0:00:30")),
    )

    assert [(v.arrived, v.started, v.ended) for v in read_month(path).visits] == [
        (at(3, 0, 0, 5), at(3, 0, 1), at(3, 0, 2)),
        (at(3, 0, 0, 2), at(3, 0, 0, 2), at(3, 0, 2)),
        (at(3, 0, 0, 5), None, at(3, 0, 0, 30)),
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


def test_the_order_of_the_calls_makes_no_difference_to_who_is_on_duty() -> None:
    calls = [answered(0, 100), answered(900, 1000), answered(2000, 2400)]

    assert on_duty(calls[::-1], 300, 8) == on_duty(calls, 300, 8) == [1] * 8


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

    computed = replay(*given(january, [*shift, *calm]))

    assert computed == replay(*given(january, [*shift, *awful]))
    assert sum(row.waiting for row in computed) > 0
    assert len(computed) == 24 * 12


def test_flowtime_is_told_the_judged_arrivals_and_agents_and_the_tuning_habits() -> None:
    tuning = [answered(9 * 3600 + 60 * i, 9 * 3600 + 60 * i + 90, name) for i in range(100) for name in "AB"]
    judged = [answered(3600, 5400), answered(3700, 3800, "ROTH"), Visit("agents", 5000, None, 5100, "left")]

    arrived, servers, seconds, habits = given(tuning, judged)

    assert seconds == 300
    assert [i for i, n in enumerate(arrived) for _ in range(n)] == [12, 12, 16]
    assert [i for i, n in enumerate(servers) if n] == [12, 13, 14, 15, 16, 17]
    assert max(servers) == 1
    assert habits == learn(tuning, PAUSE)


def test_a_part_of_a_month_holds_the_calls_that_arrived_on_its_days() -> None:
    before, first, last, after = (answered(t, t + 60) for t in (DAY - 1, DAY, 3 * DAY - 1, 3 * DAY))

    assert part([before, first, last, after], first=2, last=3) == [first, last]


def waited(arrived: float, wait: float) -> Visit:
    return Visit("agents", arrived, arrived + wait, arrived + wait + 100, "finished", "ANAT")


def test_real_values_guess_and_computed_values_are_set_side_by_side_per_half_hour() -> None:
    """The tuning days have calls from nine to half past nine only, so there is no guess for the afternoon."""
    nine, three = at(1, 9, 0), at(1, 15, 0)
    tuning = [waited(nine + 60 * i, 40) for i in range(3)]
    tuning += [Visit("agents", nine + DAY, None, nine + DAY + 200, "left")]
    judged = [waited(nine, 0), waited(nine + 1790, 30), waited(three, 0), waited(three + 60, 50)]
    judged += [Visit("agents", nine + 300, None, nine + 360, "left")]

    wait, give_up = compare(tuning, judged)

    assert (wait.arrived[18], wait.arrived[30], sum(wait.arrived)) == (3, 2, 5)
    assert (wait.real[18], wait.real[19], wait.real[30]) == (60 + 10, 20, 50)
    assert (give_up.real[18], give_up.real[19], give_up.real[30]) == (1, 0, 0)
    assert (wait.guess[18], wait.guess[30]) == (3 * (3 * 40 + 200) / 4, None)
    assert (give_up.guess[18], give_up.guess[30]) == (3 * 1 / 4, None)
    computed = replay(*given(tuning, judged))[18 * 6 : 19 * 6]
    assert wait.computed[18] == pytest.approx(sum(row.waiting for row in computed))
    assert give_up.computed[18] == pytest.approx(sum(row.left for row in computed))
    for one in (wait, give_up):
        guess, real = one.guess[18], one.real[18]
        assert guess is not None and real is not None
        assert one.judgement.guess == pytest.approx(abs(guess - real) / 3)
        assert one.judgement.flowtime == pytest.approx(abs(one.computed[18] - real) / 3)
        assert one.judgement.left_out == 1


def test_a_perfect_models_error_comes_from_many_different_random_months() -> None:
    tuning = [waited(at(1, 9, 0) + 60 * i, 40) for i in range(3)]
    tuning += [Visit("agents", at(1, 9, 0), None, at(1, 9, 3), "left")]
    judged = [waited(at(1, 9, 0) + 100 * i, 30) for i in range(10)]

    wait, give_up = compare(tuning, judged)

    months = [play(*given(tuning, judged), random.Random(seed))[18 * 6 : 19 * 6] for seed in range(MONTHS)]
    waits = [sum(row.waiting for row in month) for month in months]
    leavers = [sum(row.left for row in month) for month in months]
    assert len(set(waits)) > MONTHS / 2
    for one, values in ((wait, waits), (give_up, leavers)):
        assert one.judgement.perfect == pytest.approx(fmean(abs(v - fmean(values)) for v in values) / 10)


def month_of_calls(folder: Path, days: int) -> Path:
    folder.mkdir()
    rows = [
        call(
            "AGENT",
            date=f"9901{day:02}",
            queue=("10:00:00", f"10:00:{day + minute:02}"),
            service=(f"10:00:{day + minute:02}", f"10:{minute:02}:59"),
            server="VICKY",
        )
        for day in range(1, days + 1)
        for minute in range(1, 6)
    ]
    return month(folder, *rows)


def test_two_months_are_judged_with_one_command(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    january, february = month_of_calls(tmp_path / "jan", 3), month_of_calls(tmp_path / "feb", 2)

    main([str(january), str(february)])

    out = capsys.readouterr().out
    assert out.count("Habits from") == 1
    assert f"Habits from {january}, judged on {february}: 10 calls" in out
    waits = re.search(r"seconds of waiting per call: real 4\.5, simple guess 5\.0, FlowTime \d", out)
    assert waits, out
    assert re.search(r"day  2 10:00 +5 calls +real +5\.0 +guess +5\.0 +FlowTime +\d", out), out
    for unit, c in zip(
        (1, 100), compare(read_month(january).visits, read_month(february).visits), strict=True
    ):
        j = c.judgement
        assert (
            f"simple guess {unit * j.guess:.2f}, a perfect model {unit * j.perfect:.2f}, "
            f"halfway {unit * j.mark:.2f}, FlowTime {unit * j.flowtime:.2f}: {j.result}\n"
            f"  half hours judged {len(j.largest)}, left out {j.left_out}"
        ) in out


def test_calls_and_half_hours_left_out_are_shown(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    january = month_of_calls(tmp_path / "jan", 1)
    morning, afternoon = (call("AGENT", service=(f"{h}:00:00", f"{h}:01:00")) for h in (10, 15))
    february = month(tmp_path, call("HANG"), call("HANG"), morning, afternoon)

    main([str(january), str(february)])

    out = capsys.readouterr().out
    assert f"{february}: not counted: 2 hung up in the phone menu" in out
    assert "half hours judged 1, left out 1" in out  # January has no calls at three


def test_one_month_is_judged_half_by_half(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    january = month_of_calls(tmp_path / "jan", 18)

    main([str(january)])

    out = capsys.readouterr().out
    assert "Habits from days 1-16, judged on days 17-31: 10 calls" in out
    assert "Habits from days 17-31, judged on days 1-16: 80 calls" in out
    assert re.search(r"day 18 10:00 +5 calls", out), out
