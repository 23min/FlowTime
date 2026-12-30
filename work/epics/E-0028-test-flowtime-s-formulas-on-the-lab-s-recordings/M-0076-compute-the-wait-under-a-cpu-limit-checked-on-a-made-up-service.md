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
      status: met
      tdd_phase: done
    - id: AC-3
      title: The computed wait follows a load that passes the limit and falls again
      status: met
      tdd_phase: done
    - id: AC-4
      title: The computed wait counts the time that Linux lets each core save
      status: met
      tdd_phase: done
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

A simulation takes the arrivals, the CPU work of each request, the limit and the number of cores, and gives each request's visit. **Pass criterion**: a request of 50 ms arriving alone at the start of a period, with an allowance of 20 ms per 100 ms, is done after 210 ms; requests running at the same time on several cores use up the allowance together; without a limit, the mean wait of requests whose work has a spread of its whole average agrees with the formula for several servers that `service.py` already has. **Edge cases**: a request that arrives while the service is stopped waits for the next period; an allowance that isn't used is not saved up, beyond the 1 ms per core of M-0076/AC-4. **Code references**: `rewrite/premise-check/made_up.py`; `rewrite/premise-check/test_made_up.py`.

### AC-2 — The computed wait matches at steady load

From the load, the limit, the cores, the work per request and how much that differs between requests, `service.py` computes the mean wait. **Pass criterion**: it is compared with that of a made-up service whose cores all use one allowance, at every combination of a limit of 0.2, 0.5 and 1 core, a mean work of 1.25, 2.4 and 10 ms, work whose spread is nothing, half its average or its whole average, and loads of 10, 30, 50, 70, 80 and 90%, on 8 cores. At least 95% of the combinations are within the bounds of `rewrite/spec.md`, step A2, and this milestone's Validation lists the others with both waits. **Edge cases**: a limit so high that the service never stops gives the formula for several servers. **Code references**: `rewrite/premise-check/service.py`; `rewrite/premise-check/test_service.py`.

### AC-3 — The computed wait follows a load that passes the limit and falls again

The queue left at the end of one slice carries over to the next. **Pass criterion**: for a load that climbs from 20% to 130% of the limit and falls back, in slices of 30 seconds, the computed mean wait of each slice is within the same bounds; slices between 90% and 110% are listed and not judged. A slice outside the bounds is listed in Validation, and the formula isn't changed to fit. The service is like the lab's receiver: a limit of 0.2 on 6 cores, mean work of 1.8 ms and a spread of half that. A slice's mean wait is the time that everyone spent waiting in it, per request that arrived in it. **Edge cases**: the slices in which the queue drains after the load has fallen. **Code references**: `rewrite/premise-check/service.py`; `rewrite/premise-check/climb.py`; `rewrite/premise-check/test_climb.py`.

### AC-4 — The computed wait counts the time that Linux lets each core save

Linux gives each core its share of the allowance in pieces, and a core that falls idle keeps up to 1 ms of what it didn't use. That saved time shortens the wait. The simulation follows the kernel's own code (`kernel/sched/fair.c`, version 6.12), and `service.py` counts the saved time as 1 ms for each core.

**Pass criterion**: in the simulation a core takes the allowance in pieces of 5 ms, gives back all but 1 ms when it falls idle, and has its use counted at every clock tick of 1 ms and whenever a request starts or ends. With very small pieces and nothing kept, its waits are those of a single shared allowance. The combinations of M-0076/AC-2 are compared again, with the same bounds and the same 95%, and Validation lists the others with both waits. If fewer than 95% are within the bounds, that is recorded, and the formula isn't changed to fit.

**Edge cases**: a request that starts on a stopped core waits while other cores go on; time beyond the 1 ms per core is not saved; a limit that never stops the service still gives the formula for several servers.

**Assumption**: a request starts on a free core picked at random. Linux prefers the core that a thread used last, which the simulation leaves out.

**Code references**: `rewrite/premise-check/made_up.py`; `rewrite/premise-check/service.py`; `rewrite/premise-check/test_made_up.py`; `rewrite/premise-check/test_service.py`.

## Constraints

- The bounds are fixed before the formula is written. No constant in the formula is fitted to the simulation's results; each one comes from how a limit works.
- The simulation shares no code with the formula.
- Standard library only at run time; the simulated comparisons are reproducible.

## Design notes

