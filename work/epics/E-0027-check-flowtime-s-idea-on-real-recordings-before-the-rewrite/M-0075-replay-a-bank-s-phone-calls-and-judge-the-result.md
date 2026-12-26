---
id: M-0075
title: Replay a bank's phone calls and judge the result
status: in_progress
parent: E-0027
tdd: required
acs:
    - id: AC-1
      title: A month of calls becomes visits and slices
      status: met
      tdd_phase: done
    - id: AC-2
      title: The program computes waits when people give up
      status: met
      tdd_phase: done
    - id: AC-3
      title: The replay sees only arrivals and agents of the judged month
      status: met
      tdd_phase: done
    - id: AC-4
      title: The judge applies the pass mark
      status: open
      tdd_phase: green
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
- `rewrite/premise-check/service.py` computes waits from the standard formulas and assumes that nobody gives up. In January, 3,101 of the 30,119 calls that reached the agents ended with the caller giving up.
- Only January's file has been opened. February's stays closed until the last criterion.

## Acceptance criteria

### AC-1 — A month of calls becomes visits and slices

The translator turns a month's file into the visits and slices of `rewrite/input-tables.md`. **Pass criterion**: for 3 January 1999 it gives the four rows shown there. **Edge cases**: a call answered at once has no wait; a caller who hangs up in the phone menu never reached the agents; a call that runs past the end of a slice counts as still inside. **Code references**: `rewrite/premise-check/calls.py`; `rewrite/premise-check/test_calls.py`.

### AC-2 — The program computes waits when people give up

Given arrivals, servers, the time work takes and how long people put up with waiting, the program gives the mean wait and the share who give up. **Pass criterion**: with endless patience it agrees with the formula `service.py` already has, and with no patience the share who give up equals the known formula for a system without a waiting room. **Edge cases**: more work than the servers can do; no servers on duty; a wait that carries over from one half hour to the next. **Code references**: `rewrite/premise-check/service.py`; `rewrite/premise-check/test_service.py`.

### AC-3 — The replay sees only arrivals and agents of the judged month

Per half hour, the replay takes the calls that arrived and the agents on duty from the judged month, and everything else from January. **Pass criterion**: changing the waits, talk times and hang-ups in the judged month's visits, with the same arrivals and agents, leaves the computed values unchanged. **Edge cases**: a half hour with no calls; a half hour that January has no calls for. **Code references**: `rewrite/premise-check/calls.py`; `rewrite/premise-check/test_calls.py`.

### AC-4 — The judge applies the pass mark

The judge sets FlowTime's error beside those of the simple guess and of a perfect model, as step A3 defines them. **Pass criterion**: an error exactly midway between the two passes and one just above it fails, separately for the mean wait and for the share who give up; a month played out at random by FlowTime's own rules, with the judged month's arrivals and agents, has on average the waits and give-ups FlowTime computes. **Edge cases**: half hours are weighted by their calls; a half hour with an unknown value is left out and counted as such; a guess no worse than a perfect model is recorded as untested. **Code references**: `rewrite/premise-check/judge.py`; `rewrite/premise-check/test_judge.py`.

### AC-5 — February is replayed once and the result recorded

After the four criteria above are met and the program is committed, February's file is opened and replayed once. **Pass criterion**: this milestone's Validation records the date, the FlowTime commit, FlowTime's errors beside the guess's and a perfect model's, the verdict, and the half hours with the largest differences; `rewrite/spec.md` records the verdict. The criterion claims an observation and is met by the record. **Edge cases**: a miss is recorded the same way. **Code references**: `rewrite/premise-check/calls.py`; `rewrite/spec.md`.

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
