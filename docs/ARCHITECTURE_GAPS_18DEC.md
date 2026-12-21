# Mirx architecture pipeline

State on Friday 18 December 2026, evening. Written from the code at `main f5df336`, `machine/mac 3e0e854` and `machine/spark 1d40fd5`, and from the assessment of 72 outside projects in `docs/ECOSYSTEM.md`.

This file says what the pipeline is today, where it falls short, and which parts would close each gap. **Nothing in a "part" column is built.** It is a map, not a schedule: it sets no order and assigns no work.

## 1. What does not change

1. Every model decision goes through `router.py` with model `auto`, and every call writes a ledger row.
2. The policy gate, phone approvals, the typed confirmations for real apps and for iPhone Mirroring, the kill switch, and dry run as the default.
3. Numbers are measured here and reported with their success rate. Figures from other projects are never quoted as ours.
4. No third-party code enters `src/` without a line in `docs/THIRD_PARTY.md`. OpenAI's closed Skydive is never driven.
5. A helper that does not decide (speech to text, pointing at a named target, moving the pointer) may run outside Nexus **only if the README says so**. A helper never chooses what to do.

## 2. The pipeline

```
            phone cockpit  <->  dispatcher (127.0.0.1, token; Tailscale Serve)  <->  one runner per machine
                                              |
  HEAR  ->  PREPARE  ->  UNDERSTAND  ->  SEE  ->  GATE  ->  ACT  ->  CHECK  ->  REMEMBER
  words     read-only    instant: 0      text     never-do   hands    did it    skills,
  as they   work done    calls           first;   rules,     per      happen?   game
  arrive    during       replay: 0       picture  approval,  machine  locally   memory
            speech       calls           when     takeover            where
                         Nexus auto      there is                     possible
                         for the rest    no text
```

`PREPARE` and takeover detection in `GATE` do not exist yet. Everything else exists in some form.

## 3. Stage by stage

Measured figures are the builders' own, from `docs/RESULTS.md` and the machine status files on 18 December.

