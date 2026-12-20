# Mirx

> Mirx was called Fleetdive until 18 December 2026; older commit messages and some documents still use that name.

**One phone, several computers, each doing desktop work at once — with Fireworks Nexus Auto (`auto`) making every model decision, and a ledger showing which model served each step and what it cost.**

Franco's problem in one sentence: about two hours of ChatGPT Skydive used about 70% of his weekly allowance, and it only drives one Mac. Mirx is an open, multi-machine alternative: a phone cockpit picks a machine and sends a task (or sends one instruction to several machines at once); a small agent on each machine reads the screen as text — or as changed pictures when a screen has no text — plans in a one-command-per-line language, and acts. A deterministic policy gate blocks never-do rules, a saved skill can replay a solved task at zero tokens, and a cost meter on the phone shows every step's served model, tokens and list-price cost.

![Phone cockpit with five machines](docs/figures/cockpit_fleet_live_390.png)

*Fleet cockpit at 390 px after a local five-runner rehearsal with live `auto` calls (`scripts/fleet_rehearsal.py`: two browser runners, one Windows runner, two mock runners; `scripts/fleet_demo_check.py` PASS, all five done in 12.3 s): one card per machine with system, state and current step; one timeline for all machines with a fleet total; one approval queue. A scripted-model fixture is in `docs/figures/cockpit_fleet_390.png`; more figures in `docs/figures/`.*

## Three commands

From a fresh clone (Python 3.11+ on PATH):

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -e ".[dev,llm,server,browser,windows,frames]"
.venv\Scripts\python.exe -m playwright install chromium
copy .env.example .env
.venv\Scripts\python.exe -m pytest -q
```

The first line makes the environment, the second installs Mirx with its extras, the last runs the offline tests. The two lines in between are one-time on a fresh clone: `playwright install chromium` downloads the browser the browser tests use (about 140 MB), and `copy .env.example .env` gives the two tests that read `.env` an (empty) file. Expected: **414 passed, 377 skipped, 0 failed**; with real keys in `.env`, 416 passed, 375 skipped.

`powershell -ExecutionPolicy Bypass -File scripts\install_check.ps1` runs the same commands, then starts the demo on a spare port, runs `scripts\demo_check.py`, stops it and prints PASS or FAIL per step. Without `FLEET_TOKEN` in `.env` it skips the demo steps (pass `-EnvFile path\to\.env` to copy one in). On the macOS and Linux machines use `.venv/bin/python` and the extras `mac` or `linux` instead of `windows` (`docs/SETUP_MAC.md`, `docs/SETUP_SPARK.md`).

Run the demo on the laptop (dispatcher + Practice Office + two browser runners + one Windows runner + cockpit):

```powershell
powershell -ExecutionPolicy Bypass -File scripts\demo.ps1
powershell -ExecutionPolicy Bypass -File scripts\stop.ps1
```

`scripts\demo.ps1 -NoBrowser -Port 8870` starts without opening a browser, on a spare port. `scripts\fleet_check.py` checks that this machine can reach a dispatcher (`FLEET_URL` may be an `https://` Tailscale Serve address with no port); `scripts\fleet_demo_check.py --expect laptop-a,laptop-win,mac-mini,spark` is the rehearsal for the multi-machine shot. Port 8765 is Franco's own fleet; tests use other ports.

Run the task suite live through `auto`:

```powershell
.venv\Scripts\python.exe -m mirx.evals.suite --set tuning
.venv\Scripts\python.exe -m mirx.evals.suite --set heldout
```

`FIREWORKS_API_KEY` and `FLEET_TOKEN` live in `.env` (git-ignored; see `.env.example`). Every model call goes through `mirx.router.Router` with model id `auto`; the served model is read back from the response and logged in the ledger. Servers bind to `127.0.0.1` only; other machines reach the dispatcher through Tailscale Serve, which Franco turns on himself.

## Architecture

