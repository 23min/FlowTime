# What openshift-lab gives FlowTime

openshift-lab (`github.com/23min/openshift-lab`) is one source of data among others. It saves a copy of what it already records for its services during a run, and FlowTime works with what it gets.

- **What:** the services' normal metrics and traces, as the tools return them, unchanged and with any gaps left in. The lab decides which files and how to save them.
- **A short note per recording:** what each file is, and which period it covers.
- **Where:** one folder per recording in `~/ProjectData/openshift-lab-dev/runs/`, which FlowTime's container can read but not change.

FlowTime does the rest: it translates the files into its own tables (`input-tables.md`), marks what is missing as unknown, and reports what it cannot work out.

**Received:** `loadtest-20261223T143312Z`, metrics from an idle lab, and two recordings under load with every trace, `loadtest-20261226T102008Z` and `loadtest-20261227T103228Z`. What FlowTime read in those two, and what it could not work out, is in the Validation section of `M-0073`, under `work/epics/`. FlowTime doesn't use every file yet; please keep saving them all.

**Wanted next:** the same load recorded twice, with the same steps, on a quiet machine: 10, 20, 40, 60 and 80 requests a second, a minute each. FlowTime will be built on the first recording. The lab says which one is the second, and that one stays unopened until FlowTime has computed its waiting times, so that the test is fair.

**One wish for that load:** requests that arrive at random moments, as they do from people, instead of evenly spaced. In the steady recording nearly the same number arrived in every tenth of a second, so they hardly ever waited for each other: at twice the load, a request was at the receiver for only 0.14 ms longer. That leaves FlowTime almost nothing to compute. On a made-up service with the receiver's CPU limit, 80 evenly spaced requests a second wait 0.1 ms on average, and about 2 ms if they come at random. A random pause of up to two seconds before each request is enough.
