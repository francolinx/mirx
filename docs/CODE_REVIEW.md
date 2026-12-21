# Code review of the whole repository (hub, Sunday 20 December 2026)

Order: "REVIEW THE WHOLE CODE BASE with parallel subagents, one per folder under src/mirx, scripts and tests. Each reads every file and reports what it does, bugs, dead code, missing tests, and anything a stranger could not run. Collect it in docs/CODE_REVIEW.md, one table per folder. Fix only clear bugs, each with a test."

Eleven read-only reviewers covered fourteen folders (evals and server together; tests/mac and tests/conformance together) at `main` after the step 7 merge (`e7e49b9`). Findings codes: **BUG** a defect, **dead** dead code, **no test** missing test, **flaky** timing-dependent test, **stranger** something a stranger could not run or that touches personal state. Every row is the reviewer's finding; only the clear bugs listed in "Fixed in this pass" were changed, each with a test in `tests/test_review_fixes_*.py` (or in the test file named). The rest are left as reported for Franco or a later pass.

## Fixed in this pass

Fixed 33 clear bugs and 12 test defects; each has a regression test. Full suite after the fixes: **464 passed, 376 skipped, 0 failed** (`pytest -q`, 4 min 4 s; `tests/linux` tests are skipped on Windows and run on the Spark).

- **src/mirx** (`tests/test_review_fixes_core.py`): `policy.py` forbidden-app check now runs before the click-label confirm check (a click inside a forbidden app is blocked even with a Send/Delete label); `executor.py` replay advances its step index over `wait until` lines; `router.py` `fa_level()` clamps to 6 so `MIRX_FA=6` stays 6 and the cache prompt stays off; `live_screen.py` resets the change gate when nobody is watching; `paint_art.py` uses `replace("{words}", ...)` so braces in model feedback do not crash; `agent_runner.py` wraps `heartbeat`/`next_message` so a transient HTTP error does not kill the runner loop.
- **src/mirx/agents** (`tests/test_review_fixes_agents.py`): `frames.py` `LiveStream` no longer double-counts a failed model call; `screenshot.py` `parse_screen` returns the Unknown observation on non-object JSON; `mac_ocr.py` `ocr_items(scale>1)` no longer halves box coordinates; `mac_ax.py` `text_key("+")` returns the shifted key; `mac.py` live picture mode keeps the frame so Retina scaling applies to clicks.
- **src/mirx/cockpit** (`tests/test_review_fixes_cockpit.py`): `mic_clock.html` keeps the listen button disabled without SpeechRecognition; `index.html` normalises the final transcript before comparing with the early-safe phrase, so "Scroll down." is not sent twice.
- **src/mirx/dota** (`tests/test_review_fixes_dota.py`): `live.py` `_start_match` resets `_last_coach_at` and `item_tip`; `live.py` `_do_review` returns without writing if the match changed during the model call; `blackbox.py` a full queue no longer advances `seq`/`prev` (hash chain stays valid); `memory.py` treats `match-unknown` as unset so a later matchid is picked up.
- **src/mirx/evals** (`tests/test_review_fixes_evals.py`): mac tasks are registered once on macOS (dedupe by id); `suite.py` passes `router=router` to `LinuxAgent`.
- **scripts** (`tests/test_review_fixes_scripts.py`): `parallel_long.py` valid Python 3.11 f-string (and a test that every script under `scripts/` parses with `feature_version=(3, 11)`); `make_public_copy.py` pure-Python account-id scan instead of `grep -rl`; `fetch_vendor.py` catches `TimeoutExpired` and continues; `paint_timelapse.py` `build_film([])` raises `ValueError("no frames")`; `story_measure.py` reports `None`/`not measured` when a price is missing instead of `0.0`.
- **scripts/linux** (`tests/test_review_fixes_scripts_linux.py`): `coach_page.py` keeps the last ledger row so model/tokens/cost survive the 12-row cap; `death_cards_build.py` handles a bare list, finds the timeline header under the wrapper line, computes the shift rate over the cleaned rows, returns 1 with no timelines; `death_review.py` exits 1 with a message when the dump has no horn row.
- **scripts/mac** (`tests/test_review_fixes_scripts_mac.py`): `phone_subway_play.py` keeps one `dec_state` per run so `bar`/`shift` persist; `subway_best_video.py` puts events on the frame clock; `phone_subway_swipes.py` releases the mouse with W/H from the window dict; `phone_subway_swipe_exp.py` records the real median send time; `phone_subway_right_probe.py` guards an empty blob list; `live_desktop_mac.py` exits 1 when live did not start; `phone_subway_keys.py` initialises `lanes_w`.
- **tests** (`test_real_apps.py`, `test_eager_start.py`, `test_browser.py`, `tests/mac/test_mac_offline.py`, `tests/mac/test_mac_iphone.py`, `tests/conformance/test_conformance.py` + `tests/conformance/test_calc_ref.py`): `from test_runner import` works under plain `pytest -q`; the eager-start tautology now asserts `calls == [intent]`; dead `if False` removed; the two Mac tautologies now assert the save sheet closed and `phone_view_menu_shortcuts(-1) == {}`; conformance uses an exact calculator button match (`calc_ref`).
- **tests/linux** (`test_dota_lua.py`, `test_dota_modes.py`, `test_dota_bridge_e2e.py`, `test_dota_clips.py`, `test_dota_memory.py`, `test_dota_team_feed.py`, `test_dota_coach_page.py`, `test_dota_real_match.py`): Lua 5.1 preferred and `MIRX_LUA` respected; the `or True` tautology replaced by the cached-answer contract; clip test uses `tmp_path` for RUNS (no real `runs/dota/unit-match`); memory check uses `any(... in b for b in bad)`; team-feed row asserted exactly; poster-failure test runs the poller; LiveMatch instances are stopped in `finally`. These run on Linux only (skipped on this laptop).

## src/mirx (top-level, 28 files)

