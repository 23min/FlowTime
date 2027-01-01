# FlowTime Seeded Rewrite

**Status:** Decided direction, being specified. Nothing described here is built, and the new repository does not exist yet.
**Date:** 2026-10-17, revised 2026-10-18, 2026-12-13, 2026-12-14, 2026-12-15, 2026-12-16, 2026-12-17, 2026-12-18, 2026-12-23, 2026-12-25, 2026-12-26, 2026-12-31 and 2027-01-01

FlowTime restarts in a new repository, seeded with the parts of today's Rust engine that work and checked against a new oracle built from the concept spec and from queueing theory. The C# engine, both .NET services, the Blazor UI and the existing planning prose stay behind in this repository, which is archived read-only.

## Decisions

Decisions 1 to 14 were made on 2026-10-17, decisions 15 and 16 on 2026-10-18; decision 2 was revised on 2026-12-13, decisions 2 and 4 on 2026-12-14, decision 16 on 2026-12-26, decision 9 on 2026-12-31, decision 11 on 2027-01-01, and decision 14 on 2026-12-31 and 2027-01-01. Decisions 17 and 18 were made on 2027-01-01.

| # | Question | Decision |
| --- | --- | --- |
| 1 | Restart or replace in place | Seeded restart |
| 2 | Where | A new repository, `flowtime2` on GitHub, as its folder and as its devcontainer slug, created with devcontainer-kit once aiwf ships the fewer-planning-commits path that its E-0100 models; this repository keeps the name `FlowTime` and is archived |
| 3 | Shape checks | CUE schemas registered as aiwf contracts, from the start |
| 4 | The gate | From the first commit, one `check` script that a required CI check and the coding agent's Stop hook run; deny rules and a CI step keep the builder off the oracle's paths; cargo-mutants and broken models plant bugs the oracle must catch. verifier-kit joins only if FlowTime gets a state machine worth checking |
| 5 | The oracle's files | Data files that one harness reads |
| 6 | How a queue is written | One backlog row in the model; a queue resource and a service with a buffer are distinct component kinds, and the UI draws them differently |
| 7 | How flow splits | A router node with named outputs |
| 8 | Parameters | Each parameter declares its class, value or structural, and a check confirms its uses match |
| 9 | The UI | From step B2, one page that `flowtime` serves: it lists the recordings in the library and draws the one you choose. The full UI is decided once the session contract exists (direction H) |
| 10 | The oracle | Closed forms per concept as the main oracle, laws every model obeys, and one reference evaluator for combinations; the C# engine is a second opinion, never a gate |
| 11 | Validation | A small discrete-event simulation suite, run on demand, never a gate. It also judges FlowTime's own simulation (decision 17) |
| 12 | The oracle's language | Python, importing nothing from the engine |
| 13 | Randomness below capacity | Variability is part of the model language; per-bin waiting estimates from standard formulas first, built so that tracking each queue's spread can follow |
| 14 | What describes a service | Its servers, its service time per request type and, if it has one, its allowance: an amount of work that is handed out again at fixed times; its capacity follows from them, and a request's time at the service is its service time plus its wait |
| 15 | How ambitious the core is | Shaped from the start for components that carry state and mechanisms; built one concept at a time, the service first, and each further mechanism added when an incident needs it |
| 16 | What comes first | What happened in a real incident, shown on one page from its recording, without a model; then a model derived from telemetry that explains what happened; then predictions, only where that evidence reaches. Templates and the full UI follow later (Order of work) |
| 17 | How a what-if is calculated | A formula gives a quick estimate at once; a simulation that follows each piece of work then gives the better answer, in the background. FlowTime simulates only to calculate, and marks the result as calculated |
| 18 | How fast showing is | Showing what was measured never waits for a calculation: a recording opens within 1 second and a step of the time slider takes at most 0.1 second, also for a whole day |

## Why a seeded restart

- **The core is small and works.** The Rust engine's parse, compile, evaluate and analyse code is about 3,200 lines without tests, its 218 tests pass, and its numbers match the C# engine wherever both run a model.
- **The weight is everywhere else.** About 79,000 lines of C#, 62,000 lines of C# tests and 813,000 words of docs and plans, much of it describing a system the code no longer matches. Replacing in place means keeping those paths working, or deleting them, at every step.
- **Nothing forces compatibility.** FlowTime has no users (consolidation proposal, P8).
- **A new repository does not fix the process that grew this one.** Scope ran ahead of code, and the Rust engine's ten milestones (E-0020) merged in two days with a parity test that skipped whatever it could not compare. The new repository therefore has an oracle the builder cannot edit, a gate from the first commit, and plans kept only as aiwf entities.

Starting from zero was rejected because it throws away working, tested code and leaves the new spec as its only check. Replacing in place was rejected because two engines, three queue lowerings, two services and the old docs would remain until the last retirement epic, and the old structure would keep shaping the new design.

## Architecture

One Cargo workspace. A pure core holds the essence; three libraries sit above it; one binary serves every surface from the same calls. Dependencies point only downward. The oracle is Python, lives beside the code, and is never shipped.

![The Svelte UI talks HTTP and WebSocket to one Rust binary, flowtime, which serves the CLI, the HTTP API and the WebSocket session. The binary calls three libraries (templates, analysis and runs), and all of them use the pure core: model types, validate, compile, evaluate per bin, metrics and invariants. A dashed amber box below marks the Python oracle, which is never shipped and checks the engine through its CLI.](spec/1-architecture.svg)

| Crate | Owns | Never does | Seeded from |
| --- | --- | --- | --- |
| `core` | Model types; validation (schema, references, one routing authority per split); compile to a plan with a parameter table; bin-major evaluation; derived metrics; invariant warnings; diagnostics with source positions | File or network access; template syntax; anything the UI shows but the engine did not compute; names or rules from one kind of system, such as Linux, Kubernetes or the lab, which belong in that source's translator | `engine/core`: `eval.rs`, `plan.rs`, `expr.rs` copied as the formula layer, with the evaluator's loop extended for component state and steps shorter than a bin; `model.rs` and `compiler.rs` rewritten to the model spec |
| `templates` | Template parsing, typed parameters, the authoring sugar and its lowering | Text substitution on YAML; evaluation | New, in direction F; the 12 templates are its acceptance corpus |
| `analysis` | Translating a source's records into the input tables, flow accounting, deriving a model from gold, replay residuals; later sweep, sensitivity, goal-seek and Nelder–Mead optimize, each a loop over evaluate-with-overrides | Recompiling per point; reading files | New for telemetry; `FlowTime.TimeMachine/Sweep` (about 1,600 lines of C#) for the sweeps |
| `runs` | The run folder: model, one CSV per series, `run.json`, manifest; reading it back; reading a source's files, one reader per format; writing and reading the input tables | Computing values | `engine/core/src/sink.rs` |
| `flowtime` (binary) | CLI commands, HTTP endpoints, WebSocket session, all calling the same library functions | Business logic in handlers | `engine/cli` (session protocol) |

## One run, end to end

The template is lowered once; the model is compiled once; analysis and the UI session re-evaluate the same plan with different constants.

