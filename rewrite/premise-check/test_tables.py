"""Tests for tables.py: from visits to the slices of rewrite/input-tables.md.

Run from this folder: uv run pytest
"""

import pytest
from hypothesis import given
from hypothesis import strategies as st

from tables import Call, Recording, Visit, load, lost_per_call, save, slices


def finished(arrived: float, started: float | None, ended: float, server: str | None = "a") -> Visit:
    return Visit("agents", arrived, started, ended, "finished", server)


def left(arrived: float, ended: float) -> Visit:
    return Visit("agents", arrived, None, ended, "left")


def test_a_visit_counts_in_the_slice_it_arrives_in_and_the_one_it_ends_in() -> None:
    first, second = slices([finished(5, 8, 12)], start=0, seconds=10, count=2)

    assert (first.arrived, first.finished, first.inside) == (1, 0, 1)
    assert (second.arrived, second.finished, second.inside) == (0, 1, 0)
    assert (second.time_inside, second.time_waiting) == (7, 3)


def test_a_moment_on_a_boundary_belongs_to_the_slice_it_starts() -> None:
    first, second = slices([finished(0, 0, 10, "a"), finished(10, 10, 15, "b")], start=0, seconds=10, count=2)

    assert (first.arrived, first.finished, first.inside) == (1, 0, 1)
    assert (second.arrived, second.finished, second.inside) == (1, 2, 0)
    assert (first.servers, second.servers) == (1, 1)


def test_work_is_split_over_the_slices_it_spans() -> None:
    (first, second, third) = slices([finished(0, 4, 23)], start=0, seconds=10, count=3)

    assert [first.worked, second.worked, third.worked] == [6, 10, 3]
    assert [first.servers, second.servers, third.servers] == [1, 1, 1]


def test_a_server_with_several_visits_counts_once() -> None:
    (only,) = slices([finished(0, 0, 3, "a"), finished(1, 3, 6, "a"), finished(2, 2, 5, "b")], 0, 10, 1)

    assert only.servers == 2


def test_who_gives_up_counts_as_left_and_does_no_work() -> None:
    (only,) = slices([left(1, 4), finished(0, 0, 9)], start=0, seconds=10, count=1)

    assert (only.arrived, only.finished, only.left) == (2, 1, 1)
    assert (only.time_inside, only.time_waiting, only.worked) == (9, 0, 9)


def test_failed_work_is_finished_work_that_went_wrong() -> None:
    (only,) = slices([Visit("shop", 0, 0, 1, "failed", "a"), finished(0, 0, 2)], start=0, seconds=10, count=1)

    assert (only.finished, only.failed) == (2, 1)


def test_failures_are_unknown_when_the_source_does_not_say_how_work_ended() -> None:
    silent, none = slices([Visit("shop", 0, None, 1, None), finished(0, 0, 2)], start=0, seconds=10, count=2)

    assert (silent.finished, silent.failed) == (2, None)
    assert (none.finished, none.failed) == (0, 0)


def test_a_recording_gives_each_place_as_many_slices_as_fit_in_it() -> None:
    recording = Recording([finished(3, 3, 4), Visit("shop", 5, 5, 21, "finished")], [], start=0, end=21)

    places = recording.places(10)

    assert {place: [row.arrived for row in rows] for place, rows in places.items()} == {
        "agents": [1, 0],
        "shop": [1, 0],
    }
    assert [row.inside for row in places["shop"]] == [1, 1]


def test_what_the_source_does_not_say_is_unknown() -> None:
    (only,) = slices([finished(0, None, 5, None)], start=0, seconds=10, count=1)

    assert only.time_inside == 5
    assert (only.time_waiting, only.time_calls, only.worked, only.servers) == (None, None, None, None)


def test_time_spent_on_calls_is_added_up_when_every_visit_has_it() -> None:
    known = [
        Visit("shop", 0, 0, 4, "finished", "a", on_calls=1),
        Visit("shop", 0, 0, 5, "finished", "a", on_calls=2),
    ]

    assert slices(known, 0, 10, 1)[0].time_calls == 3
    assert slices([finished(0, 0, 1), *known], 0, 10, 1)[0].time_calls is None


def test_visits_outside_the_recording_count_only_where_they_overlap_it() -> None:
    (only,) = slices(
        [finished(-20, -20, -5), finished(-3, 0, 4), finished(8, 8, 30), finished(40, 40, 50)], 0, 10, 1
    )

    assert (only.arrived, only.finished, only.inside, only.worked) == (1, 1, 1, 6)


