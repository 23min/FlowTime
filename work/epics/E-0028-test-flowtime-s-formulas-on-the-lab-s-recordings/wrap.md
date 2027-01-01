# Epic wrap — E-0028

**Date:** 2027-01-01
**Closed by:** human/peter
**Integration target:** main
**Epic branch:** epic/E-0028-test-flowtime-s-formulas-on-the-lab-s-recordings

## Milestones delivered

- M-0076 — Compute the wait under a CPU limit, checked on a made-up service (merged 6e7cc8f4)
- M-0074 — Replay the lab's ramp and record the premise check's verdict (merged 18fdfa01)

## Changelog entry

### Changed — E-0028: No change to FlowTime itself

This work adds programs for planning FlowTime's next version, all under `rewrite/`. FlowTime's own code, API and screens stay as they are.

## Summary

The epic asked whether FlowTime's formulas can say how long requests wait at a service with a CPU limit. The answer is: partly.

- **Against a made-up service,** whose right answer is known, the formula is close enough in 91% of the cases, where 95% was asked for. Many of those cases hardly wait at all. Where the wait is over 1 ms, it is close enough in 45 of 60. In the others the calculated wait is too short, all at a limit of 0.2 cores.
- **Against the lab,** on a recording that was opened only after the program and the pass mark were committed, it passes at the receiver and misses at storage. Up to 60 requests a second there is hardly any wait to calculate. Above that, where the waits arise, it is mostly too short. A simulation of the limit, told no more than the formula, also passes at the receiver and misses at storage.

So the next version uses the formula and shows how far off it can be, and predictions that rest on this wait are held back (`rewrite/spec.md`, steps A3 and B6). Nothing else in the plan depends on it. The engine's core also stays free of Linux: a CPU limit is one kind of allowance, and an allowance is an optional part of a service (`rewrite/spec.md`, rule 7).

## ADRs ratified

None.

## Decisions captured

None as separate records. The rewrite keeps its decisions in `rewrite/spec.md`, which moves to the new repository: decision 14 and rule 7 on what describes a service, rule 9 on opening a calculated number, and step A3 on the pass mark and what the result means. `M-0074` records why work that differs between requests counts as chance in the mark.

## Follow-ups carried forward

No gaps. Two things about the lab are not explained: why storage needed 7% more CPU per request in the second recording than in the first, and what caused the short bursts in which the receiver and storage were slow together. Step B4 of the rewrite replays recordings with what was measured in them, and is where both come up again.

One thing has to be settled before step B6: a service can need less CPU per request the busier it is. In the lab's capacity run the receiver's falls from 1.85 ms at 80 requests a second to 0.96 ms at 200, so its real limit lies higher than its work at low load says.

## Doc findings

Clean. Checked: the Markdown files that the epic changed, for links, file names, headings and to-do marks.

## Handoff

- `rewrite/premise-check/service.py` has the formula: `run_limited`. Its `replay_step` still treats a CPU limit as one slow server. `made_up.py` has the simulation of Linux's rules, and `ramp.py` the comparison with the lab. Step B3 starts from `service.py`. `rewrite/README.md` says how to run them.
- Both of the lab's recordings of this load have been used, so neither can serve as an unopened test again. `loadtest-20261227T210758Z` is still unopened, and has no record of when requests arrived.
- The lab's pods have a limit of their own beside the container's. The calculation knows only one (`M-0074`, Design notes).
- CI runs nothing under `rewrite/premise-check/`. Whoever changes it runs its tests.
