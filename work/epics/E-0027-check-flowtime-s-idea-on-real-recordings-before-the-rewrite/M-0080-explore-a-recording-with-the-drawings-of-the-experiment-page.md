---
id: M-0080
title: Explore a recording with the drawings of the experiment page
status: draft
parent: E-0027
depends_on:
    - M-0079
tdd: required
---
## Goal

Give every recording a second page with five drawings of the experiment page: Flow, Circle, Quiet circle, Unrolled and Waterfall. They show who asks whom and where the extra time went by, over the whole recording. The first page stays the simple base. No model is involved.

## Closes

- (none)

## Context

- The experiment page, `rewrite/pages/playable/` on `main`, draws an invented system from a toy engine. Its drawings need only who asks whom and a row of numbers per place, which FlowTime's tables have.
- In a trial on 28 December 2026 its unchanged drawing code drew the shop's incident and the lab's slow recording. These five drawings were readable. The percentages, the lines of waiting work and the sentences were wrong, because they mean what the toy engine means, and places whose time is unknown looked calm.
- `M-0079` gives the page how much longer than usual each place took, slice by slice.
- No success criterion of `E-0027` asks for this page. It answers the epic's risk that the page shows no more than the tools people already have.

## Acceptance criteria

## Constraints

- The page reads FlowTime's tables only, through the code that feeds the base page. Nothing works out a part, a usual time or a mark a second time, and nothing names the source.
- One HTML file per recording, without a framework, a server or the internet.
- Colour is never the only sign: the numbers of the chosen slice can be read as well.
- The base page stays one SVG page and gains only the link.

## Design notes

- The colour is the extra time at a place, on `M-0079`'s scale. In the experiment it is how busy a service is, which `M-0079`'s design notes rule out for recordings.
- In Quiet circle a place opens up while the base page marks it, and is a thin line otherwise. The experiment opens it above 80% busy, which is a guess.
- The page draws on a canvas, because the experiment's drawings are canvas code.
- The experiment's `layouts.js`, which only works out where things go, is used as it is. The drawing code is adapted, because it draws the toy engine's terms.

## Surfaces touched

- `rewrite/premise-check/`: `page.py`, `page.html` for the link, and new files for the second page and its tests.
- `rewrite/README.md`.

## Out of scope

- Dials, what-ifs and the score. They need FlowTime's model, which `M-0076` and `M-0074` test.
- Sound, and the layouts Patch, Matrix, Tracks and Reef.
- Comb, which draws a tooth per server: the shop's recording doesn't say how many servers there were.
- Two recordings side by side on one page.
- Changes to the experiment page.

## Dependencies

- `M-0079`, for the extra time per place and slice, and because both change `page.py`.
- The experiment's files, which come to the epic's branch with a merge of `main`.

## References

- `rewrite/pages/playable/README.md`: the experiment page and what it showed.
- `rewrite/spec.md`: Stage A, step A1; step B2, which grows the base page.
- `rewrite/input-tables.md`: the tables.

---

## Release note

## Decisions made during implementation

- (none)

## Validation

## Deferrals

- (none)

## Reviewer notes

- (none)
