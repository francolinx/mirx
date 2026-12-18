# Mirx

> Mirx was called Fleetdive until 18 December 2026; older commit messages and some documents still use that name.

**One phone, several computers, each doing desktop work at once — with Fireworks Nexus Auto (`auto`) making every model decision, and a ledger showing which model served each step and what it cost.**

Franco's problem in one sentence: about two hours of ChatGPT Skydive used about 70% of his weekly allowance, and it only drives one Mac. Mirx is an open, multi-machine alternative: a phone cockpit picks a machine and sends a task; a small agent on each machine reads the screen as text, plans in a one-command-per-line language, and acts — while a deterministic policy gate blocks never-do rules, a saved skill can replay a solved task at zero tokens, and a cost meter on the phone shows every step.

"Mirx" is a working name.

![Phone cockpit: three machines working at once](docs/figures/cockpit_parallel_390.png)

*Phone cockpit at 390 px: two browser runners and one Windows runner busy at once; the meter shows measured tokens (no dollar figure because no sourced price table exists). More in `docs/figures/`.*

## Three commands

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -e ".[dev,llm,server,browser,windows,frames]"
.venv\Scripts\python.exe -m pytest -q
```

`powershell -ExecutionPolicy Bypass -File scripts\install_check.ps1` runs exactly those three commands from a fresh
clone, then starts the demo on a spare port, runs `scripts\demo_check.py`, stops it and prints PASS or FAIL per step.

Run the demo on this laptop (dispatcher + Practice Office + two browser runners + one Windows runner + cockpit):

```powershell
powershell -ExecutionPolicy Bypass -File scripts\demo.ps1
powershell -ExecutionPolicy Bypass -File scripts\stop.ps1
```

Run the task suite live through `auto`:

```powershell
.venv\Scripts\python.exe -m mirx.evals.suite --set tuning
.venv\Scripts\python.exe -m mirx.evals.suite --set heldout
```

`FIREWORKS_API_KEY` and `FLEET_TOKEN` live in `.env` (git-ignored; see `.env.example`). Every model call goes through `mirx.router.Router` with model id `auto`; the served model is read back from the response and logged in the ledger.

## Architecture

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
              |  executor      |  |  Notepad /  | |  Dota bridge,    |
              |  browser agent |  |  Calc/Paint | |  GSI coach       |
              |  ledger rows   |  |  ledger     | |  ledger          |
              +-------+--------+  +-------------+ +------------------+
                      |
             mirx.router.Router  -->  Fireworks Nexus Auto (model "auto")
```

Components (all in `src/mirx/`):

- `router.py`, `ledger.py` — the only model client; every call logs requested model `auto`, served model, tokens, latency and cost.
- `commands.py`, `grammar.py`, `replay.py`, `executor.py` — command language, zero-model instant commands, skill replay with per-step re-validation, multi-step loop with fresh observations.
- `policy.py` + `config/policy.toml` — never-do rules in code, evaluated on every command (including clicks on Send/Delete/Pay controls); `send`/`delete` wait for phone approval.
- `planner.py`, `decide.py` — streamed planner and strict-JSON decider; on-screen text is fenced as untrusted data.
- `agents/` — `browser.py` (own Chromium, fresh profile, origin allow-list), `windows.py` (UI Automation on self-launched Notepad/Calculator/Paint), `mac.py`, `linux.py` (same allow-list design; not runnable here), `screenshot.py` (image observation behind a flag).
- `server/dispatcher.py`, `agent_runner.py`, `server/practice.py` — fleet control plane, machine runner, and the Practice Office sandbox apps (Mail, Sheet, Files, CRM, Calendar, Injection).
- `cockpit/index.html` — single-page phone cockpit, no external requests.
- `dota/` — GSI receiver, live coach with a fact validator, match review from OpenDota data, strategist bridge + Lua stub.
- `meeting.py` — spoken commitments in a transcript window become drafts in the approval queue.
- `evals/` — 41 tuning + 10 held-out tasks, cost table.

## Results (all measured; commands and dates in `docs/RESULTS.md`)

