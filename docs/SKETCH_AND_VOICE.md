# Sketch mode, the on-screen strip and voice on the laptop

Built on the planner branch on Sunday 20 December 2026 (4:30 to 6:00 AM Eastern) after Franco's 4:23 AM request, and tested on the Windows laptop, from 5:27 AM with his own voice. It is now merged into `main`; the notes at the end were the merge request (the cockpit `draw` routing is still open, see "Not tested, not done").

## What it is

1. **Sketch mode** (`src/mirx/sketch.py`, `sketch_win.py`, `sketch_run.py`, `scripts/sketch_paint.py`): a clean outline-and-fill picture in Paint.
   - One streamed Nexus `auto` call writes the picture as a list of shapes, back to front (`ellipse`, `blob`, `poly`, `tube`, `curve`, `line`, with `note` lines naming the parts). No picture is built in.
   - Code turns the list into mouse work. It rasterises the shapes into a label map, traces one closed pencil loop along the inner edge of every visible piece, and picks a pour point deep inside each piece. Loops and pours are simulated offline first; a pour that would escape its piece is cancelled before the mouse moves.
   - In Paint: Pencil and black for the loops, Fill for the pours (grouped by colour), thin lines last. Toolbar colours are read from the window itself, names and real colours.
   - Two checks on the agent's own capture of the canvas: before pouring (an open outline is redrawn; if it is still open the piece is left unfilled, so nothing can flood the canvas), and at the end (a piece that is still white or has the wrong colour is poured again).
   - Only a Paint window the agent launched is touched. A real key press or mouse move pauses the picture; stop ends it.
2. **The strip** (`src/mirx/overlay.py`): a small always-on-top pill with the state, a microphone button (mute / unmute, also Ctrl+Alt+M) and a stop button (also Ctrl+Alt+S), plus notes beside the place the agent is working ("Outlining the head.", "The outline of the tail is open. Drawing it again before I pour."). It never takes the focus, and notes let clicks through. It can be dragged; a right-click closes it; `MIRX_OVERLAY_POS=bottom` starts it at the bottom.
3. **Voice on the laptop's own microphone** (`src/mirx/voice_local.py`, `scripts/mirx_voice.py`): the microphone is read through winmm, speech is cut out by loudness against a running noise floor, and each segment is transcribed on the laptop by Whisper (`faster-whisper`, model `base.en`). Audio never leaves the machine, and while muted the microphone is closed (Windows shows no microphone in use). Transcription only. What the words ask for:
   - `stop`, `mute`, `quit` act at once, by a small grammar with no model call. So does a plain `draw <anything>` when the canvas is empty.
   - Anything else, and anything said while a picture is on the canvas, is decided by one short Nexus `auto` call (`src/mirx/voice_intent.py`): a new picture, a change to the picture, a task, or not a request. "Can you draw a boat?", "when you draw a boat" and "put a dolphin in the water" all land where they should; "dry a monkey" is corrected to "draw" in code.
   - Pieces of one sentence said with pauses are joined: nothing is acted on until there has been about a second of quiet.
   - A change ("add a dolphin") sends the last picture's shape list back to the model, which returns the whole new list; the picture is redrawn with the change.
   - One request said while a task is running waits and runs next.
   - Tasks go to the normal planner through `auto` and the policy gate.
4. **It mutes itself.** The words it hears go to Nexus as text, so an open microphone next to a video, a call or a conversation would send that speech out. After 3 things in a row that were not requests (or 40 s of such speech), or 10 minutes with nothing said, the microphone is closed and the strip says so; one click or Ctrl+Alt+M opens it again. Speech longer than 25 s with no pause is never sent. `--automute 0` keeps the microphone open regardless.
5. **Captures are the Paint window's own rendering** (PrintWindow), so a window or the strip lying over the canvas is not in the picture, and no click goes through another window: a stroke or pour whose point is covered is skipped and counted. The strip moves off the canvas while a picture is drawn.

## How to run it (laptop)

