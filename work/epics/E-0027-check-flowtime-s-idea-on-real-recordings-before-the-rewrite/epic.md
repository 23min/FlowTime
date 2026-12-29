---
id: E-0027
title: Check FlowTime's idea on real recordings before the rewrite
status: active
---
## Goal

Show, before the new repository or any Rust exists, what happened in a real incident: its recording becomes FlowTime's tables, and one page shows how work flowed and where the time went, without any model. Whether FlowTime's formulas explain what a real system did is `E-0028`'s question.

## Context

- `rewrite/spec.md`, Stage A, step A1, is the plan this epic carries out, together with step A3's first try, on a bank's phone calls.
- `rewrite/input-tables.md` defines FlowTime's own tables, with real rows from a bank's call centre, an online shop with a fault caused on purpose, and openshift-lab.
- `rewrite/premise-check/service.py` computes services from the standard formulas, and `test_service.py` checks it.
- openshift-lab saves copies of what it already records (`rewrite/lab-data-request.md`). They arrive in `/workspaces/ProjectData/openshift-lab-dev/runs/`, which this repository's devcontainer mounts read-only. Two of them were made under the same load, one steady and one slow in bursts.

## Scope

- The incident: turn the online shop's recording into the input tables, and show it on one page.
- The call centre: translate the calls into the input tables, teach the program that people give up waiting, judge January, and record the result.
- The lab: show its recordings made under load on the page.

## Out of scope

- Fetching data from a source: FlowTime starts at saved files.
- The call centre's February: its recording doesn't say how many agents were on duty, so it can't settle whether FlowTime's model is right. It stays unopened.
- A model of the shop: the page shows what its recording says, and explaining an incident with a model is the rewrite's Stage C.
- Testing FlowTime's formulas, on a made-up service and on the lab: `E-0028`.
- Predicting a setup that was never run: the rewrite's step B6.

## Constraints

- Python 3.12, standard library only at run time, except `pyarrow` to read the shop's Parquet files; uv, Ruff, ty, pytest and Hypothesis for development, as the `python/astral` guidance pack says, and Playwright to test the page in a browser.
- Data used for judging is opened once, after the program and the mark are committed.
- The lab's recording `loadtest-20261227T210758Z` stays unopened: it is kept for `E-0028`'s verdict.
- No recording is committed to the repository.
- The code imports nothing from FlowTime's engine; it moves with `rewrite/` to the new repository.

## Success criteria

- [ ] One page shows the shop's incident from FlowTime's tables alone, and points at the place where the time is lost.
- [ ] `rewrite/spec.md` records what the call centre's January showed, with the errors behind it.

## Open questions

None.

## Risks

| Risk | Impact | Mitigation |
|---|---|---|
| The page shows no more than the tools people already have | high | it is the epic's first result, so this is seen before anything is built on it |

## Milestones

- `M-0077` — Turn a real incident into FlowTime's tables · depends on: —
- `M-0078` — Show the incident on one page · depends on: `M-0077`
- `M-0075` — Replay a bank's phone calls and judge the result · depends on: —
- `M-0073` — Show the lab's recordings on the page · depends on: `M-0078`
- `M-0079` — Show where a recording's extra time went in one picture · depends on: `M-0073`
- `M-0080` — Explore a recording with the drawings of the experiment page · depends on: `M-0079`

## References

- `rewrite/spec.md`: Stage A; rules 7 and 8; decisions 12, 13, 14 and 16.
- `rewrite/input-tables.md` and `rewrite/lab-data-request.md`.
- `rewrite/telemetry-analysis/spec.md`: "First use: what happened", F2 and F7.