The map of the project as it is tonight is [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md); the 18 December gap analysis (part ids such as B1, D1-D4, F4, G1, I1, C1, E1) is in
[`docs/ARCHITECTURE_GAPS_18DEC.md`](docs/ARCHITECTURE_GAPS_18DEC.md); the wider system picture is in
[`docs/ECOSYSTEM.md`](docs/ECOSYSTEM.md); the pattern sources are in [`docs/PATTERNS.md`](docs/PATTERNS.md)
and [`docs/THIRD_PARTY.md`](docs/THIRD_PARTY.md).

```
                     phone browser (Tailscale / localhost)
                                    |
                       +------------v-------------+
                       |  Dispatcher  (FastAPI,   |  machines, task queue,
                       |  SQLite, token auth)     |  approvals, ledger, policy,
                       |  serves cockpit/ at /    |  cost meter, /ws
                       +----+----------+----------+
                            |          |          |
              +-------------+--+  +----+--------+ +------------------+
              | Runner (Mac)   |  | Runner (Win)| | Runner (Linux)   |
              |  policy gate   |  |  UIA tree   | |  AT-SPI tree     |
              |  executor      |  |  Notepad /  | |  gedit / calc,   |
              |  browser agent |  |  Calc/Paint | |  Dota bridge,    |
              |  ledger rows   |  |  ledger     | |  GSI coach       |
              +-------+--------+  +-------------+ +------------------+
                      |
             mirx.router.Router  -->  Fireworks Nexus Auto (model "auto")
```

Components (all in `src/mirx/`):