```
python -m venv .venv ; .venv\Scripts\python -m pip install openai pywinauto Pillow mss faster-whisper pytest
.venv\Scripts\python scripts\sketch_paint.py "a cute cartoon monkey sitting, with a banana beside it" --runs 3
.venv\Scripts\python scripts\sketch_paint.py --plan-only "a small sailboat on the sea" --change "add a dolphin"   (no Paint, no mouse)
.venv\Scripts\python scripts\mirx_voice.py            (starts muted; click the microphone, then speak)
.venv\Scripts\python scripts\mirx_voice.py --listen   (starts with the microphone open)
.venv\Scripts\python scripts\mirx_voice.py --say "draw a red sailboat" --say "put a dolphin next to it"
.venv\Scripts\python scripts\mirx_voice.py --mic-check
```

Sketch mode and the strip need nothing beyond what the hub's environment already has (Pillow, mss, pywinauto, openai, tkinter). Only voice needs `faster-whisper`.

## Measured (Windows laptop, live `auto`, Paint launched by the agent)

Request: "a cute cartoon monkey sitting, with a banana beside it" (run 3: the spoken sentence "Draw a monkey holding a banana.", played from a recording made with Windows text to speech). Times are seconds from the request (run 3: from the end of speech). Source: each run's `result.json` under `runs/sketch/` and `runs/voice/` on the laptop.

| Run | Time | Finished | First stroke | Plan | Drawing | Loops | Pours | Repairs | Line match |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 4:47 AM | 21.0 | not measured | 3.3 | 14.1 | 30 | 25 | 0 | not measured |
| 2 | 4:51 AM | 17.1 | not measured | 5.5 | 7.6 | 25 | 21 | 0 | 1.0 |
| 3 (from speech) | 5:03 AM | 18.0 | 9.6 | 4.4 | 9.2 | 36 | 26 | 0 | 1.0 |
| 4 | 5:11 AM | 18.0 | 7.6 | 3.3 | 10.9 | 31 | 27 | 2 outlines redrawn | 1.0 |
| 5 (plan asked while Paint opens) | 5:11 AM | 12.3 | 4.5 | 4.0 | 8.3 | 28 | 23 | 0 | 1.0 |

- 5 of 5 pictures finished. Every plan was served by `deepseek-v4p1-flash-1214-ultrafast` (chosen by Nexus `auto`), 3,002 to 5,253 tokens, $0.0028 to $0.0057 a picture at list price (`src/mirx/config/prices.toml`).
- Run 1 used 4 ms a mouse point; runs 2 to 5 use 2 ms. Opening Paint takes 3.6 to 4.5 s of every run.
- Speech to text (local Whisper `base.en`, CPU): 423 to 496 ms for three recorded sentences of 1.4 to 3.2 s; all three transcribed correctly except the name ("Merx" for "Mirx").
- A typed task through the voice path, "open Notepad and type hello from Mirx": done in 3 steps, first action 3.6 s after the request.
- Tests: `tests/test_sketch.py`, `tests/test_voice_local.py` and `tests/test_voice_bar.py`, 27 passed off the laptop at 6:00 AM (17 of them also ran on the laptop at 4:58 AM).

### Franco's own voice (5:27 to 5:33 AM)

Source: the strip's log on the laptop, `runs/voice/20261220-051956/voice.jsonl` and `ledger.jsonl`. This was the first version of the strip (grammar only, every pause ends a sentence).

| Said (as transcribed) | What happened | Finished | First stroke | Plan | Drawing | Served by |
| --- | --- | --- | --- | --- | --- | --- |
| "Can you draw a boat?" | drawn | 8.2 s | 5.3 s | 2.5 s | 3.2 s | `glm-5p3-flash` |
| "Can you draw a boat sailing in front of the sunset?" | drawn | 19.0 s | 12.7 s | 5.5 s | 7.4 s | `deepseek-v4p1-flash-1214-ultrafast` |
| "Can you draw a spongebob?" | no picture: empty plan | | | | | `deepseek-v4p1-flash-1214-ultrafast` |
| "Draw a dolphin." | no picture: empty plan | | | | | `deepseek-v4p1-flash-1214-ultrafast` |
| "When you draw a boat." | sent to the task planner, refused | | | | | |
| "If I just dry the monkey but then I had" | sent to the task planner, refused | | | | | |
| "the dolphin jumping through the water." (after a pause) | treated as a task, did nothing | | | | | |

What that showed, and what was changed (commits `2722d43`, `2eff00e`, `c68bc8f` on `planner`):