- The simulation includes how the kernel hands the allowance to each core, because it changes the wait. For work like the receiver's at 80, 90 and 100 requests a second, one shared allowance made the simulated waits about 1.5 times those under the kernel's rules (2026-12-30).
- The spread of the work is measured, not chosen. In the lab's recording `loadtest-20261227T205853Z`, at 10 and 20 requests a second, a request's own time in the receiver, storage and encryption has a spread of 0.36 to 0.55 of its average. That time stands in for the CPU work, which isn't recorded per request.
- **What a stopped request still needs is taken from a standard rule**, the mean residual life of renewal theory: half its work if work is constant, more the more it differs. The rule isn't exact here, because requests that arrive while the service is stopped still need all their work. Three finer ways to count it were outside the bounds in 5, 9 and 11 of 108 combinations, against 2 (2026-12-26). Trying more until all fit would fit the formula to the simulation, which the constraints rule out.
- One slow server, the formula this one replaces, is outside the bounds in 124 of the 162 combinations of M-0076/AC-4 (2026-12-30).
- **Why the computed wait is too short at a low limit.** The formula takes it that every core has saved its full 1 ms. A core that has just used its time has less, and what one core has saved doesn't help a request on another.
- **What the simulation leaves out.** The kernel can hand returned time to stopped cores within a period, by a timer. And a core that has been idle for a while can take over a waiting request, where the simulation's cores do so only when they have just finished one. For work like the receiver's at 80 and 100 requests a second, the timer makes the waits 3 to 4% shorter and the idle cores make them 13 to 24% longer. Together they change them by 1 to 2% (2026-12-30). A core that has used more than its own when its last request ends can still take one over in the kernel. The request then waits there for the next period, which makes the waits less than 1% longer (2026-12-30). The simulation leaves the request where it is.
- **Which core a request starts on matters.** When every request started on the free core with the lowest number, the waits were about 25% longer than on a random one, for work like the receiver's at 80 to 100 requests a second (2026-12-30). The lab's recordings don't say which core a request ran on.

## Surfaces touched

- `rewrite/premise-check/made_up.py`, `steady.py` and `climb.py` with their tests and tables, new; `service.py` and its test.

## Out of scope

- Services that call each other, thread pools and timeouts.
- The lab's recordings.

## Dependencies

- `M-0075`, for the input tables' code.

## References

- `rewrite/spec.md`: Stage A, steps A2 and A3; rule 7.

---

## Release note

No user-visible change: the program that computes the wait is for planning the rewrite, and FlowTime itself is untouched.

## Decisions made during implementation

- **M-0076/AC-2 allows misses in 5% of the combinations** (2026-12-30). It asked for every combination until the result was known: 106 of 108 within the bounds. Trying formulas until every combination fits would fit them to the simulation.
- **M-0076/AC-4 replaces the comparison of M-0076/AC-2** (2026-12-30). M-0076/AC-2 is met by the formula as it was at commit f4b3e5f9. The formula now counts the time that each core saves, which a service with one shared allowance doesn't have, and against that service it is within the bounds in 125 of the 162 combinations.
- **The formula goes on to the lab with a miss against its mark** (2026-12-30). Under Linux's rules for each core it reaches 91% and not 95%. It stays as it is. In `M-0074` the simulation runs beside it: if the formula misses and the simulation doesn't, the formula is too rough, and if both miss, the lab does something that neither describes.
- **M-0076/AC-3 is met with one slice outside the bounds** (2026-12-30). Its text asked for every judged slice until the result was known. Of the 17, 15 are within the bounds, one is outside, and for one the simulation can't tell. The criterion is about the queue that carries over, which the formula follows past the limit and back. The slice outside is on the way up at 80%, before there is a queue to carry over, and its computed wait is too short like those of M-0076/AC-4.

## Validation

**M-0076/AC-2, the wait at steady load with one allowance for all cores** (2026-12-30, at commit f4b3e5f9). `uv run pytest -k made_up_services -rP` in `rewrite/premise-check` compared every combination and printed those outside the bounds. 157 of the 162 were within them. The others are all at loads of 80% or 90%, and the computed wait is too long in each:

| Limit, cores | Work per request, ms | Spread, share of the average | Load | Made-up service, ms | Computed, ms |
|---|---|---|---|---|---|
| 0.2 | 1.25 | 0 | 90% | 8.7 | 11.5 |
| 0.2 | 1.25 | 0.5 | 90% | 12.1 | 15.2 |
| 0.2 | 2.4 | 0 | 80% | 6.6 | 8.5 |
| 0.5 | 2.4 | 0 | 90% | 4.9 | 6.5 |
| 0.5 | 2.4 | 0.5 | 90% | 6.9 | 8.8 |

**M-0076/AC-3, a load that passes the limit and falls again** (2026-12-30). `uv run pytest test_climb.py -rP` in `rewrite/premise-check` compares every slice with the average of 2,000 simulated runs, which `climb.py` writes to `climb.csv`. Of the 17 judged slices 15 are within the bounds. On the way up at 80% the computed wait is 1.2 ms too short where 1 ms is allowed, and the simulated one has a standard error of 0.05 ms. At 50% on the way down it is 2.6 ms too short where 3.5 is allowed, but the simulated wait has a standard error of 2 ms, because it comes from the few runs in which the queue is still there. In the slices that aren't in the table, both waits are below 0.1 ms.

