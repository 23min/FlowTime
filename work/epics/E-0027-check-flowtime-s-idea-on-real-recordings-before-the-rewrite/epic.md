---
id: E-0027
title: Check FlowTime's idea on real recordings before the rewrite
status: active
---
## Goal

Show, before the new repository or any Rust exists, what happened in a real incident: its recording becomes FlowTime's tables, and one page shows how work flowed and where the time went, without any model. Then find out whether FlowTime's way of modelling explains what real systems did. A small Python program is checked against a made-up service whose every setting is known, and replays a recording of openshift-lab, set against a mark fixed beforehand. What the model misses is a finding that says where to look next.

## Context

- `rewrite/spec.md`, Stage A, is the plan this epic carries out. Step A3 holds the pass mark; the milestones cite it rather than restating it.
- `rewrite/input-tables.md` defines FlowTime's own tables, with real rows from a bank's call centre, an online shop with a fault caused on purpose, and openshift-lab.
- `rewrite/premise-check/service.py` computes services from the standard formulas, and `test_service.py` checks it.
- openshift-lab saves copies of what it already records (`rewrite/lab-data-request.md`). They arrive in `/workspaces/ProjectData/openshift-lab-dev/runs/`, which this repository's devcontainer mounts read-only. Two of them were made under the same load, one steady and one slow in bursts.

## Scope

- The incident: turn the online shop's recording into the input tables, and show it on one page.
- The call centre: translate the calls into the input tables, teach the program that people give up waiting, judge January, and record the result.
- The made-up service: imitate a service under a CPU limit, with arrivals, work and limit all chosen, and compute its wait correctly.
- The lab: show two recordings made under load on the page, then replay one whose load rises step by step, and record the verdict.

## Out of scope

- Fetching data from a source: FlowTime starts at saved files.
- The call centre's February: its recording doesn't say how many agents were on duty, so it can't settle whether FlowTime's model is right. It stays unopened.
- A model of the shop: the page shows what its recording says, and explaining an incident with a model is the rewrite's Stage C.
- Predicting a setup that was never run: the rewrite's step B6.

## Constraints

- Python 3.12, standard library only at run time, except `pyarrow` to read the shop's Parquet files; uv, Ruff, ty, pytest and Hypothesis for development, as the `python/astral` guidance pack says, and Playwright to test the page in a browser.
- Data used for judging is opened once, after the program and the mark are committed.
- No recording is committed to the repository.
- The code imports nothing from FlowTime's engine; it moves with `rewrite/` to the new repository.

## Success criteria

- [ ] One page shows the shop's incident from FlowTime's tables alone, and points at the place where the time is lost.
- [ ] `rewrite/spec.md` records what the call centre's January showed, with the errors behind it.
- [ ] The computed wait under a CPU limit matches the made-up service's, within the bounds of `rewrite/spec.md`, step A2.
- [ ] `rewrite/spec.md` records the lab's result against the mark, with its largest differences.

## Open questions

| Question | Blocking? | Resolution path |
|---|---|---|
| How to compute the wait under a CPU limit | yes, for the lab's replay | the made-up service's milestone |
| Whether FlowTime should take the number of arrivals as uncertain, although it is told it | yes, for the lab's replay | settled when M-0074 is rewritten |
| How long work waits before the first service starts on it | yes, for M-0074 | the tables don't hold that wait: a service's record starts when it starts on a request, and only a service that another one calls has its wait counted, by its caller. It isn't small: in the lab's capacity run, `loadtest-20261227T214958Z`, it is estimated at 1 to 1.5 ms per request up to 100 requests a second, 4 ms at 120 and 30 ms at 200. That estimate needs evenly spaced requests, and those of the pair come at random. So either M-0074 judges only the services that others call, or the lab also records when each request reaches the system; settled when M-0074 is rewritten |
| Whether the lab's pair, up to 80 requests a second, loads the services enough to test the formula | yes, for M-0074 | in the first recording the receiver's time per request rises by at most 0.3 ms from 10 to 80 a second, so a simple guess may do as well as a model; settled when M-0074 is rewritten. The second recording, `loadtest-20261227T210758Z`, stays unopened until then |

## Risks

| Risk | Impact | Mitigation |
|---|---|---|
| The made-up service leaves out something that matters in the real one | med | the lab's replay is the test that decides; its largest differences are listed with the verdict |
| The page shows no more than the tools people already have | high | it is the epic's first result, so this is seen before anything is built on it |
| The result on the model rests on one real system | med | the rewrite's later steps test it on incidents and on a setup never run |

## Milestones

- `M-0077` — Turn a real incident into FlowTime's tables · depends on: —
- `M-0078` — Show the incident on one page · depends on: `M-0077`
- `M-0075` — Replay a bank's phone calls and judge the result · depends on: —
- `M-0076` — Compute the wait under a CPU limit, checked on a made-up service · depends on: `M-0075`
- `M-0073` — Show the lab's recordings on the page · depends on: `M-0078`
- `M-0079` — Show where a recording's extra time went in one picture · depends on: `M-0073`
- `M-0080` — Explore a recording with the drawings of the experiment page · depends on: `M-0079`
- `M-0074` — Replay the lab's ramp and record the verdict; to be rewritten for the pair of recordings that the lab has made · depends on: `M-0073`, `M-0076`

## References

- `rewrite/spec.md`: Stage A; rules 7 and 8; decisions 12, 13, 14 and 16.
- `rewrite/input-tables.md` and `rewrite/lab-data-request.md`.
- `rewrite/telemetry-analysis/spec.md`: "First use: what happened", F2 and F7.
