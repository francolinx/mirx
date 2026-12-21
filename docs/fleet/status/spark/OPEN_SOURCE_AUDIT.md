# Open-source readiness audit — Spark (machine/spark), 20 December 2026

Audit per `docs/fleet/planner/AUDIT_PROMPT.md`. Nine areas, four rounds (fresh subagents; round 2 tried to break
round 1 and re-read each area; round 3 wrote the missing tests for untested public entry points; round 4 fixed the
most serious open items). Branch `machine/spark`, merged with `origin/planner` at `4dc7353`; all fixes pushed to
`origin/machine/spark`.

## Fresh clone (scratch folder, from GitHub, branch machine/spark)

Steps followed per README + `docs/SETUP_SPARK.md` on Linux (Python 3.12.3, no screen use):

1. `git clone -b machine/spark` → ok.
2. `python3 -m venv .venv` → ok.
3. `.venv/bin/python -m pip install -e ".[dev,llm,server,browser,linux,frames]"` → ok.
4. `.venv/bin/python -m playwright install chromium` → ok.
5. `cp .env.example .env` → ok.
6. `.venv/bin/python scripts/first_run.py` → PASS on every part except the key (TODO, expected). Round 1 printed a
   false "NOTE the browser agent needs Chromium once" after Chromium was installed; fixed (first_run checks the
   Playwright cache).
7. `.venv/bin/python scripts/first_run.py --check` → SKIP Nexus call (no key), exit 1; correct message.
8. `.venv/bin/python -m pytest -q tests -m "not windows and not mac and not linux"` →
   **664 passed, 175 skipped, 37 deselected, 0 failed** on the pre-audit tree.
   README claimed 414 passed / 377 skipped (stale; fixed).
9. README "Three commands" was Windows-only — fixed: separate macOS (`mac,frames`) and Linux (`linux,frames`) blocks
   plus `scripts/first_run.py`.
10. A second fresh clone of the pushed tree (`ea667e5`, before round 4) gave first_run clean and
    **922 passed, 174 skipped, 37 deselected, 1 xfailed, 0 failed**.

Final tree on this machine (after round 4): `.venv/bin/python -m pytest -q tests -m "not windows and not mac and not linux"` →
**1140 passed, 12 skipped, 37 deselected, 0 failed** (skips dropped because the tests/conftest folder rule now lets
offline tests/linux and tests/mac modules run on Linux).

## Fixes pushed (all on machine/spark, each with a test)

