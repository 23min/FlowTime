---
id: E-0028
title: Test FlowTime's formulas on the lab's recordings
status: active
---
## Goal

Find out whether FlowTime's formulas explain what a real system did, before the new engine is built on them. A small Python program calculates how long work should have waited, first for a made-up service whose every setting is known, then for a recording of openshift-lab, set against a mark fixed beforehand. What the formulas miss is a finding that says where to look next.

## Context

- `rewrite/spec.md`, Stage A, steps A2 and A3, is the plan this epic carries out. Step A3 holds the pass mark; the milestones cite it rather than restating it.
- `E-0027` shows what happened, without formulas. This epic prepares what comes after showing: step B3, where the new engine starts to calculate, waits for its result.
- `M-0076` has begun. Its code and its notes are on the branch `milestone/M-0076-compute-the-wait-under-a-cpu-limit-checked-on-a-made-up-service`.
- `M-0074` was planned before the lab's recordings existed, and is rewritten before it starts.
- The new repository doesn't wait for this epic. It starts once aiwf is ready for it (step B0), with steps B1 and B2, which need no formulas. If this epic isn't finished by then, it moves there.
- The lab has recorded the same load twice, rising step by step from 10 to 80 requests a second: `loadtest-20261227T205853Z`, which the program is built on, and `loadtest-20261227T210758Z`, which is kept for the verdict.

## Scope

- The made-up service: imitate a service under a CPU limit, with arrivals, work and limit all chosen, and calculate its wait correctly.
- The lab: replay a recording whose load rises step by step, and record the verdict.

## Out of scope

- Showing recordings: `E-0027`, and step B2 of the rewrite.
- Predicting a setup that was never run: the rewrite's step B6.
- Fetching data from a source: FlowTime starts at saved files.

## Constraints

- Python 3.12, standard library only at run time; uv, Ruff, ty, pytest and Hypothesis for development, as the `python/astral` guidance pack says.
- Data used for judging is opened once, after the program and the mark are committed. Until then nobody reads `loadtest-20261227T210758Z`, nor what the lab measured in it.
- That the recording can't tell is a result too: it is recorded as untested, as step A3 says, and ends the epic like a pass or a miss.
- The simple guess of step A3 comes from the quietest whole slice. A recording's first and last slices can be cut off, and look quiet only because of that.
- No recording is committed to the repository.
- The code imports nothing from FlowTime's engine.

## Success criteria

- [ ] The calculated wait under a CPU limit matches the made-up service's, within the bounds of `rewrite/spec.md`, step A2. Missed on 2026-12-30, with 145 of 162 combinations within them where 95% was asked; `M-0076` lists the others.
- [ ] `rewrite/spec.md` records the lab's result against the mark, with its largest differences.

## Open questions

| Question | Blocking? | Resolution path |
|---|---|---|
| How to calculate the wait under a CPU limit | yes, for the lab's replay | `M-0076` |
| How to test the first service, the receiver, whose wait is only partly recorded | no: settled | a service's record starts when it starts on a request, and only a service that another one calls has its whole wait counted, by its caller. In the lab's capacity run, `loadtest-20261227T214958Z`, the unrecorded part is estimated at 1 to 1.5 ms per request up to 100 requests a second, 4 ms at 120 and 30 ms at 200. The lab's coming recordings also hold the log of the cluster's router, which says when each request arrived; `rewrite/lab-data-request.md` describes it. `M-0074` reads it, and the receiver counts in the verdict. A recorded arrival is about 1 ms early on average, so a wait worked out from it is about 1 ms too long, in quiet and busy slices alike. `M-0074` takes that off before it compares, so it favours neither the simple guess nor FlowTime |
| Whether the lab's pair loads the services enough to test the formulas | yes, for `M-0074` | in the first recording the receiver's time per request rises by at most 0.3 ms from 10 to 80 a second, so a simple guess may do as well as a formula. So the lab is asked for a new pair with two more steps, 90 and 100 a second, at random moments: in made-up recordings of that load under Linux's rules, 60 for each service, a calculation that follows the same rules reaches the mark for storage in all of them and for the receiver and encryption in 93%. Above 100 a second the test doesn't work: in the capacity run a caller's time is a steady 0.4 ms above the called service's own up to there, and about 5 ms above it at 120 |
| Whether the formula or the simulation is judged against the mark | yes, for `M-0074` | both run on the recording. In the same made-up recordings the formula reaches the mark for the receiver in 93%, for storage in 78% and for encryption in 7%, where even the longest wait, at 100 a second, is about 0.2 ms. So the formula would almost surely miss for encryption even if the lab followed Linux's rules exactly. Settled when `M-0074` is rewritten, before the second recording is opened |
| Whether FlowTime should take the number of arrivals as uncertain, although it is told it | yes, for the lab's replay | settled when `M-0074` is rewritten |
| What to do about a service that needs less CPU per request the busier it is | no: both recordings of the pair have the same load | in the capacity run the receiver's CPU per request falls from 1.85 ms at 80 a second to 0.96 ms at 200, so its limit lies higher than its work at low load says. It has to be settled before step B6 |

## Risks

| Risk | Impact | Mitigation |
|---|---|---|
| The made-up service leaves out something that matters in the real one | med | the lab's replay is the test that decides; its largest differences are listed with the verdict |
| The result rests on one real system | med | the rewrite's later steps test the formulas on incidents and on a setup never run |
| The parts of the rewrite's plan that calculate stay unproven until this epic is done | med | steps B1 and B2 use no formulas, and B3 waits for the result |

## Milestones

- `M-0076` — Compute the wait under a CPU limit, checked on a made-up service · depends on: `M-0075`
- `M-0074` — Replay the lab's ramp and record the verdict · depends on: `M-0073`, `M-0076`

## References

- `rewrite/spec.md`: Stage A, steps A2 and A3; rules 7 and 8; decisions 12, 13, 14 and 16.
- `rewrite/input-tables.md` and `rewrite/lab-data-request.md`.
