---
id: M-0074
title: Replay the lab's ramp and record the premise check's verdict
status: draft
parent: E-0027
depends_on:
    - M-0073
tdd: required
---
## Goal

Replay the lab's first ramp with step A2's program from the reader's inputs, list the residuals, judge step A3's criteria, and record the verdict in `rewrite/spec.md`.

## Closes

- (none)

## Context

- The reader milestone yields each step's inputs and the lab's latencies from a run's folder.
- Step A2's `replay_step` in `rewrite/premise-check/service.py` computes one step of a system of services, with each service's backlog carried in.
- Step A3's criteria, with the epic's knee questions settled, are fixed in `rewrite/spec.md` before the lab's first folder is read.

## Acceptance criteria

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
