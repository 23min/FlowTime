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
      status: met
      tdd_phase: done
    - id: AC-5
      title: February is replayed once and the result recorded
      status: cancelled
---
## Goal

Find out what a real call centre can tell about FlowTime's way of modelling: work out January 1999's waits from its arrivals and agents, and judge them against a simple guess and a perfect model.

## Closes

- (none)

## Context

- `rewrite/input-tables.md` defines the tables and shows four real rows from the calls of 3 January 1999. `rewrite/evidence/measurements/input-tables/examples.py` produced them.
- `rewrite/premise-check/service.py` computes waits from the standard formulas and assumes that nobody gives up. In January, 3,101 of the 30,119 calls that reached the agents ended with the caller giving up.
- Only January's file has been opened. February's stays closed.

## Acceptance criteria

### AC-1 — A month of calls becomes visits and slices

The translator turns a month's file into the visits and slices of `rewrite/input-tables.md`. **Pass criterion**: for 3 January 1999 it gives the four rows shown there. **Edge cases**: a call answered at once has no wait; a caller who hangs up in the phone menu never reached the agents; a call that runs past the end of a slice counts as still inside. **Code references**: `rewrite/premise-check/calls.py`; `rewrite/premise-check/test_calls.py`.

### AC-2 — The program computes waits when people give up

Given arrivals, servers, the time work takes and how long people put up with waiting, the program gives the mean wait and the share who give up. **Pass criterion**: with endless patience it agrees with the formula `service.py` already has, and with no patience the share who give up equals the known formula for a system without a waiting room. **Edge cases**: more work than the servers can do; no servers on duty; a wait that carries over from one half hour to the next. **Code references**: `rewrite/premise-check/service.py`; `rewrite/premise-check/test_service.py`.

### AC-3 — The replay sees only arrivals and agents of the judged month

For every five minutes, the replay takes the calls that arrived and the agents on duty from the judged part, and everything else from the other part. **Pass criterion**: changing the waits, talk times and hang-ups in the judged month's visits, with the same arrivals and agents, leaves the computed values unchanged. **Edge cases**: a slice with no calls; an hour of the day that the other part has too few calls for. **Code references**: `rewrite/premise-check/calls.py`; `rewrite/premise-check/test_calls.py`.

### AC-4 — The judge applies the pass mark

The judge sets FlowTime's error beside those of the simple guess and of a perfect model, as `rewrite/spec.md`, step A3, defines them; for the calls, the simple guess is the other part's average for that half hour of the day. **Pass criterion**: an error exactly midway between the two passes and one just above it fails, separately for the mean wait and for the share who give up; a perfect model answers with the average of months played out at random by FlowTime's own rules; such a month gets exactly the judged month's arrivals, and has on average the waits and give-ups FlowTime computes once the number of arrivals varies as FlowTime assumes. **Edge cases**: half hours are weighted by their calls; a half hour with an unknown value is left out and counted as such; a guess no worse than a perfect model is recorded as untested. **Code references**: `rewrite/premise-check/judge.py`; `rewrite/premise-check/test_judge.py`.

### AC-5 — February is replayed once and the result recorded

**Cancelled.** The number of agents on duty isn't recorded, so February couldn't settle whether FlowTime's model is right. The month stays unopened.

## Constraints

- Only January is used; February stays closed.
- The call files are not committed. The tests use small made-up files and, for the rows of 3 January, a local copy that they skip without.
- Standard library only at run time.

## Out of scope

- The lab's replay and the wait under a CPU limit: the lab's milestones.
- February and the other ten months.

## Dependencies

- `rewrite/input-tables.md` on main.

## References

- `rewrite/spec.md`: Stage A, steps A1 to A3.
- `rewrite/input-tables.md`: the tables and the source's terms.

---

## Release note

No user-visible change: the premise check is a program for planning the rewrite, and FlowTime itself is untouched.

## Decisions made during implementation

- The call centre doesn't decide whether the rewrite starts, and February stays closed: the number of agents on duty isn't recorded, so a miss can't be traced to the model or to the estimate (`rewrite/spec.md`, step A3).
- A perfect model answers with the average of the random months, and not with what FlowTime computes, which carries an error of FlowTime's own. The choice makes the mark stricter and decides the wait in days 17 to 31 (`rewrite/spec.md`, Measurements).

## Validation

- 2026-12-26, in this devcontainer: `uv run calls.py data/calls-1999-01.zip` judged each half of January with habits from the other half. Expected: FlowTime's average error at or below the halfway mark in all four comparisons. Observed: the wait fails in both halves (20.55 seconds against 18.41 in days 1 to 16, 18.94 against 17.63 in days 17 to 31); give-ups pass in both, with settings chosen on the same month. Not a pass. `rewrite/spec.md`, Measurements, has the full table.
- `uv run ../evidence/measurements/call-centre/by_load.py data/calls-1999-01.zip`: computed waits are too short below the agents' capacity and too long beyond it, in both halves.
- `uv run ../evidence/measurements/call-centre/settings.py data/calls-1999-01.zip`: the wait fails in both halves for all 25 combinations of the two chosen settings; give-ups pass in both halves for 12.
- `uv run pytest`: 98 passed. `uv run ruff check .`, `uv run ruff format --check .` and `uv run ty check`: clean.

## Deferrals

- (none)

## Reviewer notes

- `run_queue` agrees with an independent solution of the same equations on nine cases, with and without servers and patience.
- Agents on duty are estimated from when the judged calls were answered and ended, so a little about the waits reaches FlowTime. The result is a miss all the same.
- Declined: cutting `calls.py` further, including the command's second month, and the six tests that repeat what others catch. The code is finished, and February, if it is ever judged, needs that command.
- Declined: cutting a patience of zero from `run_queue`. It is the case with a known formula to check against.
- Nothing here obliges later changes. The bounds and constraints that the next milestones follow are written in `M-0076` and in `rewrite/spec.md`, steps A2 and A3.
