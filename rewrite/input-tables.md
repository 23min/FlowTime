# FlowTime's input tables

**Status:** Proposed. The rows below are real; the premise check's Python is the only code that reads these tables. It doesn't have these parts yet: `kind`, `item`, `parent`, visits that haven't ended, `waits`, `order`, `visits_are`, `share_kept`, `complete_until` and the places table.

FlowTime starts at files that someone has already saved. How they were fetched is outside FlowTime. One small translator per source turns the files into the tables below, and everything after that reads only these tables. They contain no product, metric or label names, so a call centre and a cluster of services look the same.

## Slices: what happened at one place in one slice of time

| Column | Meaning |
| --- | --- |
| `place` | Where work is done: a service, a group of agents, a clinic's front desk |
| `start`, `seconds` | When the slice starts, in UTC where the source allows it, and its length; every slice of a recording is equally long |
| `kind` | The type of work, if the source tells types apart |
| `arrived` | Pieces of work that came in |
| `finished`, `failed` | Pieces completed, and how many of those went wrong |
| `left` | Pieces that gave up or were turned away |
| `inside` | Pieces at the place when the slice ends |
| `time_inside` | Seconds the finished pieces had spent at the place, added up |
| `time_waiting` | The part of `time_inside` before work on them began |
| `time_calls` | The part of `time_inside` spent on calls to other places |
| `worked` | Seconds of work done in the slice, added up over the servers: agents talking, or CPU time |
| `servers` | Seconds of work available per second: agents on duty, or the CPU cores a service may use |

**An empty cell means unknown and 0 means none.** Nothing is ever filled in. Only `place`, `start`, `seconds` and one of `arrived` or `finished` are required. The more columns a source can fill, the more FlowTime can say, and it reports which of these questions it cannot answer:

| Question | Needs |
| --- | --- |
| How much work flows where, and when? | `arrived` or `finished` |
| Where does the time go? | `time_inside`, better with `time_waiting` and `time_calls` |
| Where does work pile up? | `inside`, or both `arrived` and `finished` |
| Why does it wait, and what would change that? | `arrived`, `worked` and `servers` |
| How long does a piece of work take from start to finish, how many take longer than promised, and which are stuck? | visits with `item` |

**A slice can be incomplete,** such as the last one of a recording that still grows. A recording says until when it is complete, in `complete_until`. Slices that end later are marked as incomplete wherever they are shown, and are left out of judging.

## Links: who passes work to whom

