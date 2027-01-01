---
id: M-0082
title: Show the loan applications on both pages
status: draft
parent: E-0029
depends_on:
    - M-0081
tdd: required
---
## Goal

Show the loan applications on the two pages that every other recording has, the page with the drawings and the page with all the numbers, so that they point at where work waited.

## Closes

- (none)

## Context

- `page.py` makes the pages in `out/drawings/` from a file that lists the recordings, with a button for each.
- Its pages count a place's time by how long the sender waits for the answer. On a made-up clinic in which patients are passed on, they show 0 ms at a doctor with a long queue.
- It refuses work that goes back to an earlier step, or to the same step twice.

## Acceptance criteria

## Constraints

- The pages read FlowTime's tables only. Nothing in them names the bank or its steps.
- Each page is one HTML file, without a framework, a server or the internet.
- Every criterion about the pages is tested in a real browser, on made-up tables. What the real recording shows is recorded in this milestone's Validation.
- The words are standard terms, as on the existing pages.

## Design notes

- Whether time is counted by the sender's wait or per step follows from the links, which say whether the sender waits. Nobody chooses it per recording.

## Surfaces touched

- `rewrite/premise-check/`: `page.py`, `page.html`, `drawings.html`, `drawings.js`, `shared.js` and their tests; a new `README.md`.
- `rewrite/README.md`.

## Out of scope

- New drawings or layouts, sound, and following one application on the page.
- The speed that `rewrite/spec.md`, decision 18, asks for: that is for step B2's page.

## Dependencies

- `M-0081`, for the tables.

## References

- `rewrite/spec.md`: Stage A, step A4.
- `M-0078` and `M-0080`: how the two pages work.