| Stage | Today | Where it falls short | Part | Pattern seen in |
| --- | --- | --- | --- | --- |
| **HEAR** | The phone browser's recogniser fills the task box and streams interim words (`cockpit/index.html`). Before the final sentence only four phrases may run (scroll and page, up and down). A correction word cancels | The clock that reads 869 to 973 ms uses a scripted recogniser (`scripts/voice_first_action.py`). The real microphone has never been timed. Nothing useful happens while the person is still speaking | **A1** time the real microphone. **A2** (optional, at the desk) two local recognisers: a fast one for early words, an accurate one for the final sentence | OpenDive, Benson, Paraglide |
| **PREPARE** | Does not exist | The first model call starts only after the final sentence | **B1** eager start: on a stable partial sentence, route it, observe the screen, and ask for the first decision, executing nothing. Use the result only if the final sentence is the same text and the screen has not changed | terencela/spacedive (`spacedive/prep.py`), Doppio |
| **UNDERSTAND** | `grammar.py` (no model call, 171 ms to first action), `replay.py` (no model call, 194 ms), `planner.py` streaming one command per line, `decide.py` for bounded questions | A call has one 60-second timeout and two retries (`router.py`). A slow call is simply slow: a live image call took up to 9.7 s on the Spark | **C1** a deadline on every decision with a named fallback, and late answers thrown away | Doppio (1.4 s for text, 2.5 s with an image, then escalate) |
| **SEE** | Text first: numbered elements from UI Automation, Accessibility, AT-SPI or the page (`agents/base.py`). Picture mode: `agents/screenshot.py` asks for up to 16 controls as JSON, then the planner is called again. Live mode: `agents/frames.py` captures every 0.4 s, drops unchanged frames, keeps the newest, one image call in flight | Picture mode takes two model calls a look: 12.9 to 15.6 s a task at the median and 4 to 7 of 8 tasks. The Windows agent captures no frames at all | **D1** one streamed pointing call. **D2** a second, independent locate before a risky picture click. **D3** a closer second look at small targets. **D4** frame capture on Windows. **D5** (optional) a local pointing helper | Deixis (output shapes), Mars-CRM-Agent/OpenSkydive (act on streamed coordinates), Wingmate, Linger-Skydive, wr-web/openskydive (`dxcam`, `mss`) |
| **GATE** | `policy.py` and `src/mirx/config/policy.toml` on every command; approvals on the phone; typed phrases for `--real` and `--allow-iphone-mirror`; kill switch | Nothing notices the person taking the mouse or keyboard back (no such code anywhere in `src/`) | **E1** takeover detection. **E2** (optional) one approval for a run of typing. **E3** (later) a journal of actions with undo | Dexter-1, DeskDive, Linger-Skydive, SGLive; Valen; Dive Makeup |
| **ACT** | Windows: UI Automation through `pywinauto` (`agents/windows.py`). Mac: Accessibility, with events posted to the app's own process (`agents/mac_ax.py`). iPhone Mirroring: click only, from pictures (`agents/mac_iphone.py`). Linux: AT-SPI, X11 keys as a last resort (`agents/linux.py`). Browser: its own Chromium. Dota: `dota/bridge.py` and two Lua files. Eleven verbs | Taps posted to the iPhone Mirroring process are ignored. No `drag` or `hold`. The Dota bots do not receive Nexus's choices in the real game (found in the 18 December code review) | **F1** phone taps that land. **F2** phone keyboard grammar. **F3** voice-to-keys game mode. **F4** `drag` and `hold` verbs. **F5** Dota bridge repairs. **F6** (optional) a motor lane | Cua, Oxidive, Dexter-1 and terencela/spacedive (hardware-level posting in Python); terencela/spacedive (`spacedive/fast/`); Dexter-1 |
| **CHECK** | `executor.py` re-validates an element before acting and observes again afterwards | Every wait is a fresh observation or a fixed pause | **G1** waits checked on the machine: "until this text appears", "until the frame stops changing" | Mars-CRM-Agent/OpenSkydive (`hash`), Oxidive |
| **REMEMBER** | `replay.py` skills; `dota/gsi.py` keeps game state in memory; `meeting.py` | Game state uses only the single-player shape and is not kept after the run | **H1** game memory: every player when spectating, item times, kept on disk | 18 December code review |
| **FLEET** | Dispatcher, runner, cockpit with machine cards, steps, approvals and cost per minute. Rehearsed with five runners on one machine; the three machines have not yet joined over Tailscale | The phone shows steps, not screens | **I1** live screens in the cockpit, with taps. **I2** (later) offer the fleet to other agents as one tool | Rikinshah787/open-skydive (`docs/phone.md`); jevdrive, Cua Driver |

## 4. The parts

Size is an estimate for one builder: **S** a few hours, **M** most of a day, **L** longer or dependent on hardware.

