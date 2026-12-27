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
      tdd_phase: green
    - id: AC-4
      title: The page shows how much of the time at a place was work
      status: met
      tdd_phase: done
    - id: AC-5
      title: The page names the places that explain a delay, also when there are several
      status: met
      tdd_phase: done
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

No user-visible change: the programs are part of planning the rewrite, and FlowTime itself is untouched.

## Decisions made during implementation

- (none)

## Validation

**The two recordings**, 2026-12-27, in this devcontainer. Read with `uv run lab.py RECORDING_FOLDER TABLES_FOLDER` at `7777e683`; drawn with `uv run page.py` at `48d98e7a`, the slow recording compared with the steady one, and opened in Chromium.

| | `loadtest-20261226T102008Z` | `loadtest-20261227T103228Z` |
| --- | --- | --- |
| Requests read, none of them failed | 62,998 | 62,999 |
| Average time per request, and in the slowest ten seconds | 54.8 ms, 251 ms | 9.5 ms, 13.5 ms |
| CPU time per request at about 100 a second: receiver, storage, encryption | 1.94, 1.86, 1.50 ms | 1.82, 1.68, 1.36 ms |
| Share of the CPU limit at about 100 a second: receiver, storage, encryption | 97%, 93%, 75% | 91%, 84%, 68% |
| Requests in the traces but not in the metrics: fake-postgres, fake-blobstore, other places | 159, 22, 0 | 42, 66, 0 |
| Slices with work, and those that took more than twice the usual time | 67, 63 | 67, 0 |

What the page shows:

- **The slow recording.** Usual, from the steady one, is 9.2 ms. Receiver and storage together explain the delay in 59 of the 63 slow slices, the receiver alone in 2, the receiver with encryption in 1, and encryption, storage and Vault in 1. In the slowest slice the receiver takes 119 ms of the 251 and works for 1.8 ms.
- **The slow recording by itself.** Usual, from its own start, is 18.2 ms, because it was slow from early on. The page then marks 37 slices, 31 of them with receiver and storage.
- **The steady recording.** Nothing is marked.

What could not be worked out:

- Why a service waited for its CPU in a given slice: the counters of stopped periods are saved 45 to 77 seconds apart. Over a whole recording, the receiver was stopped in 1,545 of 6,667 periods in the slow one and 361 of 6,684 in the steady one, storage in 1,168 of 6,639 and 180 of 6,684.
- What slowed the first recording. The lab says that other containers were loading the machine, and nothing in the files shows it.
- What happened inside Vault, which keeps no traces.
- CPU time in the first and last ten seconds, except the receiver's last ten in the steady recording, and for the fakes also from 40 to 60 seconds, when new pods took over.
- The fakes' requests before their new pods' counters were first saved. The numbers missing are exactly those first values.

`lab.py` uses the traces, the count of requests answered, the processes' CPU time and the CPU limits. It leaves the other files alone; the stopped periods above were counted from them separately.

**The answer to the lab** is this section, with `rewrite/lab-data-request.md` for what is wanted next.

**The incident**: in the shop's recording the catalogue alone is marked in all 72 slices of the fault. Before it one slice is marked, for the cart.

**The code**, at `48d98e7a`:

- `uv run pytest`: 200 passed, with the shop's recording and a browser present. `uv run ruff check .`, `uv run ruff format --check .` and `uv run ty check`: clean.
- A second program for the same rule, which shares only the reading of the tables with the page's, marks the same places in every slice of both recordings and of the incident.
- Bugs planted one at a time in a copy of the programs: the tests catch all but two. One changes the order in which arrows reach a box, the other changes no result.
- Looked at in light and dark, at the width of a desktop and of a phone.

## Deferrals

- (none)

## Reviewer notes

- The parts are wrong for a place that asks several others at once or doesn't wait for their answer, and for one that others ask while it also takes in work of its own. No recording in use has such a place.
- They add up to the time from start to finish, apart from work that crosses the edge of a slice: at most 2.9 ms per request in the slow recording.
- "More than twice the usual" and "more than half of the extra time" are choices, tried on the incident, the two recordings and made-up tables.
- `lab.py` takes one CPU limit per pod for a whole recording. A counter that starts again loses what it counted since the sample before, up to five seconds of CPU time; neither recording has one.
- `lab.py` counts a span of any kind other than `Client` as work at its service. The recordings hold only `Client` and `Server` spans, and any other would show in the comparison with the metrics.