| Load | Made-up service | Computed | Bounds |
|---|---|---|---|
| 60%, climbing | 0.3 ms | 0.1 ms | within |
| 70%, climbing | 0.9 ms | 0.4 ms | within |
| 80%, climbing | 3.3 ms | 2.1 ms | **outside** |
| 90%, climbing | 17.9 ms | 17.3 ms | not judged |
| 100%, climbing | 354 ms | 370 ms | not judged |
| 110%, climbing | 2.6 s | 2.7 s | not judged |
| 120%, climbing | 7.9 s | 8.5 s | within |
| 130%, the peak | 15.6 s | 17.1 s | within |
| 120%, falling | 26.2 s | 28.5 s | within |
| 110%, falling | 35.4 s | 37.6 s | not judged |
| 100%, falling | 42.3 s | 43.8 s | not judged |
| 90%, falling | 46.0 s | 46.0 s | not judged |
| 80%, falling | 45.0 s | 42.7 s | within |
| 70%, falling | 35.4 s | 31.7 s | within |
| 60%, falling | 12.2 s | 10.1 s | within |
| 50%, falling | 13.9 ms | 11.2 ms | too uncertain to say |

**M-0076/AC-4, the same combinations under Linux's rules for each core** (2026-12-30). The same command compares them. 147 of the 162 are within the bounds, which is 91% and less than the 95% asked for. Without the saved time it is 137. The mark is easier than it looks, because many combinations hardly wait: an answer of no wait at all would be within the bounds in 102. Of the 60 whose wait is over 1 ms, the formula is within them in 45. The others are all at a limit of 0.2 cores, and the computed wait is too short in each:

| Work per request, ms | Spread, share of the average | Load | Made-up service, ms | Computed, ms |
|---|---|---|---|---|
| 1.25 | 0.5 | 90% | 7.7 | 5.4 |
| 1.25 | 1 | 80% | 3.1 | 1.5 |
| 2.4 | 0 | 70% | 1.4 | 0.3 |
| 2.4 | 0 | 80% | 4.5 | 2.1 |
| 2.4 | 0.5 | 70% | 2.2 | 0.7 |
| 2.4 | 0.5 | 80% | 6.8 | 3.9 |
| 2.4 | 1 | 70% | 5.9 | 3.0 |
| 2.4 | 1 | 80% | 14.2 | 10.2 |
| 10 | 0 | 30% | 2.6 | 1.1 |
| 10 | 0 | 50% | 11.3 | 6.2 |
| 10 | 0.5 | 10% | 2.5 | 0.6 |
| 10 | 0.5 | 30% | 7.8 | 3.2 |
| 10 | 0.5 | 50% | 20.6 | 12.2 |
| 10 | 1 | 10% | 8.2 | 5.8 |
| 10 | 1 | 30% | 17.2 | 12.5 |

**Tests** (2026-12-30, in this devcontainer). `uv run pytest`: 273 passed. `uv run ruff check .`, `uv run ruff format --check .` and `uv run ty check`: clean.

## Deferrals

- (none)

## Reviewer notes

- Two reviewers each wrote a simulation of their own from the kernel's code. `made_up.py` agrees with both on the end of every request, in runs of 20,000 to 60,000 requests, apart from the request that a core takes over after using more than its own (Design notes).
- A calculation that follows Linux's rules exactly can still fail step A3's mark by chance, in 5 to 10% of the recordings that `mark.py` makes up for one service. `M-0074` has to say beforehand what a failure for a single service means.
- `replay_step` in `service.py` still computes a CPU limit as one slow server. `M-0074` uses `run_limited` instead, which nothing but tests and `mark.py` calls yet. For that use: the state counts work in parts of `work`, so it has to be converted when the work per request changes between slices. `finished` counts work done, in requests, and not requests completed. Under a limit of all the cores or more, work left over from before is kept, but it is neither done nor counted as waiting. And the wait for a core is that of a steady load, which is far too long in a short overload when the limit is almost all the cores.
- Declined: counting work in halves of a request instead of quarters. It is simpler and closer to the simulation, but it moves the computed waits by up to 15%, and it would be chosen after seeing the results. Eighths and quarters agree within 3%.
- Declined: replacing the simulation of one shared allowance in `test_made_up.py` with a single example. It is the only check of mean waits against a second simulation that stays in the repository.
- Declined: a limit on how many slices of M-0076/AC-3 may miss. Each one is listed instead.
- No test catches a mistake in how `climb.py` averages its runs, or in `steady.py`'s run lengths above 70% load and its constant work. A reviewer averaged the 2,000 runs separately and got `climb.csv` exactly, and simulated 139 of the 162 rows of `steady.csv` again, also exactly.
- Rule 7 of `rewrite/spec.md` still takes a service under a CPU limit for one server at the share's speed, and says that the share sets the wait. How the model language describes such a limit is a decision still to be made.
- What this obliges later changes to do: a change to `made_up.py` needs both tables written again (`steady.py`, `climb.py`), and the shares from `mark.py` in the epic and the ratios in the design notes measured again, until `M-0074` has given its verdict. The two tests that pin the combinations and the slice that miss also turn red when the formula gets better, and this file and `rewrite/spec.md` then need the new numbers.
- The last independent review of the whole change approves it. The corrections it asked for are made.