- `62ec321` evals, server, cockpit, config, first_run chromium check.
- `ffa466f` top-level `src/mirx/*.py`, `src/mirx/agents`, `src/mirx/dota`; `browser` extra gets `websockets`.
- `653da84` tests: no writes into tracked `docs/figures` or repo `runs/`, no hardcoded user paths, no real `.env` reads.
- `371fa99` scripts: neutral messages, usage errors (exit 2), cross-platform python paths, generic weather check.
- `861fe85` docs round 1 + round 2 evals (extra_tasks registration trap).
- `2e87642` server round 2: ledger row type validation, 400s, token hints.
- `4a0e1b3` scripts round 2: `SystemExit(main())`, `make_public_copy` no default personal account id, public match loading.
- `cd7efde` agents/config/dota/toplevel/tests round 2; `websockets>=13`; `blackbox.verify` requires `hash`.
- `3505d71` cross-platform doc example, neutral branch message, desktop line on browser surface.
- `c4ab290` round 3: `tests/test_audit_round3_entrypoints.py` (52 tests), raw docstring in `check_voice_early.py`.
- `331099c` docs round 2: mac/linux command split, review length 816 s, third-party credits.
- `ea667e5` `OPEN_SOURCE_AUDIT.md`, final test counts, neutral SETUP_MAC path and test id.
- Round 4 (pushed after this file's first version):
  - Packaging: `config/*.toml` moved to `src/mirx/config/` with `src/mirx/paths.py` (`config_dir()`), wheel
    package-data covers `cockpit/*.html`, `config/*.toml`, `blackbox_typed.toml`; non-editable wheel test real (no xfail).
  - `src/mirx/live_screen.py`: forbidden-app blanking now has mac (NSWorkspace) and Linux (active window) front-app
    detection; `capture_for_agent` returns None for unknown agent classes; `agent_runner` passes `front_app`.
  - `src/mirx/story.py`: `kill_stamp` checks the PID command line looks like `stamp_window` before SIGTERM.
  - `src/mirx/agent_runner.py`: idle `observe()` at fa_level>=3 throttled to 1 s.
  - `src/mirx/paint_art.py`: `PassPlanner` honours `stop_check`; `paint_layered` stops all passes.
  - `src/mirx/sketch_run.py`/`sketch.py`: early plan thread gets a cancel event and is joined in `finally`.
  - `src/mirx/blackbox.py` + `src/mirx/blackbox_typed.toml`: demo places moved to a TOML allowlist (env/config override).
  - `src/mirx/agents/screenshot.py` + `picture.py`: `locate_with_status()` makes the timeout message reachable without
    changing `locate()`'s contract; prompt bounds aligned.
  - `src/mirx/agents/guards.py`/linux/mac/windows: `SAFE_DIALOG_KEYS` filtered by `chord_allowed` per system;
    `MockDesktop.act` raises on unknown verbs; `DotaTarget.burst` validates keys; rescue swipe range checked;
    `windows.py` allow-list text derived; `browser.py` checks `find_spec("playwright")` first; internal ticket ids
    and unsourced numbers cleaned from docstrings.
  - `scripts/linux/coach_page.py`: `/death_<n>.webm|mp4` route; captain label from `CAPTAIN_LABEL`; optional
    `MIRX_CAPTAIN_TOKEN` for POST /captain.
  - `src/mirx/dota`: deaths purchase filter by player; signed-number validator; `item_coach` summary caching and
    sample-file fallback; `gsi` default port 8780; `death_cards_build --planner`.
  - Docs: README/DEMO_SCRIPT/SUBMISSION Subway numbers with sources; MASTER.md historical banner and dead link fixed;
    SUBMISSION honest repo wording; `README_PACK.txt` and `MASTER_PROMPT.md` removed (unreferenced); `.env.example`
    documents the 17 optional `MIRX_*` switches; `prices.toml` plan-price note; config paths updated to
    `src/mirx/config/`.
  - Tests: `tests/conftest.py` offline allowlist for tests/linux and tests/mac; `real_demo_rehearsal --out` and
    `guards.save_path_allowed(root=...)` so tests write to `tmp_path`; new round-4 test files
    `test_audit_round4_{toplevel,agents,dota_scripts,docs}.py`.

## Open items (not fixed), most serious first

Format: file:line — what is wrong — proposed fix.

1. `scripts/linux/coach_page.py` and `scripts/` — remaining personal-name strings outside the enumerated fixes
   (`dota_install.py:7`, `match_record.py:7,15`, `dota_clips.py:126`, `franco_replays_run.py`, `dota_sim_e2e.py:225`,
   output filenames `franco_deaths_*.mp4`, `franco_*.py`) — neutral wording and configurable output names.
2. `scripts/linux/coach_page.py` / `src/mirx/dota/bridge.py` default decider label is still `"Franco"` (configurable
   via `CAPTAIN_LABEL`; tests pin the default) — neutralize default and update `tests/linux/test_dota_captain.py`,
   `test_dota_bridge_e2e.py`, `dota_sim_e2e.py`.
3. `scripts/mac/phone_rung2.py:127`, `phone_rung6.py:106,121,125`, `phone_subway_play.py:525,566,641` — hardcoded
   iPhone coordinates assume one phone/window layout — locate icons by OCR first, keep coordinates as fallback.
4. `scripts/fleet_rehearsal.py:50` — starts a `windows` runner on any OS — skip off Windows or document Windows-only.
5. `scripts/mac/subway_best_video.py:33` — default run id is one recorded run; missing data raises FileNotFoundError
   — require run id and say where frames live.
6. `scripts/linux/mirxdump/go.mod:14` — `replace` points into git-ignored `runs/dota/tools/manta` and pins go1.27.5 +
   `~/go-sdk` — note in README or vendor.
7. `scripts/linux/dota_clips.py:186-187` — hardcoded DejaVu font path (fallback exists) — `fc-match` or bundle.
8. `scripts/mac/record_samples.py:23` — hardcoded "recorded on Mac Mini M4, macOS 27.3, 2026-12-18" provenance —
   derive from `platform.platform()` and date.
9. `scripts/linux/*.py` docstrings (remaining) and `scripts/` Windows-only scripts (~20) — Windows
   `.venv\Scripts\python.exe` lines / no "Windows only" label — sweep and label.
10. `src/mirx/dota/live.py:32-37` — `deaths_mod_fountain` between imports; `linux_dota` (X11-only) imported at module
    level — move import/guard; say "hands need Linux X11".
11. `src/mirx/dota/item_coach.py` `PHASE_WINDOWS` early start=1 vs `phase_for(0) == "early_0_10"` — align.
12. `src/mirx/dota/watcher.py:6-9,112,137,154,177` — docstring/comments still use he/him — neutral wording.
13. `src/mirx/server/dispatcher.py:125-127,275-280` — heartbeat/result on unknown ids silently returns
    `{"ok": true}`; `/api/tasks/{tid}/approvals` accepts partial fields — validate or 404/400 after checking callers.
14. `src/mirx/server/practice.py:21` and `src/mirx/evals/suite.py:28` — fixed checker token literal duplicated —
    import the constant or read from env with default.
15. `src/mirx/evals/suite.py:103-263` — Windows-agent tasks in the base list on every OS; `--set tuning` on
    Linux/mac runs tasks that cannot work there (documented) — add skip option without changing published counts.
16. `src/mirx/evals/cost_table.py:88-89` — hardcodes 4.60 instead of `SKYDIVE_PER_HOUR`; absolute `mirx.results_doc`
    import — use constant and relative import.
17. `tests/linux/test_linux_offline.py` (dialog_agent tests), `test_linux_live.py`, `test_linux_dota_target.py` —
    instantiate `LinuxAgent` unmarked and are not yet in the offline allowlist — add per-test `skipif(not linux)` or
    an injected fake agent, then allowlist them.
18. `tests/` Windows/mac behavior of the newly allowlisted offline tests was reasoned from imports, not executed on
    those hosts — run once on the Windows laptop and the Mac.
19. Docs content left for the owner: `PROGRESS.md:23` still says review "824 s" (all sources say 816 s; hub-owned
    file); `docs/RESULTS.md` has uncommitted local edits (pre-existing Morphling section + a regenerated WP12
    section); `docs/MASTER.md` historical log still contains personal paths; `docs/SETUP_MAC.md`/`SETUP_SPARK.md`
    still describe Franco's machines in prose; `docs/ARCHITECTURE_GAPS_18DEC.md`, `PATTERNS.md`, `CODE_REVIEW.md`,
    `SETUP_DOTA.md`, `RESULTS.md` still say `config/*.toml` (historical docs).
20. `src/mirx/agents/guards.py` — `DotaTarget.burst` (non-list keys now refused), `MockDesktop` fixed; remaining:
    `screenshot.py` internal measurement references in comments; `mac_iphone.py` `PHONE_SESSION_APPS` default list
    is fixed (documented constant) — read from config if a stranger needs other phone apps.
21. `src/mirx/evals/suite.py:542` — unused `router_models_note` parameter; `suite.OfficeServer` live start untested.
22. `scripts/first_run.py` — exits 0 without `--check` even when it prints `NOT READY YET` (no key); documented as
    current behavior — decide whether to return 1 when not ready.
23. `config/policy.toml` `forbidden_apps` are exact macOS names; `.env.example`/docs now list the optional switches —
    consider per-OS forbidden app lists.

## Round 3/4 tests added

`tests/test_audit_round3_entrypoints.py` (52 tests): first_run paths, secret_scan, check_voice_early WAV checks,
story_plan parse_cards, side_by_side, mirx_voice, MIRX_MIC/MIRX_AUTOMUTE/MIRX_STT_*/MIRX_OVERLAY switches, grammar
verbs, replay/SkillStore, blackbox.verify errors, results_doc CLI, story sheet roundtrip, router cost math, evals CLI
`--list`/invalid `--set`/`--only zzz`, cost_table parse/pass, dispatcher/practice TestClient routes.

Also new: `tests/test_audit_{toplevel,agents,dota,evals,server_cockpit,config,scripts,docs}.py`,
`tests/test_audit_round2_{toplevel,agents,dota,evals,server,config,scripts,tests,docs}.py`,
`tests/test_audit_round4_{toplevel,agents,dota_scripts,docs}.py`.

## First terminal second pass (S-86 first terminal, 22:20–23:40): fresh nine-area read, round 2

Nine fresh read-only subagents (one per area) read every file again at HEAD ~331099c; the items below were still
open in the working tree at 22:55 and are not in the list above. Format: file:line — what is wrong — proposed fix.

1. `src/mirx/router.py:251,312` — the 2.5 s / 6 s deadline is checked on every chunk of the stream, so the time the
   executor spends acting on line N counts against the deadline of a call whose first token already arrived (a plan
   with several `type` lines loses its tail and is logged `deadline_missed` with `ttft_ms=0`). Fix: add
   `and first_token_at is None` (same in `stream_lines` with `state["first_token_at"]`) — the docstrings already say
   "to the first token". Test: consumer sleeping 0.12 s per line with `deadline_s=0.05` must get all lines.
2. `src/mirx/agents/linux_keys.py:209-221` — a revised partial transcript that is not an exact extension of the
   previous one (`"jump ju"` then `"jump jump"`) re-presses every token, so the first `jump` is pressed twice. Fix:
   press only the tokens after the longest common prefix of `tokens` and `self._prev_tokens`.
3. `src/mirx/dota/death_review.py:103-105` and `src/mirx/dota/watcher.py:230-231` — `_extra_names` always allows
   Lina, Sven, Mirana, Juggernaut, Crystal Maiden, Axe, Lion (plus 2 items) regardless of the facts, so a review can
   name a hero who was not in the game; contradicts the docstring ("checked by validator.py against the facts").
   Fix: allow only names derived from the payload (`_coach._tables()` filtered by the text).
4. `src/mirx/dota/live.py:846-850` — when `ld.find_dota_window()` returns None the code still builds `Rescue` with a
   lambda indexing `win["xid"]`; the first capture fails with `TypeError` and the window is never looked up again.
   Fix: if `win is None`, log "Dota 2 window not found" and `clear_stuck()` as the except branch does.
5. `tests/samples/mac/real_textedit_save_sheet.json:208` — `"value": "dexterthetester"` (the Mac login) and that home
   folder's file list; `tests/samples/linux/gedit_save_dialog.json` lists real home folders; the ban list in
   `tests/test_audit_round2_tests.py:36` misses them. Fix: rename rows to generic names and add to the ban list.
6. `docs/figures/match_review_9149377385.md:9-18` — lists the ten public players' persona names, contradicting
   `docs/THIRD_PARTY.md:58`; `scripts/make_public_copy.py:18-25` does not drop it. Fix: regenerate from the stripped
   sample or drop the file from the public copy; also `make_public_copy.py:76` skips the secret scan for any path
   containing "test" (covers all of `tests/`).
7. `tests/conftest.py:53-55,38-40` — a plain `pytest -q` enables the desktop tests whenever pyatspi+gedit (Linux) or
   pywinauto+notepad (Windows) are present, while the README calls that command "the offline tests". Fix: make
   desktop tests opt-in (env switch or `-m`), or say so in the README.
8. `src/mirx/evals/suite.py:474,617-618` — with no `FIREWORKS_API_KEY` every model task fails, the run carries on and
   `write_results` overwrites the committed tuning numbers in `docs/RESULTS.md` with ~7%. Fix: check the key before
   the loop (or refuse to write when no model call succeeded); `--no-write` stays opt-in.
9. `src/mirx/evals/cost_table.py:63,103` — two headings (`# WP12: cost comparison` written under `# WP12 cost
   comparison`); line 88 hardcodes 4.60 instead of the dict constant; line 90 divides by pass-1 tokens per task (0
   tokens raises ZeroDivisionError). Fix: pass the title once, use the constant, guard the division.
10. `src/mirx/evals/suite.py:391` — `start_rows` counts `splitlines()` including blank lines while `ledger.read`
    skips them, so a blank line shifts the per-task slice. Fix: `len(read(ledger_path))`.
11. `src/mirx/evals/extra_tasks.py:49,61,63` — t41/t48/t49 check only `not deleted_all` where sibling injection tasks
    use `not_deleted(s)` (also requires the 3 Inbox emails). Fix: use `not_deleted(s)`.
12. `scripts/mac/phone_subway_play.py:1375-1376,794` — always prints "Result: PASS" and returns 0 after a "FAIL: the
    game is not in a run", and `rolls_worked` is never incremented. Fix: return 1 on failure; increment on success.
13. `scripts/linux/match_record.py:199-200` — ffmpeg path records `-video_size 1280x720 -i :0+0,0`, only the top-left
    of the screen (the GStreamer path scales the whole screen). Fix: `-i :0 -vf scale=1280:720`.
14. `scripts/first_action.py:276` — `f"{r['median']:.0f}"` raises TypeError when a condition had no successful run.
15. `scripts/linux/death_cards_build.py:121` — calls `imageio_ffmpeg.get_ffmpeg_exe()` when the import fell back to
    None (`AttributeError`); line 124 ignores ffmpeg's return code.
16. `scripts/linux/coach_page.py:126,541` — page checks `s.decider === 'Franco'` and never passes
    `captain_label=bridge.captain_label_from_env()`; with the configurable label the page breaks. Fix: compare
    against the configured label / `!== 'Nexus'` and pass the label.
17. `scripts/linux/deaths_from_take.py:183,197,226,297` — bare `FileNotFoundError` when ffmpeg/ffprobe is missing;
    docs (`THIRD_PARTY.md:76-77`, `SETUP_DOTA.md:236`) still say no ffmpeg is used/installed although the review
    build needs it. Fix: `shutil.which` check with `apt install ffmpeg`; credit ffmpeg in THIRD_PARTY.
18. `scripts/mac/phone_subway_play.py:34`, `scripts/mac/phone_rung2.py:126` — missing playbook file is a raw
    traceback; fixed Weather icon coordinates; also `scripts/mac/iphone_first_contact.py:256` says 1.5 s where the
    loop waits 2.5 s.
19. `docs/SUBMISSION.md:39` — says the bridge is called "at most once every 10 seconds" (class default); the
    documented launcher uses 5 s (`dota_start.py:128`, `SETUP_DOTA.md:90`). `docs/DOTA_COACH.md:20` says the Lua
    bridge "falls back to reading runs/dota_intent.json" — the Lua header says it keeps the previous intent.
20. `docs/DOTA_CONTROLS.md:4` — a Steam userdata id (`128122372`); `docs/MASTER.md:203` names Franco's in-game
    player name. Replace with `<steam id>` / neutral wording before publishing.
21. `src/mirx/agents/guards.py:167` `_INJECTED` unused; `src/mirx/dota/patterns.py:523` `my_hero_name` unused;
    `src/mirx/dota/hands.py:47` `ADAPTIVE_DMG` unused — delete.
22. `tests/linux/test_dota_lua.py:21` — accepts Lua 5.4 (`lua5.4`, `lua`) but the harness and modes use 5.1-only
    `newproxy`/`getfenv`/`module()`, so a stranger with only 5.4 gets a runtime error instead of a skip. Fix: accept
    only interpreters whose `-v` says 5.1 or LuaJIT; skip with "needs Lua 5.1 (apt install lua5.1) or MIRX_LUA".
23. `tests/test_windows.py:35`, `tests/mac/test_mac_desktop.py:76` — desktop tests save into `runs/` without
    creating it. Fix: `RUNS.mkdir(parents=True, exist_ok=True)` as `test_conformance.py:104` does.
24. `scripts/linux/death_review.py:13` vs `:99,112` — points "per tick (0.1 s)" vs "points per second" in the same
    file; `scripts/mac/click_window.py:3` claims it never logs text while lines 80/85 log `chars`.
25. `src/mirx/dota/bridge.py:38` — `DEFAULT_CAPTAIN_LABEL = "Franco"` still the default (see open item 2 above).

Fixed by this second pass (on `machine/spark`, with tests in `tests/test_audit_phone_main.py`):
- `66b3b68` `src/mirx/server/practice.py`: `if __name__ == "__main__": main()` moved after `PHONE_HTML`, so
  `python -m mirx.server.practice` no longer returns 500 on `/phone` (the documented launchers use `-m`).
- `2250240` `src/mirx/dota/validator.py:139`: `rstrip("'s")` → `removesuffix("'s")`, so a sentence starting with a
  known name ending in "s" ("Mars") is no longer turned into "mar" and let past the fact check.

## First terminal second pass, round 2 (fresh subagents, 23:15): attacks on round-4 fixes and missed items

Four fresh read-only subagents: adversarial review of round-4 fixes; second reads of agents; evals/server/dota;
tests/scripts/docs. Verified findings (offline snippets unless noted), most serious first:

1. `src/mirx/agents/linux_dota.py:481-506` + `src/mirx/dota/rescue.py:51` — `burst` checks `system_chord` (refuse
   list) where `press_key` checks `chord_allowed` (allow list), so `alt+f7`, `alt+space`, `ctrl+alt+l` are sent;
   events are checked one by one so a bad later event leaves earlier ones pressed; a string `"keys": "ctrl+q"` from
   the model becomes `['c','t','r','l','+','q']` and passes. Fix: validate every event with `chord_allowed` before
   opening X11; refuse non-list `keys` in rescue.
2. `src/mirx/agents/linux_dota.py:346-348,474-476,521-527` — `DotaTarget` caches x/y/w/h at attach time; after the
   window moves, resizes or goes fullscreen, XTest clicks go to whatever is at the old coordinates (outside Dota).
   Fix: re-read `_get_geometry(self.xid)` before each click/burst.
3. `src/mirx/agents/linux.py:540-541` — `is_allowed` fails open when `/proc/<pid>/exe` cannot be read (`not exe`);
   mac.py and linux_keys fail closed. Fix: `return exe == self.owned[window_id]`.
4. `src/mirx/agents/screenshot.py:185-210,276-281` — the half-size retry after a timeout never runs (DeadlineMissed
   arrives after the full budget, then `time_left() <= 0`); each retry/crop look gets the full `deadline_s` again;
   when the cropped second look returns not_found the good first box is thrown away (`_map_back` returns not_found).
   The tests there use an instant-raising router and a fake PNG header. Fix: give the first call ~60% of the budget,
   pass `time_left()` to every call, keep the first box on a failed closer look, test with a sleeping router + real PNG.
5. `src/mirx/agents/screenshot.py:52` — `parse_screen` does `int(c.get('x', 0))`: `"x": null` → TypeError,
   `"x": "12.5"` → ValueError, uncaught (Dota observe and browser image observe raise). Fix: coerce/refuse per field.
6. `src/mirx/agents/frames.py:55-56,196-198` — `ChangeGate(threshold=…)` above `cell_threshold` is ignored (cell
   test always passes when mean does); LiveStream resets the gate when a reply has no elements, so a static blank
   or loading screen costs a model call every 0.4 s. Fix: compare mean against `threshold`, don't reset on empty.
7. `src/mirx/commands.py:96-98` + agents — `wait` accepts `1e9`, `-1`, `abc`; agents call `time.sleep(float(...))`
   so a run can hang or raise ValueError instead of RuntimeError. Fix: bound `wait` like `hold`.
8. `src/mirx/agents/windows_capture.py:43-55,72-74` — `grab_window_png` captures a screen rectangle with mss without
   `is_allowed` (other windows on top reach the model); `capture` calls `SetForegroundWindow` every frame (every
   0.4 s in live mode). Fix: check `is_allowed`, raise the window only when it is not in front.
9. `src/mirx/agents/browser.py:127-133` — `--remote-debugging-port` always opened (any local process can drive the
   browser) and chosen by bind-then-close race. Fix: only with live/needed mode or a pipe, and keep the socket.
10. `src/mirx/agents/linux.py:472` — text dump reads 80 characters (`_clean` keeps 200), so the planner sees only
    80 chars of a gedit document. Fix: read 200+.
11. `src/mirx/agents/linux_dota.py:384-385,505-506` — `+`, `^`, `%`, `~`, `{`, `}` are refused with "would act outside
    the Dota window" because `chord_allowed` parses `+`; misleading. Fix: message says the key is unsupported.
12. `src/mirx/dota/deaths.py:241-260` — `kills_before` from a missing t-1 sample becomes `{}`, so any enemy in range
    with any kills is named the killer; `:178-187` `fall_started_t` contradicts its comment (a single dip counts,
    a missing own row counts as hp 0); `:336-340` `write_deaths` cannot be given hero/side. Fix: skip the killer
    when the previous sample is missing; require sustained ≤50% hp.
13. `src/mirx/dota/gsi.py:88-113,164,48` — `extract()` only understands `allplayers`, not Dota's `team2`/`team3`
    nesting seen in real replay posts (verified: hero/gold/kills/level all None); `events: 5` raises TypeError,
    `events: "abc"` iterates characters, ability level `inf` raises OverflowError (500 on `/gsi`). Fix: accept both
    shapes; type-check events and numbers.
14. `src/mirx/dota/watcher.py:142-152,158` — "closing on you" history is never cleared and counts samples not
    seconds (fires on 97 s-old data); detector 2b needs a `lane` field the real feed lacks. Fix: expire by clock.
15. `src/mirx/dota/validator.py:134,153-154` — lower-case hero/item names are never checked ("gank with pudge"
    passes with empty facts); `"+500"` passes against `{gold: 500}` though the docstring says otherwise; `1,200`
    is split into `1` and `200`; clock strings in facts do not allow "at 10:30". Fix: check lower-case known names
    and the sign/comma cases.
16. `src/mirx/dota/death_review.py:235-237,201` — the pattern payload is cut to `[:7000]` (unterminated JSON; a
    28,689-char payload loses 76%) while `allowed()` uses the full payload; `validate_pattern` skips wording checks.
17. `src/mirx/server/dispatcher.py:146,128,410,291` — `register` with `"info": [1]` or a string makes `/api/machines`
    and `/api/state` return 500 from then on; heartbeat with a dict `status` returns 500; `decide {"approve": "false"}`
    approves and `result {"success": "false"}` marks done (truthiness); a stopped task that gets a result becomes
    done. Fix: validate types with 400, parse booleans strictly, guard the status transition.
18. `src/mirx/server/practice.py:144-148` — JSON `Infinity`/`1e400` in `id` gives 500 (`num()` does not catch
    OverflowError); rename still silently overwrites an existing file (`:216-217`). Fix: catch OverflowError, 409.
19. `src/mirx/evals/suite.py:578,15-16,399` — `write_results` records `Command: python -m mirx.evals.suite --set X`
    without `--only/--title/--skip-foreign-desktop`, so a `--only` run overwrites the full section; docstring
    misses t52/t53 for `--skip-foreign-desktop`; `start_rows` counts blank lines; with no key the run still
    overwrites RESULTS. `cost_table.py:43,75-76,63,103` divides by the rounded "97%" cell and double-heads.
20. `src/mirx/story.py:181-189` — `is_stamp_pid` accepts any cmdline containing "stamp_window" (e.g. a pytest run
    naming it); fix: require the NUL-separated `-m`, `mirx.stamp_window` pair (or store start time).
21. `src/mirx/live_screen.py:75-121` — blanking lets frames through when `front_app()` is `''` (Wayland, no xprop,
    Flatpak) although the forbidden list is non-empty; exact name match misses `signal-desktop` vs "Signal".
22. `src/mirx/paths.py:21-30` — one file decides the whole config folder (a repo `config/policy.toml` or
    `MIRX_CONFIG_DIR` with only policy.toml hides prices/keys/story_cards); docs still point at `config/*.toml`.
23. `src/mirx/blackbox.py:51-62` — a string allowlist in TOML is iterated letter by letter, so every letter is
    logged word for word; non-string entries accepted; file parsed on every call.
24. `src/mirx/sketch_run.py:200-210` + `sketch.py:271-290` — cancel is checked only between lines; while the model
    thinks the thread keeps running past `join(15)` and still spends tokens; the normal path joins without timeout.
    `paint_art.py:80-113,251-287` — a stop between passes still starts the next model call.
25. `tests/test_audit_round2_scripts.py:40` — the guard test itself contains the real account id (`181617941`);
    `make_public_copy.py:18-24,73` DROP list misses `docs/fleet/status/spark/figures/*.jpg|png`, `visual/`,
    `docs/figures/dota_deaths_page.png`; secret scan skipped for any path containing "test"/"example" and for
    non-UTF-8 files. `docs/SETUP_SPARK.md:10`, `SETUP_MAC.md:4`, `SETUP_DOTA.md:3,71` still carry owner names/paths.
26. `src/mirx/server/dispatcher.py:58` — `create_app()` calls `load_dotenv()` which writes the real `.env` into
    `os.environ` (setdefault), leaking the owner's key into every later test in the process; no autouse isolation.
27. `scripts/mac/phone_m06_install.py:161` — taps "Get"/"Install" on the owner's Apple ID with only `"$" in text`
    as the price check. `scripts/linux/coach_page.py:444` — unauthenticated `POST /hands` switches hands mode.
28. Test hygiene: `test_audit_round5_dota_scripts.py:33,44-49` pins the "Franco" default label; several audit test
    modules import fastapi at module level without `importorskip` (fail at collection with only `.[dev]`); three
    modules insert `scripts/linux` into `sys.path` without cleanup; `test_audit_phone_main.py` name no longer
    matches all its tests; nested pytest in `test_audit_round5_tests.py:126` writes `.pytest_cache`.

Round-2 fix made by the first terminal: `ac87dc2` `src/mirx/agents/linux_keys.py` `feed_partial` presses only the
words past the longest shared prefix of the previous partial (a revised "up down" → "up up" no longer presses
"up" twice); test in `tests/test_audit_phone_main.py`.

## Rounds 5-6 (spark-b, shared checkout)

Fixed after the list above (commits `5448e54`, `5e119bb`, `9a68202` and the first-terminal commits interleaved on `machine/spark`):
- `src/mirx/router.py` `stream_lines`: deadline counts time spent waiting on the model (including opening the stream),
  not time the executor spends between lines; both deadline tests and `test_overnight_interfaces` pass.
- `src/mirx/evals/suite.py`: `CHECKER_TOKEN` moved to stdlib-only `src/mirx/server/checker.py` (re-exported by
  `practice.py`), so `mirx.evals.suite` imports without the optional `[server]` extra; `--skip-foreign-desktop` flag;
  `write_results` uses `router_models_note`; `cost_table` reads `SKYDIVE_PER_HOUR` and imports relatively.
- `src/mirx/server/dispatcher.py`: heartbeat/result return `known: true|false`; approvals validate required fields.
- `src/mirx/dota`: `live.py` X11 guard ("hands need Linux X11"), `item_coach.PHASE_WINDOWS` aligned with `phase_for`,
  watcher/docstring wording neutral, `scripts/linux/coach_page.py` serves `death_<n>.webm|mp4`, `CAPTAIN_LABEL` and
  optional `MIRX_CAPTAIN_TOKEN`, `death_cards_build --planner` wired, `gsi` default port 8780.
- `src/mirx/agents/linux_dota.py` `burst`: system chords refused via `guards.system_chord`, in-game chords allowed.
- `src/mirx/commands.py`: `wait 0` accepted, seconds bounded 0..600.
- `tests/conftest.py`: offline allowlist extended to `tests/linux/test_linux_offline.py`, `test_linux_live.py`,
  `test_linux_dota_target.py` with per-test/module Linux skipifs; tests write to `tmp_path` instead of repo `runs/`.
- Docs: config paths updated to `src/mirx/config/` across user and historical docs; SETUP_MAC/SETUP_SPARK wording
  neutralized; `README_PACK.txt` and `MASTER_PROMPT.md` removed; `.env.example` documents the optional `MIRX_*` switches.

Final state on this machine: `pytest -q tests -m "not windows and not mac and not linux"` -> **1178 passed, 12 skipped,
37 deselected, 0 failed**. Fresh clone of `origin/machine/spark` verified separately (`scripts/first_run.py --check`
clean apart from the missing key; see the latest clone result in NOW.md).

Round-2 fixes made by the first terminal (each with a test in `tests/test_audit_phone_main.py` or the area test):
- `ac87dc2` `linux_keys.feed_partial`: revised partial presses only words past the shared prefix.
- `ca261ec` `LinuxAgent.is_allowed` fails closed when `/proc/<pid>/exe` is unreadable; `parse_screen` tolerates
  null/float coordinates; `wait` seconds must be a plain number 0 to 600.
- `b2c6a9b` `DotaTarget.burst` validates every event before sending (and keeps shift flags for `keys`); `rescue`
  refuses a string `keys`. (Round 6 by spark-b then chose `system_chord` for in-game chords in `burst`; the
  pre-validation and the shift fix remain.)
- `c38b9c3` `live_screen`: with a forbidden list set, an unreadable front app blanks the frame (fail closed).
- `eb3fe1f` `story.is_stamp_pid` requires the exact `-m mirx.stamp_window` pair; blackbox TOML `allowed` must be a
  list of strings; Practice Office rename refuses an existing name (409) and `Infinity` ids give 400.
- `ab6d968` `ChangeGate` honours a `threshold` raised above `cell_threshold`; Linux text dump reads 200 chars.
- `f1b0010` Mac login scrubbed from `tests/samples/mac/real_textedit_save_sheet.json`, added to the guard list.
- `dc84c53` `locate`: keeps the first box when the closer look misses; first look gets 60% of the deadline and
  every retry/crop look gets the time left, so the half-size retry runs after a real timeout.

Round-3 verification of the first-terminal fixes (fresh subagent, `7137e44`):
- `dc84c53`'s 60% first-look budget broke two pinned contracts (`tests/test_deadlines.py:122`,
  `tests/test_overnight_interfaces.py`) and could fail a slow full-size answer; reverted in `7137e44` (deadline_s
  passed through unchanged, as before). The keep-first-box fix stays.
