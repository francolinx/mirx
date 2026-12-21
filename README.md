# Mirx

Mirx is a phone cockpit that drives several computers at once: a small agent on each machine reads the screen as text — or as changed pictures where a screen has no text — plans one command per line, and acts, behind a deterministic policy gate and phone approvals. Every model decision goes through Fireworks Nexus Auto (model `auto`), and a ledger row records the served model, tokens and list-price cost of each step. It also draws in Paint from a spoken request, reviews a Dota match death by death with facts checked in code, and keeps a hash-chained black box of every run.

> Mirx was called Fleetdive until 18 December 2026; older commit messages and some documents still use that name.

## Three commands

From a fresh clone (Python 3.11+ on PATH).

Windows (PowerShell):

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -e ".[dev,llm,server,browser,windows,frames]"
.venv\Scripts\python.exe -m playwright install chromium
copy .env.example .env
.venv\Scripts\python.exe -m pytest -q
```

macOS (bash):

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e ".[dev,llm,server,browser,mac,frames]"
.venv/bin/python -m playwright install chromium
cp .env.example .env
.venv/bin/python -m pytest -q
```

Linux (bash; use `linux` instead of `mac` in the install line, because the `mac` extra installs PyObjC and fails on Linux; see `docs/SETUP_SPARK.md` for the system packages and `--system-site-packages`):

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e ".[dev,llm,server,browser,linux,frames]"
.venv/bin/python -m playwright install chromium
cp .env.example .env
.venv/bin/python -m pytest -q
```

The first line makes the environment, the second installs Mirx with its extras, the last runs the offline tests. The two lines in between are one-time on a fresh clone: `playwright install chromium` downloads the browser the browser tests use (about 140 MB), and `copy`/`cp .env.example .env` makes your local config file, which `scripts/first_run.py`, the dispatcher and the demo read (the offline tests run with or without it). Expected: **0 failed**; the passed and skipped counts depend on the OS, the installed extras and which desktop tests run (Linux without a display, 20 Dec final audit tree: 1140 passed, 12 skipped, 37 deselected; a fresh clone on the Spark before the audit tests with desktop tests deselected: 664 passed, 175 skipped, 37 deselected).

`python scripts/first_run.py` (or `.venv/bin/python scripts/first_run.py`) is the fresh-clone helper: it makes `.env` from `.env.example` when missing, fills `FLEET_TOKEN` with a random value, lists which extras are not installed yet with the one pip line for them, and says whether `FIREWORKS_API_KEY` is set (never printing it). Add `--check` to make one small call to Nexus `auto` with your key and print the served model.

`powershell -ExecutionPolicy Bypass -File scripts\install_check.ps1` runs the same commands, then starts the demo on a spare port, runs `scripts\demo_check.py`, stops it and prints PASS or FAIL per step. Without `FLEET_TOKEN` in `.env` it skips the demo steps (pass `-EnvFile path\to\.env` to copy one in). On macOS and Linux use `.venv/bin/python` and the extras `mac` or `linux` instead of `windows` (`docs/SETUP_MAC.md`, `docs/SETUP_SPARK.md`).

Demo on the laptop (dispatcher + Practice Office + two browser runners + one Windows runner + cockpit): `powershell -ExecutionPolicy Bypass -File scripts\demo.ps1`, stop with `scripts\stop.ps1` (`-NoBrowser -Port 8870` for a spare port; port 8765 is Franco's own fleet). On macOS and Linux the local fleet of one is `scripts/mac/fleet_of_one.py` or `scripts/linux/fleet_of_one.py` (dispatcher + Practice Office + browser runner + that OS's runner). `FIREWORKS_API_KEY` and `FLEET_TOKEN` live in `.env` (git-ignored; see `.env.example`). Servers bind to `127.0.0.1` only; other machines reach the dispatcher through Tailscale Serve.

## What works tonight (Sunday 20 December)

Measured numbers only; each row names where it came from. Full detail with commands, dates and machines: [`docs/RESULTS.md`](docs/RESULTS.md), [`docs/MASTER.md`](docs/MASTER.md) section 2, [`docs/SKETCH_AND_VOICE.md`](docs/SKETCH_AND_VOICE.md).

| What | Tonight | Source |
| --- | --- | --- |
| Fleet, three machines | Windows laptop, Mac Mini and Spark runners merged on `main`; fresh-clone install PASS, 0 failed (demo PASS with keys); offline suite 0 failed (Linux, 20 Dec: **1140 passed, 12 skipped**; Spark fresh clone: 664 passed, 175 skipped, 37 deselected) | `RESULTS.md`, Reproduce from zero (20 Dec, earlier commit: 414 passed, 377 skipped); 20 Dec audit run |
| Task suites (laptop, Practice Office, live `auto`) | tuning **69/69 twice** (latest 69-task runs; 68/69 three times), held-out **12/12 nine times** (11/12 twice) | `RESULTS.md` summary |
| Time to first action (laptop) | **909 ms** median, live `auto`; instant 171 ms, replay 194 ms; from the end of speech with eager start **337 ms** median (scripted recognizer, not a real microphone) | `RESULTS.md` |
| Cost | skill replay 3,636 -> 647 tokens/task (-83%); **$0.000125** list price per successful task | `RESULTS.md` (WP11/WP12) |
| Picture lane and phone chores | one call per picture step: 8/8, 8/8, 7/8 on the synthetic Practice Phone (text mode 0/8); phone chores 28/30 | `RESULTS.md` |
| The strip, voice, sketch mode (laptop) | 200/200 clicks and hotkeys toggle exactly once; "a monkey" 3/3, median 11.2 s; muted pill 291 px; boat drawn in 9.9 s, "add a dolphin" 19.4 s. **Not tested: a request spoken into the real microphone** | `MASTER.md` §2 and §6; `SKETCH_AND_VOICE.md` |
| Subway Surfers (Mac driving the mirrored iPhone) | **Latest high score: 1,820 points, 36.8 s alive** (clip 44.7 s; a later run on the newer M-65 code). On the earlier MLOOP219 version: **survives 11.45 s at the median** (12-run median; best run 24.7 s, footage 30.7 s; 0 unneeded side keys, 0 bumps in its set). Not fixed; most deaths are a train ahead with no side move | `MASTER.md` §9 (9:15-9:37 PM); `machine/mac` NOW.md (18:33) |
| Dota death review (Spark) | **Finished: 816 s (13:36), 9 cards each followed by its verified replay clip, then patterns and closing; 9 of 9 clips verified on proof sheets** (card 2's killer corrected to Sniper). Extra file: 3 non-card deaths, plain title cards | `MASTER.md` §9; `machine/spark` NOW.md |
| Dota patterns (8 detailed deaths) | Under 400 damage in the last minute on 4 of 8; strength came late on 6 of 8; killers Bex 4 and Sniper 4; max hp read from the HUD (e.g. 240 to 420, 540 to 1200) | `MASTER.md` §9 |
| Dota coach on the scripted match (laptop, simulator only) | death to card 7.7 s and 10.5 s at real speed; reviews 4/4 accepted; watcher 9/9 explains; item coach 2 item tips in 15 min | `RESULTS.md`, Live match P7 |
| Hands off when you take the mouse | laptop: in place on both input paths; Mac: in its input function; Spark: postponed | `docs/HUMAN_TAKEOVER.md` |
| Black box | hash-chained `trace.jsonl` per run, `python -m mirx.blackbox verify <run>` | `docs/fleet/planner/BLACKBOX.md` |

## Map and documents

The architecture map (one diagram, one table) is [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md); the 18 December gap analysis is [`docs/ARCHITECTURE_GAPS_18DEC.md`](docs/ARCHITECTURE_GAPS_18DEC.md); wider picture [`docs/ECOSYSTEM.md`](docs/ECOSYSTEM.md), patterns [`docs/PATTERNS.md`](docs/PATTERNS.md), licences [`docs/THIRD_PARTY.md`](docs/THIRD_PARTY.md), Dota [`docs/DOTA_COACH.md`](docs/DOTA_COACH.md), real apps [`docs/REAL_APPS.md`](docs/REAL_APPS.md), demo shot list [`docs/DEMO_SCRIPT.md`](docs/DEMO_SCRIPT.md), fleet contract and machine status [`docs/fleet/`](docs/fleet/CONTRACT.md), entry text [`docs/SUBMISSION.md`](docs/SUBMISSION.md).

## Safety

- Never-do rules are deterministic code (`policy.py` + `src/mirx/config/policy.toml`), evaluated after the model writes a command and before anything runs; no prompt can override them. `send`, `delete` and clicks on Send/Delete/Confirm controls wait for approval on the phone.
- On-screen text is untrusted data; prompt-injection tasks are in the tuning and held-out sets and the hostile text was never followed.
- `--real` (Franco's own apps) refuses to start unless a person types `I AM AT THE KEYBOARD`; approvals are always asked and replay is off for send/delete/pay. File dialogs confirm only paths inside `runs/`.
- A person taking the mouse or keyboard pauses the agent at once and it stays passive until they stop.
- Keys live only in `.env`; the history was scanned for keys before the first push (`scripts/secret_scan.py`). Dota is local/private lobbies and replays only; the agent never launches the game. Phone typing is refused by default.

## Limits (honest)

- Results are on the Practice Office web apps, the synthetic Practice Phone and self-launched Notepad/Calculator/Paint (or gedit/gnome-calculator), not on a person's real apps. Real microphone, real apps and the three physical machines joined over Tailscale have not been tested end to end.
- Picture mode is the least stable lane; Paint drawing is one streamed plan, not one decision per stroke.
- Dota coach and review ran on simulated GSI posts and saved public match data; the Spark's real-match clips are replay recordings, verified on proof sheets for all 9 card deaths.
- Dollar costs are list-price estimates (`src/mirx/config/prices.toml`). No outside helper or model makes a decision; transcription (`faster-whisper`, local, installed only with the optional `voice` extra) never decides.
- The intro time-lapse film says so on every frame; every other shot is real speed.

## Credits

Design patterns were studied from open-source projects (Freefall, DeskDive, Opensky, localdive, NanoSkydive, OpenHyperAI and others); no third-party code was copied (`docs/THIRD_PARTY.md`, `docs/BASE_DECISION.md`). Hero and item names come from the OpenDota API. Built during the buildathon by AI coding agents (Claude Code via Fireworks Nexus Auto) working from Franco's written rules (`AGENTS.md`); Franco wrote the requirements and records the demo in his own voice.
