# What openshift-lab gives FlowTime

openshift-lab (`github.com/23min/openshift-lab`) is one source of data among others. It saves a copy of what it already records for its services during a run, and FlowTime works with what it gets.

- **What:** the services' normal metrics and traces, as the tools return them, unchanged and with any gaps left in. The lab decides which files and how to save them.
- **A short note per recording:** what each file is, and which period it covers.
- **Where:** one folder per recording in `~/ProjectData/openshift-lab-dev/runs/`, which FlowTime's container can read but not change.

FlowTime does the rest: it translates the files into its own tables (`input-tables.md`), marks what is missing as unknown, and reports what it cannot work out.

**Received:** `loadtest-20261223T143312Z`, metrics from an idle lab, and two recordings under load with every trace, `loadtest-20261226T102008Z` and `loadtest-20261227T103228Z`. What FlowTime read in those two, and what it could not work out, is in the Validation section of `M-0073`, under `work/epics/`. Then came a load rising from 10 to 80 requests a second, recorded twice at random moments, after a short trial: `loadtest-20261227T205853Z`, which FlowTime has read, and `loadtest-20261227T210758Z`, which it hasn't opened. After that came a load rising from 50 to 200 a second, `loadtest-20261227T214958Z`; the lab keeps FlowTime's report on it. FlowTime doesn't use every file yet; please keep saving them all.

**The pair for the test of FlowTime's formulas:** the same rising load twice, 10, 20, 40, 60, 80, 90 and 100 requests a second, a minute each, at random moments. FlowTime works with the first, `loadtest-20261231T094413Z`. The second, `loadtest-20261231T095544Z`, stays unopened until FlowTime has calculated its waiting times.

**Two runs at 200 a second,** `loadtest-20261231T173508Z` for 15 seconds and `loadtest-20261231T175536Z` for 20 minutes. The lab keeps FlowTime's reports on them.

**Wanted next:** nothing.

**When each request arrived.** The lab has recorded this since 2026-12-31; earlier recordings don't have it.

- **What it is:** the moment a request's first byte reached the cluster's router, in front of the receiver, from the router's own log. A service's own record starts only when it starts on a request, so this is the one file that shows the wait before the receiver.
- **How exact:** in whole milliseconds and rounded down twice, so about 1 ms early on average and up to 2. A single short wait says nothing; averages do, less that 1 ms. The wait includes a little of the router's own time.
- **How it fits the traces:** one line per request, with the same `correlation.id` as the receiver's span.
- **Where:** `elasticsearch/router/` in the recording's folder. Its README explains each field; they are read by name, not by position.