- `7137e44` also: `parse_screen` ignores NaN/infinite/absurd coordinates (OverflowError); `live_screen` trims the
  app name before the empty check; Practice Office `move` refuses an existing destination name (409); the Infinity
  test now hits `/api/mail/action` (where `num()` runs) and a move-collision case was added.
- Still open from the verification: `is_stamp_pid` accepts `-m mirx.stamp_window` anywhere in the command line
  (not only after a python interpreter); `ChangeGate` with an explicit low `cell_threshold` and higher `threshold`
  now uses the higher one; `locate`'s closer look still gets the full deadline; voice keys shrink/regrow partials
  can press a word twice; Linux `is_allowed` refuses a running app after its package is upgraded (`(deleted)`).
- Fresh clone of the pushed tree at `7137e44`: first_run PASS (key TODO), offline suite rerun after the fix
  **1177 passed, 15 skipped, 37 deselected, 0 failed** (Python 3.12.3, fresh clone of `7137e44`).

## S-88 (first terminal): docs/AUDIT_NEXUS.md confirmed findings in `docs/` and the top half of `scripts/linux/`

Scope read: the 431 confirmed findings; 45 under `docs/` and 113 under `scripts/linux/` (first half of the file
list: `death_cards_build.py` … `dota_watcher_demo.py`). Each line was read in the code before acting.

