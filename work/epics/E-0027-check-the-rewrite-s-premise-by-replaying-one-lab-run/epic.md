---
id: E-0027
title: Check the rewrite's premise by replaying one lab run
status: proposed
---
## Goal

Find out, before the new repository or any Rust exists, whether a flow model explains a real run of openshift-lab: replay one ramp the lab ran with the premise check's Python program, and record a verdict against criteria fixed before the replay runs. A pass starts the rewrite's Stage B; a miss stops the plan for a rethink.

## Context

- `rewrite/spec.md`, section "Stage A: the premise check", is the plan this epic carries out. Its step A3 defines the reader, the replay and the criteria; this epic's milestones cite those definitions rather than restating them.
- Step A2 exists: `rewrite/premise-check/service.py` computes services step by step from the standard formulas, and `test_service.py` checks it against closed forms, laws and the spec's numbers.
- `rewrite/lab-data-request.md`, version 2, says what a run's folder holds: the run record, raw Prometheus answers, a sample of spans from Elasticsearch, and a manifest naming each file's format.
- openshift-lab writes the export program in its own planning, openshift-lab's `E-0009`. Each run's folder lands in `/workspaces/ProjectData/openshift-lab-dev/runs/<run-id>/`, which this repository's devcontainer mounts read-only. openshift-lab's `M-0049` records FlowTime's report on reading the first real folder.

## Scope

- A reader in `rewrite/premise-check/` that turns a run's folder into the replay's per-step inputs and reruns the request's folder-based checks.
- The replay of the lab's first ramp with step A2's program, the residuals per service and step, and the verdict against step A3's criteria, recorded in `rewrite/spec.md`.

## Out of scope

- Readers for other sources, such as Application Insights: the rewrite's step B1, in the new repository.
- Deriving service times or CPU per request from configuration: the rewrite's step B4.
- Predicting a setup the lab has not run: the rewrite's step B6.
- The lab's export program, which openshift-lab builds.
- Every span of a run; the request asks for a sample.

## Constraints

- Python 3.12, standard library only at run time; uv, Ruff, ty, pytest and Hypothesis for development, as the `python/astral` guidance pack says.
- Tests read fixture folders under `rewrite/premise-check/` and never the network; only the last criterion of each milestone reads the lab's real folder.
- The criteria are the ones `rewrite/spec.md` states for step A3, settled before the lab's first folder is read, since the reader's report shows the lab's latencies.
- The code imports nothing from FlowTime's engine; it moves with `rewrite/` to the new repository.

## Success criteria

- [ ] FlowTime's reader has read the lab's first ramp folder, and its report is what openshift-lab's `M-0049` records.
- [ ] `rewrite/spec.md` records the replay's verdict against step A3's criteria, with the residuals behind it, and says whether Stage B starts.

## Open questions

| Question | Blocking? | Resolution path |
|---|---|---|
| Which knee bounds "every judged step below the knee": the lab's or the replay's? | yes, before the lab's first folder is read | a decision, then an edit to step A3 in `rewrite/spec.md` |
| What the knee criterion says when the lab's ramp or the replay never doubles its lowest step's latency | yes, before the lab's first folder is read | a decision, then an edit to step A3 in `rewrite/spec.md` |
| The span document's field layout in Elasticsearch | yes, for the spread of own time | openshift-lab reads it at the start of its `M-0048` |
| Whether Micrometer's `process.cpu.time` reads correctly in the services' native images | yes, for CPU per request | openshift-lab's check before it writes the exporter; a miss returns the CPU source to a decision |

## Risks

| Risk | Impact | Mitigation |
|---|---|---|
| Fixture folders built from documentation differ from what the lab's sources really return | med | the reader's parsers are fitted to the first real folder under the first milestone's last criterion |
| The lab's first folder arrives late | low | both milestones build and test on fixture folders until it does |

## Milestones

- `M-0073` — Read a lab run's folder into the replay's inputs, with the request's checks · depends on: —
- `M-0074` — Replay the lab's ramp and record the premise check's verdict · depends on: `M-0073`

## References

- `rewrite/spec.md`: Stage A; rules 7 and 8; decisions 12, 13, 14 and 16.
- `rewrite/lab-data-request.md`, version 2.
- `rewrite/premise-check/service.py` and `test_service.py`.
- openshift-lab: `docs/metrics.md` for scrape intervals; `loadtest/post.js` for the run record.
