"""Tests for ramp.py: small tables worked out by hand, and the made-up service.

The lab's recordings are not committed, and no test needs them.
"""

import csv
import random
import re
from collections import Counter
from collections.abc import Iterable
from dataclasses import replace
from itertools import accumulate
from pathlib import Path
from statistics import fmean, stdev

import pytest

import climb
from ramp import (
    CORES,
    HEADER,
    LESS,
    MORE,
    SPREAD,
    Comparison,
    Learned,
    calculate,
    compare,
    learn,
    main,
    moments,
    play,
    report,
    scatter,
)
from service import run_limited
from tables import Call, Link, Links, Places, Recording, Slice, Visit


def row(
    arrived: int,
    seconds_each: float,
    worked: float | None,
    calls_each: float = 0,
    servers: float | None = 0.2,
) -> Slice:
    """Ten seconds in which everything that arrived also finished. Half the limit is 1 second of `worked`."""
    return Slice(
        start=0,
        seconds=10,
        arrived=arrived,
        finished=arrived,
        time_inside=arrived * seconds_each,
        time_waiting=None,
        time_calls=arrived * calls_each,
        worked=worked,
        servers=servers,
    )


# The first and the last slice with work in them are cut off, and say something else than the rest.
IDLE, CUT = row(0, 0, None, servers=None), row(10, 0.9, 0.01)
QUIET = [row(100, 0.005, 0.3), row(300, 0.003, 0.9)]
BUSY = [row(400, 0.006, 1.0), row(600, 0.009, 1.2)]


def test_time_without_waiting_comes_from_below_half_the_limit_and_work_from_half_up() -> None:
    """Both are averages over the requests that finished, and a few more arrived."""
    rows = [replace(one, arrived=one.arrived + 9) for one in (*QUIET, *BUSY)]
    learned = learn({"receiver": [IDLE, CUT, *rows, CUT, IDLE]}, {}, "receiver")
    assert learned.unhindered == pytest.approx((0.5 + 0.9) / 400)
    assert learned.work == pytest.approx(2.2 / 1000)


def test_a_called_services_time_is_what_its_callers_wait_less_the_calls_it_makes() -> None:
    """Its own records say 3 ms, but its callers wait 5 ms, and it spends 2 ms of that on calls."""
    rows = [CUT, row(100, 0.003, 0.3, calls_each=0.002), row(500, 0.003, 1.5, calls_each=0.002), CUT]
    links: Links = {
        ("receiver", "storage"): [Link(0, 10, r.arrived, r.finished, r.finished * 0.005) for r in rows],
        ("storage", "fake"): [Link(0, 10, r.arrived, r.finished, r.finished * 0.002) for r in rows],
    }
    assert learn({"storage": rows}, links, "storage").unhindered == pytest.approx(0.003)


@pytest.mark.parametrize("missing", ["worked", "servers", "time_calls"])
def test_a_slice_with_an_unknown_value_teaches_nothing(missing: str) -> None:
    unknown = replace(row(700, 0.5, 0.4), **{missing: None})
    known: Places = {"receiver": [CUT, *QUIET, *BUSY, CUT]}
    places: Places = {"receiver": [CUT, *QUIET, unknown, *BUSY, CUT]}
    assert learn(places, {}, "receiver") == learn(known, {}, "receiver")


@pytest.mark.parametrize("rows", [QUIET, BUSY], ids=["never busy", "never quiet"])
def test_a_recording_that_never_comes_to_one_side_of_half_the_limit_is_refused(rows: list[Slice]) -> None:
    with pytest.raises(ValueError, match="storage"):
        learn({"storage": [CUT, *rows, CUT]}, {}, "storage")


def test_each_slice_takes_the_time_without_waiting_and_the_calculated_wait() -> None:
    """The second slice brings more work than the limit allows, so the third starts with a backlog."""
    learned = Learned(unhindered=0.002, work=0.0016)
    arrived = [600, 1500, 900, 0, 900]
    found = calculate(arrived, 10, learned, limit=0.21)

    state = [1.0]
    for n, seconds in zip(arrived, found, strict=True):
        stretch = run_limited(state, n / 10, 0.0016, SPREAD, 0.21, CORES, periods=100)
        state = stretch.state
        assert seconds == pytest.approx(n * 0.002 + stretch.waiting)
    assert found[2] > 2 * found[4]


