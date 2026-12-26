---
id: M-0076
title: Compute the wait under a CPU limit, checked on a made-up service
status: draft
parent: E-0027
depends_on:
    - M-0075
tdd: required
---
## Goal

Compute the wait under a CPU limit correctly. A small made-up service, whose arrivals, work per request and limit are all chosen, shows what the right answer is.

## Closes

- (none)

## Context

- `rewrite/premise-check/service.py` treats a CPU limit as one slow server, which overstates the wait several times over.
- Linux gives a limited service an allowance of CPU time for every period, a tenth of a second by default, and stops all its threads once the allowance is used up, until the next period ([kernel documentation](https://docs.kernel.org/scheduler/sched-bwc.html)).
- Each of openshift-lab's services has a limit of 0.2 cores, an allowance of 20 ms per period. Its receiver needs about 1.25 to 2.4 ms of CPU per request.

## Acceptance criteria

## Constraints

- The bounds and the combinations are fixed before the formula is written. No constant in the formula is fitted to the simulation's results; each one comes from how a limit works.
- The simulation shares no code with the formula.
- Standard library only at run time; the simulated comparisons are reproducible.

## Design notes

- The kernel hands the allowance to each core in pieces of 5 ms. The simulation leaves this out; the lab's replay shows whether it matters.

## Surfaces touched

- `rewrite/premise-check/made_up.py` and its test, new; `service.py` and its test.

## Out of scope

- Services that call each other, thread pools and timeouts.
- The lab's recordings.

## Dependencies

- `M-0075`, for the input tables' code.

## References

- `rewrite/spec.md`: Stage A, steps A2 and A3; rule 7.

---

## Release note

## Decisions made during implementation

- (none)

## Validation

## Deferrals

- (none)

## Reviewer notes

- (none)
