# /// script
# requires-python = ">=3.12"
# dependencies = ["pyarrow"]
# ///
"""What a small share of the traces still tells (rewrite/input-tables.md): the shop's traces, thinned out.

uv run sampled_traces.py RCAEVAL_CASE_FOLDER

RCAEVAL_CASE_FOLDER  re2ob_checkoutservice_cpu_1 from huggingface.co/datasets/phamquiluan/RCAEval
"""

import random
import sys
from collections import defaultdict
from pathlib import Path

import pyarrow.parquet as pq

TRIES = 200


def called(span: dict) -> str:
    """The service a span is about: `/hipstershop.CartService/GetCart` is about the cart service."""
    return span["operationName"].strip("/").split("/")[0].split(".")[-1].lower()


def look(traces: list[list[dict]]) -> dict[str, float]:
    pages = [s["duration"] / 1000 for t in traces for s in t if s["operationName"] == "frontend"]
    mean = sum(pages) / len(pages)
    spans = [s for t in traces for s in t]
    return {
        "pages": len(pages),
        "orders": sum(s["serviceName"] == called(s) == "checkoutservice" for s in spans),
        "links": len(
            {
                (s["serviceName"], called(s))
                for s in spans
                if called(s).endswith("service") and called(s) != s["serviceName"]
            }
        ),
        "average ms": mean,
        "slowest ms": max(pages),
        "spread": sum((p - mean) ** 2 for p in pages) / len(pages) / mean**2,
    }


def show(name: str, samples: list[list[list[dict]]]) -> None:
    """The middle nine tenths of the tries, for each number."""
    looks = [look(s) for s in samples]
    cells = []
    for key in looks[0]:
        values = sorted(x[key] for x in looks)
        low, high = values[len(values) // 20], values[-1 - len(values) // 20]
        digits = 1 if key == "spread" else 0
        cells.append(f"{key} {low:.{digits}f}" + (f" to {high:.{digits}f}" if low != high else ""))
    print(f"{name}: " + ", ".join(cells))


if __name__ == "__main__":
    columns = ["traceID", "serviceName", "operationName", "duration"]
    traces = defaultdict(list)
    for span in pq.read_table(Path(sys.argv[1]) / "traces.parquet", columns=columns).to_pylist():
        traces[span["traceID"]].append(span)
    pages = [t for _, t in sorted(traces.items()) if any(s["operationName"] == "frontend" for s in t)]
    slowest = sorted(pages, key=lambda t: max(s["duration"] for s in t if s["operationName"] == "frontend"))
    slowest = slowest[-(len(pages) // 100) :]
    rng = random.Random(1)
    few = [rng.sample(pages, len(pages) // 200) for _ in range(TRIES)]
    show("every trace", [pages])
    show("1 in 200, at random", few)
    show("the slowest 1 in 100, and 1 in 200 of all", [slowest + some for some in few])
