"""Translate an online shop's incident into FlowTime's input tables (rewrite/input-tables.md).

uv run shop.py CASE_FOLDER TABLES_FOLDER

CASE_FOLDER is one case of RCAEval, with the shop's traces and the moment a fault was put in. TABLES_FOLDER
gets slices.csv and links.csv. What is printed compares the time before the fault with the time after it.
"""

import math
import sys
from collections import Counter, defaultdict
from collections.abc import Iterable
from pathlib import Path
from statistics import median

import pyarrow.parquet

from tables import Call, Recording, Visit, load, lost_per_call, save

SECONDS = 10  # the length of a slice
# Health checks, and the tracing tool sending its own records. The front end's own health checks are recorded
# as pages, so they count as work: about 288 of the incident's 17,204, going by the regular times they come.
NOT_WORK = {"health", "traceservice"}
COLUMNS = "traceID spanID parentSpanID serviceName operationName startTime duration statusCode".split()


def asked(record: dict) -> str:
    """The service a record's operation belongs to: "grpc.hipstershop.CartService/GetCart" is cartservice."""
    service = record["operationName"].strip("/").split("/")[0].split(".")[-1].lower()
    return "frontendservice" if service == "frontend" else service


def translate(records: Iterable[dict]) -> Recording:
    """A record named after its own service is work arriving there. Any other is a call."""
    records = [r for r in records if asked(r) not in NOT_WORK]
    calls = []
    unplaced = set()  # services with calls that don't say which piece of work made them
    on_calls: dict[tuple[str, str], float] = defaultdict(float)
    for r in records:
        if asked(r) != r["serviceName"]:
            calls.append(Call(r["serviceName"], asked(r), r["startTime"] / 1e6, r["duration"] / 1e6))
            on_calls[r["traceID"], r["parentSpanID"]] += r["duration"] / 1e6
            if not r["parentSpanID"]:
                unplaced.add(r["serviceName"])
    visits = [
        Visit(
            place=r["serviceName"],
            arrived=r["startTime"] / 1e6,
            started=None,
            ended=(r["startTime"] + r["duration"]) / 1e6,
            outcome=None if r["statusCode"] is None else "failed" if r["statusCode"] else "finished",
            on_calls=None if r["serviceName"] in unplaced else on_calls[r["traceID"], r["spanID"]],
        )
        for r in records
        if asked(r) == r["serviceName"]
    ]
    moments = [r["startTime"] / 1e6 for r in records]
    return Recording(visits, calls, math.floor(min(moments)), max(moments))


def read(folder: Path) -> Recording:
    return translate(pyarrow.parquet.read_table(folder / "traces.parquet", columns=COLUMNS).to_pylist())


def main(case: Path, out: Path) -> None:
    recording = read(case)
    save(recording, SECONDS, out)
    places, links = load(out)
    starts = [row.start for row in next(iter(links.values()))]
    fault = float((case / "inject_time.txt").read_text())

    work = len(recording.visits) - sum(row.arrived for rows in places.values() for row in rows)
    calls = len(recording.calls) - sum(row.passed for rows in links.values() for row in rows)
    print(f"outside the {len(starts)} slices: {work} pieces of work and {calls} calls")

    made = Counter(call.receiver for call in recording.calls)
    arrived = Counter(visit.place for visit in recording.visits)
    for place in arrived:
        if made[place] and made[place] != arrived[place]:
            print(f"{place}: its callers made {made[place]} calls and {arrived[place]} arrived")

    print("time lost per call, before and after the fault (the middle slice of each):")
    for place, lost in lost_per_call(places, links).items():
        halves = (
            [x for start, x in zip(starts, lost, strict=True) if x is not None and (start >= fault) == after]
            for after in (False, True)
        )
        print(
            f"  {place:24}" + " -> ".join(f"{1000 * median(h):6.1f} ms" if h else "unknown" for h in halves)
        )


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