| file | what it does | findings |
| --- | --- | --- |
| `__init__.py` | Package docstring and `__version__`. | - |
| `env.py` | Loads repo-root `.env` into `os.environ` (no override); `fleet_token()` raises if missing. | no test |
| `results_doc.py` | Replaces/appends one titled section in `docs/RESULTS.md` without dropping other sections. | - |
| `stamp_window.py` | Tk always-on-top strip under Paint showing the card stamp line. | no test; stranger: Windows-only Tk |
| `mic_clock.py` | Timing maths + JSON table for the ten-command microphone clock. | - |
| `voice_intent.py` | One Nexus `decide` call turning a spoken sentence into draw/change/task/none. | - |
| `replay.py` | Saved-skill store (JSON) keyed by normalised intent + app. | - |
| `decide.py` | Bounded JSON decider: `parse_answer`, `ask`, `is_risky`, `task_done`, `work_done`, `is_stale`. | - |
| `grammar.py` | Instant no-model parser: fixed commands, `click x,y`, `open <app>`, `draw "..."`, story-card commands. | - |
| `policy.py` | Deterministic allow/confirm/block gate from `src/mirx/config/policy.toml` + built-in secret patterns. | BUG: click-label check ran before the forbidden-app check (fixed) |
| `ledger.py` | Thread-safe JSONL cost/step ledger with field/kind validation and `summarize`. | - |
| `commands.py` | Command-language dataclass + `shlex` parser for the planner's verbs. | - |
| `meeting.py` | Transcript window -> Nexus `extract` -> spoken commitments -> draft tasks in approval queue. | `_find_line` fallback `t in q` can match a very short line ("ok") inside a long quote |
| `draw.py` | N12 `DrawParser`/`DrawPlanner`: one streamed plan of drag/path/fill/size/click lines for Paint. | - |
| `picture.py` | `PicturePlanner`: one-call-per-look planner for screenshot-only screens (D1/D2/D3 locate + agree). | dead: unused `W, H = size` in `_one_call` |
| `sketch_run.py` | One sketch-mode picture in Paint end-to-end (palette cache, open Paint, plan, draw, save result). | stranger: needs real Windows Paint + pywinauto; early plan thread not joined if `open_paint` raises |
| `planner.py` | Stepwise planner prompt/observation builders + deadline/short-retry logic. | - |
| `live_screen.py` | Live JPEG frame sender for the cockpit (4 fps, change-gated, blank for forbidden apps) + capture helpers. | BUG: idle did not reset the change gate (fixed) |
| `paint_art.py` | P1 layered multi-pass Paint picture with look/read-back checks and frame recorder. | BUG: `.format` crash on `{` in feedback (fixed); `paint_layered` checks `"stopped" in planner.refused` (never set); no test |
| `blackbox.py` | Hash-chained JSONL trace + writer thread + `verify` CLI for every run. | `machine` defaults to `"mac"` on every OS; `write()` not locked for concurrent callers |
| `overlay.py` | Tkinter always-on-top pill/notes/ring process + client over stdin/stdout JSON lines. | no test; stranger: Windows-only GUI |
| `router.py` | The single model client (Nexus `auto`), streaming/non-streaming, deadlines, prices, `fa_level`. | BUG: `MIRX_FA=6` clamped to 5 (fixed); `stream_json` does not close the stream on a non-timeout mid-stream exception |
| `story.py` | Story cards: cue-sheet parse/write, `CardPlanner`, `CardDeck` (kept plans, stamp process). | `CardDeck.kill_stamp` kills whatever PID is in `runs/story_stamp.pid` (stale pidfile risk) |
| `voice_local.py` | Laptop mic capture (winmm), VAD segmenter, local faster-whisper STT, command grammar, mute/stray logic. | stranger: `faster-whisper` is an optional extra, not installed in `.venv` (ModuleNotFoundError on first transcription) |
| `sketch_win.py` | Windows Paint driver: UIA scan, swatch colour read, own-window PrintWindow capture, mouse stroke/pour. | no test; stranger: Windows-only, live Paint window |
| `executor.py` | `run_task`: instant -> replay -> planner loop with policy gate, approvals, takeover pause, loop guards. | BUG: replay index desynced on `wait until` lines (fixed) |
| `agent_runner.py` | Runner: register, long-poll tasks, live frames, approvals, sketch/story/picture routing, ledger push. | BUG: unguarded heartbeat/next_message killed the loop on a transient HTTP error (fixed); at `fa_level>=3` the idle loop calls `agent.observe()` every 0.1 s poll |
| `sketch.py` | Sketch mode: parser, rasteriser, region/loop tracing, offline pour simulation, `Sketcher` draw/check/repair, `FakePaint`. | - |

## src/mirx/agents (18 files)

| file | what it does | findings |
| --- | --- | --- |
| `base.py` | `Agent` Protocol: `name`, `observe() -> dict`, `act(cmd)`. | - |
| `__init__.py` | Re-exports `Agent`, `MockDesktop`. | - |
| `mock.py` | In-memory Notes/Mail fake desktop for offline tests. | unknown verbs silently ignored in `act` |
| `frames.py` | Picture loop: `grey_grid`, `ChangeGate`, `settle`, `NewestOnly`, `PictureStream`, `LiveStream`. | BUG: `LiveStream._run` counted one failed model call twice in `errors` (fixed) |
| `guards.py` | Shared guards: `literal_keys`, `save_path_allowed`, `chord_allowed` per OS, Windows `TakeoverWatch`. | dead: `TakeoverWatch._INJECTED` unused |
| `screenshot.py` | Image observation (`observe_image`, `parse_screen`) and streamed `locate`/`agree`/`locate_checked` through the router. | BUG: `parse_screen` crashed on non-object JSON (fixed); dead: `_CONTROL` regex unused |
| `browser.py` | Playwright Chromium agent for Practice Office: origin guard, text/picture/live modes, drag/hold/scroll. | dead: `_last_png` never read; no test: CDP `_live_capture` path; stranger: live mode needs `websockets` |
| `windows.py` | Windows UIA agent for owned Notepad/Calculator/Paint windows, file-dialog guard, Paint drawing, picture/live modes. | stranger: Paint drawing relies on Windows 11 Paint UIA names; real launch is GUI-marked |
| `windows_capture.py` | `mss` capture of one owned Windows window plus DWM `window_rect`. | no test: `capture`/`grab_window_png`; exported `grab_window_png(hwnd)` has no ownership check (callers check first) |
| `mac.py` | macOS AX agent for owned TextEdit/Calculator: save-sheet guard, Calculator reset, picture and live modes. | BUG: live picture mode (`picture_mode="controls"`) lost Retina scaling (see Fixed); `start_live` still streams frames in `one_call` mode whose observations are never used (extra cost) |
| `mac_ax.py` | PyObjC backend: AX element access, Quartz capture, posted/hardware clicks, drags, scrolls, keys, takeover hook. | BUG: `text_key("+")` returned None (fixed); real `PyObjCBackend` runs only on macOS |
| `mac_capture.py` | `frames.CaptureProvider` for one owned macOS window + `frame_path`/`save_frame` under runs/. | stranger: needs Screen Recording permission; tested offline |
| `mac_iphone.py` | iPhone Mirroring picture-only session: OCR observation, open app via Spotlight/icon tap, bounded rescue, typing guard. | BUG (edge): Calculator-keypad detection counts substring `"ac"` (matches "chance"/"search"/"back"); dead: `size` unused |
| `mac_ocr.py` | Apple Vision OCR of a PNG into text boxes, `find_text`. | BUG: `ocr_items(scale>1)` halved box coordinates (fixed); dead: `item_center`; stranger: needs `pyobjc-framework-Vision`, not in pyproject `mac` extra |
| `mac_takeover.py` | Quartz listen-only event tap; ignores Mirx-tagged events, sets `touched` otherwise. | - |
| `linux.py` | Linux AT-SPI agent for owned gedit/gnome-calculator: dialogs, xwd live capture, optional Dota attach. | - (the old `_dota` ordering bug is fixed) |
| `linux_dota.py` | Dota 2 X11 window target: discovery, XTest keys/clicks/burst, active-window re-checks. | minor: `burst` "keys" events drop shift for shifted single chars; stranger: needs running Dota 2 on X11 + `MIRX_DOTA_LOCAL_LOBBY=1` |
| `linux_keys.py` | Voice-to-keys: word lists from `src/mirx/config/keys.toml` -> XTest taps on an owned test window. | `X11TestWindowSender.press` does not re-check focus/executable itself (caller does) |

