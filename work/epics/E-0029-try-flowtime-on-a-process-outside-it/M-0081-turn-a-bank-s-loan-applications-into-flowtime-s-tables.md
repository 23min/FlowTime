---
id: M-0081
title: Turn a bank's loan applications into FlowTime's tables
status: draft
parent: E-0029
tdd: required
acs:
    - id: AC-1
      title: The bank's file becomes the tables, and gaps stay empty
      status: open
    - id: AC-2
      title: One application can be followed from start to finish
      status: open
    - id: AC-3
      title: Closed hours are kept apart from waiting
      status: open
---
## Goal

Turn a bank's loan applications into FlowTime's input tables, so that work which people pass on can be shown and followed like any other recording.

## Closes

- (none)

## Context

- `rewrite/input-tables.md` already defines what this needs: `item`, visits that are still `open`, links whose sender doesn't wait, and the places table. The Python in `rewrite/premise-check/tables.py` lacks them.
- The tables have no way yet to say when a place was open.

## Acceptance criteria

### AC-1 — The bank's file becomes the tables, and gaps stay empty

The translator reads the bank's file and writes slices, links, visits and places. **Pass criterion**: made-up records with known times give exactly the expected rows, and on the real file the number of applications, and of visits at each step, equals a count taken directly from the file. What the file doesn't say is empty, never 0 and never guessed. **Edge cases**: a record that names no person; work that ends without a recorded start; work that is still open when the recording ends. Records that can't be used are counted and reported. **Code references**: a new translator in `rewrite/premise-check/` with its tests; `tables.py`.

### AC-2 — One application can be followed from start to finish

A command prints one application's way through the steps, in order, with how long it waited and how long it was worked on at each. **Pass criterion**: for made-up applications the printed steps and times are the expected ones; for real ones they equal the file's own records. **Edge cases**: an application that returns to a step, also twice in a row; one that isn't finished; an application that doesn't exist, which is refused. **Code references**: the translator and its tests; `tables.py`.

### AC-3 — Closed hours are kept apart from waiting

Nights, weekends and other times when nobody works are not counted as waiting for a person who is at work. The two are kept apart, and can be added up to the whole time. Opening hours that the source doesn't state are derived from when people worked, and the recording says that they are derived. **Pass criterion**: made-up work that arrives in the evening and is taken the next morning has only the open time as waiting, and both parts add up to the time between. **Edge cases**: work done outside the usual hours; a day on which nobody works; a place without known opening hours, whose two parts are unknown. **Code references**: `tables.py`; `rewrite/input-tables.md`, which says how a source states it.

## Constraints

- One translator, which alone knows the bank's names. Everything after it reads the tables only.
- The tables of the recordings that exist stay as they are.
- The tests use made-up records. What was run on the real file is recorded in this milestone's Validation.

## Design notes

- `rewrite/spec.md`, step A4, settles three things for this source and for later ones: opening hours, waiting for the customer, and coming back to a step. This milestone writes the first and the last into `rewrite/input-tables.md`, with how the tables hold them.
- An application that returns to a step makes a new visit there, with the same `item`.

## Surfaces touched

- `rewrite/premise-check/`: a new translator with its tests, and `tables.py`.
- `rewrite/input-tables.md`.

## Out of scope

- The pages.
- Saying how many people were available: the recording doesn't.

## Dependencies

- The data: BPI Challenge 2012, whose use the maintainer has approved.

## References

- `rewrite/spec.md`: Stage A, step A4.
- BPI Challenge 2012: https://doi.org/10.4121/uuid:3926db30-f712-4394-aebc-75976070e91f
