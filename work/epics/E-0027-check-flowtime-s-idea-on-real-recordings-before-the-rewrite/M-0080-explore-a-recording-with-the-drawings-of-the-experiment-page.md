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
      status: met
      tdd_phase: done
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

Where the extra time is unknown the drawing is hatched, or dashed where it is only a thin line, and where no work was finished it is empty, by the rules of `M-0079/AC-2`. Where slices are narrower than a pixel, a pixel shows the strongest colour among its slices, then unknown, then as usual, and no work only if none of them had any. **Pass criterion**: a browser test finds unknown, no work and as usual in each of the six drawings, and no two of them look alike. **Edge cases**: a place that is unknown throughout, as the checkout is in the shop's recording; a slice that is unknown at every place because the parts add up to far more than the whole. **Code references**: the second page and its tests.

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

No user-visible change: the programs are part of planning the rewrite, and FlowTime itself is untouched.

## Decisions made during implementation

- (none)

## Validation

**The three recordings**, 2026-12-30, in this devcontainer. Drawn with `page.py` at `9915763f`, the lab's slow recording compared with the steady one, and opened in Chromium. The colours, the self times and the slices in which a ring opens were read from the page. The rest was seen in pictures of the six drawings and of the base page.

All six drawings have the same colours, from the same steps as the base page:

- **The shop's incident**: the catalogue has the strongest colour in all 72 slices of the fault and is calm before it. The cart gets to step 4 of 10 in one slice before the fault and the currency service to step 2. The other places are calm, and the checkout is unknown throughout.
- **`loadtest-20261226T102008Z`, slow**: three bursts. Storage has the strongest colour in 13 of the 67 slices with work, the receiver in 5 and encryption in 2. The other places don't get past step 4.
- **`loadtest-20261227T103228Z`, steady**: calm, apart from the first step at the receiver in 2 slices.

| | What it shows | Compared with the base page |
| --- | --- | --- |
| Flow | In the shop, three places call the slow catalogue: 535 calls from the front end, 78 from the recommendations and 11 from the checkout in the slowest slice. In both of the lab's recordings the receiver calls encryption and storage, which call the other three. | It puts each place's course in its box, where the base page has the call graph and the courses in two pictures. The base page also marks the lines to a slow place, and the places that keep no records. Flow doesn't. |
| Matrix | The same calls without curves that cross. The catalogue's column has three red dots in the shop, one for each caller. The dots are close in size for small numbers: the one for 535 calls is about two and a half times as wide as the one for 3. | The base page has these calls in the call graph and in a table. |
| Circle | The self time of every place as a ring. In the slow recording the bursts stand out in all six rings. In the shop the ordinary variation of the calm places takes as much room as the fault. | The base page shows the self time over the recording only as a colour, and Circle also as a height. |
| Quiet circle | Which places had most of the extra time. In the shop one ring is open during the fault, and the cart's for one slice. In the slow recording the receiver's is open in 62 slices, storage's in 60, encryption's in 2 and that of `host.crc.testing` in 1. In the steady one all are thin lines. | The base page marks the same places in the chosen slice. It shades the slices in the small charts of latency per call, but the receiver has none there, because nobody calls it. |
| Unrolled | What Circle shows, in rows. The receiver has the strongest colour in all three bursts of the slow recording, and the heights tell them apart: at most 42, 33 and 119 ms. | From 28 ms above the baseline on, the base page's colour stays the same. |
| Waterfall | The bursts of the slow recording at the same moment in all six rows, and the fault in the shop as one red block. | Nearly the base page's own picture, with higher rows. It adds a bar with the self time in the chosen slice, and a mark on it for the longest in the tenth of the recording up to then. |

Only the base page shows the work in progress, and how the latency of a call divides into self time, service time, downstream calls and network. Both pages show the arrivals.

The maintainer's judgment, 2026-12-30: all six drawings stay.

**The code**, at `9915763f`:

- `pytest`, in five parts at once: 339 passed and 1 skipped, with the shop's recording and a browser present. In ten parts on a busy machine, the page with 129,600 slices sometimes takes longer than the 5 seconds that its test allows. On its own it opens in about 1 second, and before this milestone in about half a second; the difference is the room kept for the longest sentence. The skipped test needs the bank's calls. `ruff check .`, `ruff format --check .` and `ty check`: clean.
- Bugs planted one at a time: at `4da04b92` the tests catch 238 of 243. One changes nothing that can be seen. Four are left open on purpose, see the last point of the reviewer notes. Of 14 more, in the code that has changed since then, they catch all.

## Deferrals

- (none)

## Reviewer notes

What this obliges later changes to do, until step B2 replaces the pages or `rewrite/premise-check/` is deleted. Nothing runs these tests by itself; whoever changes the pages runs them.

- A text that changes with the slice needs room kept for its longest form, on both pages, or the page moves.
- Both pages use `shared.js`, and need the same element names and the same words in the legend for it.
- The page is built with `layouts.js` and `themes.js` of the experiment page, so a change there also reaches this page.
- A new drawing joins the list of drawings in the tests, which then hold it to the rules for colour, height, unknown, no work and pointing.
- Many tests read the canvas through names inside `drawings.js`, because a canvas has no elements to look at. Renaming there means changing the tests.

Known limits:

- Above the largest extra time on the scale all colours are the same. The heights go on, but each place has its own scale, so one very long self time makes all its others low.
- On a phone, a swipe that starts on a drawing chooses a slice before the page scrolls, as it does on the base page's charts.
- Not tried: a finger on a real phone, Firefox and Safari, and what a screen reader says.

Declined:

- SVG in place of the canvas. It would make the tests and the pointing simpler, but every drawing would have to be written again. Worth asking again when B2 takes a drawing over.
- The browser's own pop-up for the colour menu, numbered file names, no least size for tiny windows, and fewer explained terms. Each saves a few lines and makes something visible worse.
- Tests for the least height and width of a cell in Matrix, the line under a course and the speed of playing. Nobody asked for particular values.

The last independent review of the whole change asked for changes. Each defect it found is fixed with a test; no reviewer has read those last fixes.
