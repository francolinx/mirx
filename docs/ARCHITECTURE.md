# Mirx architecture

## The voice agent, as it stands on Monday 21 December 2026 (branch `planner`)

After the buildathon the rule "no local model may decide" no longer binds, so this part names what each stage is
today, what was measured, and what is not built. The fleet picture further down is the state that was submitted.

```
 you speak
    |
  EARS      speech to text on the computer; no audio leaves it          src/mirx/voice_local.py, stt_parakeet.py
    |  words
  GRAMMAR   stop, mute, quit, window commands, draw, real on/off:       voice_local.command_of, window_cmd.py
    |       decided with no model call
  BRAIN     one call to Fireworks Nexus `auto` says what kind of        voice_intent.py, decide.py, router.py
    |       request it is; then one step at a time
  LOOP      a goal that needs the screen: look, ONE step from Nexus,    go_task.py (no operating-system code in it)
    |       check it, do it, wait for the page, look again
  GATE      never-do rules; a step that pays, sends or deletes asks     go_task.gate, policy.py, real_gate.py,
    |       you each time; "turn off real mode" to stay in Mirx's apps; config/policy.toml, agents/guards.py,
    |       your hand on the mouse stops it                             agents/mac_takeover.py
  EYES      the window in front as a numbered list, in the page's own   see.py: see_win.py (UI Automation),
    |       order (the system's accessibility list), read in one pass   see_mac.py (AX), see_linux.py (AT-SPI)
  HANDS     a click, keys, the wheel, an address, per system; a thing   the same three files; the phone:
    |       is read again right before it is clicked                    scripts/mac/phone_subway_play.py
    |
  EVENT LOG every stage writes a line; after a session a report says    session_report.py, docs/EVENT_LOG.md
            what was asked, what was done, where it got stuck and why;
            it is sent on only if the owner of that copy switched that on
```

The app is the same on every system: a small pill or bar whose buttons start these programs, with Stop by a click,
by voice or by taking the mouse (`scripts/mirx_app.py`, `src/mirx/overlay.py`; on the Mac `scripts/mac/mirx_bar.py`).

