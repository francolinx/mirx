# Echo and Echo Vision 1: what they are and what Mirx takes from them

Written 9:41 PM, Sunday 20 December 2026, by the planning chat, at Franco's request (9:25 PM). Sources read:
`https://github.com/deegolol/echo` at commit `7efeb0e` (588 files: 135 Python files, about 41,000 lines, in
`src/freefall/`; a Rust Windows client of about 5,100 lines; 289 test files) and the model card at
`https://huggingface.co/deegoo/echo-vision-1`. The repository was read only. Nothing from it was run or copied.

## What Echo is

Echo is Freefall (MIT, already in `docs/THIRD_PARTY.md` as one of the designs Mirx was built after) plus a
Windows client, local voice, and its own click model. Its parts:

| Part | What it does | Where |
|---|---|---|
| Line commands, run as they stream | One command a line (`click #12`, `type #7 "..."`, `press ctrl+s`); each line runs when its newline arrives; one dispatcher runs gate then executor in order | `commands.py`, `brain/loop.py` |
| Accessibility first | The client reads the app's UI Automation tree into a numbered table; the planner acts on `#N`; the client re-reads the element and refuses a stale one | `elements.py`, `clients/windows/src/uia.rs` |
| Named target to a point | "the search field" is matched against the table by word credit and role, and only then handed to a vision model | `live/resolve.py` |
| Click model fallback | Echo Vision 1 answers `XXX YYY` on a 0 to 999 grid; a second look at a native-resolution crop around the first answer | `live/swoop.py`, model card |
| Instant commands | A grammar matched before any model: open, scroll by notches or pages, tabs, zoom, find, a spoken key chord, "again" | `instant.py` |
| Experience replay | A verified run is turned into a recipe with the user's own words cut out as parameters; replays through the gate; falls back to the planner | `live/workflows.py`, `live/skills.py`, `live/app_maps.py` |
| Early transcription | Speech to text starts 250 ms into the pause, before the recording is closed | `audio/early.py` |
| Wait that follows the words | 360 ms of quiet ends a finished request, 850 ms is given to one that stops on "and" | `early_start.py` (`adaptive_end_ms`) |
| Early start | Harmless steps (open, scroll) begin from the half-heard sentence; anything that cannot be undone waits for the full one | `early_start.py` |
| Lookahead | The next screenshot and element table are fetched while the current step still runs | `live/lookahead.py` |
| Takeover and kill | Listen-only mouse and keyboard hooks; its own events carry a tag; a person's input pauses the agent; Esc twice stops everything | `act/interrupt*.py`, `bridge/killswitch.py` |
| Safety gate | Deny rules for typed shell text, always-ask key chords, a risk score, and a floor: a control whose own name is risky asks whatever the verb | `safety/gate.py` (2,188 lines) |
| Overlay | A top orb, a companion cursor with one bubble, note cards, and a drawing grammar (box, arrow, numbered step, card, pen) in the same stream as the clicks | `draw.py`, `clients/windows/src/bin` |
| Local voice | Parakeet v3 speech to text and Kokoro-82M text to speech on the CPU | `local-ai/stt_server.py`, `audio/` |
| Self-control | "hide yourself", "be quiet", "clear notes" are routed before the planner | `live/local.py` |
| Per-app notes and tips | Short instructions that reach the model only while that app is in front | `app_notes.py`, `live/app_tips.py` |
| Screen prewarm | The newest frame is kept in the local model's prompt cache so a planning call reads only the request | `live/screen_stream.py` |

Its published numbers (its own, on an RX 7800 XT; not re-measured here): 16 of 16 desktop tasks in 100.1 s,
1.69 planner calls a task, 96.2% of clicks through the accessibility tree; voice suite 8 of 9 with a median of
1,172 ms from the end of speech to the first action; the click model 83.3% of 72 Windows targets with the second
look (77.8% without), 345 ms a look.

## Echo Vision 1 (the model)

