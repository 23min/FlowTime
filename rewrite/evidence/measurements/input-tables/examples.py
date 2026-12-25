# /// script
# requires-python = ">=3.12"
# dependencies = ["pyarrow"]
# ///
"""Fill FlowTime's input tables (rewrite/input-tables.md) from three real sources.

uv run examples.py CALLS_ZIP RCAEVAL_CASE_FOLDER LAB_RUN_FOLDER

CALLS_ZIP            January.txt_ger.zip from the University of Bern's copy of the 1999 bank call data
RCAEVAL_CASE_FOLDER  re2ob_checkoutservice_cpu_1 from huggingface.co/datasets/phamquiluan/RCAEval
LAB_RUN_FOLDER       runs/loadtest-20261223T143312Z from openshift-lab, recorded while the lab was idle
"""

import io
import json
import sys
import zipfile
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

import pyarrow.parquet as pq

COLUMNS = (
    "place slice arrived finished failed left inside time_inside time_waiting time_calls worked servers"
).split()


@dataclass(frozen=True)
class Visit:
    """One piece of work at one place; times in seconds, None where the source does not say."""

    place: str
    arrived: float
    started: float | None
    ended: float
    outcome: str  # finished, failed or left
    server: str | None = None
    on_calls: float | None = None


def rows(visits: list[Visit], start: float, seconds: float, count: int, label) -> list[dict]:
    out = []
    for i in range(count):
        a, b = start + i * seconds, start + (i + 1) * seconds
        ending = [v for v in visits if a <= v.ended < b]
        done = [v for v in ending if v.outcome != "left"]
        by_server = [
            v for v in visits if v.server and v.started is not None and v.started < b and v.ended > a
        ]
        out.append(
            {
                "place": visits[0].place,
                "slice": label(a),
                "arrived": sum(a <= v.arrived < b for v in visits),
                "finished": len(done),
                "failed": sum(v.outcome == "failed" for v in done),
                "left": len(ending) - len(done),
                "inside": sum(v.arrived < b <= v.ended for v in visits),
                "time_inside": sum(v.ended - v.arrived for v in done),
                "time_waiting": sum(v.started - v.arrived for v in done)
                if done and all(v.started is not None for v in done)
                else None,
                "time_calls": sum(v.on_calls for v in done)
                if done and all(v.on_calls is not None for v in done)
                else None,
                "worked": sum(min(v.ended, b) - max(v.started, a) for v in by_server) if by_server else None,
                "servers": len({v.server for v in by_server}) if by_server else None,
            }
        )
    return out


def show(title: str, table: list[dict], columns=COLUMNS) -> None:
    print(f"\n{title}\n| " + " | ".join(columns) + " |")
    for row in table:
        cells = [row.get(c) for c in columns]
        print(
            "| "
            + " | ".join("" if c is None else f"{c:.1f}" if isinstance(c, float) else str(c) for c in cells)
            + " |"
        )


def clock(t: float) -> str:
    return f"{int(t) // 3600:02}:{int(t) // 60 % 60:02}"


def bank(path: str) -> None:
    archive = zipfile.ZipFile(path)
    lines = io.TextIOWrapper(archive.open(archive.namelist()[0]), encoding="latin-1").read().splitlines()
    names = ["row", *(h.strip('"') for h in lines[0].split())]
    days = defaultdict(list)
    for line in lines[1:]:
        call = dict(zip(names, (c.strip('"') for c in line.split()), strict=True))
        days[call["date"]].append(call)

    def at(text: str) -> float:
        h, m, s = text.split(":")
        return int(h) * 3600 + int(m) * 60 + int(s)

    def visits(calls):
        for c in calls:
            queued, served = c["q_start"] != "0:00:00", c["outcome"] == "AGENT"
            if served:
                arrived = at(c["q_start"]) if queued else at(c["ser_start"])
                yield Visit("agents", arrived, at(c["ser_start"]), at(c["ser_exit"]), "finished", c["server"])
            elif queued and c["outcome"] == "HANG":
                yield Visit("agents", at(c["q_start"]), None, at(c["q_exit"]), "left")

    day, calls = max(days.items(), key=lambda d: len(d[1]))
    show(
        f"Bank, 19{day[:2]}-{day[2:4]}-{day[4:]}, the busiest day of January",
        rows(list(visits(calls)), 10 * 3600, 300, 4, clock),
    )