| Stage | What it is today | Measured | Not built, or next |
| --- | --- | --- | --- |
| Ears | Parakeet TDT 0.6B v3 on the processor (sherpa-onnx), Whisper `base.en` behind it | 192 synthetic readings each: Parakeet 159 word for word, 3.9% of words wrong, about 0.25 s a sentence; Whisper 139, 7.0%, about 1.3 s (`docs/APP.md`) | Not measured on a person's voice at a real microphone. The microphone is open with no wake word. |
| Grammar | Fixed phrases, with the name Mirx taken as an address however it is spelt | Unit tests only | |
| Brain | Nexus `auto` for every decision; each call is a ledger row with the model that served it | First action 909 ms median on the laptop (submitted figure) | |
| Whole request | `workflow.py`, `know.py`, `talk.py` | A long job in parts that can be taken up again ("continue"), notes per site and program, what was asked just before. Measured 21 Dec on 25 kept-back tasks, two runs each: 49 of 50, where the loop before it did 29. How it works and how it was measured: `docs/GENERAL.md` | What the learned notes bring; programs that are not web pages |
| Loop | `go_task.py`: one goal carried out a step at a time in the window in front; what is said meanwhile goes into the same goal | On the laptop, Chrome 159 (21 Dec, 8:20 AM): a blank tab to "1 item in cart" on Amazon in 28 s and 10 steps; cart to checkout stopped at the sign-in page and asked in 4.5 s; two requests in a row through `scripts/mirx_voice.py` with the real pill. Same day, 9:10 to 9:23 AM, with what is just below the screen offered too: the same job in 5 steps and 16.9 s (6 steps and 18.9 s without it, same browser, minutes apart); a fact read from a Wikipedia table in 2 steps and 7.2 s (17 steps and 76 s before a table cell said its own value). YouTube, search and play the first video: 5 steps and 16 s. On the Spark (Linux, Firefox, eBay): a pack into the cart in 10 steps and 30.9 s; the Wikipedia fact in 2 steps and 6.8 s. The read below the screen gave 6 steps there once and 15 another time, with clicks that did not land, and is switched off on Linux for now. On the Mac mini (macOS 27.3, Chrome), 10:43 to 11:00 AM: Amazon, a pack into the cart from the results page in 2 steps and 6.4 s (the button was below the screen); the test shop: sign-in asked for, and `declined` at the order button with the total. On the laptop: a Google search answered in 2 steps and 5.6 s, a cable into an eBay cart in 7 steps and 25 s | The read below the screen on Linux (not a gain there yet); remembering per site what worked. The whole list of ideas is in `docs/FUSION.md` |
| Gate | Policy file, approvals, real-desktop switch typed by the person, hands-off; in the loop, a yes for each step that pays, sends or deletes (a button under the pill, or the words) | Tests in `tests/test_core.py`, `test_here_task.py`; hands-off on Windows and the Mac; on Linux the watch tells Mirx's own input from a person's (a synthetic click is not counted). The whole checkout on a made-up test shop (`tests/fixtures/shop`) in Chrome on the laptop, 21 Dec, 10:08 to 10:14 AM: sign-in asked for and the job went on after "continue"; the selected address and card kept; the question at **Place your order** with the total; a no left the order unplaced, a yes (given by the rehearsal, on that shop's pages only) placed it; the password, card number and security code fields were never shown to the model | The order button with a real account. Hands-off on Linux with a person at the keyboard. On Linux, Firefox does not give its address yet, so the rules that go by site do not apply there |
| Eyes | The accessibility list of the window in front, read in one cached call and kept in the page's own order (`see_win.py`); Linux's ran on the Spark (55 to 260 ms a look, Chrome and Firefox); the Mac's ran on the Mac mini (Chrome: 364 to 413 ms a look on an Amazon results page of 3,980 nodes; no rows there, so no "— item —" lines) | Calculator on Windows, three requests of three (21 Dec, 4:41 AM); an Amazon results page in Chrome: 150 to 200 ms a look | An aim model for things the list does not have. Measured on the Spark, not wired: Deixis-0.8B hit 42 of 90 named targets (median miss 2 px, 274 ms), Deixis-4B 46 of 90 (812 ms), both said "not found" 10 of 10 times for things that were not there. Half is too few to click on its word alone: it is a fallback whose click gets checked. |
| Hands | Windows UIA and input, macOS accessibility and events, Linux AT-SPI and keys; the phone through iPhone Mirroring, Subway Surfers only | Submitted figures in `docs/RESULTS.md`; on macOS 27 the phone window is brought forward through LaunchServices (0.06 s) | A fast hand for Dota (Dexter-1, Lumine-2): not measured yet |
| Event log | `voice.jsonl`, `ledger.jsonl`, `report.md` per session; `runs/app/events.jsonl` per button run; a collector that only takes rows | The collector's rules were checked as the public role (insert yes; read, change, delete, oversize, forged time no) | Reading the reports back in one place for many users |
| App | Pill on Windows; on the Mac the bar, then the pill, then a plain box, all run from Terminal | The bar's behaviour is tested off a Mac; on the Mac the pill was seen drawing and a set ran from the box | The bar has not run on a Mac as of 6:20 AM. A Mirx.app that needs no Terminal (its own Screen Recording and Accessibility). |

## The fleet, as submitted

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
| Phone cockpit and dispatcher | `src/mirx/server/dispatcher.py`, `src/mirx/cockpit/index.html`, `src/mirx/server/practice.py` | `powershell -File scripts\demo.ps1`; check `scripts\demo_check.py`; `scripts\stop.ps1` | `demo_check.py` PASS from a fresh clone (`RESULTS.md`, Reproduce from zero, 20 Dec); five-runner rehearsal 12.3 s (`fleet_rehearsal.py`) |
| Runner, Windows laptop | `src/mirx/agent_runner.py`, `agents/windows.py`, `browser.py`, `frames.py`, `guards.py` | `python -m mirx.agent_runner --real` (typed `I AM AT THE KEYBOARD`); `scripts\join_fleet_check.py` | tuning 69/69 twice (19 Dec), held-out 12/12 nine times; first action 909 ms median (live `auto`) |
| Runner, Mac with the mirrored phone | `agents/mac.py`, `mac_ax.py`, `mac_iphone.py`, `mac_takeover.py`; Subway loop `scripts/mac/phone_subway_play.py`, `subway_reader.py` | on the Mac: `.venv/bin/python -m mirx.agent_runner`; phone loop per `docs/SETUP_MAC.md` | Mac desktop first action 1,292 ms; Subway Surfers median 9.95 s over 6 runs, 25/25 side keys needed, 0 unneeded, 0 bumps (`machine/mac` NOW.md, M-49); best run 24.3 s |
| Runner, Spark (Linux) | `agents/linux.py`, `linux_dota.py`, `linux_keys.py` | on the Spark: `.venv/bin/python -m mirx.agent_runner`; Dota: `scripts/linux/dota_start.py` | Linux conformance 8/8; held-out Linux pair 2/2 repeated; `RESULTS.md` Spark sections |
| Router and ledger | `src/mirx/router.py`, `src/mirx/ledger.py`, `config/prices.toml` | every call through `Router` with model `auto`; `python -m mirx.evals.suite --set tuning` | served model read back per row; tuning 69/69 at 7,201 tokens/task median 4.31 s; replay 3,636 -> 647 tokens/task (`RESULTS.md` summary) |
| Policy gate and approvals | `src/mirx/policy.py`, `config/policy.toml`, `src/mirx/executor.py`, `tests/test_core.py` | runs on every command; approvals on the cockpit; takeover rule `docs/HUMAN_TAKEOVER.md` | never-do and approval tests in `test_core.py`; send/delete/pay ask approval in demo; laptop takeover on both input paths, Mac detector, Spark postponed |
| Strip, voice and sketch mode | `src/mirx/overlay.py`, `scripts/mirx_voice.py`, `voice_local.py`, `voice_intent.py`, `sketch.py`, `sketch_win.py`, `sketch_run.py` | `.venv\Scripts\python.exe scripts\mirx_voice.py`; `scripts\sketch_paint.py "a monkey"` | 200/200 clicks and hotkeys toggled once; "a monkey" 3/3 median 11.2 s; voice intent live; `docs/SKETCH_AND_VOICE.md` |
| Dota coach and death review | `src/mirx/dota/` (`gsi.py`, `live.py`, `deaths.py`, `death_review.py`, `watcher.py`, `item_coach.py`, `recorder.py`, `bridge.py`, `*.lua`), `scripts/linux/coach_page.py`, `dota_start.py`, `dota_live_replay.py` | `scripts\linux\dota_start.py` on the Spark; `gsi_sim.py` for the scripted match | 4/4 reviews accepted, death to card 7.7 s and 10.5 s at real speed, watcher 9/9 explains, item coach 2 item tips in 15 min (`RESULTS.md`, Live match P7); real match: 4 of 9 deaths have verified clips, review video 456 s |
| Black box of traces | `src/mirx/blackbox.py`, `scripts/blackbox_view.py`, `docs/fleet/planner/BLACKBOX.md` | `python -m mirx.blackbox verify <run folder>`; `scripts\blackbox_view.py` | hash-chained `trace.jsonl` per run, never committed; `tests/mac/test_mac_blackbox.py` and blackbox tests |
| Planner notes in Git | `docs/fleet/planner/` (`TO_MAC.md`, `TO_SPARK.md`, `MASTER.md`, `BLACKBOX.md`), `docs/fleet/status/*/NOW.md`, `REQUESTS.md`, `CONTRACT.md` | hub reads, merges and answers; machines read their notes each loop | merged 20 Dec: planner `282c54c`, spark `c39e261`, mac `65a2318`; `pytest -q` 416 passed, 375 skipped |

## What stays out (the buildathon's list; since 21 December a local model may help the eyes, see above)

Closed Skydive and tools riding it; realtime voice/video services that bypass Nexus; local models that decide (a speech-to-text helper transcribes only); anything not in `docs/THIRD_PARTY.md`; driving a hero in real time by screenshot loop; public matchmaking or public lobbies in Dota (local/private only).
