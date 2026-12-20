# Sketch mode, the on-screen strip and voice on the laptop

Built on the planner branch on Sunday 20 December 2026 (4:30 to 5:20 AM Eastern) after Franco's 4:23 AM request, and tested on the Windows laptop. Nothing here is on `main` yet; see "For the hub" at the end.

## What it is

1. **Sketch mode** (`src/mirx/sketch.py`, `sketch_win.py`, `sketch_run.py`, `scripts/sketch_paint.py`): a clean outline-and-fill picture in Paint.
   - One streamed Nexus `auto` call writes the picture as a list of shapes, back to front (`ellipse`, `blob`, `poly`, `tube`, `curve`, `line`, with `note` lines naming the parts). No picture is built in.
   - Code turns the list into mouse work. It rasterises the shapes into a label map, traces one closed pencil loop along the inner edge of every visible piece, and picks a pour point deep inside each piece. Loops and pours are simulated offline first; a pour that would escape its piece is cancelled before the mouse moves.
   - In Paint: Pencil and black for the loops, Fill for the pours (grouped by colour), thin lines last. Toolbar colours are read from the window itself, names and real colours.
   - Two checks on the agent's own capture of the canvas: before pouring (an open outline is redrawn; if it is still open the piece is left unfilled, so nothing can flood the canvas), and at the end (a piece that is still white or has the wrong colour is poured again).
   - Only a Paint window the agent launched is touched. A real key press or mouse move pauses the picture; stop ends it.
2. **The strip** (`src/mirx/overlay.py`): a small always-on-top pill with the state, a microphone button (mute / unmute, also Ctrl+Alt+M) and a stop button (also Ctrl+Alt+S), plus notes beside the place the agent is working ("Outlining the head.", "The outline of the tail is open. Drawing it again before I pour."). It never takes the focus, and notes let clicks through. It can be dragged; a right-click closes it; `MIRX_OVERLAY_POS=bottom` starts it at the bottom.
3. **Voice on the laptop's own microphone** (`src/mirx/voice_local.py`, `scripts/mirx_voice.py`): the microphone is read through winmm, speech is cut out by loudness against a running noise floor, and each segment is transcribed on the laptop by Whisper (`faster-whisper`, model `base.en`). Audio never leaves the machine, and while muted the microphone is closed (Windows shows no microphone in use). Transcription only: `stop`, `mute`, `quit` and `draw <anything>` are matched by a small grammar with no model call; any other sentence goes to the normal planner through Nexus `auto` and the policy gate (sandbox apps).

## How to run it (laptop)

```
python -m venv .venv ; .venv\Scripts\python -m pip install openai pywinauto Pillow mss faster-whisper pytest
.venv\Scripts\python scripts\sketch_paint.py "a cute cartoon monkey sitting, with a banana beside it" --runs 3
.venv\Scripts\python scripts\mirx_voice.py            (starts muted; click the microphone, then speak)
.venv\Scripts\python scripts\mirx_voice.py --say "draw a red sailboat"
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

- 5 of 5 pictures finished. Every plan was served by `deepseek-v4p1-flash-1214-ultrafast` (chosen by Nexus `auto`), 3,002 to 5,253 tokens, $0.0028 to $0.0057 a picture at list price (`config/prices.toml`).
- Run 1 used 4 ms a mouse point; runs 2 to 5 use 2 ms. Opening Paint takes 3.6 to 4.5 s of every run.
- Speech to text (local Whisper `base.en`, CPU): 423 to 496 ms for three recorded sentences of 1.4 to 3.2 s; all three transcribed correctly except the name ("Merx" for "Mirx").
- A typed task through the voice path, "open Notepad and type hello from Mirx": done in 3 steps, first action 3.6 s after the request.
- Tests: `tests/test_sketch.py` and `tests/test_voice_local.py`, 17 passed on the laptop and off it.

## Not tested, not done

- **Franco's own voice through the microphone.** The microphone opens and delivers blocks (2 s check: 66 blocks, level near 0 with nobody speaking). Real speech, his accent, room noise and the Bluetooth headset are untested.
- Speech is acted on after the speaker stops (about 0.6 s of quiet, then about 0.45 s of transcription). It does not act while he is still talking, and the "click A, no wait, click B" correction rule is not wired into this path.
- The phone cockpit and the dispatcher do not know about sketch mode yet: a `draw` task sent from the phone still runs the old stroke painter.
- Hosted Whisper on Fireworks is refused for the Nexus-plan key (HTTP 403, "This endpoint is not included"), which is why speech to text is local.
- Each picture opens a fresh Paint window (about 4 s). Reusing the open window would cut that.

## For the hub (merge notes)

- New files only, plus one line in `pyproject.toml` (`voice = ["faster-whisper>=1.0"]`): `src/mirx/sketch.py`, `sketch_win.py`, `sketch_run.py`, `overlay.py`, `voice_local.py`, `scripts/sketch_paint.py`, `scripts/mirx_voice.py`, `tests/test_sketch.py`, `tests/test_voice_local.py`, this file.
- `docs/THIRD_PARTY.md` needs: faster-whisper (MIT), CTranslate2 (MIT), the Whisper `base.en` weights (MIT, OpenAI; downloaded from Hugging Face on first use), numpy (BSD-3-Clause).
- README: say that speech to text on the laptop is a local helper used for transcription only and that every decision goes through Nexus `auto`.
- **Bug in the old painter:** `WindowsAgent.draw_setup` treats every short `ListItem` in the Paint window as a colour, so the model is offered `Oval`, `Rectangle`, `Heart` and the rest of the shape gallery as colour names. `sketch_win._swatch_colours` keeps only items whose middle is one flat colour that differs from the toolbar around it.
- To route the cockpit's `draw "<what>"` to sketch mode, call `sketch_run.draw_in_paint` from `agent_runner` where `DrawPlanner` is built today.
