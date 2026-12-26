---
id: E-0027
title: Check FlowTime's idea on real recordings before the rewrite
status: active
---
## Goal

Find out, before the new repository or any Rust exists, whether FlowTime's way of modelling explains what real systems did. A small Python program is checked against a made-up service whose every setting is known, and then replays a recording of openshift-lab, judged against a mark fixed beforehand. If the lab's replay passes, the rewrite's Stage B starts; a miss stops the plan for a rethink.

## Context

- `rewrite/spec.md`, section "Stage A: the premise check", is the plan this epic carries out. Step A3 holds the pass mark; the milestones cite it rather than restating it.
- `rewrite/input-tables.md` defines FlowTime's own tables, with real rows from a bank's call centre, an online shop with a fault caused on purpose, and openshift-lab.
- `rewrite/premise-check/service.py` computes services from the standard formulas, and `test_service.py` checks it.
- openshift-lab saves copies of what it already records (`rewrite/lab-data-request.md`). They arrive in `/workspaces/ProjectData/openshift-lab-dev/runs/`, which this repository's devcontainer mounts read-only. The first one was recorded while the lab was idle.

## Scope

- The call centre: translate the calls into the input tables, teach the program that people give up waiting, judge January, and record the result.
- The made-up service: imitate a service under a CPU limit, with arrivals, work and limit all chosen, and compute its wait correctly.
- The lab: translate a recording made under load, replay a second recording, and record the verdict.

## Out of scope

- Fetching data from a source: FlowTime starts at saved files.
- The call centre's February: its recording doesn't say how many agents were on duty, so it can't settle whether FlowTime's model is right. It stays unopened.
- Explaining the online shop's fault: it served to shape the tables, and incidents are the rewrite's Stage C.
- Predicting a setup that was never run: the rewrite's step B6.

## Constraints

- Python 3.12, standard library only at run time; uv, Ruff, ty, pytest and Hypothesis for development, as the `python/astral` guidance pack says.
- Data used for judging is opened once, after the program and the mark are committed.
- No recording is committed to the repository.
- The code imports nothing from FlowTime's engine; it moves with `rewrite/` to the new repository.

## Success criteria

- [ ] `rewrite/spec.md` records what the call centre's January showed, with the errors behind it.
- [ ] The computed wait under a CPU limit matches the made-up service's, within the bounds of `rewrite/spec.md`, step A2.
- [ ] `rewrite/spec.md` records the lab's verdict, with the errors behind it, and says whether Stage B starts.

## Open questions

| Question | Blocking? | Resolution path |
|---|---|---|
| How to compute the wait under a CPU limit | yes, for the lab's replay | the made-up service's milestone |
| Whether FlowTime should take the number of arrivals as uncertain, although it is told it | yes, for the lab's replay | settled when M-0074 is rewritten |
| When the lab records a run under load, with traces | yes, for the lab's milestones | openshift-lab |

## Risks

| Risk | Impact | Mitigation |
|---|---|---|
| The made-up service leaves out something that matters in the real one | med | the lab's replay is the test that decides; its largest differences are listed with the verdict |
| The decision rests on one real system | med | the rewrite's later steps test it on incidents and on a setup never run |

## Milestones

- `M-0075` — Replay a bank's phone calls and judge the result · depends on: —
- `M-0076` — Compute the wait under a CPU limit, checked on a made-up service · depends on: `M-0075`
- `M-0073` — Read the lab's recordings; waiting for one made under load, and rewritten when it arrives · depends on: —
- `M-0074` — Replay the lab's ramp and record the verdict; rewritten with it · depends on: `M-0073`, `M-0076`

## References

- `rewrite/spec.md`: Stage A; rules 7 and 8; decisions 12, 13, 14 and 16.
- `rewrite/input-tables.md` and `rewrite/lab-data-request.md`.