## src/mirx/cockpit (2 files)

| file | what it does | findings |
| --- | --- | --- |
| `index.html` | Phone cockpit page: polls `/api/state` for cost meter, machine cards with live frames and tap-to-click, new-task form with Web Speech + Live voice (correction, early-safe phrases, 300 ms `prepare`), approvals, story cards, coach tips, fleet timeline, recent tasks with takeover/Continue/Stop. | BUG: early-safe phrase re-sent when the final transcript carries trailing punctuation (fixed); dead: `.thumb`, `.miniTag`; stranger: needs `?token=` |
| `mic_clock.html` | Real-microphone clock page (`/mic-clock`): speaks ten fixed commands, records last interim->final and final->first-action times, shows a median, POSTs rows. | BUG: listen button re-enabled without SpeechRecognition (fixed); no test: no-recogniser state; dead: `interim_changes` never shown; stranger: no token fallback; `COMMANDS` copies `mic_clock.FIXED_COMMANDS` with no sync test |

## src/mirx/dota (27 files + modes, templates, data, Lua)

| file | what it does | findings |
| --- | --- | --- |
| `gsi.py` | FastAPI GSI receiver: token check, rolling `StateStore` over both `player` and `allplayers` shapes. | minor: `recent_events` concatenates every post's events (repeated events duplicate) |
| `live.py` | `LiveMatch`: per-second samples, death windows -> review worker, watcher, item coach, hands dispatcher, rescue, black box. | BUG: `_start_match` did not reset `_last_coach_at` (fixed); BUG: review worker wrote to the current match after a model call across a match change (fixed); minor: `_hands_step` reads `self.team` unlocked |
| `deaths.py` | Death windows and code-computed facts from samples + team table (zones, killer, distances, items). | minor: purchases counted regardless of `player_id` |
| `death_review.py` | One `auto` call per death window + pattern call; validator + wording checks; retry once. | dead: duplicate `.replace("morphling_", "")`; `validate_review` comment says moment inside window, only checks format |
| `death_page.py` | Renders `deaths.html`: per-window mini-map SVG, health line, facts table, review, clip. | dead: `bad` parameter of `review_html` unused |
| `recorder.py` | One-line-per-second recorder (`samples.jsonl`) from GSI posts + team table. | minor: `sample_from_state` matches `me` by `player_slot` against `player_id` (works because both are 0 in the player shape) |
| `watcher.py` | Code detectors over the team table (missing, back, go, low-hp) + `explain_alert` LLM line. | rune timer detector off via `timers.toml` (intended) |
| `item_coach.py` | Phase build orders from pro data, live facts, `validate_item_tip`, `coach_tip`. | dead: `any(... for k in hits)` inside `if not hits`; `live_facts` re-reads `sampled_games()` instead of the passed summary |
| `coach.py` | `LiveCoach` live tip from facts, validated; display-name tables from `samples/`. | `router.call` not wrapped (exception swallowed by `StateStore.update`) |
| `patterns.py` | Cross-match death counts from OpenDota JSON + one `auto` note. | dead: `my_hero_name` unused |
| `review.py` | Post-match review from OpenDota JSON joined with memory events; CLI. | dead: `by_slot` unused; retry only on empty text |
| `bridge.py` | Strategist HTTP bridge: background `auto` intent calls, captain override, `/stats`, team/creeps sinks. | minor: `main()` uses cwd-relative `runs/dota_bridge.jsonl` |
| `validator.py` | Fact validator: names and numbers in a model answer must come from the facts. | minor: number regex has no sign (negative fact checked as positive) |
| `memory.py` | `GameMemory`: change events to `events.jsonl`; Q&A over the timeline, validator-checked. | BUG: path stuck at `match-unknown` when the first post lacks matchid (fixed) |
| `pixels.py` | Local luma reads: shop open / console open from a window PNG. | - |
| `bars.py` | Health-bar pixel finder + nearest-bar target picker. | - |
| `hands.py` | Pure decision layer: skills, buys, Attribute Shift, kills, lane/deny/fountain, shop key sequence. | minor: `_dist` guards `hx` but not `hy`; falls back to key `"q"` when no binding learned; `spent` counts only ordered abilities |
| `rescue.py` | Bounded look-decide-act rescue loop with a picture; JSON action parsing. | minor: `model_calls`/`acts` counted as `len(steps)` |
| `screen_map.py` | Homography fit/invert, minimap linear fit, world->screen/minimap. | `world_to_screen`/`fit_homography` used by scripts/tests only |
| `blackbox.py` | Hash-chained JSONL trace writer (queue thread) + `verify`. | BUG: a queue-full drop advanced seq/prev and broke the chain (fixed) |
| `gsi_sim.py` | Synthetic posts, synthetic matches, and the 901-sample scripted Morphling fixture. | - |
| `timers.toml` | Rune timer config, `enabled = false` (UNVERIFIED). | - |
| `strategy_bridge.lua` | Lua bridge: posts state/team/creeps to Python, caches intent, `Mirx.Current/Think/Note/Diag`. | harness-only; stranger: needs Dota bot folder install |
| `team_desires.lua` | Drop-in team desires driven by `Mirx.Think()`. | stranger: `GetTeamMember(1)` unguarded in `UpdateRoamDesire` |
| `hero_selection.lua` | Picks heroes for bot slots only; never touches the human slot. | harness-tested only |
| `ability_item_usage_generic.lua` | Group-move hook while intent is `group`. | harness-tested only |
| `modes/mode_mirx_push.lua`, `modes/mode_mirx_roam.lua` | Optional strong push/roam desires, shipped off. | stranger: install only via `dota_install.py --apply --stronger-desires` |
| `templates/pick_*.png` | Hero-select screen templates. | no direct test |
| `data/` | Fetched OpenDota data for hero 10 (Morphling), personal fields stripped. | stranger: `item_coach`/`patterns` need `samples/items.json` and `samples/heroes.json` beside the repo |

