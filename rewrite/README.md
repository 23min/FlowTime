# FlowTime rewrite

The specification for FlowTime's next version: a seeded restart in a new repository (decisions 1 and 2 in `spec.md`). This folder is the seed of that repository and moves there whole once it exists. Until then it lives here, outside `docs/`, because `docs/` describes the current system and this folder does not.

Nothing here is implemented, and nothing here is authority for this repository's code.

## Specs

| File | What it covers |
| --- | --- |
| `spec.md` | The seeded rewrite: decisions, the model language, verification, order of work and the measurements behind them. Figures in `spec/`. |
| `telemetry-analysis/spec.md` | Analysing a system from its telemetry: post-incident replay first, models derived rather than built, residuals as the main output. Figures in `telemetry-analysis/spec/`. |
| `input-tables.md` | FlowTime's own input tables, with real rows from a call centre, an online shop and openshift-lab. |
| `lab-data-request.md` | What openshift-lab gives FlowTime: a copy of what it already records. |

## Premise check (Stage A)

Python, standard library only except in `shop.py`, which reads Parquet files with `pyarrow` (`spec.md`, Stage A; the exception is in E-0027's constraints). `premise-check/service.py` computes services step by step, `tables.py` holds the input tables, `replay.py` works a recording out from its arrivals and servers, and `judge.py` applies the pass mark. `made_up.py` imitates how Linux enforces a CPU limit, and `steady.py` and `climb.py` write the simulated waits that `service.py` is checked against: `uv run steady.py`, `uv run climb.py`. `shop.py` turns an online shop's incident into the tables and says where callers lose time: `uv run shop.py CASE_FOLDER TABLES_FOLDER`. `lab.py` turns a recording of openshift-lab into the tables, with the CPU time and CPU limit of each service, and prints how many requests the traces and the metrics count at each place: `uv run lab.py RECORDING_FOLDER TABLES_FOLDER`. `ramp.py` learns what each service is like from one of the lab's recordings, calculates its times in another and judges them: `uv run ramp.py LEARNED_FROM CALCULATED`. `traces.py` holds what the two share. `page.py` draws the tables as two HTML files that link to each other: `uv run page.py TABLES_FOLDER PAGE_FILE [SECOND_TABLES_FOLDER]`. The base page (`page.html`) has the numbers. The page beside it (`drawings.html` and `drawings.js`, with "-drawings" added to the file name) has six drawings of the same recording, in the layout and colours of the playable experiment and with some of its code; `shared.js` holds what the two pages share. They mark the services whose self time makes up most of the extra latency while latency is more than twice its baseline; the second folder, if given, holds the tables of the recording that the baseline comes from. `uv run page.py RECORDINGS_FILE PAGES_FOLDER` makes the pages of several recordings, with a button for each; `page.py` describes the file. It refuses services that call each other in a circle. `calls.py` translates a bank's phone calls and judges them: `uv run calls.py CALLS_ZIP`. Each has its tests beside it. The code follows the Python pack (`.guidance/packs/python/astral/`). From `premise-check/`, `uv run pytest` runs the tests. The tests of the pages need a browser and are skipped without one; `test_page.py` says how to install it. `uv run ruff format`, `uv run ruff check` and `uv run ty check` keep the code in order. uv runs its own full Python 3.12, since this devcontainer's Python is Ubuntu's minimal one, which lacks parts of the standard library such as `dataclasses` and `json`.

## Pages

Published as private claude.ai artifacts; others can open them only once they are shared.

| Page | Link | Source |
| --- | --- | --- |
| Field Guide | https://claude.ai/artifact/VmM2JELcUJa6xVtRBZoH4w | `pages/field-guide.html`: a survey of this repository at commit 412467e0; its paths are as they were then |
| Building Blocks | https://claude.ai/artifact/PwGNkMKjdG8Kb7C2pySafj | `pages/building-blocks/` |
| Census Engine | https://claude.ai/artifact/4VE6Fo381wjFxvtJwojnvm | `pages/census-engine/` |
| Derived Models | https://claude.ai/artifact/HNqTFgnjGuhE8S3buNRnFd | `pages/derived-models/` |
| Playable FlowTime | https://claude.ai/artifact/VWo3119nXuLZEQr9AKEtXp | `pages/playable/`: an experiment in showing flow, on a toy engine of its own and made-up systems. It needs no build; `checks/run.sh` checks it in a browser |

`node pages/<page>/build.cjs` writes the page into `pages/out/`, which git ignores; each build links to the published artifacts by default. The Census Engine and Derived Models builds draw their figures from `data.json`, which `node pages/<page>/gen.js` regenerates from the toy model in `evidence/toy/`. Census Engine's `data.json` also records run times, which differ on every run.

## Evidence

Scripts and model files behind numbers the specs and pages cite. They run with Node 24; the scripts that call the Rust engine expect it built at `engine/target/release/flowtime-engine` in this repository.

### `spec.md`, Measurements

| Entry | Files | How it runs |
| --- | --- | --- |
| Closed-form property | `evidence/measurements/closed-form/spike-property.js`; `spike-property-broken.js` is the same generator against a model with the queue carry removed, which the property must catch | `node spike-property.js <work-dir>` |
| Simulation, spike model; simulation, steady load; Figures 4 and 5 | `evidence/measurements/simulation/fluid-limit.js` writes `fluid-limit.json`; `charts.js` draws the two figures from it with `svg-style.txt` | `node fluid-limit.js fluid-limit.json`, then `node charts.js fluid-limit.json svg-style.txt <svg-dir> <inline-dir>` |
| Simulation, two services in series | `evidence/measurements/tandem/run.js` | `node run.js <work-dir>` |
| A bank's phone calls | `premise-check/calls.py`; by load and by setting, `evidence/measurements/call-centre/by_load.py` and `settings.py`. The calls are not committed (`input-tables.md`, Sources) | from `premise-check/`, `uv run calls.py CALLS_ZIP`, and `uv run ../evidence/measurements/call-centre/by_load.py CALLS_ZIP`; `settings.py` the same way |
| How often a calculation would pass step A3's mark (E-0028) | `evidence/measurements/cpu-limit/mark.py` | from `premise-check/`, `uv run ../evidence/measurements/cpu-limit/mark.py` |
| Four ways to write the same queue | `evidence/measurements/queue-forms/*.yaml` | each file through `flowtime run` and `flowtime-engine eval` |
| Where each engine reads its own form | `evidence/measurements/engine-agreement/*.yaml` | the same |

The other entries (Rust test suite, every model through both engines, both C# paths, double counting, constraints and WIP, sizes) were run as the commands each entry describes; no script of theirs was kept.

### Pages

| Cited in | File | What it computes |
| --- | --- | --- |
| Building Blocks, live view | `evidence/toy/model2.js` | The toy model the live view runs, with both mechanism switches |
| Building Blocks, live view prose | `evidence/toy/check2.js`, `check3.js` | All eight switch combinations; the numbers the prose quotes |
| Building Blocks, decision 14 table | `evidence/toy/erlang.js` | The 1, 10 and 100 servers comparison, from Erlang C |
| Census Engine, Figure 5 table | `evidence/toy/limits/explicit.js` | Forward-only against solved inside the step, per step size |

`evidence/toy/model.js` is the toy's first version, without the switches; `limits/explicit.js` runs it.
