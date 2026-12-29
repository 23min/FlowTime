# What openshift-lab gives FlowTime

openshift-lab (`github.com/23min/openshift-lab`) is one source of data among others. It saves a copy of what it already records for its services during a run, and FlowTime works with what it gets.

- **What:** the services' normal metrics and traces, as the tools return them, unchanged and with any gaps left in. The lab decides which files and how to save them.
- **A short note per recording:** what each file is, and which period it covers.
- **Where:** one folder per recording in `~/ProjectData/openshift-lab-dev/runs/`, which FlowTime's container can read but not change.

FlowTime does the rest: it translates the files into its own tables (`input-tables.md`), marks what is missing as unknown, and reports what it cannot work out.

**Received:** `loadtest-20261223T143312Z`, metrics from an idle lab, and two recordings under load with every trace, `loadtest-20261226T102008Z` and `loadtest-20261227T103228Z`. What FlowTime read in those two, and what it could not work out, is in the Validation section of `M-0073`, under `work/epics/`. Then came a load rising from 10 to 80 requests a second, recorded twice at random moments, after a short trial: `loadtest-20261227T205853Z`, which FlowTime works with, and `loadtest-20261227T210758Z`, which stays unopened until FlowTime has calculated its waiting times, so that the test is fair. The last is a load rising from 50 to 200 a second, `loadtest-20261227T214958Z`; the lab keeps FlowTime's report on it. FlowTime doesn't use every file yet; please keep saving them all.

**Wanted next:** the rising load recorded twice more, for the test of FlowTime's formulas: 10, 20, 40, 60, 80, 90 and 100 requests a second, a minute each, at random moments, with the same setup and on a quiet machine both times. The lab says which one is the second, and that one stays unopened until FlowTime has calculated its waiting times.

**One question before that:** can the lab also record when each request reaches the system? A service's own record starts when it starts on a request, so the wait before the receiver is in no file. The cluster's router sees each request arrive; its averages, read every 30 seconds, are too coarse. If this isn't something the lab would normally record, FlowTime does without it, and the receiver doesn't count in the test.
