---
id: M-0080
title: Explore a recording with the drawings of the experiment page
status: in_progress
parent: E-0027
depends_on:
    - M-0079
tdd: required
acs:
    - id: AC-1
      title: Six drawings show a recording from the tables alone
      status: met
      tdd_phase: done
    - id: AC-2
      title: Every word and number comes from the recording
      status: met
      tdd_phase: done
    - id: AC-3
      title: Unknown and no work never look calm, in any drawing
      status: met
      tdd_phase: done
    - id: AC-4
      title: Time and places can be explored, together with the base page
      status: met
      tdd_phase: done
    - id: AC-5
      title: The three recordings are looked at and the drawings are judged
      status: open
---
## Goal

Give every recording a second page with six drawings of the experiment page: Flow, Matrix, Circle, Quiet circle, Unrolled and Waterfall. They show who asks whom and where the extra time went by, over the whole recording. The page is laid out like the experiment page: buttons choose the drawing, one is shown at a time with the numbers beside it, and below it a strip with the whole recording sets the time. The first page stays the simple base. No model is involved.

## Closes

- (none)

## Context

- The experiment page, `rewrite/pages/playable/` on `main`, draws an invented system from a toy engine. Its drawings need only who asks whom and a row of numbers per place, which FlowTime's tables have.
- In a trial on 28 December 2026 its unchanged drawing code drew the shop's incident and the lab's slow recording. Flow, Circle, Quiet circle, Unrolled and Waterfall were readable; Matrix wasn't tried. The percentages, the lines of waiting work and the sentences were wrong, because they mean what the toy engine means, and places whose time is unknown looked calm.
- `M-0079` gives the page how much longer than usual each place took, slice by slice.
- No success criterion of `E-0027` asks for this page. It answers the epic's risk that the page shows no more than the tools people already have.

## Acceptance criteria

### AC-1 — Six drawings show a recording from the tables alone

Flow, Matrix, Circle, Quiet circle, Unrolled and Waterfall each show every place of a recording. The height, or in Waterfall the length of the bar on the right, is the self time there, each place relative to its own maximum. The colour is how much longer than usual that was. The number of calls sets how thick the lines between places are, and how large the dots in Matrix. **Pass criterion**: browser tests on made-up tables find the strongest colour, in each of the six, only at the slow place and only while it is slow; two slow places give two; a recording in which nothing changed is calm in all six. In Quiet circle, the places that open up are the ones the base page marks in the same slices. **Edge cases**: recordings of a few slices and of hundreds; a place that nobody asks; a place that keeps no records. **Code references**: `page.py`; the second page and its tests.

### AC-2 — Every word and number comes from the recording

For the chosen slice, the page gives each place's calls, its part of the time and its usual part in a table beside the drawing, the calls between places in Flow, and the base page's sentence about the slice. The words of the toy engine are gone: how busy a service is, how many wait in line, and the share of work answered. **Pass criterion**: a browser test finds the same numbers and the same sentence as on the base page, in a slow slice and in a calm one, and the time of the slice with its seconds. **Edge cases**: names with dots and hyphens stay as they are in the tables; a name that is too long for its room is shortened, and shown in full when it is pointed at. **Code references**: the second page and its tests.

### AC-3 — Unknown and no work never look calm, in any drawing

Where the extra time is unknown the drawing is hatched, or dashed where it is only a thin line, and where no work was finished it is empty, by the rules of `M-0079/AC-2`. **Pass criterion**: a browser test finds unknown, no work and as usual in each of the six drawings, and no two of them look alike. **Edge cases**: a place that is unknown throughout, as the checkout is in the shop's recording; a slice that is unknown at every place because the parts add up to far more than the whole. **Code references**: the second page and its tests.

### AC-4 — Time and places can be explored, together with the base page

Buttons choose the drawing. The strip below it, a play button and a click in a drawing choose the slice; the strip shows how long work took and how much came in, over the whole recording. Pointing at a place shows its numbers. A button changes the colour scheme. A link on each of the two pages opens the other at the same slice. There is a button for each recording that the pages were made from, and for nothing else. **Pass criterion**: a browser test chooses a slice in each of these ways and finds the drawing, the numbers and the sentence at it; it follows the link there and back and is still at that slice; a change of colours leaves the same places standing out; a recording's button opens its page with the same drawing and colours; on both pages, nothing moves or changes its size while the slice changes. **Edge cases**: the first and the last slice; a single recording, which gets no button; the width of a phone; a reader who has asked for less motion. **Code references**: `page.html`; the second page and its tests.

### AC-5 — The three recordings are looked at and the drawings are judged

**Pass criterion**: this milestone's Validation records, for the shop's incident and both of the lab's recordings, the date, the FlowTime commit and what each of the six drawings shows, also compared with the base page. It ends with the maintainer's judgment which of the drawings stay. The criterion claims an observation and is met by the record.

## Constraints

- The page reads FlowTime's tables only, through the code that feeds the base page. Nothing works out a part, a usual time or a mark a second time, and nothing names the source.
- Each page is one HTML file, without a framework, a server or the internet. The buttons for the recordings are links between these files, and whoever makes the pages gives the recordings their names.
- Colour is never the only sign: the numbers of the chosen slice can be read as well.
- The words on both pages are standard terms of performance testing, queueing theory and tracing, or FlowTime's own: average latency, arrivals, self time, service time, baseline, service, caller, callee and bin.
- The base page stays one SVG page. It gains only the link, these words and room for its longest texts, so that it stands still.

## Design notes

- The colour is the extra time at a place, on `M-0079`'s scale. In the experiment it is how busy a service is, which `M-0079`'s design notes rule out for recordings.
- In Quiet circle a place opens up while the base page marks it, and is a thin line otherwise. The experiment opens it above 80% busy, which is a guess.
- In Matrix, who asks stands in a row and whom it asks in a column. The experiment shows how busy a service is where its row and its column meet. Here its course over the recording is there, so that Matrix has a history like the other drawings.
- The page draws on a canvas, because the experiment's drawings are canvas code.
- The experiment's `layouts.js`, which only works out where things go, is used as it is. The drawing code is adapted, because it draws the toy engine's terms.

## Surfaces touched

- `rewrite/premise-check/`: `page.py`, `page.html` for the link, and new files for the second page and its tests.
- `rewrite/README.md`.

## Out of scope

- Dials, what-ifs and the score. They need FlowTime's model, which `M-0076` and `M-0074` test.
- Sound, and the layouts Patch, Tracks, Reef and Sketches.
- Comb, which draws a tooth per server: the shop's recording doesn't say how many servers there were.
- Two recordings side by side on one page.
- Changes to the experiment page.

## Dependencies

- `M-0079`, for the extra time per place and slice, and because both change `page.py`.
- The experiment's files, which come to the epic's branch with a merge of `main`.

## References

- `rewrite/pages/playable/README.md`: the experiment page and what it showed.
- `rewrite/spec.md`: Stage A, step A1; step B2, which grows the base page.
- `rewrite/input-tables.md`: the tables.

---

## Release note

## Decisions made during implementation

- (none)

## Validation

## Deferrals

- (none)

## Reviewer notes

- (none)
