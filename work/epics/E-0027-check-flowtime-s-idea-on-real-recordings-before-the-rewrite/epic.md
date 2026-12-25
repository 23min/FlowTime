---
id: E-0027
title: Check FlowTime's idea on real recordings before the rewrite
status: active
---
## Goal

Find out, before the new repository or any Rust exists, whether FlowTime's way of modelling explains what real systems did. A small Python program replays real recordings, and each result is judged against a mark fixed beforehand. If both replays pass, the rewrite's Stage B starts; a miss stops the plan for a rethink.

## Context

- `rewrite/spec.md`, section "Stage A: the premise check", is the plan this epic carries out. Step A3 holds the pass mark; the milestones cite it rather than restating it.
- `rewrite/input-tables.md` defines FlowTime's own tables, with real rows from a bank's call centre, an online shop with a fault caused on purpose, and openshift-lab.
- `rewrite/premise-check/service.py` computes services from the standard formulas, and `test_service.py` checks it.
- openshift-lab saves copies of what it already records (`rewrite/lab-data-request.md`). They arrive in `/workspaces/ProjectData/openshift-lab-dev/runs/`, which this repository's devcontainer mounts read-only. The first one was recorded while the lab was idle.

## Scope

- The call centre: translate the calls into the input tables, teach the program that people give up waiting, replay a month nobody has opened, and record the verdict.
- The lab: translate a recording made under load, compute the wait under a CPU limit correctly, replay a second recording, and record the verdict.

## Out of scope

- Fetching data from a source: FlowTime starts at saved files.
- Explaining the online shop's fault: it served to shape the tables, and incidents are the rewrite's Stage C.
- Predicting a setup that was never run: the rewrite's step B6.

## Constraints

- Python 3.12, standard library only at run time; uv, Ruff, ty, pytest and Hypothesis for development, as the `python/astral` guidance pack says.
- Data used for judging is opened once, after the program and the mark are committed.
- No recording is committed to the repository.
- The code imports nothing from FlowTime's engine; it moves with `rewrite/` to the new repository.

## Success criteria

- [ ] `rewrite/spec.md` records the call centre's verdict, with the errors behind it.
- [ ] `rewrite/spec.md` records the lab's verdict, with the errors behind it, and says whether Stage B starts.

## Open questions

| Question | Blocking? | Resolution path |
|---|---|---|
| How to compute the wait under a CPU limit, and what to do with slices in which the CPU is fully used | yes, for the lab's replay | a decision before the lab's milestones continue |
| When the lab records a run under load, with traces | yes, for the lab's milestones | openshift-lab |

## Risks

| Risk | Impact | Mitigation |
|---|---|---|
| The number of agents on duty is worked out from who was answering, so quiet agents are missed | med | tuned on January; the largest differences are listed with the verdict |
| February differs from January in a way neither FlowTime nor the simple guess can know | low | the guess has the same disadvantage; ten more months are available |

## Milestones

- `M-0075` — Replay a bank's phone calls and judge the result · depends on: —
- `M-0073` — Read the lab's recordings; started, and waiting for one made under load · depends on: —
- `M-0074` — Replay the lab's ramp and record the verdict · depends on: `M-0073`

## References

- `rewrite/spec.md`: Stage A; rules 7 and 8; decisions 12, 13, 14 and 16.
- `rewrite/input-tables.md` and `rewrite/lab-data-request.md`.
