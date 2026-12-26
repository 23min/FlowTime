---
id: M-0077
title: Turn a real incident into FlowTime's tables
status: draft
parent: E-0027
tdd: required
acs:
    - id: AC-1
      title: Each place's slices hold the work its own records show
      status: open
    - id: AC-2
      title: The links say who called whom, how often, and how long the caller waited
      status: open
    - id: AC-3
      title: The tables alone show where the incident loses its time
      status: open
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

### AC-2 — The links say who called whom, how often, and how long the caller waited

### AC-3 — The tables alone show where the incident loses its time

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

## Decisions made during implementation

- (none)

## Validation

## Deferrals

- (none)

## Reviewer notes

- (none)
