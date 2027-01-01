"""Translate one of openshift-lab's recordings into FlowTime's input tables (rewrite/input-tables.md).

uv run lab.py RECORDING_FOLDER TABLES_FOLDER

RECORDING_FOLDER is one run of the lab, whose README.md says what each file holds and which period it covers.
"""

import json
import re
import sys
from collections import Counter, defaultdict
from collections.abc import Iterator
from dataclasses import replace
from datetime import UTC, datetime
from functools import reduce
from itertools import pairwise
from pathlib import Path

from tables import Links, Outcome, Places, Recording, add, less, write
from traces import Span, visits_and_calls

type Tables = tuple[Recording, Places, Links]
type Samples = list[tuple[float, float]]  # moments, and what was counted by then

SECONDS = 10  # the length of a slice
APART = 5  # seconds between two samples of a counter
EARLY = 0.001  # how many seconds too early the router's log puts an arrival, on average
OUTCOMES: dict[str, Outcome] = {"success": "finished", "failure": "failed"}


def span(record: dict) -> Span:
    """A server's span is work at that service. A client's is a call, and names the place it calls."""
    attributes = record["attributes"]
    # Not a decimal number: milliseconds since 1970, a dot, then nanoseconds without their leading zeros.
    milliseconds, nanoseconds = record["@timestamp"].split(".")
    return Span(
        id=record["span_id"],
        parent=record.get("parent_span_id"),
        place=record["resource"]["attributes"]["service.name"],
        asked=attributes["server.address"] if record["kind"] == "Client" else None,
        start=int(milliseconds) / 1e3 + int(nanoseconds) / 1e9,
        seconds=record["duration"] / 1e9,
        outcome=OUTCOMES.get(attributes["event.outcome"]),
    )


def records(folder: Path) -> Iterator[dict]:
    """What Elasticsearch returned, over all the files of a folder."""
    for file in sorted(folder.iterdir()):
        for document in json.loads(file.read_text())["hits"]["hits"]:
            yield document["_source"]


def arrivals(log: Path) -> dict[str, float]:
    """When each request reached the router in front of the receiver, by the request's correlation.id."""
    found = {}
    for record in records(log):
        said = dict(part.split("=", 1) for part in record["message"].split() if "=" in part)
        moment = datetime.strptime(said["arrived"], "%d/%b/%Y:%H:%M:%S.%f").replace(tzinfo=UTC)
        found[said["correlation.id"]] = moment.timestamp() + EARLY
    return found


def spans(folder: Path) -> Iterator[Span]:
    """Every span of a recording. The receiver's start when the request reached the router, if the recording
    has the router's log: the receiver's own record starts only when it starts on the request."""
    log = folder / "elasticsearch" / "router"
    arrived = arrivals(log) if log.exists() else None
    for record in records(folder / "elasticsearch" / "spans"):
        one = span(record)
        request = record["attributes"].get("correlation.id")
        if arrived is not None and request is not None:
            if request not in arrived:
                raise ValueError(f"the router's log has no line for request {request}")
            start = arrived[request]
            one = replace(one, start=start, seconds=one.start + one.seconds - start)
        yield one


def period(folder: Path) -> tuple[float, float]:
    """The moments between which the lab recorded, as its note gives them."""
    [(start, end)] = re.findall(r"^Period: (\S+) to (\S+),", (folder / "README.md").read_text(), re.MULTILINE)
    return datetime.fromisoformat(start).timestamp(), datetime.fromisoformat(end).timestamp()


def series(folder: Path, metric: str) -> Iterator[tuple[dict[str, str], Samples]]:
    """Each series of a metric as Prometheus returned it: its labels and its samples."""
    answer = json.loads((folder / "prometheus" / f"{metric}.json").read_text())
    for one in answer["data"]["result"]:
        yield one["metric"], [(moment, float(value)) for moment, value in one["values"]]


def climb(samples: Samples) -> Samples:
    """How far a counter has climbed since its first sample. One that falls was started again, from 0."""
    height, so_far = 0.0, [(samples[0][0], 0.0)]
    for (_, before), (moment, after) in pairwise(samples):
        height += after - before if after >= before else after
        so_far.append((moment, height))
    return so_far


def at(samples: Samples, moment: float) -> float | None:
    """What a counter stood at, on the straight line between the samples before and after the moment. It is
    unknown outside the samples, and where they are more than a slice apart."""
    for (before, low), (after, high) in pairwise(samples):
        if before <= moment <= after:
            slope = (high - low) / (after - before)
            return low + slope * (moment - before) if after - before <= SECONDS else None
    return None


def total(parts: list[float | None]) -> float | None:
    """The sum of the parts. It is unknown if there are none, or if one of them is unknown."""
    return reduce(add, parts) if parts else None


def add_cpu(places: Places, folder: Path) -> None:
    """Fill in the CPU time each place used in a slice, and the CPU cores its pods may use. Both are unknown
    in a slice that the samples of one of its pods cover only in part, as when a new pod takes over. A pod
    is taken to have worked for up to `APART` before its first sample and after its last."""
    limits = {
        of["pod"]: samples[-1][1] for of, samples in series(folder, "kube_pod_container_resource_limits")
    }
    pods = defaultdict(list)
    for labels, samples in series(folder, "process_cpu_time_ns_total"):
        pods[labels["job"]].append((climb(samples), limits.get(labels["pod"])))
    for place, rows in places.items():
        for row in rows:
            start, end = row.start, row.start + row.seconds
            running = [
                (samples, limit)
                for samples, limit in pods[place]
                if samples[0][0] - APART < end and start < samples[-1][0] + APART
            ]
            used = total([less(at(samples, end), at(samples, start)) for samples, _ in running])
            row.worked = None if used is None else used / 1e9
            row.servers = None if used is None else total([limit for _, limit in running])


def compare(recording: Recording, folder: Path) -> None:
    """Print how many requests each place handled, by its traces and by its metrics. A counter whose first
    saved value is above zero leaves out the requests before it, as when a new pod is already at work."""
    traces = Counter(visit.place for visit in recording.visits)
    metrics: dict[str, float] = defaultdict(float)
    for labels, samples in series(folder, "http_server_requests_seconds_count"):
        metrics[labels["job"]] += climb(samples)[-1][1]
    print("requests in the traces and in the metrics:")
    for place in sorted({*traces, *metrics}):
        apart = abs(traces[place] - metrics[place])
        print(
            f"  {place}: {traces[place]} and {metrics[place]:.0f}"
            + (f", a difference of {apart:.0f}" if apart else "")
        )


def read(folder: Path) -> Recording:
    return Recording(*visits_and_calls(spans(folder)), *period(folder))


def tables(folder: Path) -> Tables:
    recording = read(folder)
    places = recording.places(SECONDS)
    add_cpu(places, folder)
    return recording, places, recording.links(SECONDS)


def main(folder: Path, out: Path) -> None:
    recording, places, links = tables(folder)
    compare(recording, folder)
    write(places, links, out)


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