def test_requests_wait_in_the_slice_they_arrive_in() -> None:
    """30 requests at once, at the end of the second slice, need more than twice the 20 ms that the limit
    allows in a tenth of a second. Most of them are done in the third. The rest come one by one. With a limit
    of all six cores, nobody waits longer than it takes to do 48 ms of work on them."""
    learned = Learned(unhindered=0.002, work=0.0016)
    came = [1.0, 2.0, 3.0, *[19.95] * 30, 21.0, 22.0]
    seconds = play(came, 3, 10, learned, limit=0.2, run=1)
    assert seconds[0] < 3 * 0.01
    assert seconds[1] > 30 * 0.002 + 10 * 0.05
    assert seconds[2] < 2 * 0.01
    assert play(came, 3, 10, learned, limit=6, run=1)[1] < 30 * (0.002 + 0.01)


def test_a_request_that_needs_more_work_than_the_average_takes_longer() -> None:
    learned = Learned(unhindered=0.002, work=0.0016)
    alone = play([10 * i + 5 for i in range(5000)], 5000, 10, learned, limit=6, run=1)
    assert fmean(alone) == pytest.approx(0.002, rel=0.02)
    assert stdev(alone) == pytest.approx(SPREAD * 0.0016, rel=0.05)


def test_random_requests_wait_as_long_as_in_the_made_up_services_own_table() -> None:
    """At 80% of the limit, for a service like the lab's receiver. By chance, the average of this many runs is
    off by about 6%."""
    with climb.TABLE.open(newline="") as file:
        expected = next(float(line["wait"]) for line in csv.DictReader(file) if line["load"] == "0.8")
    rate, learned = 0.8 * climb.LIMIT / climb.WORK, Learned(unhindered=0, work=climb.WORK)
    rng, waited, requests = random.Random(1), 0.0, 0
    for run in range(64):
        came = list(accumulate(rng.expovariate(rate) for _ in range(4000)))
        waited += sum(play(came, 10, 10, learned, climb.LIMIT, run))
        requests += len(came)
    assert waited / requests == pytest.approx(expected, rel=0.2)


def test_a_run_can_be_played_again_and_another_one_differs() -> None:
    learned = Learned(unhindered=0, work=0.0018)
    came = scatter([900, 900], 10, run=1)
    assert came == scatter([900, 900], 10, run=1) != scatter([900, 900], 10, run=2)
    first, again, other = (play(came, 2, 10, learned, limit=0.2, run=run) for run in (1, 1, 2))
    assert first == again != other


