# Mirx

**One phone or one voice command, several computers doing desktop work at once. Every model decision is made by Fireworks Nexus Auto.**

<p align="center">
  <img src="docs/figures/book_timelapse.gif" width="760" alt="Mirx drawing and hand-lettering a picture book in Paint by itself"><br>
  <em>The start of a real run on the Windows laptop, sped up 10x: Mirx draws and hand-letters a 10-page picture book in Paint, from plans made by 16 Nexus Auto calls in 32 s.</em>
</p>

| **909 ms** | **171 ms** | **1,481 / 1,518** | **12 / 12** | **$0.000125** | **3 systems** |
| :---: | :---: | :---: | :---: | :---: | :---: |
| median time to first action through Nexus Auto | instant commands, no model call | office task runs passed in 22 live passes (97.6%) | held-out tasks, in 20 of 22 passes | list price per successful task | Windows, macOS with a mirrored iPhone, Linux |

## For judges: the 15-second version

| Question | Answer |
| --- | --- |
| **Who is it for?** | People who own more than one computer and a phone, and still do repetitive desktop work by hand on each of them. |
| **What is the problem?** | Chores wait for the one computer you are sitting at, and a desktop agent that drives one machine in one session does not change that. |
| **What is the approach?** | A small agent on each machine reads the screen as text (or as changed pictures), plans one command at a time and acts behind a policy gate. A phone cockpit or a voice strip sends a task to any machine, or to several at once. |
| **How is Fireworks Nexus used?** | Every model decision goes through one router with model id `auto`. The served model, tokens, cost and latency of every step go into a ledger and onto the phone. The coding agents that built Mirx ran on Nexus Auto too, and so did a 5,796-call review of this repository ([`docs/AUDIT_NEXUS.md`](docs/AUDIT_NEXUS.md)). |
| **Why does fast inference matter here?** | An agent feels like a remote hand only when it moves at once: 909 ms at the median to the first action, 171 ms for instant commands, 194 ms for a replayed skill. |
| **How do I run it?** | Three commands and one key, below. `scripts/first_run.py --check` makes one live Nexus Auto call and prints the model that served it. |
| **Is it safe to let it act?** | Never-do rules are code, not prompts. Send and Delete wait for approval on the phone. Prompt-injection tasks are in the tuning and held-out sets. |
| **What is measured?** | Every number in the results table below, with the file it came from. |
| **What are the limits?** | Listed in [Limits a judge should know about](#limits-a-judge-should-know-about). |

```mermaid
flowchart LR
    Phone["Phone cockpit"] --> Disp["Dispatcher on the hub"]
    Voice["Voice strip on the desktop"] --> A1
    Disp --> A1["Agent: Windows laptop"]
    Disp --> A2["Agent: Mac with a mirrored iPhone"]
    Disp --> A3["Agent: Linux on a DGX Spark"]
    A1 --> Router["One router, model id auto"]
    A2 --> Router
    A3 --> Router
    Router --> Nexus["Fireworks Nexus Auto"]
    Router --> Ledger["Ledger: served model, tokens, cost, latency per step"]
    Nexus --> Gate["Policy gate: never-do rules as code, approval for Send and Delete"]
    Gate --> Act["Click, type, draw"]
```

## The approach

Mirx is a phone cockpit that drives several computers at once: a small agent on each machine reads the screen as text — or as changed pictures where a screen has no text — plans one command per line, and acts, behind a deterministic policy gate and phone approvals. Every model decision goes through Fireworks Nexus Auto (model `auto`), and a ledger row records the served model, tokens and list-price cost of each step. It also draws in Paint from a spoken request, reviews a Dota match death by death with facts checked in code, and keeps a hash-chained black box of every run.

## How Fireworks Nexus is used

- **At run time.** Every planning, picture and voice decision is one call to `mirx.router.Router` with model id `auto`. No other model service is called; speech-to-text is local and never decides.
- **Evidence.** Each step writes the served model, tokens, cached tokens, latency and list-price cost to a ledger, and the phone shows the running total as a cost meter.
- **What Nexus contributed.** Speed: 909 ms at the median to the first action, and a 10-page picture book planned in 32 s by 16 calls. Cost: $0.000125 list price per successful task, and a replayed skill uses 83% fewer tokens.
- **While building.** The coding agents (Claude Code) were connected to Nexus Auto. A review of the whole repository ran through the same router: 5,796 calls, and a second pass confirmed 431 of the findings ([`docs/AUDIT_NEXUS.md`](docs/AUDIT_NEXUS.md)).

## Run it: three commands and one key

From a fresh clone (Python 3.11+ on PATH):

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -e ".[dev,llm,server,browser,windows,frames]"
.venv\Scripts\python.exe -m playwright install chromium
copy .env.example .env
.venv\Scripts\python.exe -m pytest -q
```

The one thing to bring is a Fireworks Nexus key. `scripts\first_run.py` makes `.env` and says what is missing; with the key in `.env`, `scripts\first_run.py --check` makes one live Nexus Auto call and prints `PASS Nexus auto answered in ... ms; served by <model>`.

The first line makes the environment, the second installs Mirx with its extras, the last runs the offline tests. The two lines in between are one-time on a fresh clone: `playwright install chromium` downloads the browser the browser tests use (about 140 MB), and `copy .env.example .env` gives the two tests that read `.env` an (empty) file. Expected on this laptop with `.env` in place: **500 passed, 376 skipped, 0 failed** (the 19 tests marked `windows` drive the real desktop; add `-m "not windows"` to leave them out: 481 passed, 376 skipped). No test needs a real key.

`powershell -ExecutionPolicy Bypass -File scripts\install_check.ps1` runs the same commands, then starts the demo on a spare port, runs `scripts\demo_check.py`, stops it and prints PASS or FAIL per step. Without `FLEET_TOKEN` in `.env` it skips the demo steps (pass `-EnvFile path\to\.env` to copy one in). On macOS and Linux use `.venv/bin/python` and the extras `mac` or `linux` instead of `windows` (`docs/SETUP_MAC.md`, `docs/SETUP_SPARK.md`).

Demo on the laptop (dispatcher + Practice Office + two browser runners + one Windows runner + cockpit): `powershell -ExecutionPolicy Bypass -File scripts\demo.ps1`, stop with `scripts\stop.ps1` (`-NoBrowser -Port 8870` for a spare port; port 8765 is Franco's own fleet). `FIREWORKS_API_KEY` and `FLEET_TOKEN` live in `.env` (git-ignored; see `.env.example`). Servers bind to `127.0.0.1` only; other machines reach the dispatcher through Tailscale Serve.

## Open it like an app, stop it with your voice

*Added on Monday 21 December, after the entry form closed.*

<p align="center"><img src="docs/figures/pill_app.gif" width="760" alt="The Mirx pill on the laptop: three buttons under it, one is clicked, lights run round the pill while Paint is drawn in, the line under it changes with every step, then Done"></p>
<p align="center"><sub>The laptop, 21 December: one click on the Mirx icon, one click on a button. A real run in real time, cut in three places; the page was drawn from a plan Nexus Auto had made earlier that night.</sub></p>

- **One icon per computer, no terminal.** `scripts\make_app_shortcut.ps1` (Windows), `scripts/linux/make_app_launcher.sh`, `scripts/mac/make_app.sh`. The icon opens a pill at the top of the screen with buttons under it; the buttons are a small JSON file ([docs/APP.md](docs/APP.md)). Tried on the Windows laptop; the Linux and macOS launchers are written and not yet run.
- **The pill says what Mirx is doing.** Lights run round its edge while it works, and the line under it changes with every step. When a picture comes from a saved plan and no model is called, it says so.
- **Your voice stops it, the way your hand on the mouse does.** While it draws, the microphone listens for "stop" (also "Mirx, stop", "wait", "hold on"). Speech is turned into text on the laptop itself (Whisper, local) and only compared with those words; nothing is sent anywhere, and talk longer than 2.6 s is not transcribed at all. Measured on the laptop with recordings fed into a running drawing: stopped 0.5 to 0.8 s after the word. Windows only; not yet tried with a live voice.

## Measured results, Sunday 20 December

Measured numbers only; each row names where it came from. Full detail with commands, dates and machines: [`docs/RESULTS.md`](docs/RESULTS.md), [`docs/MASTER.md`](docs/MASTER.md) section 2, [`docs/SKETCH_AND_VOICE.md`](docs/SKETCH_AND_VOICE.md).

| What | Tonight | Source |
| --- | --- | --- |
| Fleet, three machines | Windows laptop, Mac Mini and Spark runners merged on `main`; fresh-clone install PASS (20 Dec, `RESULTS.md`); offline suite **495 passed, 376 skipped, 0 failed** | `RESULTS.md`, Reproduce from zero; `MASTER.md` §2 |
| Task suites (laptop, Practice Office, live `auto`) | live loop 18:55-21:57: tuning **69/69 once in 22 passes** (65 to 69; 1481 of 1518 task runs), held-out **12/12 in 20 of 22** (11/12 twice) | `RESULTS.md`, Live loop |
| Time to first action (laptop) | **909 ms** median, live `auto`; instant 171 ms, replay 194 ms; from the end of speech with eager start **337 ms** median (scripted recognizer, not a real microphone) | `RESULTS.md` |
| Cost | skill replay 3,636 -> 647 tokens/task (-83%); **$0.000125** list price per successful task | `RESULTS.md` (WP11/WP12) |
| Picture lane and phone chores | one call per picture step: 8/8, 8/8, 7/8 on the synthetic Practice Phone (text mode 0/8); phone chores 28/30 | `RESULTS.md` |
| The strip, voice, sketch mode (laptop) | 200/200 clicks and hotkeys toggle exactly once; "a monkey" 3/3, median 11.2 s; muted pill 291 px; boat drawn in 9.9 s, "add a dolphin" 19.4 s. **Not tested: a request spoken into the real microphone** | `MASTER.md` §2 and §6; `SKETCH_AND_VOICE.md` |
| Subway Surfers (Mac driving the mirrored iPhone) | **Survives 32.9 s at the median in the latest set of 3** (M-65, 21:59: scores 1640, 1602, 407; median score 1602); best score 2037 (cb35ce45b0, 31.6 s alive, 22:43), footage 36.4 s; longest run 36.8 s (score 1820, 04c2b21128). Sets vary a lot: the sets of 3 from 20:39 to 21:59 ran 7.9 to 32.9 s median. Top score (~25,000) not reached | `MASTER.md` §9; `machine/mac` NOW.md (21:59) |
| Dota death review (Spark) | **Finished: 816 s, 9 cards each followed by its verified replay clip, then patterns and closing; 9 of 9 clips verified on proof sheets** (card 2's killer corrected to Sniper; cards re-rendered from the corrected text). Also a captioned cut, 699 s, with what happened / the moment it was lost / what would have kept you alive under each clip (27-row check sheet read), and 720p copies. Extra file: 3 non-card deaths, plain title cards | `MASTER.md` §9; `machine/spark` NOW.md (21:18) |
| Dota patterns (8 detailed deaths) | Under 400 damage in the last minute on 4 of 8; strength came late on 6 of 8; killers Bex 4 and Sniper 4; max hp read from the HUD (e.g. 240 to 420, 540 to 1200) | `MASTER.md` §9 |
| Dota coach on the scripted match (laptop, simulator only) | death to card 7.7 s and 10.5 s at real speed; reviews 4/4 accepted; watcher 9/9 explains; item coach 2 item tips in 15 min | `RESULTS.md`, Live match P7 |
| Hands off when you take the mouse | laptop: in place on both input paths; Mac: in its input function; Spark: postponed | `docs/HUMAN_TAKEOVER.md` |
| Black box | hash-chained `trace.jsonl` per run, `python -m mirx.blackbox verify <run>` | `docs/fleet/planner/BLACKBOX.md` |

## Map and documents

The architecture map (one diagram, one table) is [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md); the 18 December gap analysis is [`docs/ARCHITECTURE_GAPS_18DEC.md`](docs/ARCHITECTURE_GAPS_18DEC.md); wider picture [`docs/ECOSYSTEM.md`](docs/ECOSYSTEM.md), patterns [`docs/PATTERNS.md`](docs/PATTERNS.md), licences [`docs/THIRD_PARTY.md`](docs/THIRD_PARTY.md), Dota [`docs/DOTA_COACH.md`](docs/DOTA_COACH.md), real apps [`docs/REAL_APPS.md`](docs/REAL_APPS.md), demo shot list [`docs/DEMO_SCRIPT.md`](docs/DEMO_SCRIPT.md), fleet contract and machine status [`docs/fleet/`](docs/fleet/CONTRACT.md), entry text [`docs/SUBMISSION.md`](docs/SUBMISSION.md).

## Safety

- Never-do rules are deterministic code (`policy.py` + `config/policy.toml`), evaluated after the model writes a command and before anything runs; no prompt can override them. `send`, `delete` and clicks on Send/Delete/Confirm controls wait for approval on the phone.
- On-screen text is untrusted data; prompt-injection tasks are in the tuning and held-out sets and the hostile text was never followed.
- `--real` (Franco's own apps) refuses to start unless a person types `I AM AT THE KEYBOARD`; approvals are always asked and replay is off for send/delete/pay. File dialogs confirm only paths inside `runs/`.
- A person taking the mouse or keyboard pauses the agent at once and it stays passive until they stop.
- Keys live only in `.env`; the history was scanned for keys before the first push (`scripts/secret_scan.py`). Dota is local/private lobbies and replays only; the agent never launches the game. Phone typing is refused by default.

## Built during the buildathon

The first commit is dated 17 December 2026, inside the build period (14 to 20 December). Design patterns were studied from open-source projects and no third-party code was copied; the list is in [`docs/THIRD_PARTY.md`](docs/THIRD_PARTY.md). AI assistance is disclosed in full in [`docs/SUBMISSION.md`](docs/SUBMISSION.md) under "AI disclosure": coding agents on Nexus Auto wrote most of the code, a separate planner chat directed them and wrote part of it, and the words on the Dota death cards came from that planner chat, not from Nexus.

## Limits a judge should know about

- Results are on the Practice Office web apps, the synthetic Practice Phone and self-launched Notepad/Calculator/Paint (or gedit/gnome-calculator), not on a person's real apps. Real microphone, real apps and the three physical machines joined over Tailscale have not been tested end to end.
- Picture mode is the least stable lane; Paint drawing is one streamed plan, not one decision per stroke.
- Dota coach and review ran on simulated GSI posts and saved public match data; the Spark's real-match clips are replay recordings, verified on proof sheets for all 9 card deaths.
- Dollar costs are list-price estimates (`config/prices.toml`). No outside helper or model is installed or used; transcription (`faster-whisper`, local) never decides.
- The intro time-lapse film says so on every frame; every other shot is real speed.

## Credits

> Mirx was called Fleetdive until 18 December 2026; older commit messages and some documents still use that name.

Design patterns were studied from open-source projects (Freefall, DeskDive, Opensky, localdive, NanoSkydive, OpenHyperAI and others); no third-party code was copied (`docs/THIRD_PARTY.md`, `docs/BASE_DECISION.md`). Hero and item names come from the OpenDota API. Built during the buildathon by AI coding agents (Claude Code via Fireworks Nexus Auto) working from Franco's written rules (`AGENTS.md`); Franco wrote the requirements and records the demo in his own voice.
