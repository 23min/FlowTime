---
id: E-0029
title: Try FlowTime on a process outside IT
status: proposed
---
## Goal

Find out, before the new engine is built, whether FlowTime can show work that people pass on to each other, and calculate how long that work waits.

## Context

- `rewrite/spec.md`, Stage A, step A4, is the plan this epic carries out. Step B3, where the new engine starts to calculate, waits for it. Step B1 builds the tables in Rust and is better off with its findings, but doesn't wait.
- In every recording so far, whoever passes work on waits for the answer, or there is only one place. Most work between people is handed over without anyone waiting for it.
- The recording is a bank's loan applications, BPI Challenge 2012. Its work items say when they joined a queue, when someone took them and when they were released.
- `rewrite/premise-check/` holds the Python that reads the tables and makes the pages. Its tables can't yet hold unfinished work, or a piece of work that is followed from place to place, and its pages refuse work that goes back to an earlier step.
- `E-0027` built the pages and is closed. `E-0028` tests the wait under a CPU limit; this epic's calculation is about waiting for people.

## Scope

- Turn the loan applications into FlowTime's tables.
- Show them on the pages that the other recordings have.
- Simulate a loan office with a known number of employees, and compare the waits FlowTime calculates with the simulated ones.

## Out of scope

- Judging calculated waits on the bank's own data: it doesn't say how many people were available.
- Following one application on the page. A command prints its way through the steps.
- New drawings or layouts.
- In the simulated office: employees who do several steps, and breaks.
- A loan office in openshift-lab. Message queues come with the rewrite's direction D.
- Fetching data from a source: FlowTime starts at saved files.

## Constraints

- Python 3.12, standard library only at run time; uv, Ruff, ty, pytest and Hypothesis for development, as the `python/astral` guidance pack says, and Playwright to test the pages in a browser.
- The bank's data is not committed, and nothing of it is built into FlowTime. Its terms ask to name the source, allow non-commercial use only, and ask that 4TU is told of any publication based on it. This repository is public, so nothing based on the data is pushed until the maintainer has settled how 4TU is told.
- The tables get no column made only for this source, and no invented value. What is worked out from the recording, such as opening hours, is marked as derived.
- The code imports nothing from FlowTime's engine; it moves with `rewrite/` to the new repository.

## Success criteria

- [ ] The pages show the loan applications and point at the step where they waited most.
- [ ] `rewrite/spec.md` records how close the calculated waits came to those in the simulated loan office.

## Open questions

| Question | Blocking? | Resolution path |
|---|---|---|
| When was the bank open? The recording may not say | no | derived from when people worked, and shown to the maintainer before anything is built on it |
| How long is a slice, for a recording of several months? | no | chosen when the pages are made, so that days can be told apart and the pages still open quickly |

## Risks

| Risk | Impact | Mitigation |
|---|---|---|
| Time in which the customer has to act looks like waiting for the bank | high | the pages say that the recording can't tell them apart |
| The calculation passes in the simulated office and real people work differently | med | the result claims only the calculation, and a recording that says how many people were available is still needed |

## Milestones

- `M-0081` — Turn a bank's loan applications into FlowTime's tables · depends on: —
- `M-0082` — Show the loan applications on both pages · depends on: `M-0081`
- `M-0083` — Test the calculated waits on a simulated loan office · depends on: —


## References

- `rewrite/spec.md`: Stage A, step A4; decisions 13, 17 and 18.
- `rewrite/input-tables.md`: the tables.
- BPI Challenge 2012: https://doi.org/10.4121/uuid:3926db30-f712-4394-aebc-75976070e91f, and its terms: https://doi.org/10.4121/resource:terms_of_use