@given(
    st.lists(
        st.tuples(
            st.integers(0, 99), st.integers(0, 60), st.integers(0, 60), st.booleans(), st.sampled_from("abc")
        ),
        max_size=30,
    )
)
def test_nothing_is_lost_or_made_up(raw: list[tuple[int, int, int, bool, str]]) -> None:
    visits = [left(a, a + w) if gone else finished(a, a + w, a + w + t, s) for a, w, t, gone, s in raw]

    table = slices(visits, start=0, seconds=10, count=30)

    inside = 0
    for row in table:
        inside += row.arrived - row.finished - row.left
        assert row.inside == inside
    assert inside == 0
    assert sum(row.arrived for row in table) == len(visits)
    assert sum(row.worked or 0 for row in table) == pytest.approx(
        sum(v.ended - v.started for v in visits if v.started is not None)
    )


def test_a_call_is_passed_when_it_is_made_and_answered_with_all_its_time_when_it_ends() -> None:
    calls = [Call("page", "cart", 9, 4), Call("page", "cart", 10, 1), Call("cart", "store", 2, 1)]

    links = Recording([], calls, start=0, end=20).links(10)

    assert [(row.passed, row.answered, row.time) for row in links["page", "cart"]] == [(1, 0, 0), (1, 2, 5)]
    assert [(row.passed, row.answered, row.time) for row in links["cart", "store"]] == [(1, 1, 1), (0, 0, 0)]


def test_only_what_falls_inside_the_whole_slices_is_in_the_table() -> None:
    calls = [
        Call("page", "cart", -3, 1),
        Call("page", "cart", -1, 2),
        Call("page", "cart", 9, 40),
        Call("page", "cart", 20, 0.5),
    ]

    links = Recording([], calls, start=0, end=21).links(10)

    assert [(row.passed, row.answered, row.time) for row in links["page", "cart"]] == [(1, 1, 2), (0, 0, 0)]


def test_saved_tables_read_back_the_same_with_unknown_still_unknown(tmp_path) -> None:
    visits = [
        Visit("shop", 1705354566, None, 1705354567.265625, None, on_calls=0.5),
        finished(1705354570, 1705354571, 1705354572),
    ]
    recording = Recording(visits, [Call("shop", "agents", 1705354570, 1.5)], 1705354560, 1705354580)

    save(recording, 10, tmp_path)

    assert load(tmp_path) == (recording.places(10), recording.links(10))
    header, first = (tmp_path / "slices.csv").read_text().splitlines()[:2]
    assert header == (
        "place,start,seconds,arrived,finished,failed,left,inside,"
        "time_inside,time_waiting,time_calls,worked,servers"
    )
    assert first == "shop,2024-01-15T21:36:00Z,10,1,1,,0,0,1.265625,,0.5,,"
    assert (tmp_path / "links.csv").read_text().splitlines()[:2] == [
        "from,to,start,seconds,passed,answered,time",
        "shop,agents,2024-01-15T21:36:00Z,10,0,0,0",
    ]


def test_a_column_that_is_missing_from_a_file_is_unknown(tmp_path) -> None:
    (tmp_path / "slices.csv").write_text("arrived,place,start,seconds\n7,desk,2024-01-15T21:36:00Z,10\n")
    (tmp_path / "links.csv").write_text("from,to,start,seconds,passed\n")

    places, links = load(tmp_path)

    (row,) = places["desk"]
    assert (row.start, row.seconds, row.arrived) == (1705354560, 10, 7)
    assert (row.finished, row.worked, row.servers) == (None, None, None)
    assert links == {}


def test_time_is_lost_when_callers_wait_longer_than_the_work_takes() -> None:
    """Two callers wait 5 and 3 seconds, 4 on average, for work that takes 1 second."""
    work = [Visit("store", 1, None, 2, "finished"), Visit("store", 3, None, 4, "finished")]
    calls = [Call("page", "store", 0, 5), Call("cart", "store", 2, 3)]
    recording = Recording(work, calls, start=0, end=20)

    assert lost_per_call(recording.places(10), recording.links(10)) == {"store": [3, None]}


def test_the_loss_is_unknown_where_the_receiver_keeps_no_records() -> None:
    recording = Recording([], [Call("page", "cart", 0, 5)], start=0, end=10)

    assert lost_per_call(recording.places(10), recording.links(10)) == {"cart": [None]}


def test_the_loss_is_unknown_in_a_slice_without_finished_work_or_without_answers() -> None:
    recording = Recording([Visit("store", 1, None, 9, "finished")], [Call("page", "store", 0, 11)], 0, 20)

    assert lost_per_call(recording.places(10), recording.links(10)) == {"store": [None, None]}


def test_work_that_slows_down_is_not_time_lost_on_the_way() -> None:
    work = [Visit("store", 1, None, 2, "finished"), Visit("store", 3, None, 33, "finished")]
    calls = [Call("page", "store", 1, 1), Call("page", "store", 3, 30)]
    recording = Recording(work, calls, start=0, end=40)

    assert lost_per_call(recording.places(10), recording.links(10)) == {"store": [0, None, None, 0]}