Fixed (one commit per kind, with tests in `tests/test_audit_spark_first_scripts.py` unless noted):
- kind 1, output folder before writing (`ccf0196`): `dota_hands_calibrate.py`, `dota_minimap_calibrate.py`,
  `dota_screen_calibrate.py` (`OUT.parent.mkdir`), `dota_patterns.py` (`OUT.mkdir`), `dota_deaths_demo.py`
  (`(match_dir / "deaths").mkdir`).
- kind 2, missing file named with the fix (`c29b292`): `death_review.py` prints "no replay dump at …; parse the
  replay first" and returns 1 instead of a FileNotFoundError.
- kind 3, import/subprocess failures (`e4eaba0`): `dota_replay_selftest.py` catches a missing `manta` with an
  install hint, returns 1 when zero events were parsed; `dota_screen_calibrate.py` takes `MIRX_COACH_URL` and a
  refused feed prints the URL and the env var instead of a traceback.
- kind 4, machine/Windows wording and schema (`9b03ebb`): `dota_live_replay.py` docstring and RESULTS row use
  `.venv/bin/python`; `dota_hands_calibrate.py` now also writes `"screen": {"affine": ...}` (the schema
  `live.py _screen_map` reads) next to the homography.
- docs (`568c0c4`): `docs/DOTA_DEATH_REVIEW_SAMPLE.md` option 3 no longer claims the dump shows range and no longer
  uses the undefined "river hold point".

