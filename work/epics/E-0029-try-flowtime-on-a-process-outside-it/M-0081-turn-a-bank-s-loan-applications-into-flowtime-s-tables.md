---
id: M-0081
title: Turn a bank's loan applications into FlowTime's tables
status: draft
parent: E-0029
tdd: required
---
## Goal

Turn a bank's loan applications into FlowTime's input tables, so that work which people pass on can be shown and followed like any other recording.

## Closes

- (none)

## Context

- `rewrite/input-tables.md` already defines what this needs: `item`, visits that are still `open`, links whose sender doesn't wait, and the places table. The Python in `rewrite/premise-check/tables.py` lacks them.
- The tables have no way yet to say when a place was open.

## Acceptance criteria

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
