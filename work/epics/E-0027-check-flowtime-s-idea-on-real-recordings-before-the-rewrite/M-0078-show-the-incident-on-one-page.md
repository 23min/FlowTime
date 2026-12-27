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
      status: met
      tdd_phase: done
    - id: AC-2
      title: Moving through time changes every number and chart on the page
      status: met
      tdd_phase: done
    - id: AC-3
      title: The place where callers lose time stands out while the fault lasts
      status: met
      tdd_phase: done
    - id: AC-4
      title: Unknown values look unknown, not like zero
      status: met
      tdd_phase: done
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

No user-visible change: the page is part of the program for planning the rewrite, and FlowTime itself is untouched.

## Decisions made during implementation

- (none)

## Validation

- 2026-12-27, in this devcontainer: `uv run shop.py data/re2ob_productcatalogservice_delay_1 TABLES_FOLDER`, then `uv run page.py TABLES_FOLDER PAGE_FILE`, and the page opened in Chromium. Expected: the product catalogue and the arrows into it stand out in every slice of the fault, and nothing does before it. Observed: so in all 72 slices of the fault and in none of the 72 before it.
- An independent calculation from the two files gives the numbers the page shows, in all 144 slices, and those for made-up tables with blanks, missing columns and empty slices.
- `uv run pytest`: 172 passed, with the recordings and a browser present. `uv run ruff check .`, `uv run ruff format --check .` and `uv run ty check`: clean.
- Bugs planted one at a time in a copy of `page.py`, `page.html` and `tables.py`: the tests catch all but one, which changes the order in which arrows reach a box.
- Looked at in light and dark, at the width of a desktop and of a phone.

## Deferrals

- (none)

## Reviewer notes

- The rule for what stands out is a choice, tried on this incident and on a made-up clinic: more than half of all the time spent in a slice is lost on the way to a place, beyond what was usual there at first. It says nothing about a place whose own work slows down, or whose loss is unknown.
- That rule goes wrong where work often finishes in a later slice than its calls, or makes several calls at once.
- Where a place that others ask also takes in work of its own, such as a pharmacy with referrals and walk-ins, the page is wrong: its averages mix the two, it can stand out without cause, and the work it takes in itself is missing from the whole. The tables show it, because more arrives at the place than it is asked for. In the incident no place does this.
- Tables with a row for each `kind` of work are read as if every row were a slice of its own. No translator writes `kind`.
- Places that ask each other in a circle, or themselves, can't be drawn: `layout` raises `graphlib.CycleError`.
- A name too long for its box runs over it, and the counts run together where very many places ask the same one.
- Declined: telling an arrow with no calls from one with an unknown number by more than its label, working out the map's size in Python instead of in the page, writing everything from one second up in seconds (in one unit, 1,147 ms and 203 ms are easier to compare), writing slices of a day in days instead of minutes, and saying in the sentence at the top how many calls one piece of work makes, which the map shows.
- Left alone, because no recording in use shows it: `shop.py` adds up calls made at the same time, which would make a place's own work too small, and `tables.py` reads a time without a zone in the computer's own.
- What this obliges later changes to do, until B2 replaces the page: keep Playwright and its browser installed, or the page's tests are skipped; change `page.py` and `page.html` together, since only the tests hold them to each other. Whoever closes a milestone of E-0027 checks that nothing was skipped. CI runs none of `premise-check`.
- The last independent review of the whole change asked for changes. Each defect it found is fixed with a test, or named above as a limit; no reviewer has read those last fixes.
