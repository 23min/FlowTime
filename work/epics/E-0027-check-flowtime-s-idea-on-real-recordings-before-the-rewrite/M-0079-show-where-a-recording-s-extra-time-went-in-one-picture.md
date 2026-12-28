---
id: M-0079
title: Show where a recording's extra time went in one picture
status: in_progress
parent: E-0027
depends_on:
    - M-0073
tdd: required
acs:
    - id: AC-1
      title: Every place has a row that shows, slice by slice, how much time it adds
      status: met
      tdd_phase: done
    - id: AC-2
      title: Unknown and no work look different from nothing wrong
      status: met
      tdd_phase: done
    - id: AC-3
      title: Choosing a slice in the picture moves the whole page
      status: met
      tdd_phase: done
    - id: AC-4
      title: The three recordings are looked at and the picture is judged
      status: open
      tdd_phase: green
---
## Goal

Show a whole recording in one picture on the page: a row for each place, a cell for each slice, and a colour that says how much of the extra time went by at that place. Someone who opens the page sees where and when it went wrong before touching the slider. No model is involved.

## Closes

- (none)

## Context

- The page shows one slice at a time. Its small charts cover the whole recording, but each has its own height and shows how long callers wait, so a place that only waits for a slow one looks slow too.
- `M-0073` gives the page each place's part of the time and what is usual. This picture draws those two over the whole recording and adds no measure of its own.
- No success criterion of `E-0027` asks for this picture. It answers the epic's risk that the page shows no more than the tools people already have.

## Acceptance criteria

### AC-1 — Every place has a row that shows, slice by slice, how much time it adds

The page has a row for every place and a cell for every slice, coloured by the time the place adds. **Pass criterion**: browser tests on made-up tables find the strongest colour only in the slow place's row and only while it is slow, also when its callers wait for it; two slow places give two such rows, and a recording where nothing changed is calm everywhere. **Edge cases**: a place that takes less time than usual is as calm as one that takes the usual; a recording that is slow from its first slice is coloured against a second recording. **Code references**: `page.py`; `page.html`; `test_page.py`.

### AC-2 — Unknown and no work look different from nothing wrong

A cell whose part of the time is unknown is hatched, and a slice in which no work was finished is left empty. A slice whose parts add up to far more than the whole is hatched at every place, because they say little about the work that finished there. So is one in which nothing says how long work took from start to finish, because then nothing says whether the parts add up. The limit is the one in `M-0073/AC-5`, with the extra time counted as at least the usual time, so that it also holds while work isn't slow. **Pass criterion**: browser tests find all three, and none has the colour of a calm cell; on a made-up recording in which many calls end and their work doesn't, the slice is hatched when work is slow and also when it takes as long as usual. **Edge cases**: a place whose part is unknown in some slices only; a place whose usual part is unknown is hatched throughout; a slice whose parts are exactly at the limit keeps its colours. **Code references**: `page.py`; `page.html`; `test_page.py`.

### AC-3 — Choosing a slice in the picture moves the whole page

Clicking or dragging in the picture chooses a slice, as in the page's other charts, and an outline shows which one is chosen. Beside each row stand the place's part in that slice and its usual part. **Pass criterion**: a browser test clicks a cell and finds the slider, the map, the sentence at the top and the numbers beside the rows at that slice; moving the slider moves the outline. **Edge cases**: the first and the last slice; the width of a phone. **Code references**: `page.html`; `test_page.py`.

### AC-4 — The three recordings are looked at and the picture is judged

**Pass criterion**: this milestone's Validation records, for the shop's incident and both of the lab's recordings, the date, the FlowTime commit, what the picture shows, and what a plain chart of the time per piece of work at each place, as monitoring tools draw it, shows for the same tables. It ends with the maintainer's judgment whether the picture stays on the page. The criterion claims an observation and is met by the record.

## Constraints

- The page reads FlowTime's tables only, and nothing in it names the source.
- One HTML file, drawn as SVG, without a framework or a server.
- The place's part, the usual, the marks and the limit on what the parts add up to come from `M-0073`'s code; nothing works them out a second time.
- Colour is never the only sign: the numbers of the chosen slice stand beside the rows, and `M-0073`'s marks stay.

## Design notes

