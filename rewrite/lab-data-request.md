# What openshift-lab gives FlowTime

openshift-lab (`github.com/23min/openshift-lab`) is one source of data among others. It saves a copy of what it already records for its services during a run, and FlowTime works with what it gets.

- **What:** the services' normal metrics and traces, as the tools return them, unchanged and with any gaps left in. The lab decides which files and how to save them.
- **A short note per recording:** what each file is, and which period it covers.
- **Where:** one folder per recording in `~/ProjectData/openshift-lab-dev/runs/`, which FlowTime's container can read but not change.

FlowTime does the rest: it translates the files into its own tables (`input-tables.md`), marks what is missing as unknown, and reports what it cannot work out.

**Received:** `loadtest-20261223T143312Z`, metrics from an idle lab, and two recordings under load with every trace, `loadtest-20261226T102008Z` and `loadtest-20261227T103228Z`. What FlowTime read in those two, and what it could not work out, is in the Validation section of `M-0073`, under `work/epics/`. FlowTime doesn't use every file yet; please keep saving them all.

**Wanted next:** the same rising load recorded twice, with the same steps, on a quiet machine. openshift-lab's `M-0043` plans one such run. FlowTime will be built on the first recording. The second stays unopened until FlowTime has computed its waiting times, so that the test is fair. The steps are the lab's to choose, with two wishes:

- **Several steps below 100 requests a second,** such as 10, 20, 40, 60 and 80. At 100 the receiver already uses more than 90% of its CPU limit, and FlowTime's result isn't judged that close to the limit.
- **At least a minute per step,** so that each step has several slices of ten seconds.