| ID | Part | What it is | Closes | Size | Who decides | Needs from Franco |
| --- | --- | --- | --- | --- | --- | --- |
| A1 | Real-microphone clock | Time end of speech to first action with the actual recogniser, on the phone and at a desk | The claim "under a second" is unproven for real speech | S | - | His voice, at each device |
| B1 | Eager start | Do the read-only work during speech; reuse it only if the final sentence and the screen both match | Under a second with a real microphone, without ever acting on words that get corrected | M | Nexus | - |
| C1 | Decision deadline | Each call gets a time limit and a fallback (text plan, or ask again with a smaller picture); a late answer is discarded | Stalls of several seconds | S | Nexus | - |
| D1 | One pointing call | Nexus says **what** to press from the words; one image call answers **where** as `{"x","y"}`, `{"box"}`, `{"start","end"}` or `{"not_found": true}` on a 0 to 1,000 grid, streamed, and the hand moves when the coordinates arrive | Picture steps of 13 to 16 s; clicking things that are not there | M | Nexus | - |
| D2 | Two locates agree | For a risky picture click, locate twice independently and cancel if they differ | Wrong taps on a phone or canvas | S | Nexus | - |
| D3 | Closer look | Crop around the first answer and locate again | Small targets | S | Nexus | - |
| D4 | Windows frames | Capture with `dxcam`, `mss` as the fallback | No live or picture mode for desktop apps on the laptop (the browser agent takes its own pictures) | S | - | Confirm the two libraries' licences |
| D5 | Local pointing helper | Deixis-0.8B answering "where" on the machine | Only if D1 through Nexus is too slow | M | Nexus says what; the helper says where | Agree to a declared local helper |
| E1 | Takeover detection | Physical mouse or keyboard input pauses the task at once; synthetic input must not trigger it | Real-app mode fighting the person for the pointer | M | - | - |
| F1 | Phone taps that land | Bring iPhone Mirroring to the front, send press, hold, release as hardware-level events, and build the release after the hold | The phone lane does not work at all today | S | - | The Mac user signed in to the phone's Apple Account; the phone nearby and locked |
| F2 | Phone keyboard grammar | Home (Command-1), App Switcher (Command-2), and "open <app>" as Spotlight (Command-3), the app's name, Return: no picture, no model call | Finding an icon in a picture | S | - | Allow typing an app's name on the phone (today the phone lane refuses all typing). Forbidden apps stay refused |
| F3 | Voice-to-keys game mode | Each spoken command word presses its key once, straight from the partial transcript, from a per-app word list. No model call | A game lane that is actually at game speed | S | Nobody: it is a key map | Local bot lobby only; his decision whether synthetic keys into the game are acceptable |
| F4 | `drag` and `hold` | Two more verbs | Sliders, canvases, games | S | Nexus | - |
| F5 | Dota bridge repairs | Use the request call Valve's bot interface provides; start decisions on a timer or game events; lobby set to local scripts on a local host | The captain lane in the real game | M | Nexus | He starts Steam and the lobby |
| F6 | Motor lane | Nexus gives the step in words; Dexter-1 moves the pointer in a closed loop inside one window | Moving targets, smooth drags, the feel of the real thing | L | Nexus says what; the motor moves | An NVIDIA machine that can serve it; agree to a declared local helper |
| G1 | Local waits | A plan line can wait for text or for the frame to settle, checked on the machine | One model call per wait in multi-step work | M | Nexus writes the plan | - |
| H1 | Game memory | All ten players when spectating, item times, kept on disk | Match review with "what you had at minute 12" | M | Nexus | - |
| I1 | Live screens on the phone | One WebSocket per machine; JPEG frames only when the screen changed, a few a second; a tap on the picture is a click | The fleet is invisible from the phone | M | - | - |

## 5. Lanes

| Lane | Path | Speed today | With the parts |
| --- | --- | --- | --- |
| **Text** (any app with an accessibility tree) | hear, prepare, instant or replay or planner, text observe, gate, act, local wait | 171 to 194 ms with no model; 869 to 973 ms planned (scripted recogniser); 1,292 ms on the Mac desktop | B1 moves the model call into the time the person is still speaking |
| **Picture** (canvas, mirrored phone, unknown app) | planner says what, pointing call says where, gate, hardware-level act, frame check | 13 to 16 s a task | D1 to D3: one call a look |
| **Phone** (Mac with iPhone Mirroring) | keyboard grammar first; picture lane for taps; every action approved; forbidden apps refused | Does not work | F1, F2, then D1 |
| **Game: captain** (Spark, local bot lobby) | game state, Nexus picks a team intent, Valve's bot interface carries it out | Works on the simulator only; 1.3 to 2.6 s a decision | F5 |
| **Game: coach and review** | game state or match data, tips checked against the facts | Built | H1 |
| **Game: voice keys** | spoken word, key | Does not exist | F3 |
| **Motor** (optional) | planner step in words, closed-loop pointer, check | Does not exist | F6 |

## 6. Outside components and where each could run

None is installed. "Untested" means nobody here has run it.