MiniCPM-o 4.5 with a desktop click adapter (rank 32) merged in, as one GGUF file plus a projector: 8.1 GB at
Q8 (about 10.6 GB of video memory) or 4.7 GB at Q4. It is trained on public interface datasets and the
author's own Windows pairs. It takes a picture 1,280 pixels wide and `Click point for: <description>` and
answers two three-digit numbers. Not taken tonight, for two reasons that stand apart from the deadline: its
weights are marked research and non-commercial (2,428 training rows carry research-only terms), and the
buildathon is about Nexus `auto` making every model decision. After the buildathon it fits the DGX Spark as a
local second opinion for picture screens (the mirrored phone, Dota): Mirx already asks twice before a risky
click (`picture.py` D2) and already looks again at a crop (D3), so the model would slot in as the second,
independent answer. Not for Origins or any paid use unless it is retrained without those rows.

## Mirx beside it

| Echo part | Mirx today | Verdict |
|---|---|---|
| Line commands run as they stream | `commands.py`, `planner.py`, `executor.py` | have |
| Accessibility table, `#N`, stale check | `agents/windows.py`, `mac.py`, `linux.py`; "block: stale element" | have |
| Second look at a crop; 0 to 1000 grid | `agents/screenshot.locate` (D1 to D3) | have |
| Instant grammar | `grammar.py`, 15 phrases + open | **widened tonight** (switch) |
| Named control clicked with no model | none: every click went through the planner | **added tonight** (switch) |
| Replay | `replay.py`: same sentence, same app, re-checked against the screen | have; parameters are next |
| Early transcription, wait that follows the words | fixed 600 ms, then Whisper | **added tonight** (switch) |
| Early start from half a sentence | `agents/linux_keys.py` for game keys only | next |
| Lookahead | `prepared` step in the executor | have |
| Takeover | `guards.TakeoverWatch` (Windows hooks), `mac_takeover.py`; postponed on the Spark at Franco's word | have |
| Esc twice | voice "stop", the strip's stop button | next (small) |
| Gate with a risky-name floor | `policy.py`: a click on Send, Delete, Pay asks or is blocked | have |
| Deny rules for typed shell text | not needed: Mirx only acts in Notepad, Calculator, Paint and its own practice pages | not needed |
| Companion cursor, drawing grammar | the strip and notes (`overlay.py`); Mirx draws in Paint itself | next |
| Local text to speech | none, on purpose tonight (the video needs a human voice) | later |
| Per-app tips | none | next; changes the prompt, so the suites must be re-run |
| Black box, fleet over three machines, phone lane, Dota review | Mirx only | Echo has none of these |

## Brought in tonight (branch `planner`, tests in `tests/test_instant_plus.py`, `tests/test_voice_early.py`)

All three are OFF unless their switch is set, because the pass rates in the README were measured without them.

1. `MIRX_INSTANT_PLUS=1`: "scroll down three times", "go down two pages", "zoom in", "find", "press control s",
   "press enter" run with no model call. A chord is accepted only when every word is a key and
   `guards.chord_allowed` passes; closing and quitting chords never are.
2. `MIRX_INSTANT_PLUS=1`: "click Save", "press the equals button", "tap seven" click the control when exactly
   one clickable element on the screen has that label. Two matches or none: the planner decides as before.
   The command still passes the gate, so "click Delete" still asks.
3. `MIRX_STT_EARLY=1`: Whisper starts 250 ms into the pause. If only quiet follows, that transcript is used
   and nothing is transcribed twice. A request of four words or more that does not end on a dangling word
   closes after 360 ms of quiet in place of 600; one that ends on "and", "the", "to" is given 850 ms.

## Next, in this order (after the entry is in)

1. Run both suites with the two switches on; if the pass rates hold, make them the default.
2. Parameters in `replay.py`: "save it as report" learned once answers "save it as notes" with no model call.
3. Early start for harmless steps from half a sentence (open, scroll), behind the same gate.
4. Esc twice as a hard stop beside the voice "stop".
5. A drawing grammar for the overlay (box, arrow, numbered step on `#N`) so Mirx can point at things.
6. Echo Vision 1 on the Spark as the second answer on picture screens (research use only).
