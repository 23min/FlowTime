"""Tests for lab.py: a small folder in the layout of openshift-lab's recordings, worked out by hand.

The real recordings are not committed, and no test needs them.
"""

import json
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

import pytest

from lab import main, read
from tables import Call, Visit, load, lost_per_call

START = datetime.fromisoformat("2026-12-27T10:00:00Z").timestamp()


def span(
    id: str,
    parent: str,
    place: str,
    at: str,
    ms: float,
    asked: str | None = None,
    outcome: str = "success",
    correlation: str | None = None,
) -> dict:
    """One span as Elasticsearch returns it, `at` milliseconds after the start, as the lab writes it."""
    before, after = at.split(".")
    source = {
        "@timestamp": f"{round(START * 1000) + int(before)}.{after}",
        "trace_id": "t",
        "span_id": id,
        "parent_span_id": parent,
        "kind": "Client" if asked else "Server",
        "duration": round(ms * 1e6),
        "attributes": {"server.address": asked or place, "event.outcome": outcome},
        "resource": {"attributes": {"service.name": place}},
    }
    if not parent:
        del source["parent_span_id"]
    if correlation:
        source["attributes"]["correlation.id"] = correlation
    return {"_index": "traces", "_id": id, "_source": source}


def series(samples: dict[int, float], **labels: str) -> dict:
    """One series as Prometheus returns it, from samples by the second after the start."""
    return {"metric": labels, "values": [[START + at, f"{value:.0f}"] for at, value in samples.items()]}


REQUEST = [
    span("request", "", "receiver", "752.3000", 40),
    span("to encryption", "request", "receiver", "760.0", 10, "encryption"),
    span("encrypts", "to encryption", "encryption", "762.0", 6),
    span("to vault", "encrypts", "encryption", "763.0", 4.7, "host.crc.testing"),
    span("to storage", "request", "receiver", "775.0", 12, "storage"),
    span("stores", "to storage", "storage", "776.0", 10, outcome="failure"),
]


@pytest.fixture
def recording(tmp_path: Path) -> Callable[..., Path]:
    """Writes a recording of 30 seconds, with its spans spread over two files, and with these metrics."""

    def write(spans: list[dict], **metrics: list[dict]) -> Path:
        folder = tmp_path / "recording"
        (folder / "elasticsearch" / "spans").mkdir(parents=True)
        (folder / "README.md").write_text(
            "# loadtest\n\nPeriod: 2026-12-27T10:00:00.000Z to 2026-12-27T10:00:30.078Z, from 60 s before\n"
        )
        for name, part in (("0001", spans[:2]), ("0002", spans[2:])):
            answer = {"took": 30, "hits": {"total": {"value": 10000}, "hits": part}}
            (folder / "elasticsearch" / "spans" / f"{name}.json").write_text(json.dumps(answer))
        (folder / "prometheus").mkdir()
        for name in (
            "http_server_requests_seconds_count",
            "process_cpu_time_ns_total",
            "kube_pod_container_resource_limits",
        ):
            answer = {"status": "success", "data": {"resultType": "matrix", "result": metrics.get(name, [])}}
            (folder / "prometheus" / f"{name}.json").write_text(json.dumps(answer))
        return folder

    return write


def close(value: float):
    return pytest.approx(value, abs=1e-6)


def test_a_request_a_service_handles_is_a_visit_and_each_call_it_makes_is_a_call(recording) -> None:
    found = read(recording(REQUEST))
    assert found.visits == [
        Visit("receiver", close(START + 0.752003), None, close(START + 0.792003), "finished", on_calls=0.022),
        Visit("encryption", close(START + 0.762), None, close(START + 0.768), "finished", on_calls=0.0047),
        Visit("storage", close(START + 0.776), None, close(START + 0.786), "failed", on_calls=0),
    ]
    assert found.calls == [
        Call("receiver", "encryption", close(START + 0.76), 0.01),
        Call("encryption", "host.crc.testing", close(START + 0.763), 0.0047),
        Call("receiver", "storage", close(START + 0.775), 0.012),
    ]


def test_a_recording_covers_the_period_its_note_names(recording) -> None:
    folder = recording(REQUEST)
    note = folder / "README.md"
    note.write_text(note.read_text().replace("10:00:00.000Z", "10:00:00.129Z"))
    found = read(folder)
    assert (found.start, found.end) == (close(START + 0.129), close(START + 30.078))


