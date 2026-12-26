---
id: M-0077
title: Turn a real incident into FlowTime's tables
status: in_progress
parent: E-0027
tdd: required
acs:
    - id: AC-1
      title: Each place's slices hold the work its own records show
      status: met
      tdd_phase: done
    - id: AC-2
      title: The links say who called whom, how often, and how long the caller waited
      status: met
      tdd_phase: done
    - id: AC-3
      title: The tables alone show where the incident loses its time
      status: met
      tdd_phase: done
---
## Goal

Turn one real incident into FlowTime's input tables: how much work each place got and how long it took, and who called whom and how long the caller waited. No model is involved.

## Closes

- (none)

## Context

- The incident is case `re2ob_productcatalogservice_delay_1` of RCAEval: 24 minutes of an online shop's traces, with a delay put on its product catalogue on purpose after 12 minutes. The case's other metrics are not needed for these tables.
- `rewrite/input-tables.md` defines the tables. `rewrite/premise-check/tables.py` builds slices from visits; links have no code yet.
- **What the traces show** (2026-12-26, a scratch script over the case's `traces.parquet`). The average page goes from 74 to 1,012 ms, and pages in progress at once from 1.1 to 11.7. The catalogue's own time per call stays at about 0.02 ms, while its callers see it go from about 3 to 203 ms. No two calls made by the same piece of work overlap.

## Acceptance criteria

### AC-1 — Each place's slices hold the work its own records show

For every place that keeps records of its own, the table has one row per slice, with what arrived, finished and was still inside, the time inside and the part of it spent on calls. **Pass criterion**: over the recording, each place's arrivals are exactly its records of work. **Edge cases**: health checks and the tracing tool's own messages are not work; the shop's front end doesn't record whether a page failed, so its `failed` is empty; work that runs past the end of the recording stays inside. **Code references**: `rewrite/premise-check/shop.py`; `rewrite/premise-check/test_shop.py`; `rewrite/premise-check/tables.py`; `rewrite/premise-check/test_tables.py`.

### AC-2 — The links say who called whom, how often, and how long the caller waited

One row per pair of places and slice, with the calls made and their time as the caller sees it. **Pass criterion**: over the recording, the calls to a place that keeps records agree with its arrivals, and a difference is printed. **Edge cases**: a place without records of its own (the cart, the ads, shipping) has links and no slices; a call that belongs to no recorded piece of work still counts on its link. **Code references**: `rewrite/premise-check/shop.py`; `rewrite/premise-check/test_shop.py`; `rewrite/premise-check/tables.py`; `rewrite/premise-check/test_tables.py`.

### AC-3 — The tables alone show where the incident loses its time

For each place and slice, the time its callers wait per call is set against the time a call spends inside it. What is left is lost on the way there and back. **Pass criterion**: read back from the two saved tables, the product catalogue's callers lose about 200 ms a call after the fault and a few ms before it, and no other place loses more than before. **Edge cases**: a place without records of its own has an unknown loss, not zero; a slice without calls has none. **Code references**: `rewrite/premise-check/tables.py`; `rewrite/premise-check/test_tables.py`; `rewrite/premise-check/shop.py`; `rewrite/premise-check/test_shop.py`.

## Constraints

- What is unknown stays empty, and nothing is filled in.
- The recording is not committed; tests on it are skipped where it is missing.
- Everything that is the shop's own (names, what counts as work) stays in its translator. Building slices and links is shared code.

## Design notes

- The traces come as a Parquet file, which Python's standard library can't read, so this translator uses `pyarrow`.
- A link's calls and their time count in the slice in which the call was made.

## Surfaces touched

- `rewrite/premise-check/shop.py` and its test, new; `tables.py` and its test.

## Out of scope

- CPU use, and so the columns `worked` and `servers`: this incident's question is where time goes.
- Whether a caller waits for the answer, and the order of its calls.
- Any page or drawing, and any formula.

## Dependencies

- The input tables' code, from `M-0075`.

## References

- `rewrite/input-tables.md`; `rewrite/spec.md`, step A1; `rewrite/telemetry-analysis/spec.md`, F2 and F7.

---

## Release note

No user-visible change: this is a program for planning the rewrite, and FlowTime itself is untouched.

## Decisions made during implementation

- (none)

## Validation

- 2026-12-26, in this devcontainer: `uv run shop.py data/re2ob_productcatalogservice_delay_1 OUT_FOLDER`. Expected: the time lost per call grows for the product catalogue's callers after the fault, and for no other place. Observed, as the middle ten-second slice before and after: catalogue 2.6 and 203.1 ms, currency 15.5 and 9.7, recommendation 4.1 and 4.1, checkout 3.3 and 3.4, payment 5.4 and 5.1, email 3.7 and 3.9; cart, ads and shipping unknown. One call falls outside the whole slices, made 0.1 ms after they end. Callers made two more calls to currency than arrived there.
- `uv run pytest`: 119 passed, with the recordings present. `uv run ruff check .`, `uv run ruff format --check .` and `uv run ty check`: clean.
- 30 bugs planted one at a time in a copy of `shop.py` and `tables.py`: the tests caught 29. The other splits the recording a minute later and leaves the printed middle values the same.

## Deferrals

- (none)

## Reviewer notes

- (none)
