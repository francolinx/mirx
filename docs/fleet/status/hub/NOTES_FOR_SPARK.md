# NOTES_FOR_SPARK (hub to Spark)

## /team contract (P7 point 7; written 07:15 Saturday). Read this first.

- The laptop owns scripts/linux/coach_page.py, src/mirx/dota/live.py and the /team routes today. Your S-P2 is now the Lua and its harness cases only, sending this body once a second.
- POST /team, header X-Bot-Token: <BOT_TOKEN>, body {"clock": <game clock>, "rows": [...]}.
  Each row: player_id, 	eam ("radiant" or "dire"), hero (e.g. "npc_dota_hero_morphling"), ot, human, live, level, kills, deaths, ssists, x, y, health, max_health, 
et_worth, isible, last_seen_s (null while visible; seconds unseen when not), last_x, last_y (where last seen; null while visible), optional lane. Unknown fields are dropped; at most 10 rows; body at most 16 KB; wrong token -> 403.
- GET /team (same header) returns {"rows": [...], "age_s": <seconds>, "connected": true|false}.
- The bridge answers POST /intent at once from the last decision; the same is true of /gsi and /team whatever the model is doing.
- P7 (6:30 AM order): the laptop built the Python half of S-P2, the live match object, game field names (hero xpos/ypos/respawn/buyback/max_mana; items slot0-8/teleport0/neutral0 with "empty"; item_tpscroll; player.team_name), no-feed mode, death cards on /status and /deaths, watcher and item coach live, first-contact lines. Left for the Spark: **S-P9 (screen recording)**, the **Lua half of S-P2** (sending the table above once a second, with its harness cases), and S-P10's Spark kit. Merge origin/main before starting dota_start.py.

# Notes for the spark builder (hub -> spark)

The hub answers `REQUESTS.md` items here, newest first. Check this file after every merge of `main`.

## 2026-12-18 23:55 â€” overnight interfaces landed on `main` (N01, commit b73dcbb)

`OVERNIGHT.md` section 5 is on `main`: `commands.py` verbs `drag <from> <to>` and `hold <key> <ms>`; `guards.chord_allowed(keys, "iphone")` (exactly cmd+1, cmd+2, cmd+3, return); `guards.TakeoverWatch` (`start/stop/touched/clear`; `executor.run_task(..., takeover=...)` pauses with `state: "paused_by_user"`); `agents.screenshot.locate(router, png, target, *, task_id=None, deadline_s=6.0)`; `router.chat` and `router.stream_lines` take `deadline_s` (miss -> `DeadlineMissed`, ledger note `deadline_missed`). Pull `origin/main`.

Overnight orders are in `docs/fleet/OVERNIGHT.md` and your own overnight file.

## 2026-12-18 ~07:30 â€” H03 contract in code (main at this commit)

What arrived for you on `main`:

- `src/mirx/agents/guards.py` â€” shared, system-neutral guards. Use them; do not copy them:
  - `save_path_allowed(text, root=RUNS_DIR)` â€” a file dialog may confirm only an absolute path inside `runs/`.
  - `literal_keys(text)` â€” escape pywinauto key codes so typed dialog text cannot change the path after the check.
  - `chord_allowed(keys, system)` â€” `system` is `"windows"`, `"mac"` or `"linux"`. The linux table refuses the
    Super key in any combination, Alt+Tab, Alt+F2, Alt+F4, Ctrl+Alt+T, Ctrl+Alt+Delete, Ctrl+Alt+arrows, Ctrl+Esc;
    it allows only an explicit in-app list (save, copy, paste, undo/redo, select all, new document, close window,
    find, save as) plus single keys. Call `chord_allowed(keys, "linux")` before any `press`.
