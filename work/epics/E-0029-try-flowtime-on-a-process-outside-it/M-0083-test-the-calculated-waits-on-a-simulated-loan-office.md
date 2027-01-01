---
id: M-0083
title: Test the calculated waits on a simulated loan office
status: draft
parent: E-0029
tdd: required
acs:
    - id: AC-1
      title: The simulated office passes applications between steps
      status: open
    - id: AC-2
      title: Each step's wait is calculated from what FlowTime is told
      status: open
    - id: AC-3
      title: Each step is judged by a mark that was fixed first
      status: open
---
## Goal

Find out whether FlowTime calculates the right waits for work that people pass on, on a simulated loan office in which the true answer is known.

## Closes

- (none)

## Context

- `run_queue` in `rewrite/premise-check/service.py` calculates the wait at one place with a number of servers. Nothing yet passes what one place finishes on to the next.
- The bank's call centre (`M-0075`) left this question open, because its recording doesn't say how many agents were on duty.

## Acceptance criteria

### AC-1 — The simulated office passes applications between steps

Applications arrive at random, go from step to step, and a share of them comes back to an earlier step. Each step has its own number of employees and its own working times, all of them chosen. **Pass criterion**: with one step and nothing coming back, the average wait over a long run agrees with the known formula for that number of employees; no application is lost or counted twice; the same seed gives the same run. **Edge cases**: a step with one employee; more work than the employees can do for a while; nothing arriving. **Code references**: a new module in `rewrite/premise-check/` with its tests.

### AC-2 — Each step's wait is calculated from what FlowTime is told

The calculation is told the work that arrived at the first step in each slice, the number of employees at each step, how long work takes there and how much that varies, and how often it comes back. It returns each step's wait and what each step passes on. **Pass criterion**: with one step it gives what `run_queue` gives; over several steps the work that goes in equals the work that comes out, is waiting or is being worked on; nothing the simulated office recorded about waiting reaches it. **Edge cases**: a step that is overloaded for a while and recovers; a step that gets nothing; work that comes back to the first step. **Code references**: `service.py` and the new calculation, with its tests.

### AC-3 — Each step is judged by a mark that was fixed first

Each step gets a result of its own: passed, missed, or untested when the simple guess is no worse than a perfect model. **Pass criterion**: this milestone's Validation records the commit that held the program, the settings and the mark before the judged run, then the command, each step's error beside the mark, and the largest differences; `rewrite/spec.md`, step A4, records the result and what it means for step B3. The criterion claims an observation and is met by the record. **Code references**: `judge.py`; `rewrite/spec.md`.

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