- **Pauses split one sentence into separate commands.** Pieces are now joined until about a second of quiet.
- **Loose phrasing missed the grammar.** One short `auto` call now decides what the words ask for.
- **Empty plans.** Both failed pictures have the same ledger line: 6,000 completion tokens (the whole budget) and an empty reply; the served model spent it all thinking. The budget is now 16,000, an empty reply is asked for once more with twice the budget, and the prompt says to decide the layout quickly. After the change (plan only, 5:44 AM, `runs/sketch/plandolphin-054455` and `planchange-054448`): "a dolphin" 12 shapes in 4.1 s with 2,824 tokens; "a small sailboat on the sea" 15 shapes in 3.5 s; then "add a dolphin jumping out of the water next to the sailboat" 30 shapes in 3.3 s with 2,638 tokens, all 22 lines of the first list kept.
- **The strip had been dragged over the canvas** and was in both boat captures. Captures now come from the Paint window itself and the strip moves away (typed run at 5:39 AM, `runs/voice/20261220-053930/draw-1`: sailboat finished in 9.9 s, first stroke 4.7 s, `own_capture` true, nothing over the picture).
- **A change, end to end in Paint (typed through the voice path, 6:00 AM,** `runs/voice/20261220-060006`**):** "draw a small sailboat on the sea" finished in 10.5 s (first stroke 5.3 s, plan 4.6 s, drawing 5.9 s); then "put a dolphin jumping out of the water next to it" was decided as a change by the `auto` call and the picture was redrawn with the dolphin in 19.4 s (first stroke 11.2 s, plan 6.9 s, drawing 8.8 s). Both plans served by `deepseek-v4p1-flash-1214-ultrafast`.
- **Left unmuted next to other speech (5:44 to 5:50 AM,** `runs/voice/20261220-054114`**):** 12 utterances that were not for it (a video or conversation near the laptop) were transcribed and sent to the intent call as text. All 12 were decided "not a request" and nothing was done (the intent call took 0.7 to 1.7 s for the 11 of them read from the ledger). One had been joined from 12 pieces over about a minute. That is why it now mutes itself (item 4 above), and why the recogniser no longer gets an opening prompt: one of those sentences came back starting with "Mirx,", a word from the prompt.

## Not tested, not done

- **The fixes above with his real voice.** Joining and the intent call ran on live speech (12 of 12 decided correctly as not requests) but not yet on a spoken request. Self-muting is tested with stand-ins for the strip and the model (`tests/test_voice_bar.py`), not yet on the live microphone. The Bluetooth headset is untested.
- Speech is acted on after the speaker stops (about 0.9 s of quiet, then about 0.45 s of transcription, then the intent call when one is needed: 0.7 to 1.7 s measured). It does not act while he is still talking.
- A change redraws the whole picture in a new Paint window; it does not edit the picture in place.
- The phone cockpit and the dispatcher do not know about sketch mode yet: a `draw` task sent from the phone still runs the old stroke painter.
- Hosted Whisper on Fireworks is refused for the Nexus-plan key (HTTP 403, "This endpoint is not included"), which is why speech to text is local.
- Each picture opens a fresh Paint window (about 4 s). Reusing the open window would cut that.

## For the hub (merge notes)

- New files only, plus one line in `pyproject.toml` (`voice = ["faster-whisper>=1.0"]`): `src/mirx/sketch.py`, `sketch_win.py`, `sketch_run.py`, `overlay.py`, `voice_local.py`, `voice_intent.py`, `scripts/sketch_paint.py`, `scripts/mirx_voice.py`, `tests/test_sketch.py`, `tests/test_voice_local.py`, `tests/test_voice_bar.py`, this file.
- `docs/THIRD_PARTY.md` lists: faster-whisper (MIT), CTranslate2 (MIT), the Whisper `base.en` weights (MIT, OpenAI; downloaded from Hugging Face on first use), numpy (BSD-3-Clause).
- README: say that speech to text on the laptop is a local helper used for transcription only and that every decision goes through Nexus `auto`.
- **Bug in the old painter:** `WindowsAgent.draw_setup` treats every short `ListItem` in the Paint window as a colour, so the model is offered `Oval`, `Rectangle`, `Heart` and the rest of the shape gallery as colour names. `sketch_win._swatch_colours` keeps only items whose middle is one flat colour that differs from the toolbar around it.
- To route the cockpit's `draw "<what>"` to sketch mode, call `sketch_run.draw_in_paint` from `agent_runner` where `DrawPlanner` is built today.