def through_the_router(folder: Path, *lines: str) -> Path:
    """Adds the router's log to a recording, a file for each line."""
    log = folder / "elasticsearch" / "router"
    log.mkdir()
    for i, line in enumerate(lines):
        document = {"_source": {"message": f"2026-12-27T10:00:00.8+00:00 crc haproxy[18]: {line}"}}
        (log / f"{i}.json").write_text(json.dumps({"hits": {"hits": [document]}}))
    return folder


# The receiver's record of this request starts at 752.3 ms and ends at 792.3 ms.
FROM_OUTSIDE = [span("request", "", "receiver", "752.3000", 40, correlation="run/7"), *REQUEST[1:]]


def test_a_request_in_the_routers_log_arrives_at_the_moment_logged_and_a_millisecond(recording) -> None:
    folder = through_the_router(
        recording(FROM_OUTSIDE),
        "arrived=27/Dec/2026:10:00:00.100 route=receiver status=204 Ta=41 correlation.id=run/6",
        "correlation.id=run/7 Ta=43 arrived=27/Dec/2026:10:00:00.749",
    )
    [receiver, *others] = read(folder).visits
    assert (receiver.arrived, receiver.ended) == (close(START + 0.75), close(START + 0.792003))
    assert (receiver.started, receiver.on_calls) == (None, close(0.022))
    assert [(v.arrived, v.ended) for v in others] == [
        (close(START + 0.762), close(START + 0.768)),
        (close(START + 0.776), close(START + 0.786)),
    ]


def test_a_request_arrives_when_its_record_starts_if_the_recording_has_no_routers_log(recording) -> None:
    assert read(recording(FROM_OUTSIDE)).visits[0].arrived == close(START + 0.752003)


def test_a_request_that_the_routers_log_misses_is_named(recording) -> None:
    folder = through_the_router(
        recording(FROM_OUTSIDE), "arrived=27/Dec/2026:10:00:00.100 correlation.id=run/6"
    )
    with pytest.raises(ValueError, match="run/7"):
        read(folder)


def test_how_a_request_ended_is_unknown_when_its_span_does_not_say(recording) -> None:
    [visit] = read(recording([span("request", "", "receiver", "0.0", 1, outcome="unknown")])).visits
    assert visit.outcome is None


def test_a_place_that_is_called_but_keeps_no_traces_has_only_its_callers_wait(recording, tmp_path) -> None:
    main(recording(REQUEST), tmp_path)
    places, links = load(tmp_path)
    assert {*places} == {"receiver", "encryption", "storage"}
    first, *rest = links["encryption", "host.crc.testing"]
    assert (first.passed, first.answered, first.time) == (1, 1, close(0.0047))
    assert [(link.passed, link.answered) for link in rest] == [(0, 0), (0, 0)]
    assert lost_per_call(places, links)["host.crc.testing"] == [None] * 3


# Seconds of CPU time that a pod's counter stood at, by the second after the start: one core-second in ten at
# first, and two from second 12 on. The lab's samples, like these, don't fall on the edges of the slices.
STEADY = {-3: 50.0, 2: 50.5, 7: 51.0, 12: 51.5, 17: 52.5, 22: 53.5, 27: 54.5, 32: 55.5}


def until(moment: int, samples: dict[int, float]) -> dict[int, float]:
    return {at: value for at, value in samples.items() if at <= moment}