- The colour runs from grey to red in ten steps. Red already means on this page that time went by somewhere, and a scale of one colour can also be read by people who can't tell red from green.
- The colour is the time a place adds: its part of the time per finished piece of work, less its usual part, divided by the usual time from start to finish. It is calm at nothing or less, and strongest from three times that usual time. Each cell gets the nearest of the ten steps, so one that adds less than 15% of the usual time still looks calm. All rows share this scale.
- A place compared with its own usual part would mislead: in the shop's incident a payment that goes from 0.2 to 0.4 ms would look as bad as a real delay.
- `M-0073` needs its limit only while work is slow, because it marks nobody otherwise. The picture colours every slice. Without a limit there, a place that answers as fast as ever would get the strongest colour while work takes as long as usual, when enough work gets stuck after the place answered.
- CPU use would mislead as well: at the higher load the receiver is above 90% of its limit in the lab's slow recording and in its steady one.
- The rows stand in the order of the map, callers first.
- A recording is over, so the picture shows all of it, before and after the chosen slice alike.

## Surfaces touched

- `rewrite/premise-check/page.py`, `page.html` and `test_page.py`.

## Out of scope

- Two recordings side by side on one page.
- The other drawings of the experiment page, its what-ifs and its sound.
- Removing the small charts in the table.

## Dependencies

- `M-0073`, for each place's part of the time, the usual, the second recording it can come from, and the limit on what the parts add up to.

## References

- `rewrite/spec.md`: Stage A, step A1; step B2, which grows this page.
- `rewrite/input-tables.md`: the tables.

---

## Release note

No user-visible change: the programs are part of planning the rewrite, and FlowTime itself is untouched.

## Decisions made during implementation

- (none)

## Validation

**The three recordings**, 2026-12-28, in this devcontainer. Drawn with `uv run page.py` at `6a7d0c08`, the lab's slow recording compared with the steady one, and opened in Chromium. The picture's colours were read from the page. The plain chart is the average time per piece of work that each place finished, its waiting for other places included, from the same tables: that is how monitoring tools usually draw it.

| | The picture | The plain chart |
| --- | --- | --- |
| The shop's incident | The catalogue has the strongest colour in all 72 slices of the fault and is calm before it. No other place gets past step 4 of 10, and that is the cart in one slice before the fault. The checkout is hatched, because nothing says what is usual there. | The front end's middle value goes from 74 ms to 1,125 in the slow slices, the checkout's from 115 to 555 and the recommendations' from 3.9 to 204. The catalogue stays at 0.0 ms, because the delay comes before a call reaches it. |
| `loadtest-20261226T102008Z`, slow | Three bursts. Storage has the strongest colour in 13 of the 67 slices with work, the receiver in 5 and encryption in 2. The other places don't get past step 4. | The same three bursts, highest at the receiver, whose line also holds its waiting for the others. |
| `loadtest-20261227T103228Z`, steady | Calm, apart from the first step at the receiver in 2 slices. | Between 8.3 and 13.5 ms at the receiver, and lower elsewhere. |

The picture says most where the plain chart misleads: in the incident that chart points at three places that only wait. In the lab's slow recording both show when it was slow, and the picture adds how the time divides between the receiver and storage.

The maintainer's judgment, 2026-12-28: the picture stays on the page.

**The code**, at `6a7d0c08`:

- `uv run pytest`: 230 passed, with the shop's recording and a browser present. `uv run ruff check .`, `uv run ruff format --check .` and `uv run ty check`: clean.
- The tests catch each of 55 bugs planted one at a time in a copy of the programs, among them those that reviewers had got past them.
- A reviewer's own version of the rule, written from the text of this milestone, gives the colour that a browser shows in all 2,412 cells of the three recordings.
- In the shop's recording, dragging along the first and the last row reaches both ends, although the sentence at the top gets longer on the way and moves the picture.
- Looked at in light and dark, at the width of a desktop and of a phone.

## Deferrals

- (none)

## Reviewer notes

- With more slices than pixels a single slice fades: at 1,440 slices, one at step 8 looks like step 3 to 5 on a desktop, and like step 1 to 5 on a phone, depending on its screen. Where a cell is two pixels wide or less, as in the shop's recording on a phone, the outline covers the chosen cell. The numbers beside the rows stay right.
- If work usually takes no time at all, the legend says "0 ms longer or more", and any extra time gets the strongest colour.
- What this obliges later changes to do, until B2 replaces the page: change `page.py` and `page.html` together, which only the page's tests check. The limit on what the parts add up to now decides both the marks and the hatching, so a change to it also has to reach "Unknown" on the page, M-0073/AC-5 and M-0079/AC-2.
- Declined: using the grey of the page's lines for a calm cell, one colour fewer. A calm cell would then look more like one without work.
- On a phone, a swipe that starts on a row chooses a slice before the page scrolls, as it does on the page's other charts.
- The bugs were planted by hand, because no mutation tool is set up for these programs.
- The last independent review of the whole change asked for changes. Each defect it found is fixed with a test; no reviewer has read those last fixes.
