---
id: M-0075
title: Replay a bank's phone calls and judge the result
status: draft
parent: E-0027
tdd: required
acs:
    - id: AC-1
      title: A month of calls becomes visits and slices
      status: open
    - id: AC-2
      title: The program computes waits when people give up
      status: open
    - id: AC-3
      title: The replay sees only arrivals and agents of the judged month
      status: open
    - id: AC-4
      title: The judge applies the pass mark
      status: open
    - id: AC-5
      title: February is replayed once and the result recorded
      status: open
---
## Goal

Find out whether FlowTime explains real waiting: replay a month of a bank's phone calls that nobody has opened, and judge the result against the pass mark in `rewrite/spec.md`, Stage A, step A3.

## Closes

- (none)

## Context

- `rewrite/input-tables.md` defines the tables and shows four real rows from the calls of 3 January 1999. `rewrite/evidence/measurements/input-tables/examples.py` produced them.
- `rewrite/premise-check/service.py` computes waits from the standard formulas and assumes that nobody gives up. In January, 4,299 of 31,599 calls ended with the caller hanging up.
- Only January's file has been opened. February's stays closed until the last criterion.

## Acceptance criteria

### AC-1 — A month of calls becomes visits and slices

### AC-2 — The program computes waits when people give up

### AC-3 — The replay sees only arrivals and agents of the judged month

### AC-4 — The judge applies the pass mark

### AC-5 — February is replayed once and the result recorded

## Constraints

- Tuning uses January only. Any change to the program after February is opened needs another unopened month.
- The call files are not committed. The tests use small made-up files and, for the rows of 3 January, a local copy that they skip without.
- Standard library only at run time.

## Out of scope

- The lab's replay and the wait under a CPU limit: the lab's milestones.
- The other ten months, unless the verdict calls for them.

## Dependencies

- `rewrite/input-tables.md` on main.

## References

- `rewrite/spec.md`: Stage A, steps A1 to A3.
- `rewrite/input-tables.md`: the tables and the source's terms.

---

## Release note

## Decisions made during implementation

- (none)

## Validation

## Deferrals

- (none)

## Reviewer notes

- (none)