@pytest.mark.parametrize(
    ("pods", "worked", "servers"),
    [
        pytest.param(
            [({0: 7.0, 5: 7.5, 10: 8.0, 15: 9.0, 20: 10.0, 25: 10.5, 30: 11.0}, 0.2)],
            [1, 2, 1],
            [0.2] * 3,
            id="samples on the edges of the slices",
        ),
        pytest.param([(until(27, STEADY), 0.2)], [1, 1.8, None], [0.2, 0.2, None], id="samples end early"),
        pytest.param(
            [(until(12, STEADY), 0.2), ({16: 0.5, 21: 1.5, 26: 2.5, 31: 3.5}, 0.3)],
            [1, None, 2],
            [0.2, None, 0.3],
            id="a new pod takes over",
        ),
        pytest.param(
            [(until(22, STEADY), 0.2), ({24: 0.5, 29: 1.5, 34: 2.5}, 0.3)],
            [1, None, None],
            [0.2, None, None],
            id="the new pod may have started before its first sample, in the slice before",
        ),
        pytest.param(
            [(until(7, STEADY), 0.2), ({3: 0.5, 8: 1.5, 13: 2.5, 18: 3.5, 23: 4.5, 28: 5.5, 33: 6.5}, 0.3)],
            [None, None, 2],
            [None, None, 0.3],
            id="the old pod may have worked on after its last sample, in the slice after",
        ),
        pytest.param(
            [({-3: 50.0, 2: 50.5, 7: 51.0, 12: 0.5, 17: 1.0, 22: 1.5, 27: 2.0, 32: 2.5}, 0.2)],
            [1, 1, 1],
            [0.2] * 3,
            id="the counter starts again",
        ),
        pytest.param(
            [({-3: 50.0, 2: 50.5, 7: 51.0, 12: 51.5, 23: 54.0, 28: 54.5, 33: 55.0}, 0.2)],
            [1, None, None],
            [0.2, None, None],
            id="a gap longer than a slice",
        ),
        pytest.param(
            [(STEADY, 0.2), ({16: 0.5, 21: 1.5, 26: 2.5, 31: 3.5}, 0.3)],
            [1, None, 4],
            [0.2, None, 0.5],
            id="a second pod joins",
        ),
        pytest.param(
            [({at: value for at, value in STEADY.items() if at != 7}, 0.2)],
            [1, 1.8, 2],
            [0.2] * 3,
            id="a gap as long as a slice, where one sample is missing",
        ),
        pytest.param([(STEADY, None)], [1, 1.8, 2], [None] * 3, id="no limit"),
    ],
)
def test_work_done_is_the_cpu_time_used_and_work_available_is_the_cpu_limit(
    recording, tmp_path, pods, worked, servers
) -> None:
    folder = recording(
        REQUEST,
        process_cpu_time_ns_total=[
            series({at: 1e9 * value for at, value in samples.items()}, job="receiver", pod=f"receiver-{i}")
            for i, (samples, _) in enumerate(pods)
        ],
        kube_pod_container_resource_limits=[
            {"metric": {"container": "receiver", "pod": f"receiver-{i}"}, "values": [[START + 5, str(limit)]]}
            for i, (_, limit) in enumerate(pods)
            if limit is not None
        ],
    )
    main(folder, tmp_path)
    places, _ = load(tmp_path)
    assert [row.worked for row in places["receiver"]] == pytest.approx(worked)
    assert [row.servers for row in places["receiver"]] == pytest.approx(servers)
    assert {(row.worked, row.servers) for row in places["storage"]} == {(None, None)}


def test_a_place_whose_metrics_count_other_than_its_traces_is_printed_with_the_difference(
    recording, tmp_path, capsys
) -> None:
    """Encryption's counter started again. Storage's second pod was first saved after its only request."""
    counters = [
        series({-3: 0, 2: 1, 32: 1}, job="receiver", pod="receiver-0", status="500"),
        series({-3: 5, 2: 5, 32: 5}, job="receiver", pod="receiver-0", status="204"),
        series({-3: 7, 2: 1, 32: 1}, job="encryption", pod="encryption-0", status="200"),
        series({-3: 9, 2: 9}, job="storage", pod="storage-0", status="204"),
        series({12: 1, 32: 1}, job="storage", pod="storage-1", status="204"),
    ]
    main(recording(REQUEST, http_server_requests_seconds_count=counters), tmp_path)
    assert capsys.readouterr().out.splitlines() == [
        "requests in the traces and in the metrics:",
        "  encryption: 1 and 1",
        "  receiver: 1 and 1",
        "  storage: 1 and 0, a difference of 1",
    ]


def test_a_place_that_only_the_metrics_or_only_the_traces_know_is_printed_too(
    recording, tmp_path, capsys
) -> None:
    counters = [series({-3: 0, 32: 2}, job="fake-postgres", pod="fake-postgres-0", status="204")]
    main(recording(REQUEST, http_server_requests_seconds_count=counters), tmp_path)
    assert capsys.readouterr().out.splitlines() == [
        "requests in the traces and in the metrics:",
        "  encryption: 1 and 0, a difference of 1",
        "  fake-postgres: 0 and 2, a difference of 2",
        "  receiver: 1 and 0, a difference of 1",
        "  storage: 1 and 0, a difference of 1",
    ]