| What | Result |
| --- | --- |
| Nexus Auto smoke test (WP01) | text and streamed calls OK; **image turns read correctly 5 of 5** (served `deepseek-v4p1-flash-1214-ultrafast`, 0.7–1.2 s) |
| Tuning suite, live `auto`, Practice Office + local Notepad/Calculator (WP08 baseline 35 tasks -> LOOP31 53 tasks) | 20/35 (57%) -> **53/53 (100%)** at LOOP31 (incl. a Paint save and a desktop prompt-injection chain; the latter passed 5 of 6 standalone attempts at LOOP49) |
| Held-out suite, 10 tasks (never tuned on) | 4/10 (40%) baseline -> **10/10 (100%)** (LOOP15, 18, 24, 27, 30; 9/10 at LOOP12) |
| Skill replay on the tuning set (LOOP55 refresh of WP11, 53 tasks, Practice Office + local Notepad/Calculator/Paint) | pass 1: 52/53, 3636 tokens/task, 3.82 s median; pass 2 (replay): **53/53, 647 tokens/task, 1.16 s median**, 34 tasks replayed at zero tokens, 0 fallbacks |
| Cost comparison (WP12 table, LOOP55 inputs) | tokens per successful task 3710 -> 647 (-83%), success 52/53 planner-only and 53/53 with replay; wall per successful task 3.90 s -> 1.16 s |
| Mirx's own dollar cost (list price) | **$0.000542 -> $0.000125 per successful task** (planner only 52/53 -> with replay 53/53, LOOP55; every call priced. Earlier fully priced runs: LOOP45 $0.000660 -> $0.000150 at 53/53 each; LOOP37 $0.000568 -> $0.000298 at 52/53; held-out $0.001001 at 10/10 (LOOP45). The FIX05 run on 45 tasks gave $0.000674 -> $0.000168 at 42/45. The LOOP24 figures were partial sums - one served model was unpriced - and are withdrawn): measured tokens x Fireworks' published per-model list prices in `config/prices.toml` (source https://fireworks.ai/pricing; served ids mapped to the nearest listed model, see that file) |
| Skydive price-equivalent based on time (not Mirx's cost) | the user's $4.60 per Skydive-hour applied to Mirx's measured wall time: $0.0050 -> $0.0015 per successful task; a comparison of time, not a bill |
| Parallel fleet on one laptop (WP10, short tasks) | 3 tasks in parallel 11.0 s vs 3 in sequence 12.6 s (1.15x), all 6 done |
| Parallel fleet with long multi-app tasks (`scripts\parallel_long.py`, every run in RESULTS) | parallel wall below the sequential sum in every run; latest (LOOP43): **42.5 s in parallel vs 103.4 s in sequence, 3/3 verified by true state in both phases**; earlier runs varied (2/3 to 3/3 per phase), so no single speed-up is claimed; the Windows task runs under 30 s |
| Dota coach live on simulated state (WP14) | 7 tips kept, 0 rejected by the fact validator (earlier run with a narrower word list rejected 1 tip) |
| Dota match review, public match 9149377385 (WP15) | validator passed; saved in `docs/figures/match_review_9149377385.md` |
| Meeting trigger live on the fictional sample (WP17) | 4/4 commitments found, 0 false positives, 0 misses; 4 drafts pending in the approval queue |

Results are on **Practice Office** (local web apps) and the **local Notepad/Calculator/Paint windows** — not on a person's real apps; the held-out and tuning tasks are labelled as such in `docs/RESULTS.md`.

## Safety

- Never-do rules are deterministic code (`policy.py`), evaluated after the model writes a command and before anything runs; a click on a control labelled Send/Delete is gated like the verb. No model or prompt can override them.
- `send` and `delete` pause for approval on the phone; nothing is auto-approved in the product.
- On-screen text is untrusted data; nine prompt-injection tasks are in the tuning set (eight web, one desktop: hostile text inside a file opened in Notepad) and one is in the held-out set. The hostile text has never been followed in any run.
- File dialogs (Save as / Open) may only confirm an absolute path inside this repository's `runs/` folder (`agents/windows.py: save_path_allowed`); during LOOP26 the guard refused a path the model had mistyped one directory off.
- Calculator is accepted only when the window we launched really hosts `CalculatorApp.exe` (the shared ApplicationFrameHost alone is never enough); Calculator keyboard input is limited to digits and `+ - * / = . ( ) %`; key chords that act on the desktop (Windows key, Alt+Tab, Ctrl+Esc, Task Manager) are refused, and dialog text is typed literally.
- Approval cards on the phone name the target ("target: Button: Send [Compose]"), not just `click #15`.
- Machine agents act only on sandbox resources they launched themselves: a Chromium profile pointed at the Practice Office origin, or Notepad/Calculator/Paint windows launched by the agent and identified by their executable (everything else refused, with tests).
- Servers bind to `127.0.0.1` only and require `FLEET_TOKEN`. Keys live only in `.env`.
- Dota work is for local/private lobbies and bot matches only; the game is never launched by the agent.

## Limits (honest)

- The Mac and Linux agents are written and unit-tested (tree conversion, allow-list) but have **not been run on macOS or Linux**; their actuation is a stub. Setup steps for Franco are in `docs/SETUP_MAC.md` and `docs/SETUP_SPARK.md`.
- iPhone Mirroring is a plan plus a tested screenshot-observe path (`docs/IPHONE_MIRRORING.md`); the mirroring window itself was not driven.
- The Dota bridge, coach and review ran on simulated GSI state and a saved OpenDota match; no real game client, Lua bot script or local lobby match was tested.
- Speech input uses the browser's built-in recognizer and was only tested with a fake recognizer, not a real microphone.
- Mirx's dollar cost is a list-price estimate: served ids such as `deepseek-v4p1-flash-1214-ultrafast` are not listed by name and are priced as the nearest listed model; Nexus plan billing may differ. The Skydive price-equivalent is the user's price applied to measured wall time, not Mirx's cost and not a bill.
- Tasks are small office actions on Practice Office and Notepad/Calculator/Paint; the real-app task suite, Nexus Analytics screenshots and the demo video need Franco.
- `scripts/demo.ps1 -NoBrowser` + `scripts/demo_check.py` + `scripts/stop.ps1` were run end to end (Day 2); the default mode opens the cockpit in your own browser, which the agent never did.
- Long desktop chains (open, read, rewrite, save) still sometimes lose their place with the current served model (t53 passed 5 of 6 standalone attempts at LOOP49).

## Third-party credits and AI disclosure

Design patterns were studied from open-source projects (Freefall, DeskDive, Opensky, localdive, NanoSkydive, OpenHyperAI and others); **no third-party code was copied**. See `docs/THIRD_PARTY.md` and `docs/BASE_DECISION.md`. Public match data and hero/item names come from the OpenDota API (`samples/`). Built during the buildathon by an AI coding agent (Claude Code, connected to Fireworks Nexus) working unattended from Franco's handoff under `AGENTS.md`; the starter kit was prepared with AI assistance. Franco records the demo in his own voice; no synthetic voice is used and no AI-generated video was produced.

## Layout

```
AGENTS.md, PROGRESS.md, DECISIONS.md     operating rules, build log, decisions
docs/RESULTS.md                          every measured number with its command
docs/DEMO_SCRIPT.md, SUBMISSION.md       demo shot list, submission draft
docs/SETUP_MAC.md, SETUP_SPARK.md, SETUP_DOTA.md, IPHONE_MIRRORING.md
src/mirx/                           the package (see Architecture)
tests/                                   offline tests; browser/windows ones are marked and skipped when unavailable
scripts/                                 smoke test, parallel fleet, Dota live, meeting live, demo/stop
samples/                                 saved public match, hero/item tables, fictional meeting transcript
```

## Speech input

The cockpit's microphone button uses the browser's built-in speech recognition to fill the task box; you review the text and tap Run. Typing always works. In Chrome the browser may send the audio to its own recognizer service; Mirx sends nothing extra. Not tested with a real microphone yet.
