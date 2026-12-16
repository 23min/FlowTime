---
id: M-0073
title: Read a lab run's folder into the replay's inputs
status: draft
parent: E-0027
tdd: required
acs:
    - id: AC-1
      title: Each file is parsed by the format name its manifest gives
      status: open
    - id: AC-2
      title: A step's counter increase spans its last samples before each end
      status: open
    - id: AC-3
      title: Each step yields arrivals, mean latency, call times and CPU per request
      status: open
    - id: AC-4
      title: The first step gives each service's own time, mean and spread
      status: open
    - id: AC-5
      title: Checks 1 to 4 and 6 are rerun and check 5 is reported
      status: open
    - id: AC-6
      title: The lab's first ramp folder is read and its report recorded
      status: open
---
## Goal

A reader in `rewrite/premise-check/` turns a run's folder into the per-step inputs step A3 of `rewrite/spec.md` lists and the lab's per-step latencies, and reruns the request's folder-based checks, so the replay reads the run as the lab exported it.

## Closes

- (none)

## Context

- `rewrite/lab-data-request.md`, version 2, defines the folder, its format names and its checks; step A3 defines each input the reader computes.
- `rewrite/premise-check/` holds step A2's program and its tests, set up with uv, Ruff, ty and pytest.
- Until the lab's first folder lands, fixture folders stand in, shaped from Prometheus's documented answer format, the run record that openshift-lab's `loadtest/post.js` writes, and the span layout openshift-lab reads at the start of its `M-0048`.

## Acceptance criteria

### AC-1 — Each file is parsed by the format name its manifest gives

### AC-2 — A step's counter increase spans its last samples before each end

### AC-3 — Each step yields arrivals, mean latency, call times and CPU per request

### AC-4 — The first step gives each service's own time, mean and spread

### AC-5 — Checks 1 to 4 and 6 are rerun and check 5 is reported

### AC-6 — The lab's first ramp folder is read and its report recorded

## Constraints

- Standard library only at run time.
- The reader never writes into a run's folder.

## Design notes

- One parser per format name, chosen by the manifest; each yields plain series, spans or the run record, so the computations never see a source's format.
- The rewrite's step B1 checks its Rust readers against this reader (`rewrite/spec.md`, B1).

## Surfaces touched

- `rewrite/premise-check/reader.py`, `test_reader.py` and a `fixtures/` folder, all new.

## Out of scope

- Replaying and judging: the next milestone.
- Parsers for formats the request does not name.

## Dependencies

- Step A2's program, on main.
- The span layout openshift-lab reads at the start of its `M-0048`, for AC-4.
- The lab's first ramp folder, for AC-6.

## References

- `rewrite/spec.md`: Stage A, steps A1 and A3; rule 8.
- `rewrite/lab-data-request.md`, version 2.

---

## Release note

## Decisions made during implementation

- (none)

## Validation

## Deferrals

- (none)

## Reviewer notes

- (none)