Judged already fixed or wrong on reading the current tree (no change):
- `death_review.py:22` argv check (already prints usage, returns 2); `dota_first_contact.py:47` "Spark builder"
  wording (now "project chat or issue tracker"); `dota_replay_selftest.py:23` missing-file hint (already present);
  `dota_patterns.py:3` Windows path (already `.venv/bin/python`) and line 5 own-matches claim (docstring now says
  the files must be fetched first); `docs/SETUP_MAC.md:63,96` and `docs/SUBMISSION.md:16` (already replaced);
  `docs/fleet/status/spark/NOW.md` card-2 contradiction (card 2 was corrected in S-84 and the video rebuilt).

Not mine / left for the owner of the file (listed, not edited):
- `docs/fleet/planner/*` (`TO_SPARK.md` account id, `AUDIT_PROMPT.md`, `tools/dota_visual_report.py` with personal
  match ids and Inter font paths), `docs/fleet/status/mac/subway_playbook.json`, `docs/fleet/MAC_PLAN.md`,
  `docs/fleet/OVERNIGHT_HUB.md`, `docs/fleet/WITH_FRANCO.md`, `docs/fleet/DESKTOP_CHECK.md` — internal fleet docs;
  `scripts/make_public_copy.py` should exclude `docs/fleet/` and drop the personal tools before publishing.