def test_exactly_the_given_number_comes_in_every_slice_in_order() -> None:
    came = scatter([3, 0, 2], 10, run=1)
    assert [int(moment // 10) for moment in came] == [0, 0, 0, 2, 2]
    assert came == sorted(came)


def test_requests_are_scattered_evenly_over_a_slice() -> None:
    came = scatter([0, 20_000], 10, run=1)
    in_each_second = Counter(int(moment) for moment in came)
    assert [in_each_second[second] for second in range(10, 20)] == pytest.approx([2000] * 10, rel=0.1)


def test_a_request_comes_when_its_caller_asks_or_else_when_it_arrives() -> None:
    recording = Recording(
        visits=[
            Visit("storage", 101.5, None, 101.6, "finished"),
            Visit("receiver", 102.0, None, 102.4, "finished"),
            Visit("receiver", 101.0, None, 101.9, "finished"),
        ],
        calls=[Call("receiver", "storage", 101.4, 0.2), Call("storage", "fake", 101.5, 0.05)],
        start=100,
        end=110,
    )
    assert moments(recording, "receiver") == [1.0, 2.0]
    assert moments(recording, "storage") == [pytest.approx(1.4)]


LEARNED = Learned(unhindered=0.002, work=0.0016)
RISING = [50, 100, 900, 1000, 1100, 1100, 50]  # the last but one uses 88% of the limit


def recorded(arrived: list[int], seconds_each: list[float], limit: float = 0.2) -> list[Slice]:
    """A request took this long in each slice. The limit was another one while there was no work."""
    rows = [row(n, s, None, servers=limit) for n, s in zip(arrived, seconds_each, strict=True)]
    return [*rows, row(0, 0, None, servers=9)]


def judged(rows: list[Slice]) -> Comparison:
    came = scatter([one.arrived for one in rows], 10, run=0)
    return compare({"receiver": rows}, {}, "receiver", came, LEARNED, runs=20)


def by_the_formula(arrived: list[int], limit: float = 0.2) -> list[float]:
    return [t / n for t, n in zip(calculate(arrived, 10, LEARNED, limit), arrived, strict=True)]


def test_a_recording_that_does_what_the_formula_says_passes() -> None:
    found = judged(recorded(RISING, by_the_formula(RISING)))
    assert found.formula.result == "pass"
    assert found.formula.flowtime == pytest.approx(0)


def test_the_limit_is_the_one_that_the_recording_names() -> None:
    arrived = [50, 100, 1800, 2000, 50]
    found = judged(recorded(arrived, by_the_formula(arrived, limit=0.4), limit=0.4))
    assert found.formula.flowtime == pytest.approx(0)


def test_a_limit_that_changes_while_there_is_work_is_refused() -> None:
    rows = recorded(RISING, [0.002] * 7)
    rows[2] = replace(rows[2], servers=0.4)
    with pytest.raises(ValueError):
        judged(rows)


def test_the_made_up_service_answers_with_the_average_of_its_runs() -> None:
    """Once it knows how many requests came in each slice, and once when each of them came. Both are set
    against the formula's mark."""

    def average(runs: list[list[float]]) -> list[float]:
        return [fmean(each) / n for n, each in zip(RISING, zip(*runs, strict=True), strict=True)]

    came = scatter(RISING, 10, run=0)
    told_numbers = [play(scatter(RISING, 10, run), 7, 10, LEARNED, 0.2, run) for run in range(20)]
    told_moments = [play(came, 7, 10, LEARNED, 0.2, run) for run in range(20)]
    one = judged(recorded(RISING, average(told_numbers)))
    other = judged(recorded(RISING, average(told_moments)))
    assert (one.by_numbers.flowtime, other.by_moments.flowtime) == (pytest.approx(0), pytest.approx(0))
    assert one.formula.mark == one.by_numbers.mark == one.by_moments.mark


def test_a_recording_far_from_both_the_formula_and_the_guess_fails() -> None:
    assert judged(recorded(RISING, [0.02] * 7)).formula.result == "fail"


def test_a_recording_so_quiet_that_nothing_waits_is_untested() -> None:
    assert judged(recorded([50] * 7, [0.002] * 7)).formula.result == "untested"


def test_what_is_chance_does_not_depend_on_when_the_recorded_requests_came() -> None:
    """Only the made-up service that is told the moments answers differently."""
    places: Places = {"receiver": [row(n, 0.004, None) for n in RISING]}
    one, other = (
        compare(places, {}, "receiver", scatter(RISING, 10, run=run), LEARNED, runs=5) for run in (100, 101)
    )
    assert one.formula.perfect > 0
    assert (one.formula, one.by_numbers) == (other.formula, other.by_numbers)
    assert one.by_moments != other.by_moments


def test_requests_outside_the_recordings_slices_are_left_out() -> None:
    """A recording ends at any moment, and its slices are whole."""
    rows = recorded(RISING, [0.004] * 7)
    came = scatter([one.arrived for one in rows], 10, run=0)
    inside, beyond = (
        compare({"receiver": rows}, {}, "receiver", moments, LEARNED, runs=2)
        for moments in (came, [-3.0, *came, 10 * len(rows), 10 * len(rows) + 1.5])
    )
    assert inside == beyond


def test_requests_that_finish_in_a_later_slice_count_where_they_arrive() -> None:
    took = by_the_formula(RISING)
    rows = recorded(RISING, took)
    rows[3] = replace(rows[3], finished=900, time_inside=900 * took[3])
    rows[4] = replace(rows[4], finished=1200, time_inside=1200 * took[4])
    assert judged(rows).formula.flowtime == pytest.approx(0)


def test_a_slice_between_90_and_110_percent_of_the_limit_is_listed_and_not_judged() -> None:
    """These use 8, 89, 91, 109 and 111% of it. What was recorded at 91 and 109% is far off."""
    arrived = [50, 100, 1112, 1138, 1362, 1388, 50]
    took = by_the_formula(arrived)
    took[3] = took[4] = 5.0
    found = judged(recorded(arrived, took))
    assert (found.near, sorted(found.formula.largest)) == ([3, 4], [1, 2, 5])
    assert found.formula.result == "pass"


@pytest.mark.parametrize("missing", ["time_calls", "servers"])
def test_a_slice_with_an_unknown_value_is_left_out_and_counted(missing: str) -> None:
    rows = recorded(RISING, [0.002] * 7)
    rows[3] = replace(rows[3], **{missing: None})
    found = judged(rows)
    assert (found.formula.left_out, sorted(found.formula.largest)) == (1, [1, 2, 4, 5])


def test_the_slices_cut_off_at_the_ends_are_not_judged() -> None:
    took = by_the_formula(RISING)
    took[0] = took[-1] = 5.0
    found = judged(recorded(RISING, took))
    assert sorted(found.formula.largest) == [1, 2, 3, 4, 5]
    assert found.formula.left_out == 0


def lab(arrived: list[int], work: float, late: float = 0) -> tuple[Recording, Places, Links]:
    """A recording of the lab in which each request takes 9 ms at the receiver. It asks storage and then
    encryption, and each takes 3 ms. Those of the second slice stay `late` seconds longer at the receiver.
    Storage needs a tenth less than the given work a request."""
    came = scatter(arrived, 10, run=0)
    recording = Recording(
        visits=[
            Visit("receiver", t, None, t + 0.009 + late * (10 <= t < 20), "finished", on_calls=0.006)
            for t in came
        ]
        + [Visit("storage", t + 0.001, None, t + 0.004, "finished", on_calls=0) for t in came]
        + [Visit("encryption", t + 0.005, None, t + 0.008, "finished", on_calls=0) for t in came],
        calls=[Call("receiver", "storage", t + 0.001, 0.003) for t in came]
        + [Call("receiver", "encryption", t + 0.005, 0.003) for t in came],
        start=0,
        end=10 * len(arrived),
    )
    places = {
        place: [
            replace(one, worked=one.arrived * work * (0.9 if place == "storage" else 1), servers=0.2)
            for one in rows
        ]
        for place, rows in recording.places(10).items()
    }
    return recording, places, recording.links(10)


def blocks(lines: Iterable[str]) -> dict[str, list[str]]:
    """What the report says of each service."""
    found: dict[str, list[str]] = {}
    for line in lines:
        if not line.startswith(" "):
            found[line.split(":")[0]] = []
        found[list(found)[-1]].append(line)
    return found


def test_the_report_says_how_each_way_of_calculating_does_for_each_service() -> None:
    """With the work learned from the first recording and the moments of the second."""
    arrived = [50, 100, 900, 1000, 1000, 50]
    first, second = lab(arrived, 0.0016), lab(arrived, 0.0011)
    recording, places, links = second
    said = blocks(report(first, second, runs=2))
    assert list(said) == ["receiver", "storage", "encryption"]
    for place, lines in said.items():
        learned = learn(first[1], first[2], place)
        one, more, less = (
            compare(places, links, place, moments(recording, place), replace(learned, work=work), runs=2)
            for work in (learned.work, learned.work * 1.03, learned.work * 0.97)
        )
        expected = {
            "the formula": one.formula,
            "the made-up service, told the numbers": one.by_numbers,
            "the made-up service, told the moments": one.by_moments,
            f"the formula{MORE}": more.formula,
            f"the formula{LESS}": less.formula,
        }
        for line, (way, judgement) in zip(lines[1:6], expected.items(), strict=True):
            name, rest = line.strip().split(": ")
            errors = (judgement.flowtime, judgement.mark, judgement.guess, judgement.perfect)
            assert name == way
            assert rest.startswith(judgement.result) == (place != "encryption")
            assert [float(x) for x in re.findall(r"\d+\.\d{3}", rest)] == pytest.approx(
                [1000 * error for error in errors], abs=0.00051
            )


def test_the_report_learns_from_the_first_recording_only() -> None:
    said = blocks(report(lab(RISING, 0.0016), lab(RISING, 0.0011), runs=2))
    assert said["receiver"][0] == "receiver: 3.000 ms without waiting, 1.600 ms of CPU a request"


def test_the_report_lists_every_judged_slice_by_its_difference_and_names_the_others() -> None:
    """The fourth slice needs exactly what the limit allows, and the fifth has an unknown time. The second has
    few requests, and they are the furthest off."""
    arrived = [50, 100, 900, 1250, 1000, 1100, 50]
    recording, places, links = lab(arrived, 0.0016, late=0.05)
    places["receiver"][4] = replace(places["receiver"][4], time_calls=None)
    said = blocks(report(lab(arrived, 0.0016), (recording, places, links), runs=2))["receiver"]
    rows = [[float(cell) for cell in line.split()] for line in said[said.index(HEADER) + 1 :]]
    assert rows[0][:3] == [10, 10, 53]
    assert sorted(second for second, *_ in rows) == [10, 20, 50]
    differences = [difference for *_, difference in rows]
    assert differences == pytest.approx([computed - real for _, _, real, computed, _ in rows], abs=0.011)
    assert differences == sorted(differences, key=abs, reverse=True)
    assert "  not judged: 1 too near the limit, from second 30; 1 with an unknown value" in said


def test_the_first_folder_is_learned_from_and_the_second_calculated(monkeypatch, capsys) -> None:
    recordings = {"one": lab(RISING, 0.0016), "other": lab([50, 100, 1000, 50], 0.0011)}
    monkeypatch.setattr("lab.tables", lambda folder: recordings[folder.name])
    monkeypatch.setattr("lab.compare", lambda recording, folder: print(f"{folder.name}'s requests"))
    main(Path("one"), Path("other"), runs=2)
    lines = capsys.readouterr().out.splitlines()
    assert lines[:4] == ["learned from one", "one's requests", "calculated for other", "other's requests"]
    receiver = blocks(lines[5:])["receiver"]
    assert receiver[0] == "receiver: 3.000 ms without waiting, 1.600 ms of CPU a request"
    assert len(receiver[receiver.index(HEADER) + 1 :]) == 2
