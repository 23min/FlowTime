---
id: M-0073
title: Show the lab's recordings on the page
status: in_progress
parent: E-0027
depends_on:
    - M-0078
tdd: required
acs:
    - id: AC-1
      title: The lab's traces become the tables
      status: met
      tdd_phase: done
    - id: AC-2
      title: CPU time and CPU limit become work done and work available
      status: met
      tdd_phase: done
    - id: AC-3
      title: What the metrics and the traces both count is compared
      status: open
      tdd_phase: red
    - id: AC-4
      title: The page shows how much of the time at a place was work
      status: open
      tdd_phase: green
    - id: AC-5
      title: The page names the places that explain a delay, also when there are several
      status: open
      tdd_phase: red
    - id: AC-6
      title: Both recordings are read and the lab gets its answer
      status: open
---
## Goal

Read openshift-lab's two recordings under load into FlowTime's tables, and show on the page why one was slower than the other. The page then also covers time that goes by inside a place, and names several places when no single one explains the delay. No model is involved.

## Closes

- (none)

## Context

- The recordings are `loadtest-20261226T102008Z`, which was slow in bursts, and `loadtest-20261227T103228Z`, which was steady. Both had the same load: a minute at 50 requests a second, then ten at 100. Each holds the lab's metrics and every trace; its `README.md` says what each file is.
- The page of M-0078 marks a place only when time is lost on the way to it. In the slow recording most of the extra time goes by inside the services, spread over several of them, so that page marks nothing.
- Other containers were loading the machine during the slow recording, the lab says, and the files don't show that load. So the page can say where the time went by, and that load stays a likely cause, not a finding.
- Traces say how long a request was at a place. Only the metrics say how much of that time the place was working.

## Acceptance criteria

### AC-1 — The lab's traces become the tables

A translator turns each request a service handled into a visit, and each call it made into a call. **Pass criterion**: a small folder in the lab's layout gives the visits and calls it was written with. **Edge cases**: a time written as `752.3000` is 752 ms and 3,000 ns; a place that is called but keeps no traces appears with its own values unknown. **Code references**: `rewrite/premise-check/lab.py`; `test_lab.py`.

### AC-2 — CPU time and CPU limit become work done and work available

`worked` is the CPU time a place used in a slice, and `servers` its CPU limit in cores. **Pass criterion**: a counter with known values gives known amounts per slice. **Edge cases**: a slice the samples don't cover is unknown; a counter that starts again in a new pod never gives a negative amount. **Code references**: `lab.py`; `test_lab.py`.

### AC-3 — What the metrics and the traces both count is compared

The translator prints, for each place, the requests in the traces and in the metrics. **Pass criterion**: on a small folder where the two differ, the difference is printed for that place and for no other. **Edge cases**: a new pod's counter whose first saved value is above zero misses the requests before it. **Code references**: `lab.py`; `test_lab.py`.

### AC-4 — The page shows how much of the time at a place was work

Beside the time a piece of work spends at a place, the page shows how long the place worked on it, `worked` divided by `finished`. **Pass criterion**: a browser test compares both with the tables. **Edge cases**: unknown work looks unknown; work can be longer than the time at the place, because a service also uses CPU outside its requests, so the page shows both and subtracts nothing. **Code references**: `page.py`; `page.html`; `test_page.py`.

### AC-5 — The page names the places that explain a delay, also when there are several

A place's part of the time is how long its callers wait for it, less the time it waits for others. These parts add up to the time from start to finish, apart from work that crosses the edge of a slice. When that time is more than twice the usual, the page marks the fewest places that together explain more than half of the extra time. Usual is the middle value over the first tenth of the recording, or over a second recording if one is given. **Pass criterion**: browser tests on made-up tables find one place marked when one is slow, two when two are, and none when nothing changed; a recording that is slow from its first slice has nothing marked by itself, and its slow place marked against a second recording; in the shop's incident, the catalogue is marked alone in every slice of the fault. **Edge cases**: a place that keeps no records has all of its callers' wait as its part, because nothing says whom it asked; a place whose part is unknown, or that the second recording doesn't have, is never marked, and the page says that some of the time can't be placed. **Code references**: `page.py`; `page.html`; `test_page.py`.

### AC-6 — Both recordings are read and the lab gets its answer

**Pass criterion**: this milestone's Validation records for each recording its name, the date, the FlowTime commit, what was read, what could not be worked out and what the page shows. The lab gets all but the last as soon as the translator is committed, because openshift-lab's `M-0049` waits for it. The criterion claims an observation and is met by the record.

## Constraints

- Standard library only at run time. The recordings are only read, and nothing of them is committed.
- Everything after the translator reads only the tables. Nothing in the page names the lab.

## Design notes

- This rule replaces M-0078's, which marks a place only for time lost on the way to it. In the shop's incident it also points at the cart in one slice before the fault, when pages took 185 ms instead of about 75 and the cart caused most of that. Step A1 of `rewrite/spec.md` says the page points at no place before the fault, so that sentence changes with it.
- Why a place had to wait for its CPU, such as being stopped by its limit, has no column in the tables. The lab samples it about once a minute, too rarely for ten-second slices. The answer to the lab says so.

## Surfaces touched

- `rewrite/premise-check/lab.py` and `test_lab.py`, new; `page.py`, `page.html` and `test_page.py`.
- `rewrite/spec.md`, step A1.

## Out of scope

- Computing the wait with a formula, and judging it. These recordings have two levels of load, and the receiver is above 90% of its limit at the higher one, where step A3 doesn't judge.
- Two recordings side by side on one page.

## Dependencies

- M-0078, for the page.

## References

- `rewrite/spec.md`: Stage A, step A1.
- `rewrite/input-tables.md`: the tables, and how the lab's recording fills them.
- `rewrite/lab-data-request.md`: what the lab saves.

---

## Release note

## Decisions made during implementation

- (none)

## Validation

## Deferrals

- (none)

## Reviewer notes

- (none)