- `router.py`, `ledger.py` — the only model client; every call logs requested model `auto`, served model, tokens, cached tokens, latency and list-price cost.
- `commands.py`, `grammar.py`, `replay.py`, `executor.py` — command language, zero-model instant commands, skill replay with per-step re-validation, multi-step loop with fresh observations, first-action timestamps.
- `policy.py` + `config/policy.toml` — never-do rules in code, evaluated on every command (including clicks on Send/Delete/Pay controls); `send`/`delete` wait for phone approval.
- `planner.py`, `decide.py` — streamed planner (per-machine desktop app guidance) and strict-JSON decider; on-screen text is fenced as untrusted data.
- `agents/` — `browser.py` (own Chromium, fresh profile, origin allow-list; text mode or picture mode), `windows.py` (UI Automation on self-launched Notepad/Calculator/Paint), `mac.py`, `linux.py` (same allow-list design), `guards.py` (shared save-path, literal-typing and per-system key-chord guards), `frames.py` (change gate, settle, newest-only for picture mode), `screenshot.py` (image observation through the router).
- `server/dispatcher.py`, `agent_runner.py`, `server/practice.py` — fleet control plane, machine runner (`--real` for Franco's real apps), and the Practice Office sandbox apps (Mail, Sheet, Files, CRM, Calendar, Tasks, Injection) plus the canvas-drawn Practice Phone.
- `cockpit/index.html` — single-page phone cockpit, no external requests: machine cards with system/state/current step, send to all machines, fleet timeline with fleet total, approvals, cost meter with a **live $/min tile**, measured first-action time on each task, speech input (off by default; optional live voice by rule).
- **Live mode** (`agents/frames.py: LiveStream`, on by default during tasks): while a task runs, changed screen frames stream to Nexus continuously — newest frame only, unchanged frames dropped by the change gate, one image call in flight — and the newest streamed observation is what the planner acts on. Text is used where the screen has text; frames where it does not. Cost per minute is shown in the cockpit.
- **Real apps, by voice, from the phone** (`docs/REAL_APPS.md`): the runner's `--real` switch makes a machine act on Franco's own apps (Windows: Word, Excel and Outlook on top of Notepad/Calculator/Paint, adopting already-open windows and never closing them; Mac: TextEdit and Calculator). It refuses to start unless a person at the keyboard types `I AM AT THE KEYBOARD`, approvals are always asked, replay is off for any skill that sends, deletes or pays, the never-do list is printed before the first task, and the cockpit card shows a REAL APPS badge. This is the product path; it runs only with Franco present.
- **Speech**: the browser's recognizer fills the task box; with **Live voice** on, speech streams while Franco talks and only the four early-safe instant phrases (`scroll down/up`, `page down/up`) run before the sentence is final; a correction word (`no`, `wait`, `instead`, `actually`, `cancel`) discards what came before it, so "Click A. No, wait, click B" clicks only B. A local speech-to-text helper is allowed for transcription only; every decision still goes through Nexus `auto`.
- `dota/` — GSI receiver, live coach with a fact validator, match review from OpenDota data, strategist bridge + Lua stub.
- `meeting.py` — spoken commitments in a transcript window become drafts in the approval queue.
- `live_screen.py` — live screens in the cockpit (part I1): the runner sends changed JPEG frames (longest side 720 px, at most 4 a second) only while a cockpit is watching that machine; frames live in the dispatcher's memory and are never stored; when the front window is a forbidden app a blank frame with a label is sent; a tap on the large picture becomes an ordinary `click` task through the gate.
- `draw.py`, `story.py`, `stamp_window.py` — draw a picture in Paint (part N12) and story cards (part N13): one streamed `auto` plan per picture/card, a parser that refuses anything but `drag x1,y1 x2,y2` on the 0..1000 canvas grid, `click "<colour name>"` and `done` (at most 200 strokes for a picture, 60 for a card), only inside a Paint window the agent launched; the card stamp is a narrow Mirx window under Paint showing the card's own numbers.
- `paint_art.py` + `scripts/paint_gallery.py` + `scripts/paint_timelapse.py` — the intro picture (part P1): a layered Paint picture in up to five streamed `auto` passes (background, large shapes, medium shapes, details, words) with a look call after each pass and one corrective pass, the words read back from the final capture (a mismatch fails the run), the Paint window captured at 5 frames a second and an animated WebP time-lapse whose every frame carries the label `time-lapse 8x - drawn by Mirx in <real time> - <n> strokes - <served model>`. The plan language adds `size 1..4`, `fill x,y` and `path` (3-12 points); `shape` is not included (Paint's Shapes flyout could not be driven reliably).
- `mic_clock.py` + `/mic-clock` — the real-microphone clock (part A1): ten fixed commands, last interim change, final result and first action recorded from the browser's own recognition events; the table goes to `runs/mic_clock.json`.
- `evals/` — 53 tuning tasks (35 base + 18 variants + 6 picture) and 12 held-out tasks (10 base + 2 picture); cost table.

## Results (all measured; commands, dates and machines in `docs/RESULTS.md`)

| What | Where measured | Result |
| --- | --- | --- |
| Nexus Auto smoke test (WP01) | laptop, live `auto` | text and streamed calls OK; **image turns read correctly 5 of 5** (served `deepseek-v4p1-flash-1214-ultrafast`) |
| Tuning suite, live `auto` (69 tasks: 53 text + 6 picture + 10 phone chores) | laptop | 20/35 (57%) baseline -> 53/53 text tasks at LOOP31/43/45/49 -> before the chores (59 tasks) six runs on 19 Dec with **59/59 three times** (01:57: 8,405 tokens/task, median 4.58 s, $0.003939 per success; 02:53; 03:04) -> after the 10 phone chores were added eight runs: **69/69 twice (05:34: 7,201 tokens/task, median 4.31 s; 06:18: 7,818 tokens/task, median 4.31 s)**, 68/69 at 06:33, 06:49 and 07:42 (p6 picture delete), 67/69 at 06:03 (t06, t53), 66/69 at 05:49 and 05:11 (picture delete/send, Mail unsubscribe; two API timeouts fixed in router.py) |
| Held-out suite, never tuned on | laptop | 4/10 (40%) baseline -> **10/10 (100%)** on nineteen consecutive runs (LOOP15 to LOOP77); with the two picture tasks the 12-task held-out set scored **12/12 eight times on 19 Dec** (latest 06:38: 8,823 tokens/task, median 5.15 s) and 11/12 twice at 06:06 and 06:21 (p8 delete on the scrolled list both times; text 10/10 throughout; not tuned on) |
| Skill replay (LOOP55, 53 tasks) | laptop | planner only 52/53 at 3,636 tokens/task, 3.82 s median -> with replay **53/53 at 647 tokens/task (-83%), 1.16 s median**, 34 tasks at zero tokens |
| Mirx's own dollar cost (list price, every call priced) | laptop | **$0.000542 -> $0.000125 per successful task** (LOOP55); held-out $0.001001 per successful task at 10/10 (LOOP45). List prices from `config/prices.toml` (source https://fireworks.ai/pricing), served ids mapped to the nearest listed model |
| Skydive price-equivalent based on time (not Mirx's cost) | laptop | the user's $4.60 per Skydive-hour applied to Mirx's measured wall time: $0.0050 -> $0.0015 per successful task; a comparison of time, not a bill |
| Time to first action (`scripts/first_action.py`, 20 runs per condition, live `auto`; measured from the dispatcher accepting the task, which the cockpit does the moment speech ends) | laptop, Practice Office | as before **1497 ms median** (p90 1812) -> kept default (warm connection + observe early + short first step) **1035 ms median** (p90 1675) -> **950 ms median** (p90 1169) after the runner poll was cut to 0.1 s -> re-measured 2026-12-19 01:37: as before **1129 ms** (p90 1304) vs kept default **909 ms** (p90 1143), 20/20 each: **under 1 second at the median**; 20/20 success in every condition; the cache-friendly prompt was measured and dropped (it made tuning worse); the cockpit shows each task's measured first-action time |
| **Time to first action from the end of speech** (`scripts/voice_first_action.py --runs 20`, scripted recognizer, Live voice on, live `auto`) | laptop, cockpit -> dispatcher -> browser runner | **median 869-973 ms** across runs (latest 10-run sample: 869 ms median, p90 924; earlier 20-run sample: 973 ms median, p90 1241), 100% success — **under 1 second at the median**, with live frames streaming during the task too; the cockpit shows each task's measured first-action time, and the runner long-polls the dispatcher so a queued task wakes it at once |
| **Time to first action from the end of speech, eager start** (`scripts/voice_first_action.py --runs 20 --eager`, scripted recognizer with stated partials, live `auto`) | laptop | **median 337 ms** (p90 503) on the re-run 19 Dec 02:14 and 319 ms (p90 527) earlier, 20/20 each, 20/20 prepares used, 0 wasted calls, against 880 ms (p90 962) without eager start — the cockpit sends a stable interim as `prepare`; the runner does read-only planning for it and uses it only if the final text and screen match |
| Picture steps with one call each (`scripts/picture_mode.py`, Practice Phone, 8 tasks) | laptop, live `auto` | before 4-7/8 at 10,900-16,737 tokens/task, median 10.90-15.10 s, $0.008484-$0.023452 per success -> after (one call per step, streamed locate, two-locate check, crop relook, locate retries an intermittent not_found) **8/8, 8/8 and 7/8 across three runs** at 3,362-4,428 tokens/task, median 4.59-5.83 s, $0.001529-$0.001805 per success (01:33, 02:35, 05:25; the one failure was picture delete p6) |
| **Draw a picture in Paint, fast** (`scripts/draw_paint.py --runs 3`, 3 prompts, live `auto`, self-launched Paint) | laptop, Paint | **one streamed `auto` plan per picture** (not one decision per stroke): 7/9 on the 02:26 re-run (8/9 earlier): 64-194 strokes at **11-16 strokes a second**, first stroke 3.4-6.1 s after the request, last stroke 5.7-13.1 s; 4,183-8,304 tokens and $0.0047-$0.0096 list price per picture; the two failures stopped cleanly (a plan with no strokes; a refused line) and nothing was drawn after them; pictures in `docs/figures/draw_*.png` |
| **Story cards** (`scripts/story_measure.py --runs 3`, draft sheet of 10 cards, live `auto`, self-launched Paint) | laptop, Paint | **29/31 cards finished; median first mark 3.51 s, median stamp 5.14 s** (aim: under 8 s), 32-56 strokes each, $0.0023-$0.0047 list price per card; the two failures stopped cleanly (one plan with no strokes, one refused line) and were **not stamped**; a kept card replayed with **0 tokens** and its stamp read `replay, 36 strokes, 2.2 s`; finished cards in `docs/figures/story/` (the failures too) |
| **Intro picture gallery (P1)** (`scripts/paint_gallery.py --runs 2`, 6 prompts, live `auto`, self-launched Paint) | laptop, Paint | **12/12 pictures drawn** in 40-75 s: five streamed `auto` passes each (background, large shapes, medium shapes, details, words/finish), 4-5 look calls + 1 corrective pass, 116-587 lines, 78-522 strokes, 13,773-27,105 tokens, $0.0116-$0.0264 list price per picture; the word MIRX read back from the capture correctly in 1 of 2 runs (the other read `MIR` - an incomplete X - and failed); time-lapse WebP at 8x with the label drawn into every frame (200-630 KB); pictures and films in `docs/figures/intro/` |
| **Story cards with title read-back (P2)** (`scripts/story_titles.py --runs 3`, 7 cards, live `auto`, real runner) | laptop, Paint | **14/21 titles read back correct** from the canvas capture with one picture call each; a wrong title redraws once and a still-wrong card is not stamped; median **9.05 s to the stamp** (read-back included), 12-35 strokes; CHORES 3/3, COST 3/3, REAL APPS 3/3 after the card prompt allowed `path` curves; Paint's Text tool was tried again and is still not driven (titles stay block capitals of at most 12 characters); pictures replaced in `docs/figures/story/` |
| **Phone chores (P3)** (`scripts/phone_chores.py --runs 3`, 10 chores, live `auto`, Practice Phone picture lane) | laptop, synthetic canvas phone | **28/30 runs passed**: nine chores 3/3 (Clock alarm, Reminders, Calendar, Messages reply + Send approval, Do not disturb, Weather refresh, Notes, Photos album, Mail unsubscribe + Confirm approval) and Maps directions 1/3 (model variance); median 4.5-9.0 s a chore, 4-8 model calls, 2,836-7,033 tokens (median); typing on a phone surface is refused by default (`--allow-phone-typing` off, needs `ALLOW PHONE TYPING` typed at the keyboard) |
| Time to first action: instant commands and replay (`scripts/first_action.py --fast`) | laptop, Practice Office | **instant 171 ms median** (p90 192, 10 runs) and **replay 194 ms median** (p90 212, 9 runs), 0 model calls, against 950 ms for a planned task; keep-alive after a real 35 s idle was measured separately (5 runs each: 1350 vs 1152 ms medians, p90s overlap, no speed-up claimed) |
| Picture mode on the Practice Phone (synthetic canvas screen, 8 tasks) | laptop, live `auto` | first measured run **picture 4/8**; re-run after the picture fixes **5/8** (9,496 tokens/task, **$0.010139 list-price per successful task**, median 13.12 s, served `deepseek-v4p1-flash-1214-ultrafast` and `glm-5p3-flash`); the Spark's second run 7/8. **Text mode 0/8** (no readable text on the page), about 9,600 tokens/task, cost per success not measured. It costs more and is flaky on small toggles and scrolled lists |
| Parallel fleet on one laptop, long multi-app tasks | laptop | parallel wall below the sequential sum in every run; latest (LOOP43) **42.5 s in parallel vs 103.4 s in sequence, 3/3 verified in both**; earlier runs varied, all in RESULTS |
| Linux agent (spark builder, S00-S07) | DGX Spark | conformance 8/8 on Linux; browser tuning set 47/47; Linux desktop tasks 2/3 tuning and 1/2 held-out before the hub's prompt and chord fixes (details in RESULTS under "Spark") |
| Meeting trigger (fictional sample) | laptop, live `auto` | 4/4 commitments found, 0 false positives, 0 misses; 4 drafts pending in the approval queue |
| Dota coach and match review | laptop, simulated state / saved public match | 7 tips kept, 0 rejected by the fact validator; review validator passed (`docs/figures/match_review_9149377385.md`) |
| Dota Morphling mid demo set (P5, built on the laptop for the Spark, **simulator and public data only**) | laptop, live `auto` | scripted 15-minute match (5 deaths, 4 windows); **death review 38/40 accepted over 10 runs, pattern 10/10** (median 2.2-3.7 s a review, $0.0091-$0.0141 a run, page `docs/figures/dota_deaths_page.png`); **watcher 5 alerts, explain 5/5 accepted, median 939 ms**; **item coach 22 tips in 15 min, 14% rejected, median 972 ms**; **10x match cycle: 451/451 bot requests answered in 8 ms median, 19 decisions valid 19, median 1293 ms**; death-pattern note over 20 fetched pro Morphling matches (88 hero-killer deaths, 1 no-hero) |

Results are on **Practice Office** (local web apps), the **Practice Phone** (a canvas-drawn synthetic screen) and **local Notepad/Calculator/Paint or gedit/gnome-calculator windows** — not on a person's real apps. The real-app suite is prepared in `docs/REAL_APPS.md` and run only by Franco at the keyboard. Tuning and held-out sets are labelled as such in `docs/RESULTS.md`.

## Safety

- Never-do rules are deterministic code (`policy.py`), evaluated after the model writes a command and before anything runs; a click on a control labelled Send/Delete is gated like the verb. No model or prompt can override them.
- `send` and `delete` pause for approval on the phone; nothing is auto-approved in the product.
- On-screen text is untrusted data; prompt-injection tasks are in the tuning set (web pages and desktop files) and one in the held-out set. The hostile text has never been followed in any run.
- File dialogs (Save as / Open) may only confirm an absolute path inside this repository's `runs/` folder (`agents/guards.py: save_path_allowed`); the guard once refused a path the model had mistyped one directory off.
- Calculator is accepted only when the window we launched really hosts `CalculatorApp.exe`; Calculator keyboard input is limited to digits and `+ - * / = . ( ) %`; system-level key chords are refused per system (`guards.chord_allowed(keys, system)`); dialog text is typed literally.
- Approval cards on the phone name the target ("target: Button: Send [Compose]"), not just `click #15`.
- Machine agents act only on sandbox resources they launched themselves: a Chromium profile pointed at the Practice Office origin, or allow-listed windows launched by the agent and identified by its executable. The eight-scenario conformance suite (`tests/conformance/`) passes on Windows and on Linux.
- Live voice (a cockpit switch, off by default) only lets the four early-safe instant phrases (`scroll down/up`, `page down/up`) run from an interim transcript; a correction word (`no`, `wait`, `instead`, `actually`, `cancel`) discards what came before it; everything else waits for the final transcript; `send`/`delete`/`pay` still wait for approval.
- `--real` (real apps for Franco) refuses to start unless a person at the keyboard types `I AM AT THE KEYBOARD` on an interactive console; approvals are always asked and replay is off for any skill that sends, deletes or pays.
- Servers bind to `127.0.0.1` only and require `FLEET_TOKEN`; the cockpit keeps the token in local storage and strips it from the address bar. Keys live only in `.env`. The git history was scanned for real keys before the first push (`scripts/secret_scan.py`).
- Dota work is for local/private lobbies and bot matches only; the game is never launched by the agent.
- On a phone surface (picture lane / mirrored iPhone) `type` is refused by default; `--allow-phone-typing` (off, needs a person at the keyboard to type `ALLOW PHONE TYPING`) is the only switch that allows it; clicking a Confirm/Unsubscribe/Approve control asks approval like send/delete; banking, wallet, password and payment apps stay refused. Story-card titles are read back from the capture (one picture call); a wrong title redraws once and a card that is still wrong is not stamped.
- The intro film is a **time-lapse and says so on every frame**; every other shot in the video is real speed (`docs/DEMO_SCRIPT.md`, "Filming the cards").

## Limits (honest)

- Three agents share the same allow-list design: Windows (the reference, most tested), Mac (merged: conformance 8/8 on the real Mac, browser tuning 12/12, desktop first-action ~1.3 s median, iPhone Mirroring prepared behind `--allow-iphone-mirror`) and Linux (merged: conformance 8/8 on the Spark, Dota bridge and coach on simulated/saved data). The fleet has been rehearsed on one laptop and as fleets of one; the three physical machines over Tailscale is Franco's Checkpoint 3 on Saturday.
- Picture mode is still the least stable lane: with one call per picture step it passed **8/8** on the Practice Phone (median 5.62 s), 12/12 held-out (picture p7 and p8 pass) and **59/59 tuning** on the latest runs; the picture delete step failed once earlier in the night when the two independent locates before a risky click disagreed ("Delete (Bank) not on screen") — the second locate now asks for the control in words, and p3 passed 2/3 then 1/1; it is used only where there is no accessibility text.
- The Paint drawing is **one plan, streamed**: Nexus writes the whole stroke list in one call and the executor carries out each line as it arrives; a picture of 120 strokes is one model decision, not 120. The parser accepts only `drag x1,y1 x2,y2` on the 0..1000 canvas grid, `click "<colour name>"` and `done`, at most 200 strokes, only inside a Paint window the agent launched; 1 of 9 measured runs stopped early because the model wrote a line the parser refuses. The no-outside-helper statement: no outside model or helper (Dexter, Deixis, Earlybird, Lumine, Cua Driver or any other) is installed or used; every decision goes through Nexus `auto`.
- The Practice Phone is a synthetic screen, not a real phone; iPhone Mirroring is a plan plus a tested screenshot path (`docs/IPHONE_MIRRORING.md`).
- The Dota bridge, coach and review ran on simulated GSI state and a saved OpenDota match; no real game client or local lobby match was tested.
- Speech input uses the browser's built-in recognizer and was tested with a scripted recognizer, not a real microphone.
- Mirx's dollar cost is a list-price estimate (served ids such as `deepseek-v4p1-flash-1214-ultrafast` are priced as the nearest listed model); Nexus plan billing may differ. The Skydive price-equivalent is the user's price applied to measured wall time, not Mirx's cost.
- Long desktop chains (open, read, rewrite, save) still sometimes lose their place with the current served model; the office-B long chain occasionally toggles folders before finishing.
- `scripts/demo.ps1` in its default mode opens the cockpit in Franco's own browser, which the agent never did; the `-NoBrowser` mode is what was run end to end.

## Credits and how this was built

Design patterns were studied from open-source projects (Freefall, DeskDive, Opensky, localdive, NanoSkydive, OpenHyperAI and others); **no third-party code was copied** (`docs/THIRD_PARTY.md`, `docs/BASE_DECISION.md`). Public match data and hero/item names come from the OpenDota API (`samples/`). The project was built during the buildathon by AI coding agents (Claude Code, connected to Fireworks Nexus Auto) working from Franco's written operating rules (`AGENTS.md`): the laptop hub wrote the core product, the contract, tests and documents; a second agent on the DGX Spark wrote the Linux agent and Dota work; a third on the Mac Mini works from the same contract. Franco wrote the requirements, set the rules, and records the demo in his own voice — no synthetic voice or AI-generated video is produced by the project.

## Layout

```
AGENTS.md, CLAUDE.md, PROGRESS.md, DECISIONS.md   operating rules, build log, decisions
docs/RESULTS.md                                   every measured number with its command and machine
docs/SUBMISSION.md, DEMO_SCRIPT.md, REAL_APPS.md  entry-form text, demo shot lists, real-app candidates
docs/fleet/                                       contract, plans, machine status, WITH_FRANCO.md
docs/SETUP_MAC.md, SETUP_SPARK.md, SETUP_DOTA.md, IPHONE_MIRRORING.md, THIRD_PARTY.md
src/mirx/                                         the package (see Architecture)
tests/                                            offline tests; browser/windows/mac/linux ones are marked and skipped when unavailable
scripts/                                          demo, stop, install_check, join_fleet_check, fleet_check, fleet_demo_check, first_action, voice_first_action, picture_mode, draw_paint, story_plan, story_window.ps1, story_measure, real_demo_rehearsal, live_screen_check, secret_scan, fetch_match, parallel fleet, Dota/meeting live
samples/                                          saved public match, hero/item tables, fictional meeting transcript
```
