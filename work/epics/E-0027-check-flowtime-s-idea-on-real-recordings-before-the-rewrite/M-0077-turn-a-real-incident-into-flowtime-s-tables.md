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
- `rewrite/input-tables.md` defines the tables. `rewrite/premise-check/tables.py` builds slices from visits.
- **What the traces show** (2026-12-26, a scratch script over the case's `traces.parquet`). The average page goes from 80 to 1,125 ms, and pages in progress at once from 1.1 to 11.6. The catalogue's own time per call stays at about 0.02 ms, while its callers see it go from about 3 to 203 ms. No two calls overlap where the recording says that the same piece of work made them.

## Acceptance criteria

### AC-1 — Each place's slices hold the work its own records show

For every place that keeps records of its own, the table has one row per slice, with what arrived, finished and was still inside, the time inside and the part of it spent on calls. **Pass criterion**: over the recording, each place's arrivals are exactly its records of work. **Edge cases**: health checks and the tracing tool's own messages are not work, except about 288 health checks of the front end, which the recording can't tell from pages; the checkout service's calls to the currency service don't say which order made them, so its time on calls is empty; the shop's front end doesn't record whether a page failed, so its `failed` is empty; work that runs past the end of the recording stays inside. **Code references**: `rewrite/premise-check/shop.py`; `rewrite/premise-check/test_shop.py`; `rewrite/premise-check/tables.py`; `rewrite/premise-check/test_tables.py`.

### AC-2 — The links say who called whom, how often, and how long the caller waited

One row per pair of places and slice, with the calls made, the calls answered, and how long the caller waited for those. **Pass criterion**: over the recording, the calls to a place that keeps records agree with its arrivals, and a difference is printed. **Edge cases**: a place without records of its own (the cart, the ads, shipping) has links and no slices; a call that belongs to no recorded piece of work still counts on its link. **Code references**: `rewrite/premise-check/shop.py`; `rewrite/premise-check/test_shop.py`; `rewrite/premise-check/tables.py`; `rewrite/premise-check/test_tables.py`.

### AC-3 — The tables alone show where the incident loses its time

For each place and slice, the time its callers wait per call is set against the time a call spends inside it. What is left is lost on the way there and back. **Pass criterion**: read back from the two saved tables, the product catalogue's callers lose about 200 ms a call after the fault and a few ms before it, and no other place whose loss is known loses over 1 ms a call more. **Edge cases**: a place without records of its own has an unknown loss, not zero; a slice without calls has none. **Code references**: `rewrite/premise-check/tables.py`; `rewrite/premise-check/test_tables.py`; `rewrite/premise-check/shop.py`; `rewrite/premise-check/test_shop.py`.

## Constraints

- What is unknown stays empty, and nothing is filled in.
- The recording is not committed; tests on it are skipped where it is missing.
- Everything that is the shop's own (names, what counts as work) stays in its translator. Building slices and links is shared code.

## Design notes

- The traces come as a Parquet file, which Python's standard library can't read, so this translator uses `pyarrow`.
- A call is passed in the slice in which it was made, and answered, with all its time, in the slice in which it ended. Work counts its time where it finished, so both averages cover the same calls, except for a call that never arrived or an answer still on its way when a slice ends. That matters in a slice with only a few calls.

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

- 2026-12-26, in this devcontainer: `uv run shop.py data/re2ob_productcatalogservice_delay_1 OUT_FOLDER`. Expected: the time lost per call grows for the product catalogue's callers after the fault, and by at most 1 ms for any other place whose loss is known. Observed, as the middle ten-second slice before and after: catalogue 2.6 and 203.1 ms, currency 15.6 and 9.7, recommendation 4.1 and 4.1, checkout 3.3 and 3.4, payment 5.4 and 5.1, email 3.7 and 3.9; cart, ads and shipping unknown. Going by `links.csv`, their callers wait at most 0.1 ms longer on average. One call falls outside the whole slices, made 0.1 ms after they end. Callers made two more calls to currency than arrived there.
- An independent calculation that matches each call to the work it caused gives the same six pairs.
- `uv run pytest`: 123 passed, with the recordings present. `uv run ruff check .`, `uv run ruff format --check .` and `uv run ty check`: clean.
- Bugs planted one at a time in a copy of `shop.py` and `tables.py`: the tests caught all but one, which splits the recording a minute later and changes the printed values by at most 0.3 ms.

## Deferrals

- (none)

## Reviewer notes

- `lost_per_call` gives averages for a place in a slice: a few callers who lose much look like many who lose little, and work that no recorded caller asked for can push the loss below its true value.
- Declined: writing the two files so that a crash leaves the old ones whole. A rerun takes a few seconds and nothing else reads them meanwhile.
- Declined: a separate test per printed line, and cuts that only save lines in working code or tests.
- `rewrite/evidence/measurements/input-tables/sampled_traces.py` keeps its own copy of the shop's naming rule. It measures something else and is finished.
- What this obliges later changes to do: `pyarrow` is needed to run `premise-check`, and the tests on the recording run only where it is present, since it isn't committed. CI runs none of `premise-check`.