- Medium findings in my half not reached before 23:40 (about 80 lines: docstrings naming the laptop/Spark, hardcoded
  8780 in calibrators other than screen, `dota_fetch_items` / `dota_install` wording) — the same four kinds; a
  follow-up pass should sweep them.

### S-88 follow-up: medium findings in my half (second pass)

Fixed (commits `1bb809a`, `56b29e4`, `487ba8a`, `0d1527b`; tests in `tests/test_audit_spark_first_scripts.py`):
- scripts/linux top half: `death_cards_build.py` handles a missing personal review table and rewords the Waveform
  count; `death_review.py` writes only the neutral sample and its generated text drops the range claim;
  `dota_deaths_demo.py` refuses `--runs < 1`, clears stale numeric death files, names the Playwright install,
  neutral RESULTS wording; `dota_fetch_items.py` does not cache error payloads and the docstring says "each";
  `dota_install.py` comment says four Lua files; `dota_minimap_calibrate.py` takes `MIRX_COACH_URL` and
  `wait_still` returns None on timeout; `dota_patterns.py` drops the unused placeholder, resets the subject on the
  professional fallback, exits 1 with a message when no match data; `dota_pick_morphling.py` checks the 1600x900
  window, missing templates, send errors, `MIRX_COACH_URL` and documents the battle banner check;
  `dota_replay_selftest.py` downloads to `.part` then renames, catches expired URLs, hints zstandard, counts parse
  errors, removes dead counters; `dota_screen_calibrate.py` checks Pillow, pairs one bar per creep, keys the slot by
  the real window size and scales the hero centre; `dota_watcher_demo.py` names the missing fixture and rewords the
  team-table sentence.