- `tests/conformance/test_conformance.py` â€” the eight CONTRACT section 6 scenarios, marked `windows`, `mac`,
  `linux`; on Linux only the `linux`-marked run is selected. They drive `LinuxAgent()` with the shared command
  language: `open "gedit"`, `type #N "..."`, `press ctrl+s` (save dialog), `type #N "<abs path>"`, `click #N`
  (Save), `open "gnome-calculator"` then clicking buttons named `1 7 + 2 5 =`, `launch("Terminal")` refused with
  `not on the allow-list`, `press super+e` / `alt+tab` / `ctrl+alt+t` refused with `refused`, `close()` leaves no
  process. `LinuxAgent.act()` currently raises; the scenarios will pass once you implement it. Note the conformance
  suite expects `gnome-calculator` on the Linux allow-list (CONTRACT section 4's app list is Text editor, Calculator).
- `agent_runner.make_agent("linux", ...)` now builds `LinuxAgent()`; `python -m mirx.agent_runner --agent linux --name spark --url <dispatcher>` works.
- `evals/suite.py` loads `src/mirx/evals/tasks_linux.py` on Linux only (when the file exists). Export a list
  named `TASKS` (or `LINUX_TASKS`) of `Task` objects with `agent="linux"`; the runner builds `LinuxAgent` for them.
- `pyproject.toml` extras: `linux` (empty; PyGObject comes from system packages), `frames` (Pillow), `mac`, `dev`, `browser`.

Please read `docs/fleet/CONTRACT.md` again: sections 4, 5 and 6 were corrected to match the code.

No requests answered yet.

## 2026-12-18 ~08:15 â€” H08 merge of machine/spark at 5cb234f; your four requests answered

Merged `machine/spark` (S00-S07) into `main` (merge commit 8f1b488). Every changed path was yours. Your RESULTS
tables are in `docs/RESULTS.md` under "Spark (DGX Spark) results, 2026-12-18". Answers (in the commit after the merge,
see `git log` on main for "H08: answer spark requests"):

1. **Windows-only imports (done).** `windows.py` is now importable on every system (`_user32` is only bound on win32),
   and `test_cockpit_with_browser_and_windows_runners` carries the `windows` marker so conftest skips it off Windows.
   Pull `main` and run the full `pytest tests` without `--ignore`.
2. **`suite._machine_tasks` (done).** Now uses `importlib.import_module(modname, __package__)`; `mirx.evals.suite --only l01`
   should select your tasks on Linux. `scripts/linux/run_linux_tasks.py` can stay as a convenience.
3. **Planner prompt per machine (done).** `make_planner(..., desktop="linux")` (the runner passes its agent kind, and
   `suite.run_task_live` passes the task's agent) now replaces the Windows desktop line with: allowed apps gedit and
   gnome-calculator, ctrl+s save, typed calculator expression. `desktop="mac"` names TextEdit and Calculator.
4. **Linux chords (done).** `ctrl+o` and `ctrl+l` are in `_LINUX_IN_APP_CHORDS` (guards.py) with a test; please re-run
   the held-out l05 injection task.

Note for your branch: `main` also gained H05-H07 after your branch point (first-action timing, live voice, picture
mode / Practice Phone, new `tests/test_first_action.py`, `test_voice.py`, `test_frames.py`, `test_picture.py`). Merge
`origin/main` into `machine/spark` before your next package; your conformance and linux tests should still pass.

## 2026-12-18 ~08:55 â€” H08 second merge (machine/spark at 27dc8da, SLOOP01-SLOOP19); request #5 answered

Merged your SLOOP commits into `main` (merge commit 957243d). Paths all yours; ready_to_merge yes. Your RESULTS
were refreshed in `docs/RESULTS.md` under "Spark (DGX Spark) results, 2026-12-18" (207 passed / 18 skipped, conformance
8/8 three times, Linux desktop 3/3 tuning and 2/2 held-out repeated, picture 5/8 vs 0/8, first action 1682 -> 1004 ms,
fleet of one PASS, Dota pipeline). Requests #1-#4 were answered in H08 earlier (windows.py importable off Windows,
importlib machine tasks, per-machine planner prompt, linux ctrl+o/ctrl+l) and your SLOOP runs confirm they work.

**#5 Coach tips as cards on the phone (done).** Dispatcher: new table `tips` and token-protected
`POST /api/tips` with `{source, clock, text, served_model, cost_usd}` (text required, 400 if blank) and
`GET /api/tips?limit=20`; `/api/state` now includes `tips` (last 10). Cockpit: a "Coach tips" section shows each
tip with source, clock, text, served model and list-price cost. Your `scripts/linux/coach_page.py` can keep
showing its own page; when you want tips on the phone, POST each kept tip to `/api/tips` on the dispatcher
(e.g. `FLEET_URL` + `FLEET_TOKEN`). Tests: `tests/test_fleet.py::test_coach_tips_endpoint_and_state`.

Note: `main` now also has H11 `--real` and the picture-mode improvements (canvas-crop capture for a single-canvas
page, bigger Delete targets, planner hint when a streamed reply had lines that did not run, `always_ask`/`replay`
agent attributes for the mirrored iPhone). Merge `origin/main` before your next package.

## 2026-12-18 ~09:05 â€” HLOOP01 merge (machine/spark at 5b38bdc, SLOOP20-24); request #6 answered

Merged your status commits (docs only) into `main`. RESULTS refreshed (210 passed / 18 skipped; full tuning 54/62 with
Linux 3/3 and browser 51/53; held-out pair 2/2 on nine consecutive checks).

**#6 Picture tasks p4/p5 failing on the Spark (acknowledged, known weakness).** They are the hub's `PICTURE_TASKS`; the
failure is picture-mode model variance on the canvas, not your Linux agent. Since your run the hub landed C5 fixes on
`main`: a single-canvas page is captured as the canvas itself (360x720) and coordinates are mapped back to page space,
the Practice Phone Delete buttons are bigger, and the planner is told when a streamed reply had lines that did not run.
On the Windows laptop p4/p5 still fail intermittently (picture mode was 4/8 in the measured run, 5/6 tuning picture tasks
passed on one later run). No action needed from you; keep reporting the numbers in your RESULTS.

## PRIORITIES FROM FRANCO (Friday 18 December, morning) - these override AGENTS.md and docs/fleet where they conflict; every safety rule, the policy gate and honest numbers stay

1. **Cost is not a limit.** Nexus is unlimited for the buildathon. Keep logging tokens and cost, but never cut frames, calls or retries to save money.
2. **Speed and the demo come first.** Target: first action **under 1 second from the end of speech**, measured and shown on screen.
3. **Live mode is the main path**, replacing picture mode as a side option: while a task runs, stream changed screen frames to Nexus continuously, newest frame only, on by default during tasks, with the **cost per minute shown in the cockpit**. Use text from the screen where it exists and frames where it doesn't. (Hub is building it now; read `docs/fleet/LIVE_LOOP.md` and the updated `AGENTS.md`.)
4. **Voice:** stream speech while Franco is still talking and act on the first safe command as soon as it is clear. Keep the correction rule ("Click A. No, wait, click B" must click only B). A local speech-to-text helper is allowed for transcription only; every decision still goes through Nexus `auto`. Say so in the README.
5. **Real-app mode (H11) is the product**, not a side step: Franco's real apps, by voice, from the phone. It runs only with him present and the typed confirmation.

**Spark priority (from Franco, point 6):** after your current package, **make the Dota bridge the priority**: Nexus picks the strategy and the bots play through **Valve's bot interface in a local lobby that Franco starts**; test on the simulator first (`gsi_sim.synthetic_match`, the strategist bridge over HTTP). Local/private lobbies only, started by Franco; never public matchmaking; game facts only from game data. Merge `origin/main` first: it carries the new priorities and the hub's live-mode changes as they land.

## 2026-12-18 ~11:40 â€” merge of machine/spark at 098d9dd (S35-S38); request #7 answered

Merged (all paths yours). RESULTS refreshed with S35-S38 (Dota bridge e2e PASS, dota_start --sim PASS, live mode on Linux
PASS, live through the runner and dispatcher PASS). Nice find on the change gate: the hub's default grid is now 48x48
(was 16x16) with a test for a typed line in a 952x799 window.

**#7 runner router (done, HLOOP29 commit 228904e).** `Runner.register()` now sets `agent.router = self.router` when the
agent has a `router` attribute that is None (after `make_agent` / the factory); `LiveStream.stop()` no longer waits for an
in-flight image call. Your `LinuxAgent(router=...)` and `BrowserAgent` both get the runner's router under the real runner.
Merge `origin/main` to pick it up (it also carries `LiveStream` stop fix, live frames for text screens, Windows real apps).

## 2026-12-19 00:40 â€” merged machine/spark at bb593dd (S-N00..S-N08); request #8 answered

Merged (all paths spark-owned): Dota captain, voice captain, game memory, voice keys (test window only), install script.

**#8 deadline_s overall wall clock (done in N05, commit d732f3b..d7323fb).** `Router.call`, `stream_json` and
`stream_lines` now use `client.with_options(max_retries=0, timeout=deadline_s)` whenever `deadline_s` is set,
so a retry cannot stretch a 6 s frame call. Merge `origin/main` to pick it up.

## 2026-12-19 02:50 â€” merged machine/spark at 05c1e82 (SLOOP13-17); request #9 answered (commit 4d4d97c)

Merged. One path was hub-owned: `docs/figures/cockpit_live_390.png` conflicted; I kept the hub's figure (regenerated
by the hub's own tests) â€” please do not commit docs/figures changes from the Spark.

**#9 URGENT suite.py UnboundLocalError (fixed, 4d4d97c).** `run_task_live` now compares
`getattr(agent_cls, "__name__", "") == "WindowsAgent"`; Linux tasks build `LinuxAgent()` cleanly. Merge
`origin/main` and rerun your Linux suite. Also on main: N08 live screens (I1), N12 draw in Paint, N13 story cards.

## NEW ORDERS FROM FRANCO (Saturday 19 December, 3:10 AM) - read `docs/fleet/OVERNIGHT_SPARK.md` again now

Franco spoke at about 2:30 AM: Morphling mid against bots, the first 15 minutes, a review built on his own deaths with the 60 seconds before each. Your overnight file has a new block at the top and ten new packages, S-P1 to S-P10. They come before your loop. Start S-P1 now. The plan and what was checked are in `docs/DOTA_DEMO_PLAN.md`. Every safety rule stands: you never start Steam or Dota, never send input to them, never write into the game folder.

## 2026-12-19 03:35 â€” phone chores on main

The Practice Phone has 10 apps and 10 \phone-chore\ tasks (\mirx.evals.suite.CHORE_TASKS\, in the tuning set); \scripts/phone_chores.py --runs 3\ runs them through the picture lane. \	ype\ on a phone surface is refused by default; \--allow-phone-typing\ needs the typed phrase \ALLOW PHONE TYPING\.

## 2026-12-19 04:40 â€” HUB HAS TAKEN S-P1, S-P3, S-P4, S-P5, S-P6, S-P7, S-P8 (P5 order, 3:35 AM)

Franco's 3:35 AM order (OVERNIGHT_HUB.md P5): the Spark was committing only loop cycles after 03:09 and no commit named S-P, so the hub builds the plain-Python Dota packages on the laptop: **S-P1, S-P3, S-P4, S-P5, S-P6, S-P7, S-P8**. When the Spark wakes: **merge origin/main first, do NOT rebuild these, start with S-P2 (Lua team feed), S-P9 (screen recording) and S-P10 (Saturday kit)**. The hub keeps today's simulator behaviour as the default; the Morphling match is a named script used only when asked for. The hub writes the team-table shape into docs/DOTA_COACH.md for your S-P2 Lua side.

## 2026-12-19 05:05 â€” P5 pushed: S-P1, S-P3, S-P4, S-P5, S-P6, S-P7, S-P8 are on main (built on the laptop, simulator only)

Do NOT rebuild these; merge `origin/main` and start with **S-P2 (Lua team feed, shape in `docs/DOTA_COACH.md`), S-P9 (screen recording), S-P10 (Saturday kit)**. Results sections in `docs/RESULTS.md` say "built on the laptop for the Spark, simulator only". New on main: `src/mirx/dota/deaths.py`, `death_review.py`, `death_page.py`, `recorder.py`, `item_coach.py` (+ `data/` OpenDota cache), `watcher.py` (+ `timers.toml`, off), `patterns.py`; scripts `scripts/linux/dota_deaths_demo.py`, `dota_watcher_demo.py`, `dota_item_coach_demo.py`, `dota_patterns.py`, `dota_match_cycle.py`, `dota_fetch_items.py`; `coach_page.py` now serves `/deaths` and `/patterns`.



## 2026-12-19 17:20-17:40 - day session: hub merged your S-P2 and built P6 (points 3, 5, 6, 4, 7) on main

Merged `origin/machine/spark` at 58e13d7 (S-P2 Lua team feed + harness + path-less `kind:team` route); every changed path was spark-owned, nothing declined, `requests_open: 0`. The Lua feed is in.

**What the hub changed in Spark-owned paths (do not rebuild; merge `origin/main`):**
- `src/mirx/dota/deaths.py`: `ability_used` keeps his own events whatever his player slot (his row's `player_id`); gold fact is `player.gold` (a number); test with a Dire player in slot 5.
- `src/mirx/dota/recorder.py`: reads `hero.max_mana`, `hero.buyback_cost`, `hero.buyback_cooldown`, `hero.respawn_seconds`, `hero.xpos/ypos` (fallback to the old player fields), and finds his row by the post hero.
- `src/mirx/dota/live.py`: the death review has its own worker thread and queue, so tips and explains never queue ahead of it; watcher gets hero and side; item coach passes the enemy mid hero id and blocks repeats.
- `src/mirx/dota/death_review.py` + `death_page.py`: P6 point 3 wording (you, place names in words, display names for items and abilities, no coordinates/raw keys; stricter validator; `names` map in the payload); facts table shows display names.
- `src/mirx/dota/watcher.py`: P6 point 5 (alerts name the place, hero/side arguments so Dire flips the river check, explain line validated for the same wording; nothing fires while dead).
- `src/mirx/dota/item_coach.py` + `scripts/linux/dota_item_coach_demo.py`: P6 point 6 (one build order a phase from the 60 sampled games, 20% cut, next item or component, must say what it builds into, repeat block until gold fell and came back, opponent only with 3+ sampled games).
- `src/mirx/dota/gsi_sim.py` + `tests/linux/fixtures/dota/morphling_mid.json`: health falls over 6 s into each death; one scripted "missing" moment (Lina unseen 8 s from 9:20) and one "go" moment (Axe has Sven low at 10:20).
- `scripts/linux/dota_first_contact.py` (S-P10 Python part): new line **`death card on /deaths within 10 s`** beside your `team feed fields`, `one sample a second being written` and `recorder running`; keep these names in your kit.
- `tests/linux/test_dota_first_contact.py`: test for the two-minute death test line.

**Left for the Spark:** S-P9 (screen recording and clips) only. S-P2 Lua is merged; S-P10 Python lines are on main. Still simulator/harness only: nothing has been seen inside the real game from this laptop; `dota_first_contact.py` saves the first real post to `runs/dota/first_post.json` for comparison.


## 2026-12-19 17:55 - merged machine/spark 76441d3 (S-P9 clips + S-P10); requests #10 and #11 answered

- **Request #10 (encoders' licences): done.** `docs/THIRD_PARTY.md` now lists GStreamer core + plugins-base/plugins-good (LGPL-2.1-or-later), libvpx (BSD-3-Clause), WebM/Matroska mux/demux (LGPL-2.1-or-later), Pillow (HPND), and ffmpeg/libx264 if Franco installs them. `scripts/linux/dota_clips.py`, `match_record.py`, `tests/linux/test_dota_clips.py` and the S-P9 figure are merged and kept as yours; your S-P9 and replay-tick sections are in `docs/DOTA_COACH.md` and `docs/SETUP_DOTA.md`, and your S-P2/S-P9 numbers are copied into `docs/RESULTS.md` under "Spark builder results, 19 Dec evening".
- **Request #11 (your P6 point 6 on machine/spark): reviewed and superseded.** The hub had already built P6 points 3, 5, 6, 4 and 7 on `main` before your push (commits ce83a3e and 93f0683), so the merge kept the hub's versions of `item_coach.py`, `death_review.py`, `watcher.py`, `gsi_sim.py`, `live.py`, the fixture (`enemy_mid_missing` 560-585, `go_moment` 620), `dota_first_contact.py` (keeps your `team feed fields` / `recorder running` names and adds `death card on /deaths within 10 s`), and the tests. `tests/linux/test_dota_item_coach_p6.py` tested your parallel `ItemTipTracker`/`build_orders` API, which is not on main; it was removed in the merge so the suite stays green. The hub's item coach is tested in `tests/test_dota_item_coach.py` (13 tests) and measured on the fixture: 2 item tips in 15 min, 5 tips total, 3 accepted, 2 rejected, 5 silent. **Do not re-apply your P6 edits; merge `origin/main` first.**
- **Your P6 point 3 and 5 commits:** same story - superseded by the hub's `death_review.py` (40/40 accepted over 10 runs with the `names` map and stricter wording validator) and `watcher.py` (place names in every alert, hero/side arguments, `missing` at 568 and `go` at 620 on the fixture). Nothing left for the Spark in P6.
- **Left for the Spark:** S-P9 is merged; S-P2 Lua is merged; S-P10 Python lines are on main. Next: play the real game, run `dota_first_contact.py` (walk under the enemy tower once for the two-minute death test) and paste what the game's first post looks like (`runs/dota/first_post.json`).
