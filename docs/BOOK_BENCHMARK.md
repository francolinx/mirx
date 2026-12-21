# The picture-book race: Mirx against Skydive

One task, given to both in the same words, each recorded on its own screen, shown side by side.

## The task (say or type exactly this to both)

> Make a ten-page children's picture book in Paint called "Help Is on the Way". It is Christmas Eve and a big red fire truck comes to save Christmas. Page 1 is the cover. Every page has a picture and one short sentence of the story. Write the words by hand with the pencil or a brush: do not type them. Save every page.

## Rules, the same for both

| Rule | Why |
| --- | --- |
| Paint, one page per canvas, canvas 1000 x 600, zoom 100% | same paper for both |
| The clock starts when the task is given and stops when page 10 is saved | one number to compare |
| Nobody touches the mouse or keyboard while it runs | it is the agent's work |
| The whole screen is recorded from before the task is given | nothing is cut |
| One attempt each for the video; rehearsals do not count | a fair take |

## What to compare

| Question | How to read it off the recording |
| --- | --- |
| How many of the 10 pages were finished? | count the saved pages |
| How long did it take? | the clock in the side-by-side video |
| How long until the first line was drawn? | the clock at the first stroke |
| Can you read the words? Were they written, not typed? | look at the pages |
| Is it the same fire truck on every page? | look at the pages |
| Does the story make sense from page 2 to page 10? | read it aloud |

## How Mirx does it

`scripts/paint_book.py` (see its first lines for the options).

1. One Nexus `auto` call writes the book: the words and the picture for each of the 10 pages.
2. Ten more `auto` calls plan the ten pictures, side by side, while the first pages are already being drawn.
3. Each page is drawn in a Paint window Mirx opens: closed pencil outlines, bucket fills, then the words underneath, letter by letter with the pencil (`src/mirx/handwriting.py`).
4. Pages are saved as PNG and joined into `book.pdf`, `book.gif` and `sheet.jpg` under `runs/book/<name>-<time>/`; `book.json` has the seconds per page, the tokens and the models Nexus served.

What is and is not the model's work: the story, the words on each page and every shape of every picture come from Nexus. The letter shapes come from a built-in single-line alphabet (Hershey simplex), drawn with a hand's wobble; the model does not design the letters.

On the laptop: double-click `Start the book.cmd` in `Downloads\mirx_planner`, or run

```
.venv\Scripts\python.exe scripts\paint_book.py --name race
```

Touching the mouse or keyboard pauses it; the strip's stop button or Ctrl+Alt+S ends it.

## The side-by-side video

```
python scripts/side_by_side.py mirx.mp4 skydive.mp4 --labels Mirx Skydive --start 3.5 12.0 --finish 310 0 -o race.mp4
```

`--start`: the second in each recording at which the task was given (both then begin at 0:00). `--finish`: seconds after its start at which each one saved page 10 (0 = it did not finish). `--speed 4` makes a 4x time-lapse; the clock still shows real time. Needs ffmpeg.

## Rehearsal results

Filled in from `book.json` after each rehearsal on the laptop.
