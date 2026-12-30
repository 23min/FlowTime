# Epic wrap — E-0027

**Date:** 2026-12-30
**Closed by:** human/peter
**Integration target:** main
**Epic branch:** epic/E-0027-check-flowtime-s-idea-on-real-recordings-before-the-rewrite

## Milestones delivered

- M-0075 — Replay a bank's phone calls and judge the result (merged c71529a1)
- M-0077 — Turn a real incident into FlowTime's tables (merged fc992c7d)
- M-0078 — Show the incident on one page (merged a9581922)
- M-0073 — Show the lab's recordings on the page (merged c1db98f9)
- M-0079 — Show where a recording's extra time went in one picture (merged c676fde5)
- M-0080 — Explore a recording with the drawings of the experiment page (merged f2e7a302)

## Changelog entry

### Changed — E-0027: No change to FlowTime itself

This work adds programs and pages for planning FlowTime's next version, all under `rewrite/`. FlowTime's own code, API and screens stay as they are.

## Summary

The epic shows what happened in a real recording by following the work that flowed, without any model. `page.py` makes two pages from a recording's tables, a base page with the map, the numbers and a picture of the extra time, and a page with six drawings to explore the same recording. In the online shop's incident they point at the delayed product catalogue in every slice of the fault. In the lab's slow recording they point mostly at the receiver and storage. The epic's one risk was that the page shows no more than the tools people already have. In the incident it shows more: a plain chart of average times points at three services that only wait, and not at the catalogue (`M-0079`, Validation).

The epic gives no verdict on FlowTime's formulas. On a bank's phone calls the computed waits missed the mark. The share of callers who give up met it, but only with about half of the settings tried. The number of agents on duty isn't in the recording and had to be estimated, so the miss can't be traced to the formulas or to that estimate.

The epic began as a test of the formulas on one lab run. Showing an incident then came first, because it needs no model and is useful by itself (`rewrite/spec.md`, decision 16), and the formula test moved to `E-0028` with `M-0074` and `M-0076`.

## ADRs ratified

None.

## Decisions captured

None as separate records. The rewrite keeps its decisions in `rewrite/spec.md`, which moves to the new repository: decision 16 on what comes first, step A3 on the pass mark and on the phone calls.

## Follow-ups carried forward

No gaps. What the pages can't do yet is in the reviewer notes of `M-0078`, `M-0073`, `M-0079` and `M-0080`, and what the next page has to settle is under "Open decisions" in `rewrite/spec.md`.

## Doc findings

Checked: the Markdown files that the epic changed, for links, file names, function names, ids, headings and to-do marks. One finding, older than the epic: `rewrite/README.md` has two headings called "Pages". No link points at either.

## Handoff

- Both pages are made from FlowTime's tables alone, whatever the source. `rewrite/README.md` says how. They can't draw services that call each other in a circle, and the reviewer notes of `M-0078` and `M-0073` name the kinds of recordings they get wrong.
- Step B2 of the rewrite replaces them. Whether it takes over the six drawings isn't decided. Until then, the reviewer notes of `M-0073`, `M-0078`, `M-0079` and `M-0080` say what a change to the pages has to respect.
- Still to be tried: whether the page helps a reader who doesn't know the shop (`rewrite/spec.md`, the table of claims).
- In each of those four milestones, no reviewer has read the fixes made after the last review.
- CI runs nothing under `rewrite/premise-check/`. Whoever changes it runs its tests, with a browser installed and the recordings in `data/`; without them, tests are skipped.
- Two recordings stay unopened: the lab's `loadtest-20261227T210758Z`, for `M-0074`'s verdict, and the bank's February calls, whose replay, `M-0075/AC-5`, was cancelled.
- Left out on purpose: what `M-0080` lists under "Out of scope", such as sound.
