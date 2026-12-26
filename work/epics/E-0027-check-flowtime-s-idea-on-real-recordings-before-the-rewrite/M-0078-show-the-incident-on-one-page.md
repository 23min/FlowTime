---
id: M-0078
title: Show the incident on one page
status: in_progress
parent: E-0027
depends_on:
    - M-0077
tdd: required
acs:
    - id: AC-1
      title: The page draws the places and the work between them from the tables alone
      status: open
      tdd_phase: green
    - id: AC-2
      title: Moving through time changes every number and chart on the page
      status: open
      tdd_phase: green
    - id: AC-3
      title: The place where callers lose time stands out while the fault lasts
      status: open
      tdd_phase: green
    - id: AC-4
      title: Unknown values look unknown, not like zero
      status: open
      tdd_phase: green
---
## Goal

Show the incident on one page that someone who doesn't know the shop can read: the shop's services, the work that flows between them, and where the time goes when the fault hits. No model is involved.

## Closes

- (none)

## Context

- `M-0077` writes the incident's slices and links.
- `rewrite/spec.md`, step B2, describes the same page for the new repository; this one is its first version.

## Acceptance criteria

### AC-1 — The page draws the places and the work between them from the tables alone

Opening the file shows every place, and an arrow for every link with the work that flows along it. **Pass criterion**: a browser test opens the page built from the incident's tables and finds every place and link in them; built from another set of tables with other names, it shows those. **Edge cases**: a place without records of its own appears because others call it. **Code references**: the page and its browser test, under `rewrite/`.

### AC-2 — Moving through time changes every number and chart on the page

A slider picks the slice, and the drawing, the numbers and a mark on each chart follow it. **Pass criterion**: a browser test moves the slider from before the fault to after it, and the values shown are those of the tables' rows. **Edge cases**: the first and the last slice. **Code references**: the page and its browser test, under `rewrite/`.

### AC-3 — The place where callers lose time stands out while the fault lasts

For each place the page shows the time callers wait and the time the work spends there, and marks where the difference grows. **Pass criterion**: in a slice during the fault, a browser test finds the mark on the product catalogue's links and nowhere else; in a slice before it, on none. **Edge cases**: a place whose own time grows only because of the places it calls is not marked. **Code references**: the page and its browser test, under `rewrite/`.

### AC-4 — Unknown values look unknown, not like zero

An empty cell in the tables is shown as unknown. **Pass criterion**: a browser test finds the cart's own time shown as unknown, and a value of 0 shown as 0. **Edge cases**: a whole column that is unknown, or missing from the file; `load` then gives `None` where the types promise a number, so the type checker doesn't warn about it. **Code references**: the page and its browser test, under `rewrite/`.

## Constraints

- The page reads FlowTime's tables only, and nothing in it names this shop.
- One HTML file, drawn as SVG, without a framework or a server.

## Design notes

- Places are laid out from the links: whoever calls stands left of whom it calls.

## Out of scope

- Several recordings side by side, and any computed series: the model comes later.

## Dependencies

- `M-0077`, for the tables.

## References

- `rewrite/spec.md`, steps A1 and B2; `rewrite/telemetry-analysis/spec.md`, F2.

---

## Release note

## Decisions made during implementation

- (none)

## Validation

## Deferrals

- (none)

## Reviewer notes

- (none)
