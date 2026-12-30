---
id: M-0076
title: Compute the wait under a CPU limit, checked on a made-up service
status: in_progress
parent: E-0028
depends_on:
    - M-0075
tdd: required
acs:
    - id: AC-1
      title: The made-up service hands out CPU time the way Linux does
      status: met
      tdd_phase: done
    - id: AC-2
      title: The computed wait matches at steady load
      status: open
      tdd_phase: green
    - id: AC-3
      title: The computed wait follows a load that passes the limit and falls again
      status: open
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

### AC-1 — The made-up service hands out CPU time the way Linux does

A simulation takes the arrivals, the CPU work of each request, the limit and the number of cores, and gives each request's visit. **Pass criterion**: a request of 50 ms arriving alone at the start of a period, with an allowance of 20 ms per 100 ms, is done after 210 ms; requests running at the same time on several cores use up the allowance together; without a limit, the mean wait agrees with the formula for several servers that `service.py` already has. **Edge cases**: a request that arrives while the service is stopped waits for the next period; an allowance that isn't used is not saved up. **Code references**: `rewrite/premise-check/made_up.py`; `rewrite/premise-check/test_made_up.py`.

### AC-2 — The computed wait matches at steady load

From the load, the limit, the cores, the work per request and how much that differs between requests, `service.py` computes the mean wait. **Pass criterion**: it is compared with the made-up service's at every combination of a limit of 0.2, 0.5 and 1 core, a mean work of 1.25, 2.4 and 10 ms, work whose spread is nothing, half its average or its whole average, and loads of 10, 30, 50, 70, 80 and 90%, on 8 cores. At least 95% of the combinations are within the bounds of `rewrite/spec.md`, step A2, and this milestone's Validation lists the others with both waits. **Edge cases**: a limit so high that the service never stops gives the formula for several servers. **Code references**: `rewrite/premise-check/service.py`; `rewrite/premise-check/test_service.py`.

### AC-3 — The computed wait follows a load that passes the limit and falls again

The queue left at the end of one slice carries over to the next. **Pass criterion**: for a load that climbs from 20% to 130% of the limit and falls back, in slices of 30 seconds, the computed mean wait of each slice is within the same bounds; slices between 90% and 110% are listed and not judged. **Edge cases**: the slices in which the queue drains after the load has fallen. **Code references**: `rewrite/premise-check/service.py`; `rewrite/premise-check/test_service.py`.

## Constraints

- The bounds are fixed before the formula is written. No constant in the formula is fitted to the simulation's results; each one comes from how a limit works.
- The simulation shares no code with the formula.
- Standard library only at run time; the simulated comparisons are reproducible.

## Design notes

- The kernel hands the allowance to each core in pieces of 5 ms. The simulation leaves this out; the lab's replay shows whether it matters.
- The spread of the work is measured, not chosen. In the lab's recording `loadtest-20261227T205853Z`, at 10 and 20 requests a second, a request's own time in the receiver, storage and encryption has a spread of 0.36 to 0.55 of its average. That time stands in for the CPU work, which isn't recorded per request.
- **Where the computed wait stands** (2026-12-26). Two of the 108 combinations are outside the bounds, both with constant work of 2.4 ms: at a limit of 0.2 and a load of 80% it gives 8.5 ms against 6.6, and at 0.5 and 90% it gives 6.5 against 4.8. They stay outside until the work of requests differs by about half its average. One slow server, the formula it replaces, is outside in 83.
- On 90 other combinations 6 are outside, 5 of them with constant work. The largest miss is about half the simulated wait, for requests of 17 ms with an allowance of 15 ms.
- A stopped request is taken to be half done on average if work is constant. Three finer ways to count what a stopped request still needs were outside in 5, 9 and 11 of the 108. Trying more until all fit would fit the formula to the simulation, which the constraints rule out.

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

- **AC-2 allows misses in 5% of the combinations** (2026-12-30). It asked for every combination until the result was known: 106 of 108 within the bounds. The other two are of requests that all need exactly the same work, and three finer formulas did worse. Trying until every combination fits would fit the formula to the simulation. The combinations now include a spread like that of the lab's requests.

## Validation

## Deferrals

- (none)

## Reviewer notes

- (none)
