---
id: M-0074
title: Replay the lab's ramp and record the premise check's verdict
status: draft
parent: E-0028
depends_on:
    - M-0073
    - M-0076
tdd: required
acs:
    - id: AC-1
      title: The receiver's time counts from the request's arrival at the router
      status: open
    - id: AC-2
      title: Residuals are listed per service and step, largest first
      status: open
    - id: AC-3
      title: The receiver and storage are each judged by step A3's mark
      status: open
    - id: AC-4
      title: The lab's ramp is replayed and the verdict recorded
      status: open
---
## Goal

Replay the lab's first ramp with step A2's program from the reader's inputs, list the residuals, judge step A3's criteria, and record the verdict in `rewrite/spec.md`.

## Closes

- (none)

## Context

- The reader milestone yields each step's inputs and the lab's latencies from a run's folder.
- Step A2's `replay_step` in `rewrite/premise-check/service.py` computes one step of a system of services, with each service's backlog carried in.
- Step A3's criteria, its knee rules included, are fixed in `rewrite/spec.md` before the lab's first folder is read.

## Acceptance criteria

### AC-1 — The receiver's time counts from the request's arrival at the router

The replay runs step A2's program over the steps the reader yields, carrying each service's backlog from step to step, with own time from the first step; the slow server of rule 7 is replayed alongside. **Pass criterion**: on a fixture folder, each step's replayed latency equals `replay_step` for that step's inputs and the backlog carried from the step before, and the slow-server replay uses own time CPU ÷ share. **Edge cases**: a step at or above a service's capacity carries its backlog into the next step; the first step is replayed and never judged. **Code references**: `rewrite/premise-check/replay.py`; `rewrite/premise-check/test_replay.py`.

### AC-2 — Residuals are listed per service and step, largest first

**Pass criterion**: for given replayed and measured latencies, the list holds, per service and judged step, the replayed mean latency less the lab's and that difference as a share of the lab's, ordered by the share's size, largest first. **Edge cases**: equal shares keep step order; a step with no measured latency is listed as missing. **Code references**: `replay.py`; `test_replay.py`.

### AC-3 — The receiver and storage are each judged by step A3's mark

The judge applies step A3's latency and knee criteria, as `rewrite/spec.md` states them, to the replayed and measured latencies. **Pass criterion**: for constructed latencies, a step inside the latency bound passes and one just outside fails, and a replayed knee at the lab's knee step or a neighbouring one passes while one two steps away fails. **Edge cases**: the 25% and 4 ms bounds exactly; the first step; a ramp with no knee, whose knee counts as one step past its last, and neither ramp having one, which the verdict records as untested. **Code references**: `replay.py`; `test_replay.py`.

### AC-4 — The lab's ramp is replayed and the verdict recorded

The replay runs on the lab's first ramp folder. **Pass criterion**: this milestone's Validation records the run id, the date, the FlowTime commit, each criterion's result and the residuals; `rewrite/spec.md` records the verdict in step A3 and in the row "A model derived from a run's telemetry explains the run" of "What is known and what isn't", and states whether Stage B starts. The criterion claims an observation and is met by the record. **Edge cases**: a miss is recorded the same way, and stops the plan for a rethink as step A3 says. **Code references**: `replay.py`; `rewrite/spec.md`.

## Constraints

- Standard library only at run time.
- Step A3's criteria are applied as `rewrite/spec.md` states them when the lab's first folder is read; the replay changes neither them nor step A2's formulas to fit the lab's numbers.

## Design notes

- The replay takes the reader's inputs as they are measured; deriving them is the rewrite's step B4.

## Surfaces touched

- `rewrite/premise-check/replay.py` and `test_replay.py`, both new; `rewrite/spec.md`.

## Out of scope

- A second run or ramp: one ramp answers the premise check.
- Predicting a setup the lab has not run: the rewrite's step B6.

## Dependencies

- The reader milestone.

## References

- `rewrite/spec.md`: Stage A, step A3; rule 7; decision 16.

---

## Release note

## Decisions made during implementation

- (none)

## Validation

## Deferrals

- (none)

## Reviewer notes

- (none)
