# Mirx

Mirx is a phone cockpit that drives several computers at once: a small agent on each machine reads the screen as text — or as changed pictures where a screen has no text — plans one command per line, and acts, behind a deterministic policy gate and phone approvals. Every model decision goes through Fireworks Nexus Auto (model `auto`), and a ledger row records the served model, tokens and list-price cost of each step. It also draws in Paint from a spoken request, reviews a Dota match death by death with facts checked in code, and keeps a hash-chained black box of every run.

> Mirx was called Fleetdive until 18 December 2026; older commit messages and some documents still use that name.

## Three commands

From a fresh clone (Python 3.11+ on PATH):

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -e ".[dev,llm,server,browser,windows,frames]"
.venv\Scripts\python.exe -m playwright install chromium
copy .env.example .env
.venv\Scripts\python.exe -m pytest -q
```

The first line makes the environment, the second installs Mirx with its extras, the last runs the offline tests. The two lines in between are one-time on a fresh clone: `playwright install chromium` downloads the browser the browser tests use (about 140 MB), and `copy .env.example .env` gives the two tests that read `.env` an (empty) file. Expected on this laptop with `.env` in place: **495 passed, 376 skipped, 0 failed** (the 19 tests marked `windows` drive the real desktop; add `-m "not windows"` to leave them out: 476 passed, 376 skipped). Without `.env`, two tests that read it fail; the empty copy from `.env.example` is enough.

`powershell -ExecutionPolicy Bypass -File scripts\install_check.ps1` runs the same commands, then starts the demo on a spare port, runs `scripts\demo_check.py`, stops it and prints PASS or FAIL per step. Without `FLEET_TOKEN` in `.env` it skips the demo steps (pass `-EnvFile path\to\.env` to copy one in). On macOS and Linux use `.venv/bin/python` and the extras `mac` or `linux` instead of `windows` (`docs/SETUP_MAC.md`, `docs/SETUP_SPARK.md`).

Demo on the laptop (dispatcher + Practice Office + two browser runners + one Windows runner + cockpit): `powershell -ExecutionPolicy Bypass -File scripts\demo.ps1`, stop with `scripts\stop.ps1` (`-NoBrowser -Port 8870` for a spare port; port 8765 is Franco's own fleet). `FIREWORKS_API_KEY` and `FLEET_TOKEN` live in `.env` (git-ignored; see `.env.example`). Servers bind to `127.0.0.1` only; other machines reach the dispatcher through Tailscale Serve.

## What works tonight (Sunday 20 December)

Measured numbers only; each row names where it came from. Full detail with commands, dates and machines: [`docs/RESULTS.md`](docs/RESULTS.md), [`docs/MASTER.md`](docs/MASTER.md) section 2, [`docs/SKETCH_AND_VOICE.md`](docs/SKETCH_AND_VOICE.md).

| What | Tonight | Source |
| --- | --- | --- |
| Fleet, three machines | Windows laptop, Mac Mini and Spark runners merged on `main`; fresh-clone install PASS (20 Dec, `RESULTS.md`); offline suite **495 passed, 376 skipped, 0 failed** | `RESULTS.md`, Reproduce from zero; `MASTER.md` §2 |
| Task suites (laptop, Practice Office, live `auto`) | live loop 18:55-21:57: tuning **69/69 once in 22 passes** (65 to 69; 1481 of 1518 task runs), held-out **12/12 in 20 of 22** (11/12 twice) | `RESULTS.md`, Live loop |
| Time to first action (laptop) | **909 ms** median, live `auto`; instant 171 ms, replay 194 ms; from the end of speech with eager start **337 ms** median (scripted recognizer, not a real microphone) | `RESULTS.md` |
| Cost | skill replay 3,636 -> 647 tokens/task (-83%); **$0.000125** list price per successful task | `RESULTS.md` (WP11/WP12) |
| Picture lane and phone chores | one call per picture step: 8/8, 8/8, 7/8 on the synthetic Practice Phone (text mode 0/8); phone chores 28/30 | `RESULTS.md` |
| The strip, voice, sketch mode (laptop) | 200/200 clicks and hotkeys toggle exactly once; "a monkey" 3/3, median 11.2 s; muted pill 291 px; boat drawn in 9.9 s, "add a dolphin" 19.4 s. **Not tested: a request spoken into the real microphone** | `MASTER.md` §2 and §6; `SKETCH_AND_VOICE.md` |
| Subway Surfers (Mac driving the mirrored iPhone) | **Survives 32.9 s at the median in the latest set of 3** (M-65, 21:59: scores 1640, 1602, 407; median score 1602); best run 36.8 s, score 1820 (04c2b21128), footage 44.7 s. Sets vary a lot: the sets of 3 from 20:39 to 21:59 ran 7.9 to 32.9 s median. Top score (~25,000) not reached | `MASTER.md` §9; `machine/mac` NOW.md (21:59) |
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

## Limits (honest)

- Results are on the Practice Office web apps, the synthetic Practice Phone and self-launched Notepad/Calculator/Paint (or gedit/gnome-calculator), not on a person's real apps. Real microphone, real apps and the three physical machines joined over Tailscale have not been tested end to end.
- Picture mode is the least stable lane; Paint drawing is one streamed plan, not one decision per stroke.
- Dota coach and review ran on simulated GSI posts and saved public match data; the Spark's real-match clips are replay recordings, verified on proof sheets for all 9 card deaths.
- Dollar costs are list-price estimates (`config/prices.toml`). No outside helper or model is installed or used; transcription (`faster-whisper`, local) never decides.
- The intro time-lapse film says so on every frame; every other shot is real speed.

## Credits

Design patterns were studied from open-source projects (Freefall, DeskDive, Opensky, localdive, NanoSkydive, OpenHyperAI and others); no third-party code was copied (`docs/THIRD_PARTY.md`, `docs/BASE_DECISION.md`). Hero and item names come from the OpenDota API. Built during the buildathon by AI coding agents (Claude Code via Fireworks Nexus Auto) working from Franco's written rules (`AGENTS.md`); Franco wrote the requirements and records the demo in his own voice.