| Component | Licence | Role | Windows laptop | Mac Mini M4 | Spark (aarch64, NVIDIA) |
| --- | --- | --- | --- | --- | --- |
| Earlybird-29M | MIT | Early words (English) | Untested; needs PyTorch | Its home platform | Untested |
| An accurate recogniser (Parakeet, Whisper small, or a Sherpa-ONNX pack) | Varies; read before use | The final sentence | Untested | Untested | Untested |
| Deixis-0.8B (GGUF) | Apache-2.0 | Says where a named target is | Through llama.cpp or Ollama; speed unknown | The same | The same |
| Dexter-1 client | Apache-2.0 | Sends steps, captures the window | Wheel for x64 | Wheel | Wheel for aarch64 |
| Dexter-1 server | Apache-2.0 | The motor model | Only with an NVIDIA card | MLX only; its README says that path adds 700 ms or more and the quality is poor | Undocumented; one test would settle it |
| Lumine-2 or OpenSkydive-9B | Apache-2.0 code | Game or desktop motor | Only with an RTX 40 or 50-class card and 16 GB or more of graphics memory | No | Not documented for aarch64 |
| `dxcam`, `mss` | To confirm | Screen capture | Yes | - | - |
| Cua Driver | MIT | Fallback hands for phone taps | - | Yes | - |

A Windows machine with a recent NVIDIA card would be the natural home for the Dexter-1 server and the only possible home for Lumine-2. Which graphics cards the Windows laptop and the Windows desktop have is not known here.

## 7. What stays out, and why

- **The closed Skydive and anything that rides it**: SkyBridge, colonelpanic8/freefall, opendyv, Joyride, Pocketdive, skydive-mac-cli, skydive-mcp, and jarvis-arc's proof of concept.
- **Realtime voice-and-video services** (Gemini Live, Qwen Omni Realtime and the shells built on them). They would bypass Nexus. Changed frames sent to Nexus are in; they are Mirx's live mode.
- **Local models that decide**: Kinglet, WSP Computer-Use, Valen-Decision, VegaML, Laya. The entry must show Nexus making the decisions.
- **Code under terms we cannot meet**: Swooplet and SeedDive (non-commercial), Pocketdive (GPL-3.0), AZERDSQ131/Open-Skydive (no licence), Cua's perception extension (AGPL-3.0).
- **Mirx's own picture loop driving a hero in real time.** A screenshot executor suits turn-based screens; a real-time game needs a motor or the game's own interface.

## 8. Open questions

For Franco:

1. Which game lanes: captain, voice captain, coach, review, voice keys, and whether to look into a game motor at all.
2. The phone: whose iPhone and Apple Account, and whether the phone lane may type an app's name.
3. Real apps on the laptop: a fixed list, or any app in front of him.
4. Which graphics card the Windows desktop has.
5. Whether a declared local helper for pointing or for the motor is acceptable in the entry. (A local speech helper already is, by the 18 December priority note.)

Unknown until tried:

- Whether hardware-level taps reach iPhone Mirroring on this Mac.
- Whether the Dexter-1 server runs on the Spark, and how fast.
- How long one pointing call through Nexus takes.
- The real-microphone delay on the phone and at a desk.
- Whether a replay feeds the game-state service the way live spectating does.

## 9. How to measure it

Tests other people already use, so the numbers can sit beside theirs:

| Test | What it shows | Reference point (not ours; see `docs/ECOSYSTEM.md` section 3) |
| --- | --- | --- |
| "Click A. No, wait, click B", 15 runs | Whether a correction is obeyed | An independent test of the official product reports A clicked first 15 times of 15 |
| 12 moving dots in 30 seconds | Reaction to a moving target: hits, false clicks, time per hit | The same test reports 7 hits for the official product and 0 for turn-based control |
| 19 static targets at 720p | Time per step and error in pixels | About 40 ms a step for Dexter-1; 75 to 704 ms for the other models listed |
| One control at a time (slider, date, switch) | Success and seconds against a person | A person: 4.8 s on average |
| End of real speech to first action | The number the demo promises | SGLive: 1.33 s at the median on recorded speech |
