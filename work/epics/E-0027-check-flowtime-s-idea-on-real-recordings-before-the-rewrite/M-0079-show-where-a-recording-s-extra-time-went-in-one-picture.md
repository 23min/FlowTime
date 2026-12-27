---
id: M-0079
title: Show where a recording's extra time went in one picture
status: draft
parent: E-0027
depends_on:
    - M-0073
tdd: required
---
## Goal

Show a whole recording in one picture on the page: a row for each place, a cell for each slice, and a colour that says how much of the extra time that place caused. Someone who opens the page sees where and when it went wrong before touching the slider. No model is involved.

## Closes

- (none)

## Context

- The page shows one slice at a time. Its small charts cover the whole recording, but each has its own height and shows how long callers wait, so a place that only waits for a slow one looks slow too.
- `M-0073` gives the page each place's part of the time and what is usual. This picture draws those two over the whole recording and adds no measure of its own.
- No success criterion of `E-0027` asks for this picture. It answers the epic's risk that the page shows no more than the tools people already have.

## Acceptance criteria

## Constraints

- The page reads FlowTime's tables only, and nothing in it names the source.
- One HTML file, drawn as SVG, without a framework or a server.
- The place's part, the usual and the marks come from `M-0073`'s code; nothing works them out a second time.
- Colour is never the only sign: the numbers of the chosen slice stand beside the rows, and `M-0073`'s marks stay.

## Design notes

- The colour is the time a place adds: its part of the time per finished piece of work, less its usual part, divided by the usual time from start to finish. It is calm at nothing or less, and strongest from three times that usual time. All rows share this scale.
- A place compared with its own usual part would mislead: in the shop's incident a payment that goes from 0.2 to 0.4 ms would look as bad as a real delay.
- CPU use would mislead as well: at the higher load the receiver is above 90% of its limit in the lab's slow recording and in its steady one.
- The rows stand in the order of the map, callers first.
- A recording is over, so the picture shows all of it, before and after the chosen slice alike.

## Surfaces touched

- `rewrite/premise-check/page.py`, `page.html` and `test_page.py`.

## Out of scope

- Two recordings side by side on one page.
- The other drawings of the experiment page, its what-ifs and its sound.
- Removing the small charts in the table.

## Dependencies

- `M-0073`, for each place's part of the time, the usual, and the second recording it can come from.

## References

- `rewrite/spec.md`: Stage A, step A1; step B2, which grows this page.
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