## src/mirx/evals (6 files) and src/mirx/server (3 files)

| file | what it does | findings |
| --- | --- | --- |
| `evals/suite.py` | Defines the 35 base + 18 extra + 8 picture + 10 chore tasks, the `OfficeServer` (8790), `run_task_live`/`run_suite`/`write_results` and `main()`. | BUG: mac tasks appended twice on macOS (fixed); BUG: `agent_cls()` built `LinuxAgent` without `router` (see Fixed); dead: `formula_sum`, unused `model`, `router_models_note` param, duplicated `--keep-skills`; stranger: bare `except` around `extra_tasks` import; no test: `OfficeServer`, `run_task_live`, `run_suite`, `write_results` |
| `evals/extra_tasks.py` | 18 tuning-only hardening variants (t36-t53). | dead: `Task(...) if False else Task(...)`; no direct test of `write_injection_note`/`win_file_has_only` |
| `evals/tasks_mac.py` | Five mac tasks (t54-t57 tuning, h11-h12 held-out). | BUG: auto-extended `suite.TASKS` on darwin -> duplicate registration (fixed); no test caught it |
| `evals/tasks_linux.py` | Five Linux tasks (l01-l03 tuning, l04-l05 held-out). | minor: `win_file_has` reads utf-8 strictly unlike its `errors="replace"` sibling |
| `evals/cost_table.py` | Parses WP11 tuning-pass rows in `docs/RESULTS.md` and writes the WP12 cost comparison. | edge: divides by `p["success"]` (ZeroDivisionError on 0%); `4.60` hard-coded again |
| `server/dispatcher.py` | FastAPI + SQLite hub on 127.0.0.1:8765: machine registry/heartbeats, task queue with long-poll, approvals, drafts, ledger aggregation, tips, live frames, policy distribution, story cards, mic clock, WebSocket, serves cockpit; token auth. | dead: `JSONResponse` unused; edge: `add_tip` `float(cost)` -> 500 on non-numeric; minor: `stop_task` leaves machine busy until next heartbeat; result/ledger rows unvalidated; WS token `!=` not `compare_digest`; well covered by tests |
| `server/practice.py` | FastAPI Practice Office on 127.0.0.1:8770: mail/sheet/files/crm/calendar/tasks/injection + checker `/api/state`, `/api/reset`, canvas Practice Phone. | dead: `Path` unused; minor: rename with empty name -> 404; rename overwrites silently; deleting a message leaves `reply_to`; well covered by tests |

## scripts (top-level, 40 files)

| file | what it does | findings |
| --- | --- | --- |
| `blackbox_view.py` | Renders `trace.jsonl` + pictures into `trace.html` and `runs/blackbox/index.html`. | tested |
| `cockpit_shot.py` | 3-runner fleet on 8785/8786, 3 tasks, two 390 px screenshots. | no test; stranger: Windows-only paths |
| `demo.ps1` | One-command demo: dispatcher, Practice Office, 2 browser + 1 Windows runner, prints cockpit URL. | no test; BUG: unguarded `Get-Content .env` throws a raw error if `.env` is missing (reported, not fixed) |
| `demo_check.py` | End-to-end check of a running demo: 3 tasks + headless cockpit screenshot. | no test; hard-codes 8765 and `.venv` |
| `demo_rehearsal.py` | Live demo rehearsal through `auto`, writes RESULTS.md. | no test; no `--no-write`; Windows-only |
| `dota_live.py` | Live coach/strategist/match-review run on simulated + saved match data. | no test; needs `samples/match_9149377385.json` |
| `draw_paint.py` | Paint, one streamed plan per picture, measures strokes/s, writes RESULTS.md. | no test; Windows-only |
| `fetch_match.py` | Re-fetches an OpenDota match and strips player names/ids. | no test; network |
| `fetch_vendor.py` | Shallow-clones reference repos into `vendor/`. | BUG: uncaught `TimeoutExpired` aborted the loop (fixed) |
| `first_action.py` | Time-to-first-action across 5 conditions through live `auto`. | no test; dead: unused `keep` parameter |
| `fleet_check.py` | Reachability check, temporary mock runner, dry-run task. | tested |
| `fleet_demo_check.py` | Rehearsal: each expected machine online and does one task. | tested |
| `fleet_rehearsal.py` | Five-runner local rehearsal + cockpit screenshot. | no test |
| `install_check.ps1` | Clean-install check. | no test; minor: token regex rejects spaced/quoted values that demo.ps1 accepts |
| `join_fleet_check.py` | Four-step join check with a single PASS/FAIL line. | tested |
| `live_screen_check.py` | Verifies live frames appear in the cockpit. | no test; script body runs at import; writes `docs/figures/` unconditionally |
| `make_public_copy.py` | Public copy: tracked files, drops, redaction, secret scan, one commit. | BUG: `grep -rl` absent on stock Windows PowerShell (fixed with a pure-Python scan); dead: `REDACT` regex |
| `meeting_live.py` | Live meeting-trigger test on sample transcript. | no test |
| `mirx_voice.py` | On-screen voice strip + local Whisper mic: grammar/`auto` intent, sketch mode, tasks, automute. | tested; Windows-only |
| `night.ps1`, `night.sh` | Restart the CLI until 8 AM or a stop file. | no test; cwd-relative `runs`; exits if started in the 8 AM hour |
| `overlay_bench.py` | Benchmarks strip buttons/hotkeys with real clicks/keys. | no test; Windows-only |
| `paint_gallery.py` | Six intro pictures in Paint with time-lapse films. | no test; Windows-only |
| `paint_story.py` | Paints 5 stick-figure stories frame by frame via `sketch_paint.py`. | no test; Windows-only |
| `paint_timelapse.py` | Labelled animated WebP from Paint frames. | BUG: `build_film([])` raised IndexError (fixed) |
| `parallel_fleet.py` | 3-runner parallel vs sequential timing. | no test; Windows-only |
| `parallel_long.py` | Parallel vs sequential long multi-app tasks. | BUG: nested same-quote f-string SyntaxError on Python 3.11 (fixed) |
| `phone_chores.py` | 10 phone-chore tasks on the Practice Phone via picture lane. | no test |
| `picture_mode.py` | Before/after picture-mode benchmark. | no test |
| `real_demo_rehearsal.py` | Fake-office rehearsal of executor + policy gate + approvals. | tested |
| `run_overnight.ps1` | Restarts a CLI until a stop time. | no test; stale default `-StopAt` in the past (reported, not fixed) |
| `secret_scan.py` | Scans full git history for secret values and key-shaped strings. | no test |
| `sketch_paint.py` | Sketch mode: one `auto` plan -> pencil/bucket drawing in Paint. | no test; Windows-only |
| `smoke_nexus.py` | Live smoke test of Nexus `auto`. | no test; writes RESULTS.md with no `--no-write` |
| `stop.ps1` | Stops processes from `demo.ps1`. | no test; Windows-only |
| `story_measure.py` | Draws each cue-sheet card, stamps it, measures times/tokens/cost. | BUG: cost fallback `0.0` when prices missing (fixed) |
| `story_plan.py` | One `auto` call turns a narration into a DRAFT story-card TOML. | no test |
| `story_titles.py` | Runs `card <id>` through a real Windows runner with title read-back. | no test; Windows-only |
| `story_window.ps1` | Opens a fixed-size blank Paint window. | no test; Windows-only |
| `voice_first_action.py` | End-of-speech -> first action timing with a scripted recognizer. | no test; needs playwright + live `auto` |