`from`, `to`, `start`, `seconds`, `passed` (pieces sent in the slice), `answered` (pieces whose answer came back in the slice), `time` (seconds the sender waited for those, added up), `waits` (yes if the sender waits for the answer, no if it hands the work over) and `order` (the order of a piece's calls, if known).

`answered` and `time` count where a call ends, as `finished` and `time_inside` do for work. So the sender's average wait and the receiver's average time cover the same pieces, except for a call that never arrived or an answer still on its way when a slice ends. The difference between the two is time lost on the way.

## Places: what each place is, if the source says

| Column | Meaning |
| --- | --- |
| `place` | The name used in the other tables |
| `type` | `service`, where work is done, or `queue`, where work waits until someone takes it |
| `group` | The larger part it belongs to, such as a department or a subsystem. A group can belong to a group |
| `shares` | A name for the servers it shares with other places, such as one doctor for two rooms or one database for three services |

Places with the same name under `shares` draw on the same servers. Each one's `servers` in the slices counts all of them, so those numbers are never added up.

**A group counts only work that enters or leaves it.** Work passed on inside the group is not counted again: 100 patients who each go through three rooms of a department are 100 for the department, not 300. This needs the links, or visits with `item`; without them a group's counts are unknown.

## Visits: one row per place a piece of work went to, if the source has them

`item`, `place`, `arrived`, `started`, `ended`, `outcome` (finished, failed, left or open), and where known `kind`, `server` and `parent`. A piece of work keeps the same `item` at every place, so it can be followed from start to finish. A visit that hasn't ended when the recording does is `open` and has no `ended`; it counts in `arrived` and `inside`. When the visits are all the work there was, slices are built from them by code every translator shares. Visits are kept because slices don't show how much the time per piece varies, which waiting depends on.

## Events: what else happened, and when, if the source says

The first question in an incident is often what changed just before it: a new version went live, a shift changed, a scanner broke down.

| Column | Meaning |
| --- | --- |
| `start` | When it happened or began |
| `ended` | When it was over, if it lasted a while and the source says so |
| `place` | The place or group it concerns. Empty if the source doesn't name one |
| `what` | What happened, in the source's own words |

- **Events are shown, and nothing is calculated from them.** FlowTime gives `what` no meaning, so a source can name anything there.
- **An event is not a cause.** FlowTime says that it happened then, and the reader judges whether it matters.
- **No events means that the source doesn't say,** not that nothing happened.
- **The table holds only what the source says.** What FlowTime finds itself, such as a place where work stood still, isn't written here.

The shop's recording has one: the moment its fault was caused, in `inject_time.txt`. No program reads this table yet.

## When only some of the work was traced

Many systems keep a small share of their traces, such as 1 in 200, while their metrics still count every request. A recording therefore says what its visits are, in `visits_are`, and which share was kept, in `share_kept`, if that is known:

| `visits_are` | Counts and average times | Who calls whom, in what order | How much times vary |
| --- | --- | --- | --- |
| `all` | from the visits | from the visits | from the visits |
| `random sample` | from the source's own metrics, or unknown without them | from the visits | from the visits, roughly |
| `selected`, for example every slow or failed request and few others | from the source's own metrics, or unknown without them | from the visits | unknown |

If a source doesn't say, its visits count as `selected`. A count is never scaled up from a sample, and a link that a sample doesn't show may still exist.

The shop's traces are complete, so thinning them out shows the difference (`evidence/measurements/input-tables/sampled_traces.py`; each range holds nine out of ten tries; how much times vary is their variance over their squared average):

| Traces kept | Orders seen | Average page time | How much page times vary | Links found |
| --- | --- | --- | --- | --- |
| Every trace | 669 | 237 ms | 1.1 | 13 |
| 1 in 200, at random | 1 to 6 | 198 to 284 ms | 0.8 to 1.4 | 13 |
| The slowest 1 in 100, and 1 in 200 of all | 15 to 20 | 965 to 993 ms | 0.3 to 0.4 | 13 |

## The same tables from three sources

Produced by `evidence/measurements/input-tables/examples.py`.

**A bank's call centre**, 3 January 1999, five-minute slices, one row per slice for the agents:

| start | arrived | finished | failed | left | inside | time_inside | time_waiting | time_calls | worked | servers |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 10:00 | 17 | 12 | 0 | 2 | 12 | 1804 | 141 | | 2649 | 11 |
| 10:05 | 13 | 14 | 0 | 0 | 11 | 3109 | 244 | | 2815 | 11 |
| 10:10 | 21 | 15 | 0 | 2 | 15 | 3129 | 504 | | 2698 | 11 |
| 10:15 | 12 | 17 | 0 | 0 | 10 | 3402 | 746 | | 3138 | 11 |

`servers` counts the agents who were on a call during the slice, so an agent with nothing to do is missed.

**An online shop with a fault caused on purpose** (RCAEval), its checkout service, one-minute slices from the fault:

| start | arrived | finished | failed | left | inside | time_inside | time_waiting | time_calls | worked | servers |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| −1 min | 30 | 30 | 0 | 0 | 0 | 10.1 | | | 0.3 | |
| +0 min | 38 | 38 | 0 | 0 | 0 | 13.2 | | | 5.9 | |
| +1 min | 35 | 34 | 0 | 0 | 1 | 12.0 | | | 11.2 | |

The fault shows in `worked`: CPU use rises about forty-fold. The CPU metric's unit is not documented with the data; it is read here as a percentage of one core. `time_calls` is empty because the checkout service's calls to the currency service don't say which order made them.

**openshift-lab**, recorded while idle, from its metrics alone:

| place | arrived | finished | failed | left | inside | time_inside | time_waiting | time_calls | worked | servers |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| receiver | | 0 | | | | 0 | | | 0.1 | 0.2 |
| storage | | 0 | | | | 0 | | | 0.2 | 0.2 |

`arrived` is empty because the counter counts requests when they finish. The same metrics already give the links: receiver to encryption and storage, encryption to Vault, storage to its two stores.

## What a translator does

A translator is a short module of code, since its rules don't fit a settings file. For the shop, one rule is that health checks are not work. Turning traces into visits and building slices from visits are shared by all translators. Reading Prometheus files and turning a counter into amounts per slice are in `lab.py`, the only one that needs them so far. A counter's value at the edge of a slice is read off a straight line between the samples before and after it.

When a source counts the same thing in two ways, the translator compares them and reports the difference. If the visits are a sample, it compares average times instead: when those from the traces and the metrics disagree, the sample wasn't random. In the shop's data, a service's own request counter shows twice as many requests as the traces. The traces agree with the count taken outside the shop, 766 page requests a minute against 754, so the counter counts every request twice. Two health checks every ten seconds, which the traces record as pages, would account for the 12.

## Is a dataset suitable?

1. **It can be used at all** if it has times, stable names for places, and a count of work.
2. **It shows the structure** if work can be followed from place to place.
3. **It is worth the effort** if it also shows queues, changing capacity, different kinds of work, rework, or an incident with a known cause.

## Sources

- **Call centre:** January 1999 from the [University of Bern's copy](https://www.math-stat.unibe.ch/studium/skripten_und_lehrmaterial/datensaetze_imsv/callcenter/index_ger.html). Free to use; its owners ask to be told about and credited in publications.
- **Shop:** case `re2ob_checkoutservice_cpu_1` of [RCAEval](https://huggingface.co/datasets/phamquiluan/RCAEval), MIT licence.
- **Shop, catalogue delayed:** case `re2ob_productcatalogservice_delay_1` of the same collection. `premise-check/shop.py` needs its `traces.parquet` and `inject_time.txt`, and the tests look for them in `premise-check/data/re2ob_productcatalogservice_delay_1/`.
- **openshift-lab:** `runs/loadtest-20261223T143312Z` in the shared data folder.
- **openshift-lab under load:** `runs/loadtest-20261226T102008Z`, slow in bursts, and `runs/loadtest-20261227T103228Z`, steady, in the same folder. `premise-check/lab.py` reads both.
