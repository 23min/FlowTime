---
id: M-0078
title: Show the incident on one page
status: draft
parent: E-0027
depends_on:
    - M-0077
tdd: required
acs:
    - id: AC-1
      title: The page draws the places and the work between them from the tables alone
      status: open
    - id: AC-2
      title: Moving through time changes every number and chart on the page
      status: open
    - id: AC-3
      title: The place where callers lose time stands out while the fault lasts
      status: open
    - id: AC-4
      title: Unknown values look unknown, not like zero
      status: open
---
## Goal

Show the incident on one page that someone who doesn't know the shop can read: the shop's services, the work that flows between them, and where the time goes when the fault hits. No model is involved.

## Closes

- (none)

## Context

- `M-0077` writes the incident's slices and links.
- `rewrite/spec.md`, step B2, describes the same page for the new repository; this one is its first version.

## Acceptance criteria

### AC-1 — The page draws the places and the work between them from the tables alone

### AC-2 — Moving through time changes every number and chart on the page

### AC-3 — The place where callers lose time stands out while the fault lasts

### AC-4 — Unknown values look unknown, not like zero

## Constraints

- The page reads FlowTime's tables only, and nothing in it names this shop.
- One HTML file, drawn as SVG, without a framework or a server.

## Design notes

- Places are laid out from the links: whoever calls stands left of whom it calls.

## Out of scope

- Several recordings side by side, and any computed series: the model comes later.

## Dependencies

- `M-0077`, for the tables.

## References

- `rewrite/spec.md`, steps A1 and B2; `rewrite/telemetry-analysis/spec.md`, F2.

---

## Release note

## Decisions made during implementation

- (none)

## Validation

## Deferrals

- (none)

## Reviewer notes

- (none)