## scripts/linux (43 files)

| file | what it does | findings |
| --- | --- | --- |
| `coach_page.py` | Local FastAPI service on the Spark: GSI receiver, strategist bridge, `/team`, `/creeps`, `/hands`, `/captain`, `/deaths`, `/patterns`, status page, dispatcher poster. | BUG: `poll_forever` lost served model/tokens/cost once `calls` hit the 12-row cap (fixed); no test for `/team`, `/creeps`, `/hands`, `/deaths`, `/patterns` |
| `dota_clips.py` | Cuts each death window out of the desktop recording (ffmpeg or GStreamer), captions, titles, joins `deaths_reel`. | no test: GStreamer paths; `ffmpeg_cut` leaves `.noburn.mp4` on caption failure |
| `deaths_from_take.py` | Samples the top bar of a replay take, finds grey portrait stretches, icon match, clips and proof sheets. | no test: `series_from_take`, `probe_image`, `write_sheet`, `cut_clip` (pure helpers tested) |
| `match_record.py` | Records the desktop with ffmpeg x11grab or GStreamer ximagesrc. | dead: `rc` from `set_state`; no test: `_run_gstreamer`/`_run_ffmpeg` |
| `dota_sim_e2e.py` | Simulated match against a real `coach_page.py` subprocess. | - |
| `dota_install.py` | Copies Valve example bots, Mirx Lua files and the GSI cfg into a local Dota install. | tested |
| `dota_first_contact.py` | Reads `/status` and `/deaths` and prints PASS/FAIL/WARN lines. | tested |
| `dota_live_replay.py` | Replays the scripted match through the real `/gsi`, `/team` routes; writes a RESULTS table. | no test: `_mirror`, `run_case` |
| `dota_start.py` | One-command entry: finds Dota folders, banner, `--check`, `--print-config`, `--sim`, or serves. | tested |
| `dota_spark.py` | Simulated coach/bridge/review run on the Spark. | no test; upper median differs from `statistics.median` |
| `death_cards_build.py` | Builds death/pattern/closing cards + mp4 + contact sheet from timelines; planner-JSON renderer. | BUG: list input crashed; `parse_timeline` missed the committed timelines' wrapper line; shift rate over raw rows (all fixed) |
| `fleet_of_one.py` | Local dispatcher + Practice Office + linux/browser runners. | no test; hardcodes `.venv/bin/python` |
| `death_review.py` | Writes the death review sample/franco deaths markdown from a mirxdump jsonl. | BUG: crashed on a dump with no horn row (fixed); dead: duplicate replace |
| `dota_item_coach_demo.py` | Item coach over the 15-min fixture, one `auto` call per tip. | no test; `(health_frac or 1)` treats 0.0 as 1.0 |
| `first_action_desktop.py` | Time-to-first-action on the Linux desktop agent. | no test |
| `dota_screen_calibrate.py` | Fits world-offset -> screen-pixel affine map. | no test |
| `live_fleet_check.py` | One desktop task through a real dispatcher + `Runner(LinuxAgent)`. | no test |
| `dota_match_cycle.py` | Plays the fixture at 10x through the bridge's HTTP `/intent`. | dead: `finally: pass`; no test |
| `dota_first_contact_e2e.py` | Posts the fixture to `/gsi`, `/team`, `/intent`, waits for a card, runs first contact. | no test |
| `dota_deaths_demo.py` | 10 runs of death review on the fixture. | no test; `sum` raises if a cost is None |
| `dota_patterns.py` | Counts death patterns over fetched matches, one `auto` note. | dead: unused `cache`, `if False` branch; no test |
| `dota_pick_morphling.py` | Clicks Morphling in hero select and locks in. | no test; needs X11 Dota |
| `dota_hands_calibrate.py` | Fits screen->world homography. | no test; needs X11 Dota |
| `dota_desktop.py` | CLI to inspect/act in the Dota window through `LinuxAgent`. | no test; `args.args[0]` unchecked |
| `run_linux_tasks.py` | Runs `tasks_linux` through `suite.run_task_live`. | - |
| `voice_keys.py` | Feeds partial transcripts to `VoiceKeys` on gedit. | agent module tested |
| `live_desktop.py` | Opens gedit, types, streams changed frames to Nexus. | no test; unguarded `last_live` |
| `review_build.py` | Builds `franco_deaths_review.mp4` from cards + clips. | no test; needs ffmpeg |
| `franco_deaths_build.py` | Builds `DOTA_FRANCO_DEATHS.md` from stat rows aligned to combat-log deaths. | dead: comprehension ending `and False`; unused `hp_at` |
| `franco_replays_run.py` | Downloads, decompresses and mirxdump-parses his 10 replays. | no test; uncaught timeout aborts loop |
| `hands_replay.py` | Replays a match's `samples.jsonl` through `Hands`. | no test; `argv[1]` unchecked |
| `morph_study_candidates.py`, `morph_study_public.py`, `morph_study_run.py` | Find and parse public pro Morphling-mid replays. | no test |
| `morph_death_review.py` | Data-only death review per parsed dump. | no test; `argv[1]` unchecked |
| `dota_replay_selftest.py` | Downloads a replay and parses it with Python `manta`. | stranger: `manta` not a dependency (Go `mirxdump` replaced it); stale docstring; dead ternary |
| `dota_fetch_items.py` | Fetches OpenDota item/matchup/benchmark/match data into `src/mirx/dota/data/`. | dead: `.replace("opendota","opendota")`; no test |
| `dota_minimap_calibrate.py` | Right-clicks minimap points, fits world->minimap map. | no test |
| `dota_watcher_demo.py` | Feeds the fixture to watcher detectors, one `auto` explain per alert. | no test |
| `slim_dota_data.py` | Strips OpenDota dumps to the fields the code reads. | no test |
| `picture_spark.py` | Picture vs text mode on PICTURE_TASKS (Spark). | no test |
| `extra_build.py` | Builds `franco_deaths_extra.mp4`. | no test; hardcoded clip paths |
| `mirxdump/main.go`, `README.md`, `go.mod` | Go/manta tool dumping combat log and Morphling stats from a `.dem`. | stranger: pins go1.27.5 download URL; `replace => ../../../runs/dota/tools/manta` needs the manual clone |

