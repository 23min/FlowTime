---
id: M-0082
title: Show the loan applications on both pages
status: draft
parent: E-0029
depends_on:
    - M-0081
tdd: required
acs:
    - id: AC-1
      title: The loan applications have a button and both pages
      status: open
    - id: AC-2
      title: Work that goes back to an earlier step is drawn
      status: open
    - id: AC-3
      title: Both pages point at the step where work waited most
      status: open
    - id: AC-4
      title: The words fit work that is passed on
      status: open
    - id: AC-5
      title: The other recordings look the same as before
      status: open
    - id: AC-6
      title: A short README says how the pages are made
      status: open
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

### AC-1 — The loan applications have a button and both pages

The loan applications are one more line in the file that lists the recordings. They get a button beside the others, and both pages. **Pass criterion**: a browser test makes the pages of a made-up process of work that is passed on together with another recording, opens the process with its button, goes through all the drawings and to the page with the numbers and back, and finds no error. **Edge cases**: a recording of several months, whose dates can be read; slices in which nobody works. **Code references**: `page.py`; `test_page.py` and `test_drawings.py`.

### AC-2 — Work that goes back to an earlier step is drawn

A process in which work returns to a step it has been through is drawn, on the page with the numbers and in every drawing. **Pass criterion**: a browser test finds every step once, and the work that goes forward and the work that comes back each with its own number. **Edge cases**: work that goes to the same step twice in a row; a circle of three steps; a process in which every step is part of a circle. **Code references**: `layout` in `page.py`; `drawings.js`.

### AC-3 — Both pages point at the step where work waited most

Where work is passed on without anyone waiting for the answer, each step shows how long work waited there and how long it was worked on. Both pages point at the step where work waited most. **Pass criterion**: on a made-up clinic in which one of two doctors leaves, both pages point at the doctor and give the waits that were put in; for the loan applications, the step they point at equals a count taken directly from the bank's file. **Edge cases**: two steps with equally long waits; a slice in which nothing was finished while work was waiting; a step whose waiting is unknown, which never looks calm. **Code references**: `shares` and `facts` in `page.py`; `test_page.py` and `test_drawings.py`.

### AC-4 — The words fit work that is passed on

For work that is passed on, the pages speak of waiting and work at a step, and not of calls, self time and latency. They say what a recording can't tell, such as whether work waited for the customer or for the bank. **Pass criterion**: a browser test finds none of the words for calls on the pages of a made-up process, finds them unchanged on a recording with calls, and finds the recording's own note about what it can't tell. **Edge cases**: a recording without such a note; a recording in which some senders wait and others don't. **Code references**: `page.html`, `drawings.html`, `shared.js` and their tests.

### AC-5 — The other recordings look the same as before

The pages of the shop and of the lab's recordings show the same as before this milestone. **Pass criterion**: made from the same tables before and after, the numbers that the pages are given are identical, and so are pictures of each drawing and of the page with the numbers, taken in the same browser at the same slices. **Edge cases**: a slice with unknown values; a recording that is compared with a second one. The criterion claims an observation on recordings that are not in the repository, and is met by the record; the existing tests of both pages guard the same on made-up tables. **Code references**: `test_page.py` and `test_drawings.py`.

### AC-6 — A short README says how the pages are made

`rewrite/premise-check/README.md` says in a few lines how to turn a recording into tables and how to make the pages from them, with the commands and the file that lists the recordings. `rewrite/README.md` points to it instead of explaining the same. **Pass criterion**: a test runs the command that makes the pages as it is written in the README, on made-up tables, and finds both pages of each recording. **Edge cases**: none beyond a renamed command or file, which the test catches. **Code references**: the README and a test beside it.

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
