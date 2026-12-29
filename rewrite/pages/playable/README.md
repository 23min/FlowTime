# Playable FlowTime

An experiment in showing how work flows through a system. A short score describes the system, and the page draws and plays what happens to it over one window of time. Changing the score, a dial or a cable changes the drawing at once.

The engine is a toy written for this page, and the four systems and their numbers are invented. Nothing here says anything about FlowTime's own engine, and none of it is a design for FlowTime's interface.

## Open it

Open `index.html` in a browser. It needs no build and no server, but it does need the internet, for the score's editor (CodeMirror) and the fonts.

The published page is listed in [`rewrite/README.md`](../../README.md). It consists of `index.html` and the `.js` files beside it, without `checks/`.

## Layouts

All of them draw the same run.

| Layout | What it shows |
| --- | --- |
| Patch | Modules on a grid with cables between them, like a modular synthesizer |
| Flow | The same modules from left to right, with the number of calls on each cable |
| Matrix | Callers as rows and the services they call as columns |
| Tracks | A row per service, like a drum machine: the busier the service, the more steps it fills |
| Reef | A creature per service, with an arm for every server |
| Sketches | Five abstract drawings side by side: Comb, Circle, Quiet circle, Unrolled and Waterfall |

## Files

| File | What it holds |
| --- | --- |
| `index.html` | The page, its styles and the explanation below the drawing |
| `app.js` | Controls, the score's editor, and the drawing of every layout but Reef and Sketches |
| `engine.js` | The toy engine: reads a score and works out one row of numbers per service |
| `tunes.js` | The four systems, as scores |
| `layouts.js` | Where the modules and cables go |
| `tracks.js` | How the run becomes bars and steps |
| `worlds.js` | Reef, and the helpers the sketches share with it |
| `sketches.js` | The five sketches |
| `themes.js` | The colour schemes |
| `sound.js` | The three sounds; the page works without this file, only silent |

## Checks

`checks/run.sh` runs every check in a real browser and prints a line for each; its first lines say what it needs. For a picture of a sketch, run this from `checks/`:

```bash
PORT=8900 node sk.js market 190 waterfall
```

The arguments are the system, the moment (0 to 359) and the sketch, or `-` for all five. The picture goes to `checks/out/`.

## What it showed

- Grey for structure, with colour only for levels, stays readable as a system grows.
- History matters: of the sketches that were kept, all but Comb show the whole window at once, what has passed and what is still to come.
- On real recordings the colour can't be how busy a service is, which is what it means here. In openshift-lab's recordings of 26 December 2026 (slow in bursts) and 27 December 2026 (steady), the receiver used 97% and 91% of its CPU limit at full load, though requests took far longer in the slow one.
- Colour by how long each service takes blames the callers of a slow one, because they wait for it. In the recorded incident of an online shop, colour by the time each service adds itself points at the right one. `M-0079` puts a Waterfall coloured that way on the page that shows real recordings.

## Still open

- Which colour scheme to keep.
- Whether the sound and Reef stay.
- Whether 80% busy is the right limit for Quiet circle to open up a service. It is a guess.