## scripts/mac (37 files)

| file | what it does | findings |
| --- | --- | --- |
| `click_probe.py` | 20 hardware clicks into `click_window.py`, checks position/hold/refusals. | no test (compile-only); needs Accessibility |
| `click_window.py` | Tiny AppKit test window logging clicks/drags/keys to JSONL. | no test (compile-only) |
| `first_action_desktop_mac.py` | Local dispatcher + `--agent mac` runner, times TTFA. | no test; always exits 0 |
| `fleet_of_one.py` | Localhost dispatcher + Practice Office + browser/mac runners. | no test |
| `grid_window.py` | 12-target borderless NSWindow for `picture_probe`. | no test (compile-only) |
| `iphone_first_contact.py` | PASS/FAIL first-contact checks on the mirrored iPhone. | tested (fake flow) |
| `join_check.sh` | Checks FLEET_URL/FLEET_TOKEN, then execs `join_fleet_check.py`. | tested; dead: env-loading heredoc's env is discarded at `exec` (harmless) |
| `key_probe.py` | cmd+1/2/3 + "Weather" + Return into `click_window.py`. | no test (compile-only) |
| `live_desktop_mac.py` | Streams changed TextEdit frames to Nexus via MacAgent live mode. | BUG: dereferenced `live` after checking it may be None (fixed) |
| `mac_preflight.py` | Read-only Mac readiness report. | no test; Screen Recording FAIL not reflected in exit code |
| `phone_m06_install.py` | OCR-driven App Store install of Subway Surfers. | no test; hard-coded pixel taps; calls private `_press` |
| `phone_rung2.py` - `phone_rung6.py` | Phone rung probes: home/apps, chores, refusals, plain sentences. | no test (compile-only); stranger: hard-coded coordinates/values for one phone |
| `phone_scroll_tap_probe.py` | Practice Phone scroll+tap via picture lane. | no test; hard-coded mouse move |
| `phone_subway_keys.py` | One arrow-key tap per run on the real phone, records blob movement. | BUG (rare): `lanes_w` unbound if `read_lanes` raises after `free_run` (fixed); no test |
| `phone_subway_play.py` | Main Subway Surfers reflex loop (capture -> reader -> decide -> input). | BUG: `dec_state` rebuilt each frame dropped `bar`/`shift` (fixed); dead: many unused helpers; no test; always returns 0 |
| `phone_subway_right_probe.py` | Records right swipes with annotated frames. | BUG: `min`/`max` on empty list (fixed); no test |
| `phone_subway_roll_probe.py`, `phone_subway_roll_zoom.py` | Probe roll methods; zoomed roll sheet. | no test; minor: crop hard-codes 425/936 |
| `phone_subway_swipe_exp.py` | Swipe duration/distance/hold experiment. | BUG: `median_send_ms` hard-coded 0.0 (fixed); dead import |
| `phone_subway_swipes.py` | Measures up/down/left/right swipe response. | BUG: W/H used before assignment so `release_mouse` never ran (fixed) |
| `picture_lane_probe.py`, `picture_probe.py` | locate + hardware click probes. | no test (compile-only); use MacAgent privates |
| `picture_mode_mac.py` | Picture vs text mode on Practice Phone. | no test; needs GUI |
| `record_samples.py` | Records real AX trees into `tests/samples/mac`. | no test; uses MacAgent privates |
| `subway_best_video.py` | Renders an mp4 of a run with action/reason overlay. | BUG: event/frame clock mismatch in the full-footage branch (fixed); no test |
| `subway_death_sheets.py` | Contact sheets of frames before each death. | no test; `labels` never passed from CLI |
| `subway_decision.py` | `decide(im, t, state)` rules for Subway Surfers. | no pytest test (replay script needs runs/ frames); dead: `ACT_BOTTOM_Y`, `PLAN_FREE_RUN`, `bottom` arg, no-op opposite-lock branch; stale docstring |
| `subway_reader.py` | Pixel rules/readers (lanes, barriers, runner blob, ground). | no pytest test; dead: several helpers/constants |
| `subway_reader_test.py`, `subway_replay_test.py` | Offline checks on saved death frames. | no test; BUG: sheet fallback ignores `want`; needs runs/ frames not in git |
| `takeover_pause_probe.py` | Real dispatcher+runner takeover-pause probe. | no test (compile-only) |
| `type_probe.py`, `swipe_probe.py` | Type/swipe probes into `click_window.py`. | no test (compile-only); type_probe ignores `text_matches` in exit code |

