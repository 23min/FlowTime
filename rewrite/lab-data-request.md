# What FlowTime needs from an openshift-lab run

**Version:** 5, for FlowTime's first replay of a lab run
**Date:** 2026-12-14, version 2 on 2026-12-15, versions 3 and 4 on 2026-12-17, version 5 on 2026-12-18

This is FlowTime's request to openshift-lab (`github.com/23min/openshift-lab`): what one load-test run has to deliver so that FlowTime can replay it, called a run bundle in FlowTime's spec (`spec.md`). The lab writes the exporter against it, in its own planning; FlowTime reads what the exporter writes. A later version asks for more only when a FlowTime step needs it.

## Principles

- **The system's own telemetry only.** FlowTime reads what the system under test records, never the load generator's measurements, since an incident has no load generator to ask. The manifest describes the experiment: the configuration in force and the ramp's steps.
- **Raw, as the source returns it.** Each file is a source's API response, saved unchanged: no rates, percentiles, unit changes or reformatting. Every calculation happens once, in FlowTime, which never fills a gap: a folder with one fails check 2, and the run is repeated.
- **The manifest says what each file is.** It names each file's source, format and the query that produced it. FlowTime picks a reader by the format's name, and every reader yields the same internal series and spans, so another source later (Application Insights, for example) is one more format name and one more reader.
- **Only what the first replay needs.** What is not asked for is listed below.

## What one run delivers

One folder per run, `runs/<run-id>/`, in the lab's data folder: `~/ProjectData/openshift-lab-dev/` on the host, which devcontainer-kit's `data_dir` answer mounts writable in the lab's container at `/workspaces/ProjectData/openshift-lab-dev/`. FlowTime's containers mount the same folder read-only (`readonly_data: [openshift-lab-dev]`), so FlowTime cannot change what the lab measured. A run's folder is written once and never changed, and holds everything FlowTime reads, so FlowTime needs nothing from the lab's repository. The window for every query is from 60 seconds before the run's start to 90 seconds after its end, as the lab's CPU measurements already use (D-0030).

| What | Source | Format name |
| --- | --- | --- |
| For the receiver, encryption, storage and the two fakes: incoming requests, `http_server_requests_seconds_count`, `_sum` and `_bucket` | the cluster's Prometheus | `prometheus-query-json` |
| For the receiver, encryption and storage: outgoing calls, `http_client_requests_seconds_count`, `_sum` and `_bucket` | the cluster's Prometheus | `prometheus-query-json` |
| For the same five: CPU used and CPU throttling, `container_cpu_usage_seconds_total`, `container_cpu_cfs_periods_total`, `container_cpu_cfs_throttled_periods_total` | the cluster's Prometheus | `prometheus-query-json` |
| For the same five: the process's CPU time, Micrometer's `process.cpu.time` counter on `/q/metrics`, sampled with the request counters every 5 seconds | the cluster's Prometheus | `prometheus-query-json` |
| Every span of at least 300 traces spread over the run | Elasticsearch, the data streams the gateway writes traces to (D-0035) | `elasticsearch-search-json` |
| The receiver's arrivals: its server spans counted by start time, in 1-second buckets over the window, by a search with `size` 0 whose one aggregation is a date histogram, with `min_doc_count` 0 and `extended_bounds` set to the window, so every second has a bucket and an empty one means no arrivals | Elasticsearch, the same data streams | `elasticsearch-date-histogram-json` |
| The configuration in force: each service's replicas and CPU limit | the deployed manifests | in the manifest |
| The ramp's steps: when the ramp started and each step's length | the load test as run | in the manifest |

Prometheus series are raw samples with their own timestamps, not values resampled to a step: a range selector over the window, evaluated once at its end, returns them.

The manifest (`manifest.json`) is JSON with camelCase names. It holds:

- `formatVersion`: 1, the version of this layout;
- `runId`, and the `window`'s `start` and `end` in UTC (RFC 3339);
- `labCommit`: the lab commit deployed;
- `configuration.services`: for each service, its `name`, `replicas` and `cpuLimit` as the deployed manifest writes it;
- `ramp`: its `start` in UTC and `stepSeconds`, each step's length in order, with no rates;
- `files`: for each file, its `path` in the folder, `source` and `format`, and for a query's answer the query sent: for Prometheus, the PromQL `query`, evaluated at the window's end, and the `serviceLabel`, the label whose value names the service (`job` on the services' own series, `container` on the kubelet's); for Elasticsearch, the search body as `query` and the `dataStream` searched;
- `checks`: for each check below, its number, whether it `passed`, and the numbers it `compared`.

`run-manifest.example.json`, beside this request, is an example with one file of each format and two of the six checks.

The span fields in the example's Elasticsearch queries, such as `trace_id`, are the lab's to confirm with the span layout (Open for the lab).

## The first run

FlowTime's first replay needs one ramp whose first step is low enough that the services barely wait: `STEPS=10:60,80:60,120:60,140:60,160:60,170:60,180:60,190:60,200:60 loadtest/run.sh`, D-0033's steps with 10 a second in front. It is run under the lab's own rules: its question and prediction written first, the operator's approval, and no step above 200 a second.

## Checks

The exporter runs these and records each result in the manifest, with the numbers it compared. FlowTime's reader runs checks 1 to 4 and 6 again from the folder's files, and reports check 5 as the manifest records it.

1. Each service's incoming requests over the run equal the receiver's.
2. No series has a gap longer than one scrape interval inside the window.
3. Every file in the folder is in the manifest, and every file the manifest names exists.
4. Every sampled trace holds a span for each hop of the request's path: the receiver, encryption with its call to Vault, and storage with its calls to the two fakes.
5. Elasticsearch holds every trace of the run: a count of the receiver's server spans in the window equals k6's iterations. The gateway is one replica and is not load-tested (D-0035), so this is checked on each run rather than assumed.
6. Each service's CPU time from `process.cpu.time` is within 2% of the increase of its `container_cpu_usage_seconds_total`, both taken between the kubelet's last samples at or before the window's start and its end. FlowTime computes CPU per request from the 5-second counter, and the kubelet's series is the CPU the CPU limit throttles.

## Not asked for

- k6's series and its run record. FlowTime reads the system's telemetry only; the lab's own checks may compare against them.
- Every span of a run. A later version asks for it once a FlowTime step needs more than a sample; check 5 already shows whether Elasticsearch has them.
- Derived numbers, dashboards, or metrics the gateway derives from spans.
- Logs. They are in Elasticsearch with each request's trace and span ids (D-0036) when a step needs them.
- Tempo. The spans come from Elasticsearch.

## Open for the lab

- The names of the data streams the gateway writes traces to, and the field layout of a span document: Elastic's own, which FlowTime's reader has to match.
- How long exporting a ramp's sample takes, recorded once, so a later version knows what asking for every span costs.
- The name `/q/metrics` gives `process.cpu.time` in each service's native image, read once with `curl` before the exporter is written.