def rcaeval(folder: str) -> None:
    """A span named after its own service is work arriving; one named after another service is a call to it.

    Health checks and the tracing tool's own messages are not work and are left out.
    """
    injected = int((Path(folder) / "inject_time.txt").read_text())
    columns = [
        "traceID",
        "spanID",
        "parentSpanID",
        "serviceName",
        "operationName",
        "startTime",
        "duration",
        "statusCode",
    ]
    spans = pq.read_table(Path(folder) / "traces.parquet", columns=columns).to_pylist()
    arriving, links, on_calls = defaultdict(list), defaultdict(lambda: [0, 0.0]), defaultdict(float)
    for s in spans:
        to = s["operationName"].strip("/").split("/")[0].split(".")[-1].lower()
        if to in ("health", "traceservice"):
            continue
        if to == s["serviceName"]:
            arriving[to].append(s)
            continue
        on_calls[(s["traceID"], s["parentSpanID"])] += s["duration"] / 1e6
        link = links[(int((s["startTime"] / 1e6 - injected) // 60), s["serviceName"], to)]
        link[0] += 1
        link[1] += s["duration"] / 1e6
    place = "checkoutservice"
    visits = [
        Visit(
            place,
            s["startTime"] / 1e6,
            None,
            (s["startTime"] + s["duration"]) / 1e6,
            "failed" if s["statusCode"] else "finished",
            on_calls=on_calls[(s["traceID"], s["spanID"])],
        )
        for s in arriving[place]
    ]
    table = rows(visits, injected - 120, 60, 5, lambda a: f"{round((a - injected) / 60):+d} min")
    names = [
        n.removesuffix("_workload")
        for n in pq.read_schema(Path(folder) / "metrics.parquet").names
        if n.endswith("_workload")
    ]
    metrics = pq.read_table(Path(folder) / "metrics.parquet").to_pylist()
    for i, row in enumerate(table):
        used = [m[f"{place}_cpu"] for m in metrics if 0 <= m["time"] - (injected - 120 + 60 * i) < 60]
        row["worked"] = 60 * sum(used) / len(used) / 100  # the metric is a percentage of one core
    show("RCAEval, checkoutservice, CPU fault injected at 0", table)
    show(
        "RCAEval, who asked whom in the minute after the fault",
        [
            {"from": a, "to": b, "passed": n, "time": spent}
            for (minute, a, b), (n, spent) in sorted(links.items())
            if minute == 0 and place in (a, b)
        ],
        ["from", "to", "passed", "time"],
    )
    minutes = (metrics[-1]["time"] - metrics[0]["time"]) / 60
    print("\nPer minute over the recording: arrivals in the traces, and by the system's own counter")
    for name in names:
        rates = [m[f"{name}_workload"] for m in metrics if m[f"{name}_workload"] is not None]
        print(f"  {name:24}{len(arriving[name]) / minutes:8.1f}{60 * sum(rates) / len(rates):8.1f}")


def lab(folder: str) -> None:
    def series(name: str) -> list[dict]:
        return json.loads((Path(folder) / "prometheus" / f"{name}.json").read_text())["data"]["result"]

    def increase(name: str, place: str, label="job") -> float:
        return sum(
            float(s["values"][-1][1]) - float(s["values"][0][1])
            for s in series(name)
            if s["metric"][label] == place
        )

    table = []
    for place in ("receiver", "encryption", "storage", "fake-postgres", "fake-blobstore"):
        limit = [s for s in series("kube_pod_container_resource_limits") if s["metric"]["container"] == place]
        table.append(
            {
                "place": place,
                "slice": "whole recording",
                "finished": int(increase("http_server_requests_seconds_count", place)),
                "time_inside": increase("http_server_requests_seconds_sum", place),
                "worked": round(increase("process_cpu_time_ns_total", place) / 1e9, 2),
                "servers": sum(float(s["values"][-1][1]) for s in limit),
            }
        )
    show("openshift-lab, idle", table)
    show(
        "openshift-lab, who calls whom, from the metrics alone",
        [
            {
                "from": s["metric"]["job"],
                "to": s["metric"]["clientName"],
                "address": s["metric"]["address"],
                "passed": 0,
            }
            for s in series("http_client_requests_seconds_count")
        ],
        ["from", "to", "address", "passed"],
    )


if __name__ == "__main__":
    bank(sys.argv[1])
    rcaeval(sys.argv[2])
    lab(sys.argv[3])