![A template and its parameter values are lowered to a model in which every series is declared once, then validated, compiled to a plan with a parameter table, and evaluated bin by bin. The result goes to a stored run folder, to the UI's live session, or to an analysis loop that re-evaluates the same plan without recompiling. A dashed amber arrow carries diagnostics from validation back to the template line and parameter.](spec/2-one-run.svg)

## Showing and calculating

Showing what was measured and calculating what would have happened are kept apart, so that showing is always fast.

| What you do | What FlowTime does |
| --- | --- |
| Open a recording, or move through its time | Shows what was measured; nothing is calculated |
| Move a setting, such as the number of doctors in a clinic | Shows a formula's quick estimate while the setting moves |
| Let go of the setting | Simulates in the background, one piece of work after another, and then replaces the estimate |

- **A long period is shown in longer slices.** The shorter ones are loaded when you zoom in.
- **A calculated value is marked as one,** and as an estimate or a simulation. A simulation can also estimate what a recording doesn't say. The recording keeps its gap, and the estimate stands beside it.
- **The same question gives the same answer.** The simulation's random numbers start from a fixed seed. A simulated number has no formula to show, so opening one shows what went in, the settings that were changed and the seed.
- **A what-if on a recording starts from the work that really arrived, when it arrived.** A PMF stands in only for what was not measured, because it forgets the order: busy slices in a row build a longer queue than the same slices spread out.
- **A what-if is saved like a recording,** in the same tables and in the library. Its note names the recording it starts from, every setting that was changed, how it was calculated and the seed.
- **FlowTime's simulation is part of the Rust engine.** It is built with the first what-ifs (direction G). The simulation suite (decision 11) is Python, written separately, and judges it. Both can share a mistake, so recordings have the last word.

## The model language

### Rules

1. **Every series is declared once, by id: as a row, or as a router's named output.** No name is invented by convention. Today's Rust engine creates names such as `processing_queue` and `processing_utilization` from a topology node's id, so renaming the node silently renames them.
2. **Anything that computes is a node:** `const`, `expr`, `pmf`, the backlog row, and `router`. A split is one router node that lists all its branches; consumers read a branch by name, such as `HubRouter.airport`. In templates, edge weights and class routes become such a router. Its shares sit in one declaration, so "positive and complete" is a local check, and the capacity-aware allocator deferred in G-0038 later takes the same shape.
3. **The topology computes nothing.** It names the components, says what kind each one is, labels rows with roles (arrivals, served, servers, service time, capacity, buffer) and carries layout. Derived metrics are outputs addressed by the component, such as `Processing.utilization`.
4. **Sugar exists only in templates,** and is lowered in one place: `queueDepth: self`, edge weights, class shorthands.
5. **Parameters are typed, and each one's class is declared.** A value parameter becomes a constant row that formulas name directly and that analysis and the UI override without recompiling. A structural parameter (a bin count, a dispatch period, a telemetry file) is resolved when the template is lowered, on the parsed template, never by replacing text. A check rejects a value parameter wherever a literal is required, such as a grid field or a `PULSE` period. Proposed syntax: `structural: true`, with value as the default.
6. **Variability is an input.** Each arrival stream and each service carries how uneven it is (its coefficient of variation): taken from a PMF, measured from telemetry, or assumed. The core reports a per-bin estimate of the random queue and wait beside the fluid queue.
7. **A service is described by its servers and its service time,** per request type. Its capacity follows: servers × bin length ÷ service time. A request's time at the service is its service time plus its wait, so two services with the same capacity can differ widely in latency. At the same capacity of 100 requests a second and a load of 90, one server taking 10 ms gives 100 ms per request, and 100 servers taking 1 s each give about 1,022 ms; a model that knows only capacity reports the same for both. Some services also have an allowance: they may do only so much work until the next one is handed out, such as a paid service that takes 1,000 calls a minute. It has three settings: how much, how often, and how much of what was not used is kept. Work goes at full speed until the allowance is used up, and the rest waits for the next one. The allowance sets the capacity when it lets through less than the servers can do. A CPU limit is one kind of allowance, and the translator writes it as one: openshift-lab's limit of 0.2 cores is 20 ms of work every 100 ms, for all the cores together, and the cores are the servers. At about 1.25 ms of CPU per request that is 160 requests a second, close to the knee the lab measured, 160 to 170 a second with the receiver saturating first (openshift-lab D-0033). The service time is then the CPU time at full speed, and the wait follows from the allowance (step A2). One server at the limit's speed has the same capacity, but its wait is many times too long. So far the wait has been checked only for CPU limits.
8. **A service's synchronous calls are declared on it, in order.** A request's time at the service is its own wait and work plus the time of each call it makes, one after another; openshift-lab's receiver span includes its calls to encryption and then storage. While it waits, the request holds one of the service's threads. That pool is a mechanism of its own, added in C1: it limits a service only when a slow dependency holds its threads while its CPU has room, and until then it changes where a request waits, not how long.
9. **Every calculated number can be opened.** It is a row, and opening it shows its formula and the rows that formula reads. What takes more than arithmetic, such as the wait in a queue, is a named function in the formula, like a spreadsheet's built-in ones, and what goes into it is a row too.

### Variability

Today both engines replace a PMF with its average before evaluating: C# fills every bin with the expected value (`PmfNode`), Rust compiles a PMF to a constant, and generated template models store a PMF as an average shaped by a daily profile. A C# path that samples a PMF per bin (`PmfCompiler`) has no caller in the application. The only use of a PMF's spread is Rust's Kingman metric, which treats every other series as having none. FlowTime computes no request-time percentiles: the Sim service's `/api/v1/series/summarize` reports percentiles of a series' per-bin values, and telemetry series can be tagged as percentiles so the UI shows them as such.

Without variability, the flow model reads zero queue and zero wait at every load below capacity (see Validation against simulation). The first estimate per bin uses standard formulas for the typical line and wait at a given load and variability, including services with several parallel workers. Carrying each queue's spread alongside its average, which also handles recovery after a rush and yields bands and approximate percentiles, can follow. The simulation suite judges both against random runs.

### Two kinds of queue

The arithmetic is one recurrence, Q[t] = max(0, Q[t−1] + inflow[t] − outflow[t] − loss[t]). What differs is who owns the backlog, what drains it, and which metrics apply.

| | Queue resource | Service with a buffer |
| --- | --- | --- |
| Examples | Azure Service Bus queue, Amazon SQS, RabbitMQ | SQL Server, an HTTP server's request queue, a thread pool |
| In the topology | Its own component, `kind: queue` | A `service` that owns a buffer row |
| What drains it | Its consumers, pulling: a consumer's served reads the queue's depth in the previous bin | The service's own capacity, which follows from its servers and service time: served = MIN(capacity, arrivals + previous depth) |
| Its own losses | Expiry (TTL), dead-lettering after too many deliveries, producers refused when full | Requests rejected when the buffer is full, client timeouts |
| Metrics | Depth and wait time; no utilization of its own | Depth, wait time and utilization |
| Template shorthand (proposed) | A queue component with `buffer: self`; its consumers name it | A service with `buffer: self`, servers and a service time, lowered to the capacity row, the buffer row and the standard served formula |

The UI draws the two differently, so the difference reaches it as a fact: the engine's graph output, in the session and in the run folder, carries each component's kind and the buffer row it owns, and that graph message has its own CUE contract. The UI never infers a kind from names. A queue with several competing consumers needs a capacity-aware share between them (ADR-0001's class 2, deferred in G-0038); until that exists it is modeled with one consumer or a fixed split.

### State, and what telemetry measures of it

Every request is somewhere at every moment: queued, being served, waiting on a call it made, backing off before a retry, done or failed. The engine's state counts the requests of each type in each of those stages, and how long they have been there. A component is a view over those counts: a service's threads in use are the requests in the stages that hold one of its threads, and its queue is every request, of any type, in the stage "queued at" it. B3 builds a service's state in this shape, after its paper systems check that a message queue and a held connection fit it.

| | What it holds |
| --- | --- |
| Carried to the next step | The counts by request type, stage and age; an attempt number, deadline or priority only where a mechanism reads it; changes under way, such as a pod becoming ready; each controller's memory, such as a breaker's mode or a token bucket's level |
| Computed in a step | The moves between stages: started, completed, called, replied, timed out, retried, rejected, abandoned, each a count with the ages of what moved. What flows between two components is the moves between their stages |
| Derived, never stored | Latency, the age at done; wait, the age when service starts; utilization, the servers or threads held divided by those there are; throughput, error rate and queue length |

The ages are in the state because mechanisms read them: a timeout depends on how long a request has waited. A mechanism that needs anything older than the state shows that the state is missing something.

Components are coupled in three ways. Requests move between them and are conserved. Resources are held by stages, so they couple only through the state. Information reaches a decision after a delay the real system has too, such as a load balancer reading queue lengths a few seconds old; that delay belongs to the mechanism, not to the step.

Telemetry measures the same things, so a derived model and its residuals compare like with like:

| Telemetry | What it measures in this state | In openshift-lab |
| --- | --- | --- |
| Counter | A move between stages, summed | `http_server_requests_seconds_count`: requests each service completed |
| Gauge | The count in one stage, or a setting | No gauge counts a stage; requests in flight are computed from the request timer (openshift-lab D-0022). The CPU limit is a setting, kube-state-metrics' `kube_pod_container_resource_limits` |
| Histogram | The ages at a move | `http_server_requests_seconds`: each service's latency, the age at done |
| Span | One request's path through the stages | A trace: the receiver, then encryption with its call to Vault, then storage with its two calls |
| Log event | A controller changing state | None yet; a circuit breaker opening would be one |

### From a source's data to the engine's

FlowTime starts at files that someone has already saved: an export, a download, a spreadsheet. How they were fetched is outside FlowTime, and a source needs to know nothing about it. The files of one recording, a bundle, reach the engine in three layers:

| Layer | What it holds | Made by |
| --- | --- | --- |
| Bronze | The source's files as they are, in its own names, units and formats, gaps included, with a note saying what each file is and which period it covers | The source |
| Silver | The same records in one of two shapes: visits, one per piece of work, or readings, a number at a time | FlowTime's shared readers, one per file format |
| Gold | FlowTime's input tables (`input-tables.md`): slices and links, with the visits they were built from, and events if the source has them | One translator per source |

A translator is a short module that says what a source's records mean: what counts as work, which number counts finished work, what a server is. Another source is another translator, and another reader only when it brings a new file format. The engine, the oracle and the pages read gold only, and nothing in gold names a product, a metric or a label. A gap is never filled, also not with 0: the slices it touches are unknown, stay unknown through a replay, and are left out of judging.

Importing a bundle adds its gold to the library, a folder that FlowTime keeps, with a subfolder for each recording: its gold, and a note with its name, its source, the period it covers and when it was imported. The source's files stay where they are, because they are large (one of openshift-lab's recordings is 450 MB, and its slices and links are 42 KB) and are needed again only when a translator changes. Importing the same bundle again, such as a recording that still grows, replaces its entry all at once: whoever reads it gets the old entry or the new one, never a part of each. The subfolders are the only list of what the library holds, so a list can't disagree with them.

### Template and model, side by side

Template, as an author writes it:

```yaml
parameters:
  - name: servers         # value (the default): a const row
    type: integer
    default: 4
  - name: serviceTime     # seconds per request
    type: number
    default: 12
  - name: bins
    type: integer
    structural: true      # resolved when lowering
    default: 12
grid: { bins: ${bins}, binSize: 10, binUnit: minutes }
nodes:
  - id: demand
    kind: const
    values: [100, 100, 100, 300, 300, 300, 100, 100, 100, 100, 100, 100]
  - id: capacity
    kind: expr
    expr: "servers * 600 / serviceTime"   # 600 s in a 10-minute bin
  - id: served
    kind: expr
    expr: "MIN(capacity, demand + SHIFT(processing_queue, 1))"
topology:
  nodes:
    - id: Processing
      kind: service
      semantics:
        arrivals: demand
        served: served
        servers: servers
        serviceTime: serviceTime
        capacity: capacity
        queueDepth: self    # sugar, lowered once
```

Model, as the engine accepts it after lowering:

```yaml
schemaVersion: 2
grid: { bins: 12, binSize: 10, binUnit: minutes }
nodes:
  - id: servers             # from the parameter
    kind: const
    values: [4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4]
  - id: serviceTime         # from the parameter
    kind: const
    values: [12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12]
  - id: capacity            # 200 per bin
    kind: expr
    expr: "servers * 600 / serviceTime"
  - id: demand
    kind: const
    values: [100, 100, 100, 300, 300, 300, 100, 100, 100, 100, 100, 100]
  - id: served
    kind: expr
    expr: "MIN(capacity, demand + SHIFT(processing_queue, 1))"
  - id: processing_queue    # declared, not implied; kind name still open
    kind: queue
    inflow: demand
    outflow: served
topology:                   # labels only
  nodes:
    - id: Processing
      kind: service
      semantics:
        arrivals: demand
        served: served
        servers: servers
        serviceTime: serviceTime
        capacity: capacity
        queueDepth: processing_queue
```

The syntax stays close to today's YAML; only the rules are new. Whether templates may refer to the name `self` lowers to, or must name the queue explicitly, is open.

## Specs and their checks

A spec without a check is the kind of document this repository already has too many of, so each spec is short and paired with a test that fails when code and spec disagree.

| Spec | Defines | Checked by | Starting material in this repository |
| --- | --- | --- | --- |
| Concepts | Per-bin equations, one section per concept, edge cases decided: queue, service (servers and service time), WIP and overflow, dispatch, routing and splits, constraints, retry echo, PMF, `SHIFT` and feedback, classes, derived metrics, invariants | Closed-form properties over generated models; laws; worked examples as readable instances | ADR-0001; `docs/architecture/nan-policy.md`, except that it counts missing inflow to a queue as 0, which here stays unknown; `retry-modeling.md`, `flow-authority-policy.md` |
| Model language | Node kinds and fields, reference rules, one routing authority per split | A CUE schema registered as an aiwf contract, with valid and invalid fixtures; the Rust parser reads the same fixtures | The 13 cross-reference rules listed in `docs/schemas/model.schema.yaml`; E-0023's 94-rule audit, deleted in the May migration and recoverable from git (`d0127eee`) |
| Template language | Typed parameters, structural or value; the sugar and exactly what it lowers to | A CUE contract for the template's shape; snapshot tests for the lowering, template in, model out | The 12 templates; `QueueNodeSynthesizer` and `ModelCompiler` as reference behavior |
| Run folder | Layout, series id format, `run.json`, manifest | A CUE contract per file; a write-then-read round trip; the writer's output checked against the contract | `engine/core/src/sink.rs` |
| Bundle, bronze | The files of one recording, and a note saying what each one is; the source decides the rest | No check on the source: FlowTime reports what a bundle doesn't show | openshift-lab (`lab-data-request.md`), RCAEval, a bank's call records |
| Gold | The input tables, `input-tables.md` | A CUE schema registered as an aiwf contract, with valid and invalid fixtures; what the translators write and what the engine reads are checked against the same fixtures | The rows from three sources in `input-tables.md` |
| Library | A subfolder for each recording, and its note | A CUE contract for the note; an import-then-read round trip | New |
| Session and HTTP | Messages and endpoints, including the graph output with component kinds | A CUE contract for the messages; a state-machine check of the session's states; Playwright tests in the UI | `engine/cli/src/protocol.rs`, `session.rs` |

## Verification

One gate, two kinds of check now and a third later. The builder's Stop hook, CI and a person all run `check`, a short script in the repository that runs `cargo test`, clippy, format, `aiwf contract verify` and the Python oracle's property tests; `check --full` adds cargo-mutants and the broken models. aiwf's own pre-push hook also runs the contract checks.

![The builder agent's Stop hook, CI on every pull request, and a person before review all call one check script. It runs two kinds of check now. Shape: CUE schemas registered as aiwf contracts, with valid and invalid fixtures that the Rust parser also reads; it misses wrong numbers. Meaning: closed forms, laws and a reference evaluator; it misses what no form, law or generated model reaches. A third kind, outlined in dashed amber, comes later: a state-machine check for the session and circuit-breaker modes, when verifier-kit is considered; there is no lifecycle in Stages A to C. Below, deny rules and a CI step let the builder read the oracle's paths but never change them, and check --full uses cargo-mutants and broken models to plant bugs that must be caught.](spec/3-verification.svg)

CUE is the source of truth for shape, and a Rust test feeds the same `valid/` and `invalid/` fixtures to the Rust parser; if they disagree, the build fails. Without that test the repository would again have two validators drifting apart, which E-0023 spent three milestones removing.

verifier-kit is not used. It checks code against state machines, which cover lifecycle, permissions and outputs; its README sends computation to other tools, and its one view for computation, decision tables, is designed but not built. FlowTime's core is arithmetic, and the gate around its oracle is a few plain parts: the script, a required CI check, deny rules, a Stop hook and one CI step on the oracle's paths. A state machine arrives with circuit-breaker modes (D) or the live session (H), and verifier-kit is considered then.

### Where the expected numbers come from

Closed forms per concept are the main oracle; one reference evaluator covers combinations and is trusted only after it passes every closed-form property. Nobody computes grids by hand. The whole oracle side is Python, imports nothing from the engine, and reaches it only through its CLI.

| Source | Covers | Independent because |
| --- | --- | --- |
| Closed forms from queueing theory | Each concept in simple shapes: a queue's growth, peak and clear time; queues in series; splits; WIP limits and overflow; constraints; dispatch; retries; Little's law over a period that starts and ends empty; the Kingman metric against exact M/M/1 | Derived by algebra over the whole run, not bin by bin |
| Laws | Any model: conservation, non-negativity, more capacity never lengthens a queue, renaming changes nothing | They hold for any correct engine |
| Reference evaluator | Combinations with no closed form, such as retries feeding a router in a feedback loop | Written from the spec alone, naive and grid-shaped, small enough to read in one sitting, trusted only after passing every closed-form property |
| C# second opinion | Whatever C# can run | Written by other hands, earlier; see below for when to distrust it |
| The premise check's translators (A3) | Ingestion: the input tables each source yields | Written in Python, before the engine's own exist |

Models come from a property-based generator: seeded so any failure replays, shrinking a failing model to the smallest one that still fails, and owned by the oracle side. Every model it produces must pass the CUE model contract. Worked examples are readable instances of the closed forms: the spike example's peak of 300 is 3 bins × 100 excess.

### The oracle's files

```
oracle/
  examples/                # one folder per concept
    queue/
      spike-drains/
        model.yaml         # in the new model language
        expected.csv       # a row per bin, a column per series
        warnings.yaml      # expected warnings
        derivation.md      # the closed form behind the numbers
        example.yaml       # what it shows, who ratified it
  properties/              # closed forms and laws, with generators
  reference/               # the reference evaluator, once ratified
```

`example.yaml`, whose shape is itself a CUE contract:

```yaml
id: queue/spike-drains
concept: queue
shows: >
  Demand of 300 against capacity 200 builds the queue by 100 per bin;
  it drains by 100 per bin once demand falls back to 100.
derivedFrom: >
  peak = spike bins x (spike demand - capacity);
  clears after peak / (capacity - base demand) bins
checkedBy: reference evaluator, every bin
secondOpinion: C# engine agrees in every bin
ratifiedBy: human/peter
tolerance: { relative: 1.0e-9, absolute: 1.0e-9 }
```

The harness follows five rules:

1. Every series in `expected.csv` must exist in the output. A missing series fails; nothing is skipped silently.
2. Values are compared bin by bin within the tolerance. A failure names the example, the series, the first differing bin and both values.
3. Warnings are compared exactly, as a set of node and code.
4. Extra output series are ignored: an example pins only what someone derived.
5. An example is committed only when its closed form, the reference evaluator and your ratification agree. A disagreement, including one with the C# second opinion, is settled in the concept spec first.

The first rule is aimed at a known failure: today's parity test (`RustEngineParityTests.cs`) skips every Rust series that has no C# series of the same name, so it never compared a queue Rust created.

### Validation against simulation

The simulation suite checks how good the per-bin flow approximation is, not the code. Its standard systems are one queue, two queues in series, a router, and retries with timeouts. It runs on demand, never as a gate, and is built once the queue, routing and retry concepts are specified. Its findings become stated accuracy limits in the concept spec, and its output doubles as synthetic telemetry with known true parameters for the telemetry work.

#### The theory: the fluid limit

FlowTime's per-bin recurrence is what queueing theory calls a fluid model. Work is treated as a continuous flow, so a queue grows exactly as fast as arrivals exceed capacity and drains exactly as fast as capacity exceeds arrivals. A real system is random: arrivals come in bursts and service times vary, so its queue follows a random path.

The fluid limit connects the two. Multiply arrivals and capacity by a factor n and divide the random queue by n; as n grows, the result converges to the fluid path, the way an average converges in the law of large numbers. The random wobble around that path grows only like √n, by the central limit theorem, so relative to the flow it shrinks like 1/√n. In one line: queue ≈ n × fluid path + √n × noise.

![Three panels show the spike model at 1, 10 and 100 times the volume. FlowTime's queue rises linearly to its peak at 60 minutes and falls back to zero at 90. The simulation's average follows it, and the band holding the middle 90% of runs narrows from 79–122% of the peak at 1× to 98–102% at 100×. At 90 minutes, when FlowTime's queue is zero, the simulation still holds 7.0%, 2.1% and 0.63% of the peak.](spec/4-fluid-limit.svg)

The spike model shows it. The middle 90% of simulated runs spans 79–122% of FlowTime's peak at 1× volume, 94–107% at 10× and 98–102% at 100×, narrowing by about √10 at each step.

**Where the gap concentrates.** A queue can't go below zero, so wherever the fluid path sits at zero, randomness only adds: the average of max(0, X) is larger than max(0, the average of X). At the moment a backlog clears, the queue's accumulated randomness is close to normal, with variance σ² = Σ (arrival rate + service rate) × duration over the busy period, and the average of its positive part is σ/√(2π), about 0.4σ. For the spike, σ² = (30 + 20) × 30 + (10 + 20) × 30 = 2,400 at 1×, so theory predicts 19.5 items still waiting where FlowTime says zero; the simulation shows 21.0. At 10× the prediction is 61.8 and the simulation shows 61.6; at 100×, 195 and 188, within one standard error over 1,000 runs. This closed form can be one of the simulation suite's own checks.

**At steady load.** Below capacity the fluid queue is zero at any load, but a random queue holds ρ/(1 − ρ) items on average, where ρ is arrivals divided by capacity (one server, random arrivals and service times: the M/M/1 queue). The simulation lands on that curve.

![Average number of items in a one-server system against load. FlowTime's queue is zero at every load below capacity. Queueing theory's curve, rho over one minus rho, rises slowly and then steeply near capacity, and the simulation's points at loads 0.5, 0.7, 0.8, 0.9 and 0.95 sit on it; a table beside the chart lists the simulated and theoretical values.](spec/5-steady-load.svg)

Counted in items, that queue does not grow with volume when one server simply gets faster, so at high volume it is small next to the flow. Counted in time it does not shrink: an item spends 1/(1 − ρ) service times in the system at any volume, 10 at a load of 0.9 and 20 at 0.95, and that is what latency targets feel. It grows without bound as load approaches capacity: 9 items at 0.9, 19 at 0.95, 99 at 0.99. That is where the flow model is least reliable. FlowTime's Kingman metric is its tool for that wait, and it needs the variability of arrivals and service as input: today it takes it from PMF nodes and treats constant series as having none. When volume comes from more parallel servers rather than a faster one, a different regime applies (the many-server, or Halfin–Whitt, regime); that is a question for the simulation suite and is not measured here. Tails such as p99 stay outside what a flow model predicts at any volume.

**Two services in series, near capacity.** A more realistic case shows the size of the gap. Service A feeds service B, which is 10% faster. Demand rises from 75% of A's capacity to 90%, then 95%, exceeds it at 105% for 30 minutes, and recedes. FlowTime (the Rust engine on the same model) reports no queue at A except during the overload, and never a queue at B. The simulation holds 9 items at A at 90% load and 16 at 95%; during the overload it holds 54 to FlowTime's 30; when FlowTime says A has cleared, it still holds 35; and B, which FlowTime never shows queueing, holds 2 to 9 items throughout. This is not a defect in the engine, which computes the fluid model exactly. It is the fluid model's blind spot, and it sits where most production systems run, between about 70% and 95% of capacity. FlowTime therefore carries variability as an input and estimates waiting per bin (decision 13, and Variability under The model language); the simulation suite's main job is to judge those estimates.

### The C# engine as a second opinion

The C# engine stays runnable in the archived repository and is consulted while examples are derived. A disagreement with it is a question for the concept spec, settled there and never in C#'s favor by default. Nothing is captured from it, and nothing in the new repository depends on it. Its arithmetic holds up where it can be checked independently, but it records current behavior, not correct behavior, and these problems are known:

| Problem | Where | Evidence | For a second opinion |
| --- | --- | --- | --- |
| A convolution estimate of backlog is added to a queue's inflow, so backlog is counted twice; each queue peaks 2.8 times higher than the same recurrence without it | `it-system-microservices`, `manufacturing-line`, `network-reliability` | measured | Don't use these templates' results as a reference |
| C#'s own conservation check fails (`edge_flow_mismatch_incoming`, 6 warnings): splits are written as arithmetic in the consumer while edges keep weight 1 | the three above and `transportation-basic` | measured | Treat their split values as suspect |
| Capacity, processing-time or served-count series are missing, so utilization or service time can't be computed for some nodes | `supply-chain-incident-retry`, `transportation-basic-classes` | measured | No opinion on those metrics |
| Constraint allocation and WIP-overflow routing are never applied on any run path; no template exercises either | engine | from code; measured for the templates | No opinion at all on constraints or WIP limits |
| Crash in a feedback loop when the queue has a constant loss series | engine | measured | Leave the loss out, or skip C# |
| `flowtime run` crashes on `queueDepth: self` | engine | measured | Write the queue as an explicit node |
| The orchestration path fails on `supply-chain-incident-retry` (duplicate key in `EdgeFlowMaterializer.BuildEdgeFlowSeries`, `EdgeFlowMaterializer.cs:27`) | engine | measured | Use `flowtime run` for that template |
| The test suite's warning baseline doesn't match today's runs (8 expected and 3 raised on `transportation-basic-classes`) | `TemplateWarningSurveyTests.cs` | measured against the code's table | Unexplained; don't rely on it |

So the closed forms and laws must cover everything the templates don't exercise and C# can't vouch for: a constraint that binds, WIP limits and overflow, dispatch schedules, retries and feedback loops.

## What crosses over

![Left, today's repository with sizes in production lines; right, the new repository. The Rust evaluator, plan and expression parser (885 lines) are copied, then reworked. The Rust model and compiler (2,071 lines) are rewritten against the model spec. The 12 templates are rewritten in the new template language as acceptance tests. The C# engine (15,014 lines) is consulted as a second opinion while deriving examples, never as a gate. Selected pages of the Svelte UI and dag-map are ported once the API settles. ADR-0001, the concept docs and the schema's rules become specs with checks. The .NET services, CLIs and TimeMachine (30,989 lines), the Blazor UI (32,812), the C# tests (62,056) and about 813,000 words of docs and plans stay behind in the archived repository.](spec/6-what-crosses-over.svg)

Only about 3,000 lines cross over as code. The rest crosses as tests (the templates) or as specs. What survives as code is the formula layer: expressions, operations over series, parameter overrides and the bin-by-bin loop, with the tests that pin their edge cases. How a service is modeled, latency and the compiler are new.

## What is known and what isn't

The design rests on the claims below. Some are settled by measurement; the others are open, and the order of work places a step to settle each before much is built on it.

| Claim | Evidence | Settled by |
| --- | --- | --- |
| The per-bin recurrence computes the fluid model exactly | Measurements: Rust test suite; closed-form property | Settled |
| At high volume a random queue follows the fluid path, so a deterministic engine is right for overload | Measurements: simulation, spike model | Settled for one queue |
| Below capacity, waiting follows queueing theory's formulas for the load, the servers and the variability | Measurements: simulation, steady load | Settled for one server at steady load; several servers not measured |
| Per-step waiting estimates stay accurate while load changes | Not measured; Measurements: two services in series shows the gap they have to close | B3: the simulation suite states the accuracy between 70% and 95% load |
| Held workers, timeouts, retries and wasted work can be computed step by step | A toy model only (`evidence/toy/` and the Census Engine page), which also shows that the step has to be short enough for a timeout to be expressed and for forward-only stepping to settle | C1 to C3, against the lab and its simulation |
| The wait under a CPU limit follows from the load, the limit and the work per request | Partly: also from how much that work differs and from the time each core saves. Within A2's bounds in 91% of its combinations, too short in the rest. In the lab it passes A3's mark at the receiver and misses it at storage | B4, if a replay passes the mark |
| A model derived from a run's telemetry explains the run | Partly, on a bank's phone calls: waits and give-ups grow with load, but the computed waits are too short below the agents' capacity and too long beyond it (Measurements). Partly on the lab's ramp too, on a recording nobody had opened: the receiver's times pass a mark that was fixed first, and storage's don't (A3) | B4 (a derived replay); B6 (a prediction for a setup never run) |
| Following the work shows where an incident loses its time, without a model | Yes, on one incident with a known cause: after the fault, callers of the delayed catalogue lose 203 ms a call instead of 2.6, and no other place whose loss is known loses over 1 ms a call more. Three places keep no records, and their callers wait at most 0.1 ms longer than before (`premise-check/shop.py` and the `links.csv` it writes, 2026-12-26) | A1's page, for a reader who doesn't know the shop |
| The approach carries beyond one small synchronous system | Not measured; B3's paper systems check only that the state layout fits | A4, for showing; D and E, for calculating |
| Tracking each queue's spread gives usable approximate percentiles | Not measured | Once decision 13's spread tracking exists, judged by the simulation suite (telemetry-analysis F4) |
| A day at steps of a second or less, for dozens of components, runs fast enough | Not measured | When a need arises (Future directions) |
| A whole day opens within 1 second, and a step of the time slider takes at most 0.1 second | Not yet. With a recording of 24 minutes repeated 60 times (8,640 slices, 7 places), A1's page opens in 0.8 seconds and takes 0.27 per step; the page with the drawings takes 1.8 and 0.09 (headless Chromium, one run, 2027-01-01) | B2 |
| A simulation is fast enough to run when a setting is let go | Partly: 10 minutes of one made-up service take 0.8 seconds at 80 requests a second and 1.6 at 130 (Python, one run, 2027-01-01). Several services and heavier traffic are not measured | The first what-ifs (direction G) |

## Order of work

Show, then explain, then predict. The first result is a page that shows what happened in a real incident by counting the work that flowed, which needs no model and is useful by itself (A1). Next comes a model derived from telemetry that replays what happened, before templates or a full UI exist. Where it disagrees with the recording is its most useful result, because that shows what to look at next. For the model, two sources of telemetry go through the same code: openshift-lab (`github.com/23min/openshift-lab`, private), a small real system that runs load tests and emits metrics and OpenTelemetry traces, and a simulation of it whose true parameters are known. Each step ends on a check a machine can run, and the oracle for each concept exists before its Rust does.

### Stage A: an incident shown, then the premise check

Needs no new repository. A1 shows what happened in a real incident. A2 and A3 ask the question the model rests on: does a flow model explain what a real system did? Each part is reused in Stage B. Its code lives in `rewrite/premise-check/` and moves with `rewrite/` at B0.

1. **A1 An incident, shown from its recording.** RCAEval's recording of an online shop whose product catalogue was delayed on purpose is translated into the input tables, and one page shows the shop's services, the work that flows between them and where the time goes, from the tables alone. No model is involved. The tables fit any source: `input-tables.md` shows them filled from a bank's call centre, the same shop and openshift-lab, none of which is asked to change what it records.
   *Done when* the page names the delayed catalogue, and nothing else, in every slice of the fault. Before the fault it names a place only where work took more than twice as long as usual: in this recording one slice of ten seconds, because of the cart.
2. **A2 The service, in Python.** A small program, standard library only, that computes services step by step: servers, service time and variability (decisions 13 and 14), each queue's wait from the standard formulas, the wait under a CPU limit from the allowance that Linux hands out, synchronous calls in order (rule 8), and people who give up waiting. The closed forms and laws it uses are checked by pytest tests, the laws as Hypothesis properties.

   The wait under a CPU limit is checked against a made-up service: a simulation in which the arrivals, the work per request and the limit are all chosen, so the right answer is known. It hands out CPU time the way Linux does: an allowance for every tenth of a second, which the cores take in pieces. A core stops when it has used up its own and the allowance is gone, and an idle one keeps up to 1 ms for later. A2 computes the wait from the load, the limit, the work per request and how much that differs between requests, with no constant fitted to the simulation's results.
   *Done when* every assert passes, and at steady loads from 10% to 90% of the limit the computed mean wait is within 25% of the simulated one, or within 1 ms where that is under 4 ms, in at least 95% of the combinations that `M-0076` lists.
   *Missed* on 2026-12-30: 147 of the 162 are within the bounds, which is 91%. In the others, all at a limit of 0.2 cores, the computed wait is too short. A3 runs the simulation beside it, so that a miss there can be traced to the formula or to the lab.
3. **A3 The replay.** Replay a recording of the lab under load with A2's program, from the input tables. The lab is real, and what it can do is known: its CPU limits are set.

   The pass mark is fixed before the replay runs: **FlowTime has to clearly beat a simple guess, on data nobody has opened.**
   - **The data.** The program is built on one recording of a ramp and judged once on another of the same ramp.
   - **What FlowTime is given.** From the judged recording, only the work that arrived in each slice and the servers there were. How much the work varies was measured in an earlier recording, and the rest comes from the other one of the two. The time that work takes without waiting is the average over the slices in which a service uses less than half its CPU limit, because hardly anything waits there. The CPU time per request is that of the slices from half the limit up, because that is where the waits arise, and a request needs less CPU the busier the service is.
   - **The simple guess.** That same time without waiting, at every load, as if load changed nothing.
   - **A perfect model.** Part of what happens in a single slice is chance, such as three long requests coming together, which no model can know. The judged recording is played out at random many times by A2's made-up service, with exactly as many arrivals in each slice as FlowTime is told. A perfect model answers with the average of those random recordings, and its error is how far they are from it on average.
   - **The mark.** FlowTime gets at least halfway from the simple guess to a perfect model: for each service's mean time, its average error is at most midway between theirs. A slice counts by the work that arrived in it, and one with unknown values is left out. If the guess is no worse than a perfect model, the data cannot tell them apart, and the result is recorded as untested.
   - **Which services.** Each one gets a result of its own. The receiver and storage are judged. Encryption is listed only: at the ramp's highest load its requests hardly wait, so its result would say nothing.
   - **The simulation beside it.** The made-up service is set against the same mark, once knowing only how many requests came in each slice and once knowing when each one came. It doesn't count for the result. It says where a miss comes from: if only the formula misses, the formula is too rough; if both miss, the lab does something that neither knows.
   - **Slices near the limit.** Between 90% and 110% of the limit a small error in the load changes the wait many times over, so these slices are listed and not judged.

   The real and the computed values are listed side by side, largest difference first.
   *Done when* the result is recorded against the mark, with its largest differences. A miss is a finding: it says what the model lacks or what the recording doesn't tell.

   **What the result means for B3** is fixed before the judged recording is opened. The lab's test covers one thing, the wait under a CPU limit, so its result only decides whether that calculation is good enough to use. It doesn't change how FlowTime calculates anything else, and every recording can be shown whatever the result.
   - **The formula passes at both the receiver and storage.** B3 uses it.
   - **The formula misses at either, or either is untested.** B3 uses it for the quick estimate, shown with the error measured here. The final answer comes from a simulation of the limit, if A2's made-up service, told only what the formula is told, passes the same mark at both. Otherwise the estimate is also the final answer, and keeps its error.
   - **Neither passes at both.** Predictions that rest on this wait, B6's among them, are held back until the cause is known or a replay in B4 passes the mark.
   - **Other waits,** such as for an agent or for a message's turn in a queue, follow decision 13: formulas first.

   **The result, on 2027-01-01: the receiver passes and storage misses.** The formula is off by 0.28 ms a request at the receiver, with the mark at 0.41, and by 0.46 ms at storage, with the mark at 0.31. The simulation passes at the receiver and misses at storage too. So neither passes at both: B3 uses the formula and shows it with this error, and predictions that rest on this wait are held back. Most of both errors is time that the calculation doesn't expect at 80 requests a second and more. In each one's worst ten seconds the calculated time is 1.5 ms a request too short at the receiver and 2.0 ms at storage. Looked at afterwards, storage needed 7% more CPU per request than in the recording it was learned from. With its own value the simulation passes there and the formula just misses: 0.364 ms against a mark of 0.360. `M-0074` has the numbers.

   **A bank's call centre, tried first, is not a pass.** On the calls of January 1999, the wait missed the mark in both halves of the month, for all 25 combinations tried of two settings that had to be chosen; the share of callers who give up passed it for about half of them (Measurements). The computed waits grow with load, as the real ones do, but are too short below the agents' capacity and too long beyond it. The recording doesn't say how many agents were on duty, so that had to be estimated from their calls, and a miss can't be traced to the model or to the estimate. The calls of February 1999 stay unopened. With the agents still unknown they can't settle the question either, but they can show whether a later version comes closer.
4. **A4 A process outside IT, shown.** In none of the recordings so far is work passed on without anyone waiting for the answer, as most work between people is. A public recording of such a process is translated into the input tables, with what the Python still lacks for it, and A1's page shows it. The candidate is a bank's 13,087 loan applications ([BPI Challenge 2012](https://doi.org/10.4121/uuid:3926db30-f712-4394-aebc-75976070e91f)). Its work items say when they joined a queue, when someone took them and when they were released, so the waits are measured. Calculated waits are not judged: its description doesn't say how many people were available, which is what left the call centre's result open. Its terms ask to name the source, allow non-commercial use only, and ask that 4TU is told of any publication based on it.
   Three things that other sources will have too are settled here, and written down in `input-tables.md`:
   - **Opening hours.** Nights and weekends are not waiting for a person who is at work.
   - **Waiting for the customer.** The recording doesn't mark it, so the page says that it can't tell this from waiting for the bank.
   - **Coming back.** An application often returns to the same step. Each return is work of its own there, and still belongs to the same application.

   A loan office is also simulated, with a known number of employees. The waits FlowTime calculates for it are compared with the simulated ones, against a mark that is fixed first. This shows whether the calculation holds for work that is passed on, not whether people work that way.

   A4 is best done before B1, which builds the tables in Rust, but doesn't hold it up; B3 waits for it.
   *Done when* the tables hold the process without a column made only for it and without an invented value, one application can be followed from start to finish, also where it returns to a step, the page points at the step where work waited most, as counted directly from the source's file, and the result of the simulated office is recorded against its mark.

### Stage B: the first useful slice

Needs the new repository. B1 and B2 need no model: they follow A1, whether or not A2 and A3 are done. B3 waits for A4.

1. **B0 New repository, gate first.** Starts once aiwf ships the fewer-planning-commits path that its E-0100 models (decision 2). Generate the devcontainer with devcontainer-kit (answers below), create the Cargo workspace, run `aiwf init`, install the CUE recipe, and set up the gate (decision 4), with the oracle under its guarded paths. Move `rewrite/` in, with `E-0028` and its branches if the formula test isn't finished, and copy the formula layer: evaluator, plan and expression parser. Tag this repository, point its README and GitHub description to `flowtime2`, and archive it read-only under its name `FlowTime`, so no link to it breaks, keeping it runnable for second opinions.
   *Done when* a failing test, a fixture the schema wrongly accepts, and a builder change to an oracle path each fail the pull request.
2. **B1 Ingest and flow accounting.** Take a bundle to gold through the three layers, and add it to the library: one reader per file format, with Prometheus's and Elasticsearch's answers first, and one translator per source, with A1's three first. A3's Python translators check these from the oracle side. Balance each place's flow on gold, with no model (telemetry-analysis F1's adapters, F7, F2's first half). Gold follows a piece of work from place to place, also when it isn't finished yet, and says what each place is, which group it belongs to and which places share their servers (`input-tables.md`). If a source says what else happened, such as a new version going live, that is kept as events. A made-up clinic tests this: patients are passed on, one doctor serves two places, and some patients are still waiting when the recording ends.
   *Done when* its gold from each source passes the gold contract and matches A3's to rounding in the columns A3's has, the clinic's gold shows each patient's whole way and who is still waiting, its shared doctor is counted once, the shop's gold has the moment its fault was caused as an event, the lab's links equal its call path (rule 8), and every imbalance is listed and explained.
3. **B2 Page, telemetry only.** A1's page, grown to any recording in the library. `flowtime` serves it: one page that lists the recordings and draws the gold of the one you choose, with the topology from the data, a time scrubber and per-hop charts, in SVG. The server only reads: it answers which recordings there are and what the gold of one says, and only on the computer it runs on. `flowtime` can also write the page of one recording as a single file that opens without the server, to send to someone. The page points at the places where work waits, and not only at those whose own work got slower: in a made-up clinic where one of two doctors leaves, A1's page never points at the doctor, although 58 to 100% of each half hour's waiting that afternoon is there. Events are marks on the timeline, with their text and place. The page says that they happened then, and never that they were the cause.
   *Done when* a browser test chooses between two recordings and scrubbing moves every view; a recording imported while the server runs is listed after a reload; the single file shows the same as the page; a whole day opens and scrubs as fast as decision 18 says; an event is marked at its time in every view that shows time; and for that clinic the page points at the doctor.
4. **B3 The service: oracle, then engine.** First the oracle, seeded from A2's program: the concept spec for a service (decisions 13 and 14, rule 8) with its closed forms, laws and 3 to 5 worked examples as oracle files, at least one of them from outside IT, such as a call centre, and the reference evaluator. One discrete-event simulation, configured as one service, as two in series, and as the lab: its services, CPU limits, thread pools and calls in order, and k6 with its cap on virtual users and its request timeout. As the lab it writes input tables and records its true parameters. The C# engine is consulted as a second opinion, and each disagreement is settled in the concept spec. Two systems the lab doesn't have are written in the model language on paper, a message queue between two services and a database connection held through a transaction, to check that the state layout leaves room for queues and held resources. Then the Rust, with each service's state shaped for counts by stage and age so that mechanisms can be added later.
   *Done when* the reference evaluator passes every closed-form property; the simulation as the lab matches the lab's per-hop latencies at its lowest load within 25%, or within 1 ms where the lab's mean is under 4 ms; both paper systems are written, with any change they force recorded in the concept spec; and every closed-form property, law and worked example passes in Rust, the engine agrees with the reference evaluator, and the simulation suite states the concept's accuracy between 70% and 95% load.
5. **B4 Derive and replay.** Build a model from gold: servers and service times from its quantities, demand from its arrivals. Replay the run and report residuals per hop and bin (F1, F2). The receiver's CPU per request fell from 2.39 ms at 10 to 40 a second (openshift-lab D-0030) to about 1.25 ms at 160 (D-0033), so a service time taken at low load alone puts the knee near half its measured rate; the derivation accounts for that difference.
   The lab exports bundles for three ramps and a jump from idle, repeating D-0033's conditions on the lab as it runs now.
   *Done when* the parameters derived from the simulation's bundles match its true ones and their residuals stay within tolerance; the lab's bundles get residuals reported, largest first; and each of D-0033's three unexplained behaviors (bursts in the receiver's latency, baselines that differ between ramps, more CPU per request after idle) shows as a residual at its time and service, or is recorded as not recurring. Explaining them is not required: each explanation arrives as a mechanism, the way Stage C's do.
6. **B5 Page, model and telemetry.** Telemetry as dots, the replay as lines, residuals marked. The page also shows two entries of the library beside each other, such as last week and this week, or a recording and a what-if.
   *Done when* a browser test shows a replay beside its telemetry and the largest residual is marked, and another shows two recordings beside each other.
7. **B6 First prediction.** Predict a setup of openshift-lab that has never been run, chosen once B5 is done, which changes only what the model already describes: the receiver's CPU limit or its number of copies, for example. The lab's current setup already has a measured knee (openshift-lab D-0033). The prediction states the knee, the order in which hops saturate and the latency at each step of a ramp, and is committed before the ramp runs. The lab needs a way to change CPU limits or copies between runs, which openshift-lab's E-0008 lists as tooling it lacks.
   It rests on the wait under a CPU limit, so after A3's result it waits until the cause of the miss is known or a replay in B4 passes the mark.
   *Done when* the ramp's result is compared with the committed prediction and the comparison is recorded; a miss names what the model lacks.
8. **B7 An AI describes the system.** A skill reads openshift-lab's code, manifests and configuration and writes the model, citing the file and line behind each value, then validates, evaluates and revises it against the residuals. A cited value counts as configured, an uncited one as assumed.
   *Done when* its model is compared with B4's derived model and each disagreement is explained: a misreading, configuration that isn't what runs, or a mechanism the configuration doesn't show.

### Stage C: incidents, one mechanism each

Each incident is designed in openshift-lab with its settings known, predicted before it runs, then run, replayed and explained. A mechanism's closed forms and simulation checks come before its Rust, and it is accepted when it shrinks the residual on the lab's incident and recovers the true parameters from the simulated one. The telemetry-analysis spec's coverage map records each one.

1. **C1 Held workers.** A slow dependency holds the receiver's threads for the length of each call, until its thread pool (200 threads and a queue with no limit, openshift-lab D-0022) is full and requests wait at the receiver while its CPU has room (F3, blocking calls). The thread pool joins the service concept here. The lab needs a way to slow a dependency during a run, which openshift-lab's E-0008 leaves to a later epic; the fakes are the natural place for it.
2. **C2 Timeouts and retries.** A client timeout with retries on the call to encryption, under load (F3).
3. **C3 Wasted work.** The same, where the called service keeps working on calls whose caller gave up: the metastable case (F3). Whether the lab's services keep working after the caller gives up is to be checked.
4. **C4 Counterfactuals.** Replay an incident with one setting changed, predict the outcome, then run that setting in the lab.

*Done when* each mechanism passes its closed forms, recovers the simulation's truth and shrinks the lab's residual, and each counterfactual's prediction is compared with the lab's run.

Not in Stages A to C: templates and the template language, the HTTP API beyond what B2's page reads, the live session, the full UI, sweeps and optimization, request classes, autoscalers and modes, variability levels above 1, and what-ifs computed in the page.

### Next: D, more mechanisms

Parallel calls and joins, asynchronous hand-offs and message queues, circuit breakers and other modes, autoscalers, rate limits, caches and batching. Each arrives the way Stage C's do: an incident designed in the lab, its prediction, its replay.

### Future directions

A note, not a plan. These follow as needs arise, in no fixed order.

- **E More systems:** several request types (classes), a system of a different shape, a system too large for one picture, where a group of places is drawn as one until you open it, and production telemetry, where spans are sampled and formats differ.
- **F Authoring:** the template language, for systems that don't exist yet, lowered to the model language, with the 12 templates as its acceptance tests once the mechanisms they use exist; and the AI skill grown up.
- **G Analysis:** what-ifs with a quick estimate and a simulation (decision 17), uncertainty bands, the coverage map, competing mechanisms, and sweep, sensitivity, goal-seek and optimize.
- **H Interaction:** the engine in the browser for live what-ifs, the animated view, then the rest of the HTTP API, the session and a full UI; what the Svelte UI keeps is decided here (decision 9).
- **I Live:** telemetry streaming in, the model kept aligned with the present, and projection forward.

Also waiting for a need: chunked evaluation, an MCP server, the capacity-aware allocator (G-0038) and deployment. The cost of a day at steps of a second or less for dozens of components is not measured.

## Devcontainer

Generated by devcontainer-kit.

| Answer | Value | Why |
| --- | --- | --- |
| `languages` | `rust`, `python`, `go`; `node` when the UI returns | Rust for the system; Python for the oracle side; Go to build CUE; Node for the Svelte UI when it returns (direction H) |
| `aiwf` | `true` | Planning, contracts and the pre-push contract check |
| `siblings` | `flowtime-vnext`, read-only | The archived repository beside the new one, for edge cases. Running C# as a second opinion needs .NET, which this devcontainer leaves out, so that happens in the old repository's devcontainer |
| `readonly_data` | `openshift-lab-dev` | The lab's exported runs, mounted read-only (`lab-data-request.md`) |
| `ports` | The new binary's HTTP port; `5173` when the UI returns | One service replaces 8081 and 8090 |
| Open | How `cue` gets installed | devcontainer-kit has no CUE option: a Go install step, an apt package, or a new kit option |

## Risks

| Risk | How it shows up | Guard |
| --- | --- | --- |
| Second-system effect | The new design tries to fix everything at once | Stages A to C only, D next; the future directions wait for a need |
| Lost edge cases | Behavior that 62,000 lines of C# tests pinned silently changes | The schema's rule list; closed forms and laws for every concept; the archived repository and its C# engine stay available |
| A spec that is complete and wrong | Code and spec agree, and both are wrong | Closed forms derived independently of any evaluator; laws; validation against simulation, and later real telemetry |
| The builder grades its own work | Tests written to pass, as with the parity test that skipped what it couldn't compare | Oracle files the builder never edits; each new test seen failing first; planted bugs in `check --full` |
| Prose regrows | Plans and docs outnumber code and drift from it | Docs are the specs plus one architecture page; plans live only as aiwf entities |
| A long stretch with nothing to show | Usefulness is untested until late | A real incident on a page at A1, the premise check at A3, any recording on that page at B2, a derived replay at B4 and a checked prediction at B6 |
| The simulation shares a mistake with the spec | The lab simulation and FlowTime agree, and both are wrong | The simulation is written from the lab's code and checked against the lab's baseline before use; the lab itself is the final check |
| One kind of system | openshift-lab is synchronous, with one request type on one path, so message queues (decision 6), routers (decision 7), fan-out and asynchronous hand-offs meet no real telemetry until D or E | The simulation suite checks them meanwhile; B3's paper systems check that the state layout fits them; D adds them to the lab one at a time |
| A noisy lab | Runs differ because CRC shares one iMac with k6 and everything else | Repeated runs; residuals read against the spread between runs |
| CUE and Rust drift apart | The schema accepts a model the Rust parser rejects, or the reverse | One fixture set read by both; a disagreement fails the build |

## Open decisions

- **The backlog row's kind name:** `buffer` would keep it apart from the `queue` component.
- **Whether templates may refer to the name `self` lowers to,** or must name the queue explicitly.
- **What the UI keeps:** decided in direction H.
- **What B2's page is written in:** plain JavaScript, as A1's page is, or Svelte, as today's UI is. Settled before B2 starts, because the full UI may grow from that page.
- **How B2's browser test runs:** Playwright for Python, as A1's does, or Node.
- **How B2 shows what is shorter than a slice:** in the lab's capacity run, `loadtest-20261227T214958Z`, one service stopped completely for 0.2 to 0.5 seconds eight times. In A1's page those slices of ten seconds are redder than the ones beside them, and nothing says that work stood still.
- **What B2 says about the wait before the first service:** a service's record starts when it starts on a request, so the page's start-to-finish time leaves out how long requests waited before that. In the same run, at 160 requests a second, the middle request took 18 ms by the first service's record and 50 ms for its sender.
- **How often a what-if is simulated for one answer:** one run is one way the day could have gone. Several runs give an average and a spread, and take longer.

## Measurements

Taken 2026-10-17 on commit 412467e0, in this repository's devcontainer (Linux; .NET SDK 10.0.401 targeting net9.0; cargo 1.98.1; Node 24.21.0). The scripts, and the model files they read, are in `evidence/measurements/`, indexed in `README.md`; entries without a script were single commands, and each entry says what was run. Figures 1 to 3 in `spec/` show the proposed system; Figures 4 and 5 chart the simulation entry below; the sizes in Figure 6 come from the last entry.

- **Rust test suite.** `cargo test --release` in `engine/`: 218 passed, 0 failed.
- **Every model in the repository through both engines.** 75 files through `flowtime run` (C#) and `flowtime-engine eval` (Rust):

  | Source | Files | C# runs | Rust runs |
  | --- | --- | --- | --- |
  | Generated from the 12 templates (`flow-sim generate`) | 12 | 12 | 2 (7 fail on the queue node, 3 on the router form; each file's byte-order mark also has to be removed first) |
  | `engine/fixtures/` | 21 | 2 | 14 |
  | Svelte samples | 8 | 5 | 8 |
  | Blazor models | 7 | 6 | 7 (the seventh is invalid on purpose; Rust accepts it) |
  | `examples/` and `fixtures/` | 17 | 4 | 7 (`examples/m0.const.yaml`, the README quickstart, fails in both) |

- **Four ways to write the same queue,** each through both engines: an explicit node in `nodes[]` runs in C# only; a queue implied by the topology and never referenced runs in both, identical in every bin; a queue implied and referenced by name runs in Rust only; `queueDepth: self` crashes `flowtime run` and makes Rust name the queue column `self`.
- **Where each engine reads its own form, they agree:** a demand spike and a `SHIFT`-based backpressure loop gave identical series in both.
- **Both C# paths over the 12 templates** at default parameters and declared seeds (`flowtime run`, and the Sim orchestration endpoint run locally): on the 11 where both succeed, every shared series is identical in every bin; orchestration adds 6 to 47 edge series per template, needs an explicit `rng.seed`, and fails on `supply-chain-incident-retry`.
- **Double counting.** With the templates' `outputs:` filter removed, every queue whose inflow includes a `_carry` series was re-run as the same recurrence without it: `it-system-microservices` peaks at 11,552 against 4,122, `manufacturing-line` 10,878 against 3,905, `network-reliability` 8,521 against 3,087.
- **Constraints and WIP.** The only template declaring constraints (`dependency-constraints-attached`) sets each constraint's capacity equal to its demand, so none binds; no template uses WIP limits.
- **Closed-form property.** A generator built 300 random single-queue spike models (6 to 40 bins; base demand below capacity below spike demand; random spike start and length) and ran each through `flowtime-engine eval`. Every bin of every model matched the closed form: growth of (spike demand − capacity) per bin during the spike, drain of (capacity − base demand) per bin after it, never below zero. With the backlog removed from the served formula, all 300 failed, each naming its first wrong bin.
- **Simulation, spike model.** The spike model as an M/M/1 queue (capacity 20 per minute, demand 10 rising to 30 per minute from minute 30 to 60), queue length sampled every minute, demand and capacity scaled together:

  | Volume | Runs | Simulated mean at the peak, against FlowTime | Middle 90% of runs at the peak | Still waiting at 90 min, simulated | Predicted, σ/√(2π) |
  | --- | --- | --- | --- | --- | --- |
  | 1× | 4,000 | +0.76% | 79–122% | 21.0 items, 7.0% of the peak | 19.5 |
  | 10× | 2,000 | +0.09% | 94–107% | 61.6 items, 2.1% of the peak | 61.8 |
  | 100× | 1,000 | −0.01% | 98–102% | 188 items, 0.63% of the peak | 195 |

- **Simulation, two services in series.** Service A (capacity 20 per minute) feeds B (22 per minute). Demand per 10-minute bin is 150, 180, 190, 210, 190, 180 and 150 items, each phase lasting 30 minutes and the last 60. FlowTime from `flowtime-engine eval`; simulation a tandem M/M/1, 2,000 runs. Queue at A at the end of each phase, FlowTime against simulation: 0 and 2.9 (75% load), 0 and 9.1 (90%), 0 and 15.8 (95%), 30 and 53.6 (105%), 0 and 35.5 (back to 95%), 0 and 14.9 (90%), 0 and 2.9 (75%). Queue at B: FlowTime 0 throughout, simulation 2.1 to 9.0.
- **Simulation, steady load.** M/M/1 with capacity 1, run for 4 million time units at each load, the first 5% discarded: average items in the system 1.00, 2.34, 4.00, 8.79 and 20.01 at loads 0.5, 0.7, 0.8, 0.9 and 0.95, against theory's 1.00, 2.33, 4.00, 9.00 and 19.00.

- **A bank's phone calls** (2026-12-26, Python 3.12). The waits and give-ups in each half of January 1999, worked out from that half's arrivals and agents on duty, five minutes at a time, with habits learned from the other half. The agents on duty are an estimate: each counts from their first call to their last, silences of more than 20 minutes aside, and the 490 answered calls without an agent's name don't count. The simple guess is the other half's average for the same half hour of the day. Waiting counts in the half hour in which it happens. The errors are averages per call:

  | | Simple guess | Perfect model | Halfway, the mark | FlowTime | |
  | --- | --- | --- | --- | --- | --- |
  | Wait, days 1 to 16 | 23.82 s | 13.01 s | 18.41 s | 20.55 s | fail |
  | Wait, days 17 to 31 | 23.00 s | 12.27 s | 17.63 s | 18.94 s | fail |
  | Give up, days 1 to 16, per 100 callers | 7.51 | 3.70 | 5.61 | 5.32 | pass |
  | Give up, days 17 to 31, per 100 callers | 7.47 | 3.58 | 5.53 | 5.30 | pass |

  With FlowTime's own answers as the perfect model's, the mark for the wait would be 19.08 seconds in days 17 to 31, which FlowTime passes, and 19.62 in days 1 to 16, which it doesn't. Those answers carry an error of FlowTime's: it takes the number of arrivals as uncertain although it is told it.

  Over a whole half, waits average 39.6 seconds against a computed 38.9 in days 1 to 16, and 34.5 against 33.8 in days 17 to 31. That agreement is no evidence: the 20 minutes and a pause of 10 seconds between an agent's calls were chosen to give it. With breaks from 10 to 60 minutes and pauses from 0 to 20 seconds, 25 combinations, the wait fails in both halves every time; give-ups pass in both halves in 12 of them. By load, the computed waits are too short below the agents' capacity and too long beyond it:

  | Load, days 1 to 16 | Wait, real | FlowTime | Simple guess | Give up, real | FlowTime | Simple guess |
  | --- | --- | --- | --- | --- | --- | --- |
  | under 50% | 9.7 s | 9.1 s | 17.7 s | 2.1% | 2.6% | 3.9% |
  | 50 to 65% | 19.1 s | 15.1 s | 24.4 s | 3.6% | 4.2% | 6.1% |
  | 65 to 80% | 31.4 s | 25.6 s | 33.7 s | 6.8% | 7.2% | 9.0% |
  | 80 to 95% | 46.4 s | 36.9 s | 39.1 s | 12.4% | 10.4% | 10.9% |
  | 95 to 110% | 59.9 s | 55.9 s | 40.6 s | 16.3% | 15.7% | 11.7% |
  | over 110% | 79.4 s | 110.7 s | 43.9 s | 28.5% | 31.1% | 14.9% |

  Days 17 to 31 show the same pattern. FlowTime also takes talk times to vary as an exponential distribution does; January's vary more, with a squared coefficient of variation of 1.56 against 1.

- **Sizes.** `wc -l` on production code, tests excluded: Rust engine logic 3,204; Rust artifacts, CLI and session 1,723; C# Core 15,014; Blazor UI 32,812; Svelte UI 15,916 (pages: analysis 1,826, time-travel 1,379, what-if 709, run 240, health 124; shared components 6,465 in 44 files); C# tests 62,056. Markdown in `docs/` and `work/`: 694 files, about 813,000 words.
