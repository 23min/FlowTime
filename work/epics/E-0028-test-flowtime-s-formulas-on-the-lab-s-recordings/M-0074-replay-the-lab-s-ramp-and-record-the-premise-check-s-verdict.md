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
      status: met
      tdd_phase: done
    - id: AC-4
      title: The lab's ramp is replayed and the verdict recorded
      status: met
      tdd_phase: done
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
- If the run stops with an error before it gives a result, only what stopped it is repaired, and it runs again. The calculation, what was learned and the mark stay as they are, and the repair is recorded beside the result.
- The formula isn't adjusted to the first recording either. That recording gives the two learned values and shows defects in the program.

## Design notes

- **What the results mean together,** fixed before the second recording is opened:

  | Formula | Simulation | Meaning |
  |---|---|---|
  | passes | passes | The formula works for a service like this |
  | fails | passes | The service is understood, and the formula is too rough |
  | fails | fails | The lab does something that neither knows |
  | passes | fails | Probably luck, and not counted as proof |

  What they mean for the rewrite is in `rewrite/spec.md`, at the end of step A3. There, only the simulation that is told no more than the formula counts.

- **Even a perfect calculation can miss by chance.** `rewrite/evidence/measurements/cpu-limit/mark.py` says how often, for this load and these services; its shares are under Calculated beforehand.
- **The lab's requests come more evenly than by chance.** Each is held back by 0 to 2 seconds from an even schedule. At 100 a second that makes the simulated waits 20 to 25% shorter (2026-12-31). The formula's waits are too short anyway, so this helps it a little.
- **The result at 100 a second depends heavily on the CPU per request.** For the receiver, 3% more makes the calculated wait about 75% longer, and 3% less makes it about 45% shorter (2026-12-31, first recording).
- **The spread of the work stays 0.5 of its average,** as `M-0076` measured it.
- **How often the lab's services were stopped by their limit** is recorded beside the result, from the kubelet's own count. It is saved once a minute and covers the container's limit, not the pod's, so it is a rough check and not part of the mark.
- **The lab has a second limit that the program doesn't know.** Each pod has one of its own beside its container's, and Linux stops the container when either is used up. A simulation with both, tried once on the first recording, makes the receiver wait 2.02 ms a request at 100 a second. With one limit it is 1.13 ms, and the recording has 1.04 ms. For storage it is 0.59 ms with both and 0.34 ms with one, against 0.73 ms recorded (2026-12-31, a script that isn't kept). So the second limit alone doesn't explain the difference, and a pass can be partly luck.

### Calculated beforehand

From the first recording, `loadtest-20261231T094413Z`, on 2027-01-01. Encryption is listed, not judged.

| | Time without waiting | CPU per request | Share of the limit at 100 a second |
|---|---|---|---|
| Receiver | 2.118 ms | 1.559 ms | 78% |
| Storage | 1.960 ms | 1.417 ms | 71% |
| Encryption | 1.601 ms | 1.184 ms | 59% |

The time per request in ms, for a minute at each load with the requests at random moments. The simulation is the made-up service, told only the numbers, and is the average of 100 runs:

| Requests a second | 10 | 20 | 40 | 60 | 80 | 90 | 100 |
|---|---|---|---|---|---|---|---|
| Receiver, formula | 2.12 | 2.12 | 2.12 | 2.12 | 2.17 | 2.32 | 2.96 |
| Receiver, simulation | 2.12 | 2.12 | 2.12 | 2.16 | 2.32 | 2.69 | 3.65 |
| Storage, formula | 1.96 | 1.96 | 1.96 | 1.96 | 1.97 | 2.00 | 2.10 |
| Storage, simulation | 1.96 | 1.96 | 1.96 | 1.97 | 2.04 | 2.15 | 2.42 |
| Encryption, formula | 1.60 | 1.60 | 1.60 | 1.60 | 1.60 | 1.60 | 1.61 |
| Encryption, simulation | 1.60 | 1.60 | 1.60 | 1.60 | 1.61 | 1.62 | 1.66 |

How the same program does on the first recording itself, average error in ms a request. This is a trial: what it learned comes from the same recording.

| | Simple guess | Perfect model | Mark | Formula | Simulation, told the numbers | Simulation, told the moments |
|---|---|---|---|---|---|---|
| Receiver | 0.426 | 0.296 | 0.361 | 0.225, pass | 0.261, pass | 0.240, pass |
| Storage | 0.266 | 0.109 | 0.187 | 0.233, fail | 0.187, pass | 0.198, fail |

How often each result would come out if the lab did exactly what the made-up service does (`mark.py`, 200 made-up recordings):

| | Pass | Fail | Untested |
|---|---|---|---|
| Receiver, formula | 97.5% | 0% | 2.5% |
| Receiver, simulation | 96% | 1.5% | 2.5% |
| Storage, formula | 82.5% | 11% | 6.5% |
| Storage, simulation | 90.5% | 3% | 6.5% |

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

Nothing changes for users of FlowTime. In `rewrite/premise-check`, `ramp.py` learns what a service is like from one of the lab's recordings, calculates its times in another and judges them.

## Decisions made during implementation

- **That some requests need more work than others counts as chance** (2027-01-01, decided after the trial on the first recording). No model can know it for a single slice, so a perfect model misses it too. It makes the mark easier: 0.361 ms instead of 0.355 for the receiver, and 0.187 instead of 0.181 for storage. In the trial it changes no result of the formula. Storage's simulation, told the numbers, passes instead of failing.

## Validation

**The formula passes at the receiver and misses at storage.** At storage the simulation misses too, so by the table in Design notes the lab does something there that neither knows. By the rule at the end of step A3, B3 uses the formula and shows it with this error, and predictions that rest on the wait under a CPU limit are held back.

The one run was made on 2027-01-01 at 15:12 UTC, at FlowTime commit `354a412f`, with Python 3.12.16 in this repository's devcontainer. It ended without an error, so nothing was repaired. From `rewrite/premise-check`, with the recordings in the lab's shared folder:

    uv run ramp.py loadtest-20261231T094413Z loadtest-20261231T095544Z

Average error in ms a request:

| | Simple guess | Perfect model | Mark | Formula | Simulation, told the numbers | Simulation, told the moments |
|---|---|---|---|---|---|---|
| Receiver | 0.519 | 0.292 | 0.406 | 0.282, **pass** | 0.237, pass | 0.251, pass |
| Storage | 0.509 | 0.110 | 0.310 | 0.464, **fail** | 0.353, fail | 0.371, fail |
| Encryption, not judged | 0.209 | 0.031 | 0.120 | 0.207 | 0.189 | 0.182 |

With 3% more CPU per request the formula's results stay the same. With 3% less, the receiver misses as well: 0.374 ms against a mark of 0.364. No slice was too near the limit to judge, and none had an unknown value.

The time per request in ms, over the judged slices of each load:

| Requests a second | 10 | 20 | 40 | 60 | 80 | 90 | 100 |
|---|---|---|---|---|---|---|---|
| Receiver, recorded | 2.19 | 1.98 | 2.06 | 2.22 | 2.55 | 2.46 | 3.40 |
| Receiver, formula | 2.12 | 2.12 | 2.12 | 2.12 | 2.17 | 2.32 | 2.92 |
| Storage, recorded | 2.05 | 1.67 | 1.92 | 1.96 | 2.50 | 2.40 | 2.96 |
| Storage, formula | 1.96 | 1.96 | 1.96 | 1.96 | 1.97 | 2.00 | 2.10 |

The largest differences, in ms a request; the second counts from the recording's start:

| | Second | Requests a second | Recorded | Formula | Difference |
|---|---|---|---|---|---|
| Receiver | 330 | 80.6 | 3.68 | 2.17 | -1.51 |
| | 420 | 96.8 | 3.54 | 2.64 | -0.90 |
| | 430 | 100.8 | 3.93 | 3.06 | -0.86 |
| Storage | 420 | 96.7 | 4.02 | 2.05 | -1.97 |
| | 330 | 80.6 | 3.79 | 1.97 | -1.82 |
| | 470 | 99.5 | 3.25 | 2.10 | -1.15 |

**How often the limit stopped the services,** by the container's count: the receiver in 100 of 4,222 periods, storage in 51 of 4,190 and encryption in 3 of 4,169. Nearly all of it was from 80 requests a second up.

**The checks at closing** (2027-01-01, same devcontainer): all tests pass, run in parts side by side, with those that need a browser run in Chromium. `uv run ruff check`, `uv run ruff format --check` and `uv run ty check` find nothing, and `aiwf check` has no errors.

### Looked at afterwards

These were measured after the result was known, by scripts that aren't kept. They don't change it.

- **Storage needed more CPU per request than in the first recording:** 1.514 ms against 1.417, which is 7% more. For the receiver it was 1.602 against 1.559, 3% more. Why it differs between two recordings of the same setup is not known. With each service's own value in place of the learned one (400 runs):

  | | Mark | Formula | Simulation, told the numbers |
  |---|---|---|---|
  | Receiver | 0.465 | 0.227, pass | 0.378, pass |
  | Storage | 0.360 | 0.364, fail | 0.298, pass |

  So this explains part of storage's miss: the formula's error falls from 0.464 to 0.364 ms. The mark also gets easier, because more work per request leaves more to chance. At the receiver the simulation gets worse.
- **The worst slices hold short bursts.** In the slices at 330, 420 and 470 seconds, a single second holds about half or more of the time that requests took beyond the slice's median. It is the same second at the receiver and at storage: from 330.5, 427.5 and 470.5. What causes them is not known.

## Deferrals

- (none)

## Reviewer notes

- **What this asks of later changes:** one thing. Step B6 of the rewrite waits until the cause of storage's miss is known or a replay in B4 passes the mark. `rewrite/spec.md` holds that rule in step B6. Whoever meets either condition takes it out.
- A recording whose CPU limit changes while there is work stops the program with Python's own message. The lab's limits are fixed, so there is no message of its own for it.
- A service that stops the program keeps the results of those after it from being printed. A run is repeated after a repair, so nothing is lost by that.
- The scripts behind "Looked at afterwards" aren't kept. They explain this result and nothing uses them again.