## tests (top-level, 44 files)

| file | what it covers | findings |
| --- | --- | --- |
| `conftest.py` | Markers and platform/browser availability skips. | stranger: several pure tests import WindowsAgent unmarked (works because import-guarded) |
| `test_core.py` | Commands parse, policy, instant grammar, router/ledger, replay store, executor dry-run/replay/gate. | - |
| `test_dispatcher.py` | Dispatcher routes: token auth, register, task queue, approvals, ledger, summary, policy. | - |
| `test_deaths_from_take.py` | Pure helpers of `scripts/linux/deaths_from_take.py`. | - |
| `test_dota_recorder.py` | Recorder samples/fields, teleport slot, size budget. | - |
| `test_join_and_real_demo.py` | `join_fleet_check.py` against live dispatcher; `real_demo_rehearsal.py` with fakes. | BUG: reads `.env` unconditionally (known; README covers it); writes into repo `runs/real_demo/` |
| `test_dota_patterns.py` | Death patterns from match data, counts, validated note. | - |
| `test_mic_clock.py` | Mic-clock row/summary maths, `/api/mic_clock`, page (browser). | - |
| `test_guards.py` | Shared save-path/typing/chord guards, Windows open path rules. | - |
| `test_waits.py` | `wait until` parsing, machine waits, prompt switch. | dead: `SlowText.never` stored and never used |
| `test_platform_adapters.py` | Mac/Linux tree->elements, allow-lists, screenshot observer, prompts. | brittle: one test asserts source text, not behaviour |
| `test_planner.py` | Planner prompt, streaming, decider, multistep loop, approvals, round limit. | - |
| `test_windows_frames.py` | Real Windows: Paint drag, picture bounds, hold key, live frames. | - (windows-marked) |
| `test_practice.py` | Practice Office/Phone pages, checker token, actions, reset. | - |
| `test_voice_bar.py` | Voice strip auto-mute rules, long-speech filter, automute off. | - |
| `test_windows_guards.py` | Windows save-dialog guards, Calculator identify, chords. | - (windows-marked) |
| `test_phone_chores.py` | Phone chore tasks/checks, confirm gate, typing refusal, no picture replay. | - |
| `test_voice_local.py` | Voice command parsing, noise filter, segmenter, intent, stray counter. | - |
| `test_dota_deaths.py` | Simulated match: death windows, facts, zone names, Dire mirror. | - |
| `test_windows.py` | Real Windows Notepad/Calculator/Paint and foreign-window refusal. | - (windows-marked) |
| `test_browser.py` | Browser agent end-to-end on Practice Office. | dead: `url + "/health" if False else ...` (fixed) |
| `test_dota_watcher.py` | Watcher alerts and timers off. | - |
| `test_dota_death_review.py` | Death review validation/retry, pattern, `/deaths` page rendering. | - |
| `test_first_action.py` | Timestamps, cache-friendly prompt, caps, keepalive. | - |
| `test_dota_item_coach.py` | Item coach from fetched OpenDota data and fake router. | - |
| `test_overnight_interfaces.py` | drag/hold, iphone chords, TakeoverWatch, deadlines, locate. | - |
| `test_runner.py` | Runner against in-process dispatcher. | - |
| `test_sketch.py` | Sketch grammar, FakePaint pours, redraw/repour, stop, plan retry. | - |
| `test_draw.py` | Draw parser refusals, DrawPlanner, executor streaming, Paint guards. | - |
| `test_frames.py` | Picture-mode building blocks: grid, change gate, settle, streams. | - |
| `test_live_screen.py` | Live screen sender, frame endpoints, cockpit live picture. | stranger: browser test overwrites tracked `docs/figures/cockpit_live_390.png` |
| `test_fleet.py` | Registry/away, cockpit host, https addresses, fleet_check/demo_check, tips. | BUG: reads `.env` unconditionally (known; README covers it) |
| `test_picture_one_call.py` | One-call picture planner, locate/agree, crop, stream_json early return. | - |
| `test_deadlines.py` | Text/picture deadlines, retries, late-answer discard, timeouts. | - |
| `test_dota_live.py` | Live match over coach-page routes, team feed, Dire mirror, reviews. | leak: `_app` never calls `live.stop()` |
| `test_takeover.py` | Takeover pausing, injected-input ignore, runner pause, cockpit takeover. | - |
| `test_voice.py` | Cockpit live voice (browser): corrections, early-safe, no duplicates. | - |
| `test_picture.py` | Browser picture mode on Practice Phone; live streaming and freshness. | - |
| `test_story.py` | Story cards: sheet rules, CardPlanner, deck/kept plans, dispatcher, serialisation. | - |
| `test_eager_start.py` | Eager prepare: correction safety, matching, gate, dispatcher, debounce. | BUG: line 101 assertion ended in `or True` (fixed) |
| `test_real_apps.py` | `--real` confirmation phrase, replay-off rules, real runner with fakes. | BUG: `from tests.test_runner import` fails under plain `pytest -q` (fixed); dead: unused `server` import |
| `test_dota.py` | GSI receiver, validator, coach, review, bridge, meeting trigger, Lua stub. | - |
| `test_cockpit.py` | Browser+Windows cockpit e2e, speech box, XSS-safe approval, 5-machine fleet view. | stranger: writes tracked `docs/figures/cockpit_*.png` |
| `test_hardening.py` | Regression suite: stale refs, loops, replay revalidation, cost tables, prompt checks. | - |

## tests/linux (28 files + Lua harnesses + fixtures)

