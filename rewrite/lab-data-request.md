# What openshift-lab gives FlowTime

openshift-lab (`github.com/23min/openshift-lab`) is one source of data among others. It saves a copy of what it already records for its services during a run, and FlowTime works with what it gets.

- **What:** the services' normal metrics and traces, as the tools return them, unchanged and with any gaps left in. The lab decides which files and how to save them.
- **A short note per recording:** what each file is, and which period it covers.
- **Where:** one folder per recording in `~/ProjectData/openshift-lab-dev/runs/`, which FlowTime's container can read but not change.

FlowTime does the rest: it translates the files into its own tables (`input-tables.md`), marks what is missing as unknown, and reports what it cannot work out.

**Received:** `loadtest-20261223T143312Z`, metrics from an idle lab, and two recordings under load with every trace, `loadtest-20261226T102008Z` and `loadtest-20261227T103228Z`. What FlowTime read in those two, and what it could not work out, is in the Validation section of `M-0073`, under `work/epics/`. Then came a load rising from 10 to 80 requests a second, recorded twice at random moments, after a short trial: `loadtest-20261227T205853Z`, which FlowTime works with, and `loadtest-20261227T210758Z`, which stays unopened until FlowTime has calculated its waiting times, so that the test is fair. The last is a load rising from 50 to 200 a second, `loadtest-20261227T214958Z`; the lab keeps FlowTime's report on it. FlowTime doesn't use every file yet; please keep saving them all.

**Wanted next:** nothing for now. FlowTime works on showing recordings first. When it starts to test its formulas, it may ask for the rising load again, with more steps.
