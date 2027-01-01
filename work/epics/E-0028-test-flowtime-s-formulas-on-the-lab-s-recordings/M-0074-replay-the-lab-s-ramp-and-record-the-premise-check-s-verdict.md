---
id: M-0074
title: Replay the lab's ramp and record the premise check's verdict
status: in_progress
parent: E-0028
depends_on:
    - M-0073
    - M-0076
tdd: required
acs:
    - id: AC-1
      title: The receiver's time counts from the request's arrival at the router
      status: met
      tdd_phase: done
    - id: AC-2
      title: Each service's time is calculated from the arrivals and the other recording
      status: met
      tdd_phase: done
    - id: AC-3
      title: The receiver and storage are each judged by step A3's mark
      status: open
      tdd_phase: green
    - id: AC-4
      title: The lab's ramp is replayed and the verdict recorded
      status: open
---
## Goal

Calculate how long a request takes at the receiver and at storage in a recording of the lab that nobody has opened, judge that against step A3's mark, and record the verdict in `rewrite/spec.md`.

## Closes

- (none)

## Context

- `M-0076` made the calculation: `run_limited` in `rewrite/premise-check/service.py`, and the made-up service it is checked on, `made_up.py`. At a limit of 0.2 cores, which is what the lab's services have, some of its waits are too short.
- `rewrite/spec.md`, step A3, holds the pass mark and says what is taken from which recording.
- The lab made its two recordings on 2026-12-31 with the same setup: 10, 20, 40, 60, 80, 90 and 100 requests a second, a minute each. The program is built on the first, `loadtest-20261231T094413Z`. The second, `loadtest-20261231T095544Z`, is for the verdict.

## Acceptance criteria

### AC-1 — The receiver's time counts from the request's arrival at the router

`lab.py` finds each of the receiver's requests in the router's log by its `correlation.id`, and takes the arrival logged there, plus the 1 ms that it is early on average, as the request's arrival at the receiver. **Pass criterion**: in a small recording with such a log, the receiver's visits start at those moments, and the visits of the other services stay as they are. **Edge cases**: a recording without the log is read as before; a request that the log doesn't have stops the program and is named. **Code references**: `rewrite/premise-check/lab.py`; `rewrite/premise-check/test_lab.py`.

### AC-2 — Each service's time is calculated from the arrivals and the other recording

From one recording the program learns each service's time without waiting and its CPU time per request, as step A3 says. From the other it takes only how many requests arrived in each slice, and the CPU limit. The calculated time is the time without waiting plus the wait from `run_limited`, with the backlog carried from slice to slice. A service's own time is what its caller waits for it, less the calls it makes itself. The made-up service calculates the same slices, once with that many requests at random moments and once with the recorded moments. **Pass criterion**: on tables worked out by hand, both learned values are the expected ones, and each slice's calculated time is the time without waiting plus `run_limited`'s wait for that slice's arrivals and the backlog before it. **Edge cases**: the first and the last slice with work in them are left out; a slice whose CPU time is unknown teaches nothing; a recording with no slice below half the limit, or none from half up, is refused. **Code references**: `rewrite/premise-check/ramp.py`; `rewrite/premise-check/test_ramp.py`.

### AC-3 — The receiver and storage are each judged by step A3's mark

For each of the two, `judge.py` compares the calculated times with the real ones, the simple guess and a perfect model, and says pass, fail or untested. The made-up service's times are set against the same mark, beside it. **Pass criterion**: a made-up recording whose times are what the formula calculates passes; one whose times are far from both the formula and the guess fails; and one so quiet that the guess is as good as a perfect model is untested. **Edge cases**: a slice at 90% to 110% of the limit is listed and not judged; a slice with an unknown value is left out and counted; encryption is listed without a result. The output lists the slices with the largest differences first, and gives each result again for 3% more and 3% less CPU per request. **Code references**: `ramp.py`; `test_ramp.py`.

### AC-4 — The lab's ramp is replayed and the verdict recorded

Before the second recording is opened, the program is reviewed and committed, and this file holds what it learned from the first recording and the times it calculates for each of the seven loads. Then it runs once on the second. **Pass criterion**: Validation records the command, both recordings, the date, the FlowTime commit, each service's result and the largest differences; `rewrite/spec.md` records the verdict in step A3 and in two rows of "What is known and what isn't": the one on the wait under a CPU limit and the one on a model derived from a run's telemetry. The criterion claims an observation and is met by the record. **Edge cases**: a miss or an untested result is recorded the same way. **Code references**: `ramp.py`; `rewrite/spec.md`.

## Constraints

- Nobody opens the second recording, or reads what the lab measured in it, before the program and its calculated times are committed.
- After it is opened, the program, what was learned and the mark stay as they are. A defect found then is recorded with the verdict, beside the result as it first came out.
- The formula isn't adjusted to the first recording either. That recording gives the two learned values and shows defects in the program.
- `loadtest-20261227T210758Z` stays closed. This milestone doesn't need it.

## Design notes

- **What the results mean together,** fixed before the second recording is opened:

  | Formula | Simulation | Meaning |
  |---|---|---|
  | passes | passes | The formula works for a service like this |
  | fails | passes | The service is understood, and the formula is too rough |
  | fails | fails | The lab does something that neither knows |
  | passes | fails | Probably luck, and not counted as proof |

- **Even a perfect calculation can miss by chance.** `rewrite/evidence/measurements/cpu-limit/mark.py` says how often, for this load and these services. Its shares are recorded here together with the calculated times.
- **The lab's requests come more evenly than by chance.** Each is held back by 0 to 2 seconds from an even schedule. At 100 a second that makes the simulated waits 20 to 25% shorter (2026-12-31). The formula's waits are too short anyway, so this helps it a little.
- **The result at 100 a second depends heavily on the CPU per request.** For the receiver, 3% more turns a calculated wait of 0.84 ms into 1.48 ms, and 3% less into 0.47 ms (2026-12-31, first recording).
- **The spread of the work stays 0.5 of its average,** as `M-0076` measured it.
- **How often the lab's services were stopped by their limit** is recorded beside the result, from the kubelet's own count. It is saved once a minute, so it is a rough check and not part of the mark.

## Surfaces touched

- `rewrite/premise-check/lab.py`, and `ramp.py` with its tests, both new
- `rewrite/evidence/measurements/cpu-limit/mark.py`
- `rewrite/spec.md`, step A3 and "What is known and what isn't"

## Out of scope

- Other reasons to wait: a limit on threads or connections, garbage collection, the machine itself.
- The two fakes and Vault.
- Predicting a setup the lab has not run: the rewrite's step B6.

## Dependencies

- `M-0073`, which reads the lab's recordings, and `M-0076`.

## References

- `rewrite/spec.md`: Stage A, steps A2 and A3; rule 7; decision 16.
- `rewrite/lab-data-request.md`: the router's log.

---

## Release note

## Decisions made during implementation

- (none)

## Validation

## Deferrals

- (none)

## Reviewer notes

- (none)
