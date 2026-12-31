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
- The new repository doesn't wait for this epic. It starts once aiwf is ready for it (step B0), with steps B1 and B2, which need no formulas. If this epic isn't finished by then, it moves there.
- The lab has recorded the same load twice, rising step by step from 10 to 100 requests a second at random moments, with the moment each request arrived: `loadtest-20261231T094413Z`, which the program is built on, and `loadtest-20261231T095544Z`, which is kept for the verdict.

## Scope

- The made-up service: imitate a service under a CPU limit, with arrivals, work and limit all chosen, and calculate its wait correctly.
- The lab: replay a recording whose load rises step by step, and record the verdict.

## Out of scope

- Showing recordings: `E-0027`, and step B2 of the rewrite.
- Predicting a setup that was never run: the rewrite's step B6.
- Fetching data from a source: FlowTime starts at saved files.

## Constraints

- Python 3.12, standard library only at run time; uv, Ruff, ty, pytest and Hypothesis for development, as the `python/astral` guidance pack says.
- Data used for judging is opened once, after the program and the mark are committed. Until then nobody reads `loadtest-20261231T095544Z`, nor what the lab measured in it. `loadtest-20261227T210758Z`, kept for the same purpose before, stays closed too.
- That the recording can't tell is a result too: it is recorded as untested, as step A3 says, and ends the epic like a pass or a miss.
- A recording's first and last slices with work in them can be cut off, and look quiet only because of that. They are left out, both for learning and for judging.
- No recording is committed to the repository.
- The code imports nothing from FlowTime's engine.

## Success criteria

- [ ] The calculated wait under a CPU limit matches the made-up service's, within the bounds of `rewrite/spec.md`, step A2. Missed on 2026-12-30; `M-0076` says by how much.
- [ ] `rewrite/spec.md` records the lab's result against the mark, with its largest differences.

## Open questions

| Question | Blocking? | Resolution path |
|---|---|---|
| How to calculate the wait under a CPU limit | no: settled | from the allowance that Linux hands out every tenth of a second; `M-0076` says how, and where the result is too short |
| How to test the first service, the receiver, whose wait is only partly recorded | no: settled | a service's record starts when it starts on a request, and only a service that another one calls has its whole wait counted, by its caller. The lab's recordings from 2026-12-31 on also hold the log of the cluster's router, which says when each request arrived; `rewrite/lab-data-request.md` describes it. `M-0074` reads it, and the receiver counts in the verdict. A recorded arrival is about 1 ms early on average. `M-0074` takes that off before it compares |
| Whether the lab's pair loads the services enough to test the formulas | no: settled | for the receiver and storage, which use about 77% and 72% of their CPU limit at 100 a second in the first recording. Encryption uses 57%, and its requests wait less than 0.1 ms there by the simulation, so it is listed and not judged. Above 100 a second the test doesn't work: in the capacity run a caller's time is a steady 0.4 ms above the called service's own up to there, and about 5 ms above it at 120 |
| Whether the formula or the simulation is judged against the mark | no: settled | the formula, because it is what FlowTime will use. The simulation runs beside it and says where a miss comes from (`rewrite/spec.md`, step A3) |
| Whether FlowTime should take the number of arrivals as uncertain, although it is told it | no: settled | the number counts as known, because the recording has it. That makes the simulated waits at most 9% shorter than an uncertain number with the same average (2026-12-31). When each request came matters more, and only the simulation is told that, in one of its two runs |
| What to do about a service that needs less CPU per request the busier it is | no: both recordings of the pair have the same load, and the CPU per request is taken where the waits arise | in the capacity run the receiver's CPU per request falls from 1.85 ms at 80 a second to 0.96 ms at 200, so its limit lies higher than its work at low load says. It has to be settled before step B6 |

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