| file | what it covers | findings |
| --- | --- | --- |
| `lua_ability_harness.lua` | Offline Lua stub for the group-move hook. | - |
| `lua_bridge_harness.lua` | 19-section Lua 5.1 harness for the bridge, desires, modes. | stranger: requires Lua 5.1; dead: duplicate line, dead loop |
| `lua_hero_selection_harness.lua` | Stubs Valve bot API to verify `hero_selection.lua`. | - |
| `fixtures/dota/morphling_mid.json` | Scripted 15-min Morphling match fixture. | - |
| `test_dota_bars.py` | Creep health bar read + `pick_target`. | - |
| `test_dota_bridge_e2e.py` | Offline bridge E2E on `dota_sim_e2e`. | BUG: line 97 vacuous `or True` (fixed) |
| `test_dota_captain.py` | `/captain` parser, override logging, clamp, Playwright textbox. | stranger: browser test needs uvicorn |
| `test_dota_clips.py` | `match_record`/`dota_clips` parsing, captions, VTT, clip build. | BUG: touched real `runs/dota/unit-match` (fixed); skips without GStreamer |
| `test_dota_coach_page.py` | Coach page service: status, tips, HTML, auth, sparse posts, poster. | BUG: "poster failures are harmless" check was vacuous (fixed) |
| `test_dota_first_contact.py` | `evaluate`/`live_checks`/`format_report`. | - |
| `test_dota_hands.py` | Pure `hands` decisions. | - |
| `test_dota_install.py` | `dota_install` check/apply/undo on a fake tree. | - |
| `test_dota_item_coach_afford.py` | Item-coach validator affordability rules. | - |
| `test_dota_lua.py` | Runs the three Lua harnesses. | BUG: preferred lua5.4 before lua5.1 (fixed) |
| `test_dota_memory.py` | `GameMemory`: both shapes, events on disk, validator, review join. | BUG: `"Refresher" in bad` list membership (fixed) |
| `test_dota_modes.py` | Optional mode Lua files, loopback-only, installer ships off. | BUG: ignored `MIRX_LUA` (fixed) |
| `test_dota_pixels.py` | Shop/console pixel checks and buy key sequences. | - |
| `test_dota_real_match.py` | Fixes from real match 2. | BUG: LiveMatch threads never stopped (fixed) |
| `test_dota_rescue_blackbox.py` | BlackBox chain, rescue parse, camera lock, minimap, watchdog. | flaky: real sleeps decide burst finish (reported, not fixed) |
| `test_dota_screen_map.py` | Homography fit/invert, world->screen/minimap. | - |
| `test_dota_start.py` | `dota_start` locate/check/banner, GSI template, Lua loopback. | - |
| `test_dota_strategist_prompt.py` | Strategist prompt, previous intent, hung-call timeout. | - |
| `test_dota_team_feed.py` | Lua team feed contract, token, row cleaning, status, GET `/team`. | BUG: `or` let drifted rows pass (fixed) |
| `test_dota_watcher_p6.py` | Watcher explain payload has no coordinates. | - |
| `test_linux_desktop.py` | Real Spark desktop (linux-marked). | stranger: needs AT-SPI + gedit; leaves a fixture file behind |
| `test_linux_dota_target.py` | `linux_dota` flag, never starts Dota, window picking, guards. | dead: `FakeTarget.click` ignores `button` |
| `test_linux_live.py` | XWD decode, ownership, fail-closed capture, LiveStream wiring. | dead: unused `png` variable |
| `test_linux_offline.py` | Recorded AT-SPI trees, allow-list, chords, dialog guard, calc typing. | dead: `dialog_agent` lacks the `skipif` peers have |
| `test_voice_keys.py` | Voice-to-keys word lists, Dota refusal, unsafe keys, partials. | - |

## tests/mac (15 files) and tests/conformance (1 file)

| file | what it covers | findings |
| --- | --- | --- |
| `tests/mac/fake_ax.py` | Fake AX backend: TextEdit/Calculator models, recording, tiny PNG. | - |
| `tests/mac/test_mac_conformance_offline.py` | 8 CONTRACT §6 scenarios against `MacAgent` with the fake backend. | - |
| `tests/mac/test_mac_hardware_click.py` | `hardware_click_refusal` table; click_at goes through `hardware_click`. | - |
| `tests/mac/test_mac_takeover.py` | `MacTakeoverWatch` tag/time; `run_task` pauses with `paused_by_user`. | - |
| `tests/mac/test_mac_backend_real.py` | Real PyObjC backend on macOS. | stranger: leaves `runs/backend_real_probe.jsonl` behind |
| `tests/mac/test_mac_desktop.py` | Real TextEdit/Calculator on macOS (skipped without Accessibility). | - |
| `tests/mac/test_mac_picture.py` | Picture/live mode offline; one-call locate. | - |
| `tests/mac/test_mac_offline.py` | Offline MacAgent: allow-list, ownership, guards, save sheet, capture. | BUG: line 449 tautology (fixed); weak: mac-tasks test silently passes off macOS |
| `tests/mac/test_mac_phone_typing.py` | `--allow-phone-typing` off by default; refusals; sensitive-screen check. | dead: tests `mac_iphone.confirm_phone_typing`, production calls the runner's copy |
| `tests/mac/test_human_takeover.py` | Backend human detection and wait-for-quiet. | flaky: wall-clock `elapsed >= 0.9` |
| `tests/mac/test_mac_blackbox.py` | Hash chain, tamper detection, ledger feed, picture saved, phone click line. | - |
| `tests/mac/test_mac_iphone.py` | iPhone Mirroring offline: phrase gate, ownership, forbidden apps, OCR. | BUG: line 257 `== {} or isinstance(..., dict)` tautology (fixed) |
| `tests/mac/test_mac_phone_keys.py` | press home/switcher/cmd+3, open app, swipe, OCR-first, Spotlight fallback. | - |
| `tests/mac/test_mac_phone_move.py` | scroll/drag/press back refusals and hardware paths. | - |
| `tests/mac/test_mac_saturday_kit.py` | First-contact script, join_check wrapper, blackbox_view, probe scripts compile. | stranger: hardcoded list of 22 script names; runs only on macOS |
| `tests/conformance/test_conformance.py` | The 8 CONTRACT §6 scenarios for Windows/Mac/Linux by platform. | BUG: `ref()` substring match can pick the wrong calculator button (fixed); flaky: fixed sleeps; stranger: `RUNS.mkdir` at import |

## Not fixed, worth knowing

- Tests that write into the repository tree (`docs/figures/cockpit_*.png`, `runs/real_demo/`, `runs/backend_real_probe.jsonl`) still do; a plain test run can dirty the working tree.
- Two tests still read `.env` unconditionally (`test_fleet.py`, `test_join_and_real_demo.py`); the README's `copy .env.example .env` line covers a fresh clone.
- `scripts/run_overnight.ps1` and `night.ps1`/`night.sh` have stale defaults/hour checks; `demo.ps1` throws a raw error if `.env` is missing.
- Many one-off probe scripts (scripts/mac phone probes, scripts/linux study scripts) are compile-only or need real hardware; they are kept for the record.
- `faster-whisper` is not installed by the README extras; the voice strip's local transcription needs `pip install -e ".[voice]"`.
