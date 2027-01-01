---
id: M-0083
title: Test the calculated waits on a simulated loan office
status: draft
parent: E-0029
tdd: required
---
## Goal

Find out whether FlowTime calculates the right waits for work that people pass on, on a simulated loan office in which the true answer is known.

## Closes

- (none)

## Context

- `run_queue` in `rewrite/premise-check/service.py` calculates the wait at one place with a number of servers. Nothing yet passes what one place finishes on to the next.
- The bank's call centre (`M-0075`) left this question open, because its recording doesn't say how many agents were on duty.

## Acceptance criteria

## Constraints

- The program, the office's settings and the mark are committed before the run that is judged, and that run happens once.
- The simulation is written apart from the calculation and shares no code with it, so that they don't share a mistake.
- The result claims that the calculation holds or doesn't for work that is passed on. It claims nothing about how people work.

## Design notes

- The mark is the one of `rewrite/spec.md`, step A3: at least halfway from a simple guess to a perfect model. Here the perfect model is the average of many runs of the office itself with the same arrivals at the first step.
- Only opening hours are simulated, one day after the other.

## Surfaces touched

- `rewrite/premise-check/`: the simulated office and the calculation over several steps, with their tests.
- `rewrite/spec.md`: step A4 and the table of what is known.

## Out of scope

- Employees who do several steps, breaks, and applications that are urgent or easy and go first.
- Changing the calculation until it passes: a miss is a finding.

## Dependencies

- None. `E-0028` also changes `service.py` and `judge.py`, so this milestone starts from a branch that holds its result.

## References

- `rewrite/spec.md`: Stage A, steps A3 and A4; decision 13.
