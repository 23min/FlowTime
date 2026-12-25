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

import json
import sys
from collections import defaultdict
from pathlib import Path

import pyarrow.parquet as pq

sys.path.insert(0, str(Path(__file__).parents[3] / "premise-check"))
from calls import DAY, read_month  # noqa: E402
from tables import Visit, slices  # noqa: E402

COLUMNS = (
    "place slice arrived finished failed left inside time_inside time_waiting time_calls worked servers"
).split()


def rows(visits: list[Visit], start: float, seconds: float, count: int, label) -> list[dict]:
    return [
        {"place": visits[0].place, "slice": label(r.start), **vars(r)}
        for r in slices(visits, start, seconds, count)
    ]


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
    ten_on_the_third = 2 * DAY + 10 * 3600
    title = "Bank, 1999-01-03, the busiest day of January"
    show(title, rows(read_month(Path(path)).visits, ten_on_the_third, 300, 4, lambda t: clock(t % DAY)))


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