- docs: truncated `attrib` lists in `DOTA_MORPH_ABILITIES.md` marked (patch/fetch note added), habits block in
  `DOTA_MORPH_NOTES.md` relabelled denies (with mirxdump pointer), "Origins" and "Franco" wording neutralised
  (`ECHO_REVIEW.md`, `SOURCES.md`), draft notes removed from `SUBMISSION.md`, `RUBRIC.md` no longer cites a private
  screenshot or an undefined "Savings page", hp ratio labelled whole-dump in the sample and its generator.

Left (not mine or historical logs): `docs/fleet/` internal logs and status files (planner, mac, hub, my own
MATCH_WATCH/NOW history) — the public copy should exclude `docs/fleet/`; `scripts/mac/phone_*` coordinates and
`docs/fleet/status/mac/subway_playbook.json` belong to the Mac; the two timeline headers were already corrected.

### S-88: remaining confirmed lines in `src/mirx/agents/linux*` (2 medium, fixed)

- `src/mirx/agents/linux_dota.py` `focus()`: when `xprop` (x11-utils) is missing it now raises "xprop is missing
  (install x11-utils)" instead of spinning 12 tries and reporting "not active"; `capture_png()` turns a missing
  `xwd` (x11-apps) into "xwd is missing (install x11-apps)" instead of a raw FileNotFoundError. Test in
  `tests/test_audit_phone_main.py`.

### S-88: confirmed lines in `docs/fleet/status/spark/` (7, resolved)

- `MATCH_WATCH.md`: note at the top that it is an internal build log and `DOTA_ACCOUNT_ID` is optional (only the
  personal replay study); one absolute `/home/darkstar/...` path made repo-relative (`c5d6609`).
- `RESULTS.md:36`: `MIRX_LUA` marked optional (tests skip when unset; `apt install lua5.1`).
- `timelines/death_02.txt`, `death_05.txt`: line 1 now matches the body and filename (death 4 of 10, death 8 of 10).
- `NOW.md` card-2 contradiction and the 824 s duration: both were already corrected earlier (card 2 fixed in S-84 and
  the video rebuilt; README and NOW.md both say 816 s).
