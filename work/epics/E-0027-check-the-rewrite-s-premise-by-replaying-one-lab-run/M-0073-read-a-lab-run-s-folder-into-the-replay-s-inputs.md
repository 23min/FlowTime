---
id: M-0073
title: Read a lab run's folder into the replay's inputs
status: draft
parent: E-0027
tdd: required
acs:
    - id: AC-1
      title: Each file is parsed by the format name its manifest gives
      status: open
    - id: AC-2
      title: A step's counter increase spans its last samples before each end
      status: open
    - id: AC-3
      title: Each step yields arrivals, mean latency, call times and CPU per request
      status: open
    - id: AC-4
      title: The first step gives each service's own time, mean and spread
      status: open
    - id: AC-5
      title: Checks 1 to 4 and 6 are rerun and check 5 is reported
      status: open
    - id: AC-6
      title: The lab's first ramp folder is read and its report recorded
      status: open
---
## Goal

A reader in `rewrite/premise-check/` turns a run's folder into the per-step inputs step A3 of `rewrite/spec.md` lists and the lab's per-step latencies, and reruns the request's folder-based checks, so the replay reads the run as the lab exported it.

## Closes

- (none)

## Context

- `rewrite/lab-data-request.md`, version 2, defines the folder, its format names and its checks; step A3 defines each input the reader computes.
- `rewrite/premise-check/` holds step A2's program and its tests, set up with uv, Ruff, ty and pytest.
- Until the lab's first folder lands, fixture folders stand in, shaped from Prometheus's documented answer format, the run record that openshift-lab's `loadtest/post.js` writes, and the span layout openshift-lab reads at the start of its `M-0048`.

## Acceptance criteria

### AC-1 — Each file is parsed by the format name its manifest gives

The reader opens `manifest.json` and parses each file it names with the parser for that file's format name. **Pass criterion**: on a fixture folder holding one file of each format the request names, each file parses into its run record, series or spans. **Edge cases**: a missing `manifest.json`, a manifest format version other than the request's, and a format name with no parser each stop the read with an error naming the file and the cause. **Code references**: `rewrite/premise-check/reader.py`; `rewrite/premise-check/test_reader.py`.

### AC-2 — A step's counter increase spans its last samples before each end

The reader cuts the run into the steps the run record's start and stages give, and takes a counter's increase over a step as step A3 defines it. **Pass criterion**: for a fixture counter with known samples, each step's increase equals the difference between its last samples at or before the step's two ends. **Edge cases**: a sample exactly at a step's end counts for that end; no sample at or before a step's start, and a counter that falls, each stop the read with an error naming the series and the time. **Code references**: `reader.py`; `test_reader.py`.

### AC-3 — Each step yields arrivals, mean latency, call times and CPU per request

Per step and service, the reader yields the inputs step A3 lists, each computed as step A3 defines it from the increases of AC-2, and the lab's mean latency, which step A3's criteria compare with. **Pass criterion**: on a fixture folder whose counters rise at known rates, each value equals the one those rates give; the CPU limits equal the manifest's configuration. **Edge cases**: a step in which a service completes no request yields no mean latency and no CPU per request for it, rather than a division by zero. **Code references**: `reader.py`; `test_reader.py`.

### AC-4 — The first step gives each service's own time, mean and spread

From the first step, the reader yields each service's own time as step A3 defines it, its mean from the metrics and its spread from the sampled spans, and the call order the spans give. **Pass criterion**: on a fixture folder whose spans have known durations, the spread equals the squared coefficient of variation of those spans' own durations, and the call order equals the fixture's. **Edge cases**: a server span whose client spans overlap is reported, since rule 8 assumes calls in order; a trace missing a hop is left out of the spread. **Code references**: `reader.py`; `test_reader.py`.

### AC-5 — Checks 1 to 4 and 6 are rerun and check 5 is reported

The reader reruns the request's checks 1 to 4 and 6 from the folder's files and reports check 5 as the manifest records it, each with its result and the numbers compared. **Pass criterion**: on a good fixture folder every rerun check passes, and for each rerun check a fixture folder built to break it fails that check alone. **Edge cases**: check 6 at its 2% bound; a manifest that records no check 5 is reported as missing it. **Code references**: `reader.py`; `test_reader.py`.

### AC-6 — The lab's first ramp folder is read and its report recorded

Once the epic's knee questions are settled in `rewrite/spec.md`, the reader reads the lab's first ramp folder under `/workspaces/ProjectData/openshift-lab-dev/runs/`. **Pass criterion**: this milestone's Validation records the run id, the folder's path, each check's result, the per-step inputs, the date and the FlowTime commit that read it; openshift-lab's `M-0049` cites that record. The criterion claims an observation and is met by the record. **Edge cases**: a folder that fails a check is recorded as failing, with what failed, and the lab is told. **Code references**: `reader.py`.

## Constraints

- Standard library only at run time.
- The reader never writes into a run's folder.

## Design notes

- One parser per format name, chosen by the manifest; each yields plain series, spans or the run record, so the computations never see a source's format.
- The rewrite's step B1 checks its Rust readers against this reader (`rewrite/spec.md`, B1).

## Surfaces touched

- `rewrite/premise-check/reader.py`, `test_reader.py` and a `fixtures/` folder, all new.

## Out of scope

- Replaying and judging: the next milestone.
- Parsers for formats the request does not name.

## Dependencies

- Step A2's program, on main.
- The span layout openshift-lab reads at the start of its `M-0048`, for AC-4.
- The lab's first ramp folder, for AC-6.

## References

- `rewrite/spec.md`: Stage A, steps A1 and A3; rule 8.
- `rewrite/lab-data-request.md`, version 2.

---

## Release note

## Decisions made during implementation

- (none)

## Validation

## Deferrals

- (none)

## Reviewer notes

- (none)
