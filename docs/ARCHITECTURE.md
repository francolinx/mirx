# Mirx architecture

State on Sunday 20 December 2026, evening, `main` (planner, spark and mac merged). This is the one map of the project as it is tonight. The 18 December gap analysis (parts A1-I2, outside components) is kept in [`ARCHITECTURE_GAPS_18DEC.md`](ARCHITECTURE_GAPS_18DEC.md); the wider system picture is [`ECOSYSTEM.md`](ECOSYSTEM.md), patterns [`PATTERNS.md`](PATTERNS.md), licences [`THIRD_PARTY.md`](THIRD_PARTY.md).

```
                 phone browser (Tailscale Serve / localhost) -- cockpit: machines, tasks, approvals, cost
                                        |
                      dispatcher  (127.0.0.1, FLEET_TOKEN, SQLite, /ws)  -- serves cockpit at /
                       |  policy gate (policy.toml) and approvals      |  ledger (every model call)
                       |                                              |
     +-----------------+------------------+                           |
     | runner, Windows laptop             | runner, Mac Mini          | runner, DGX Spark (Linux)
     |  UIA / browser / frames            |  Accessibility, iPhone    |  AT-SPI, X11 keys
     |  strip, voice, sketch (Paint)      |  Mirroring (Subway loop)  |  Dota GSI coach, recorder,
     |  human-takeover guard              |  takeover detector        |  death review, black box
     +-----------------+------------------+-----------+---------------+------------------+
                       |                              |
                       +------ mirx.router.Router ----+---> Fireworks Nexus Auto (model "auto")
                                                        every model decision; ledger row per call
     planner notes in Git (docs/fleet/planner/TO_MAC.md, TO_SPARK.md, MASTER.md) -> commits on
     planner / machine/mac / machine/spark -> hub merges into main
```

## Parts

| Part | File | How to run it | How it was measured |
| --- | --- | --- | --- |
| Phone cockpit and dispatcher | `src/mirx/server/dispatcher.py`, `src/mirx/cockpit/index.html`, `src/mirx/server/practice.py` | Windows: `powershell -File scripts\demo.ps1`; macOS/Linux: `scripts/mac/fleet_of_one.py` or `scripts/linux/fleet_of_one.py`; check `scripts\demo_check.py`; `scripts\stop.ps1` | `demo_check.py` PASS from a fresh clone (`RESULTS.md`, Reproduce from zero, 20 Dec); five-runner rehearsal 12.3 s (`fleet_rehearsal.py`) |
| Runner, Windows laptop | `src/mirx/agent_runner.py`, `agents/windows.py`, `browser.py`, `frames.py`, `guards.py` | `python -m mirx.agent_runner --real` (typed `I AM AT THE KEYBOARD`); `scripts\join_fleet_check.py` | tuning 69/69 twice (19 Dec), held-out 12/12 nine times; first action 909 ms median (live `auto`) |
| Runner, Mac with the mirrored phone | `agents/mac.py`, `mac_ax.py`, `mac_iphone.py`, `mac_takeover.py`; Subway loop `scripts/mac/phone_subway_play.py`, `subway_reader.py` | on the Mac: `.venv/bin/python -m mirx.agent_runner`; phone loop per `docs/SETUP_MAC.md` | Mac desktop first action 1,292 ms; Subway Surfers median 11.45 s on the current version MLOOP219 (12 runs), best run 24.7 s (`machine/mac` NOW.md, 18:33) |
| Runner, Spark (Linux) | `agents/linux.py`, `linux_dota.py`, `linux_keys.py` | on the Spark: `.venv/bin/python -m mirx.agent_runner`; Dota: `scripts/linux/dota_start.py` | Linux conformance 8/8; held-out Linux pair 2/2 repeated; `RESULTS.md` Spark sections |
| Router and ledger | `src/mirx/router.py`, `src/mirx/ledger.py`, `src/mirx/config/prices.toml` | every call through `Router` with model `auto`; `python -m mirx.evals.suite --set tuning` | served model read back per row; tuning 69/69 at 7,201 tokens/task median 4.31 s; replay 3,636 -> 647 tokens/task (`RESULTS.md` summary) |
| Policy gate and approvals | `src/mirx/policy.py`, `src/mirx/config/policy.toml`, `src/mirx/executor.py`, `tests/test_core.py` | runs on every command; approvals on the cockpit; takeover rule `docs/HUMAN_TAKEOVER.md` | never-do and approval tests in `test_core.py`; send/delete/pay ask approval in demo; laptop takeover on both input paths, Mac detector, Spark postponed |
| Strip, voice and sketch mode | `src/mirx/overlay.py`, `scripts/mirx_voice.py`, `voice_local.py`, `voice_intent.py`, `sketch.py`, `sketch_win.py`, `sketch_run.py` | `.venv\Scripts\python.exe scripts\mirx_voice.py`; `scripts\sketch_paint.py "a monkey"` | 200/200 clicks and hotkeys toggled once; "a monkey" 3/3 median 11.2 s; voice intent live; `docs/SKETCH_AND_VOICE.md` |
| Dota coach and death review | `src/mirx/dota/` (`gsi.py`, `live.py`, `deaths.py`, `death_review.py`, `watcher.py`, `item_coach.py`, `recorder.py`, `bridge.py`, `*.lua`), `scripts/linux/coach_page.py`, `dota_start.py`, `dota_live_replay.py` | `scripts\linux\dota_start.py` on the Spark; `gsi_sim.py` for the scripted match | 4/4 reviews accepted, death to card 7.7 s and 10.5 s at real speed, watcher 9/9 explains, item coach 2 item tips in 15 min (`RESULTS.md`, Live match P7); real match: 9 of 9 death clips verified on proof sheets, review video 816 s / 13:36 (`machine/spark` NOW.md, `MASTER.md` §9) |
| Black box of traces | `src/mirx/blackbox.py`, `scripts/blackbox_view.py`, `docs/fleet/planner/BLACKBOX.md` | `python -m mirx.blackbox verify <run folder>`; `scripts\blackbox_view.py` | hash-chained `trace.jsonl` per run, never committed; `tests/mac/test_mac_blackbox.py` and blackbox tests |
| Planner notes in Git | `docs/fleet/planner/` (`TO_MAC.md`, `TO_SPARK.md`, `MASTER.md`, `BLACKBOX.md`), `docs/fleet/status/*/NOW.md`, `REQUESTS.md`, `CONTRACT.md` | hub reads, merges and answers; machines read their notes each loop | merged 20 Dec: planner `282c54c`, spark `c39e261`, mac `65a2318`; `pytest -q` 0 failed (Linux, 20 Dec: 1140 passed, 12 skipped) |

## What stays out

Closed Skydive and tools riding it; realtime voice/video services that bypass Nexus; local models that decide (a speech-to-text helper transcribes only); anything not in `docs/THIRD_PARTY.md`; driving a hero in real time by screenshot loop; public matchmaking or public lobbies in Dota (local/private only).
