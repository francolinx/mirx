# Open-source readiness audit — Spark (machine/spark), 20 December 2026

Audit per `docs/fleet/planner/AUDIT_PROMPT.md`. Nine areas, three rounds (fresh subagents; round 2 tried to break
round 1 and re-read each area; round 3 wrote the missing tests for untested public entry points).
Branch `machine/spark`, merged with `origin/planner` at `4dc7353`; all fixes pushed to `origin/machine/spark`.

## Fresh clone (scratch folder, from GitHub, branch machine/spark)

Steps followed per README + `docs/SETUP_SPARK.md` on Linux (Python 3.12.3, no screen use):

1. `git clone -b machine/spark` → ok (4dc7353).
2. `python3 -m venv .venv` → ok.
3. `.venv/bin/python -m pip install -e ".[dev,llm,server,browser,linux,frames]"` → ok.
4. `.venv/bin/python -m playwright install chromium` → ok.
5. `cp .env.example .env` → ok.
6. `.venv/bin/python scripts/first_run.py` → PASS on every part except the key (TODO, expected); it also printed
   a false "NOTE the browser agent needs Chromium once" after Chromium was already installed (fixed: first_run now
   checks the Playwright cache; `scripts/first_run.py`, test `tests/test_first_run.py`).
7. `.venv/bin/python scripts/first_run.py --check` → SKIP Nexus call (no key), exit 1; correct message.
8. `.venv/bin/python -m pytest -q tests -m "not windows and not mac and not linux"` →
   **664 passed, 175 skipped, 37 deselected, 0 failed** (before the audit's new tests).
   README claimed 414 passed / 377 skipped (stale; fixed to current counts).
9. README "Three commands" was Windows-only (`.venv\Scripts\python.exe`, `copy`, extra `windows`) — fixed: separate
   macOS and Linux blocks, plus `scripts/first_run.py`. First round-2 attempt had one bash block with the `mac`
   extra, which fails on Linux (PyObjC has no Linux build); split into macOS (`mac,frames`) and Linux (`linux,frames`).

Final tree on this machine: `.venv/bin/python -m pytest -q tests -m "not windows and not mac and not linux"` →
**925 passed, 171 skipped, 37 deselected, 1 xfailed, 0 failed**.

## Fixes pushed (all on machine/spark, each with a test)

- `62ec321` evals, server, cockpit, config, first_run chromium check.
- `ffa466f` top-level `src/mirx/*.py`, `src/mirx/agents`, `src/mirx/dota`; `browser` extra gets `websockets`.
- `653da84` tests: no writes into tracked `docs/figures` or repo `runs/`, no hardcoded user paths, no real `.env` reads.
- `371fa99` scripts: neutral messages, usage errors (exit 2), cross-platform python paths, weather check generic.
- `861fe85` docs round 1 + round 2 evals (extra_tasks registration trap).
- `2e87642` server round 2: ledger row type validation (no permanent /api/summary poisoning), 400s, token hints.
- `4a0e1b3` scripts round 2: `SystemExit(main())`, `make_public_copy` no default personal account id, public match loading.
- `cd7efde` agents/config/dota/toplevel/tests round 2; `websockets>=13`; `blackbox.verify` rejects a line with no `hash`.
- `3505d71` cross-platform doc example, neutral branch message, desktop line on browser surface.
- `c4ab290` round 3: `tests/test_audit_round3_entrypoints.py` (52 tests), raw docstring in `check_voice_early.py`.
- `331099c` docs round 2: mac/linux command split, review length 816 s, third-party credits.
- Plus: `pyproject.toml` `readme`/`license`, `package-data` for cockpit HTML, `browser` extra gets `Pillow`,
  `websockets>=13` (legacy=True needs >=13); docs test counts updated to 925/171.

## Open items (not fixed), most serious first

Format: file:line — what is wrong — proposed fix.

1. `config/` is not packaged: a non-editable wheel install breaks `policy.py`, `prices`, `story_cards`, `keys.toml`,
   `cockpit/*.html` is now packaged but `config/*.toml` still resolves only from a repo clone — move the TOMLs under
   `src/mirx/config/` with `package-data` and add a `config_dir()` fallback (test `tests/test_audit_round2_config.py::test_wheel_layout_can_load_config` is xfail until then).
2. `src/mirx/live_screen.py:56-72,102-109` — forbidden-app blanking only works on Windows (`front_app_windows()` returns "" on macOS/Linux), so live frames of a forbidden app are streamed unblanked on Mac/Linux — add a platform front-app name (mac `mac_ax.front_pid`/NSWorkspace; Linux active window) and test with a fake.
3. `src/mirx/live_screen.py:215-255` — `capture_for_agent` falls back to whole-screen capture for any unknown agent class — return None for unknown classes; make full-screen capture explicit.
4. `src/mirx/agents/screenshot.py:263-267` — `locate()` swallows `DeadlineMissed` into `{"not_found": True}`, so `picture.py:109`'s timeout message is never reached in practice — return a timeout marker or let `DeadlineMissed` propagate and update `tests/test_deadlines.py` contract.
5. `scripts/linux/coach_page.py:470-473` — serves `deaths.html` but no route for the `death_<n>.webm` clips, so the relative `<video src>` 404s on the coach page (works only via `file://`) — add a route for the match folder's clip files.
6. `scripts/linux/coach_page.py:126,165,541` and `src/mirx/dota/bridge.py` default — UI/JS still hardcodes the decider label `"Franco"` (bridge now configurable via `CAPTAIN_LABEL`, default unchanged to keep tests); neutralize default + update `tests/linux/test_dota_captain.py`, `test_dota_bridge_e2e.py`, `dota_sim_e2e.py`.
7. `src/mirx/story.py:194-211` — `CardDeck.kill_stamp` trusts `runs/story_stamp.pid` and sends SIGTERM without checking the process is a stamp window — verify `/proc/<pid>/cmdline` before killing.
8. `src/mirx/agent_runner.py:661` — at `fa_level>=3` the idle loop calls `agent.observe()` every 0.1 s and discards it (10/s CPU/GPU) — refresh every 1–2 s or only on prepare/task.
9. `src/mirx/paint_art.py:239` — cockpit Stop never stops a layered paint pass (`PassPlanner` has no `stop_check` and never sets `refused`) — give it a per-line `stop_check` like `DrawPlanner`.
10. `src/mirx/sketch_run.py:83-105` — early plan thread is a daemon, not joined if `open_paint` raises — join/cancel in `finally` and report the error.
11. `src/mirx/blackbox.py:29-32` — `TYPED_ALLOWED` hardcodes demo-specific places ("sanford stadium, athens ga", ...) — move the allowlist to config (test `tests/mac/test_mac_blackbox.py` pins one entry).
12. `scripts/make_public_copy.py` / docs — remaining personal names ("Franco") in docstrings, UI text and generated RESULTS lines across `scripts/linux/dota_install.py:7`, `match_record.py:7,15`, `iphone_first_contact.py:1,36,209`, `voice_first_action.py:1,7,178`, `first_action.py:262`, `coach_page.py:78,126-128,165` — neutral wording ("the operator/player").
13. `scripts/mac/phone_rung2.py:127`, `phone_rung6.py:106,121,125`, `phone_subway_play.py:525,566,641` — hardcoded iPhone coordinates assume one phone/window layout — locate icons by OCR first, keep coordinates as fallback.
14. `scripts/fleet_rehearsal.py:50` — starts a `windows` runner on any OS; fails on Linux/macOS — skip off Windows or document Windows-only.
15. `scripts/mac/subway_best_video.py:33` — default run id `40fd91e4ed` is one recorded run; missing data raises FileNotFoundError — require run id and say where frames live.
16. `scripts/linux/coach_page.py:515-516` — default tokens `mirx-gsi`/`mirx-bot` when env unset; `/captain` POST unauthenticated (loopback only) — document or add optional token.
17. `scripts/linux/mirxdump/go.mod:14` — `replace` points into git-ignored `runs/dota/tools/manta` and pins go1.27.5 + `~/go-sdk` — note in README or vendor.
18. `scripts/linux/dota_clips.py:186-187` — hardcoded DejaVu font path (fallback exists) — use `fc-match` or bundle.
19. `scripts/mac/record_samples.py:23` — hardcoded "recorded on Mac Mini M4, macOS 27.3, 2026-12-18" provenance — derive from `platform.platform()` and date.
20. `scripts/linux/death_cards_build.py:134` — `render_planner_cards()` never called from main or any CLI (dead public entry point) — add `--planner` flag or call it.
21. `scripts/linux/*.py` docstrings (~25) — Windows `.venv\Scripts\python.exe` command lines in Linux scripts — use `.venv/bin/python` or `python -m`.
22. `scripts/` top-level Windows-only scripts (~20) not labelled Windows-only — add a "Windows only" line to docstrings or move to `scripts/windows/`.
23. `src/mirx/dota/live.py:32-37` — `deaths_mod_fountain` defined between imports; `live.py` imports `linux_dota` (X11-only) at module level — move import/guard, say "hands need Linux X11".
24. `src/mirx/dota/deaths.py:270` — purchase events counted regardless of `player_id`; validator number regex has no sign (`"+500"` passes) — filter by player and allow signed numbers explicitly.
25. `src/mirx/dota/item_coach.py:273` — `live_facts(..., summary=...)` calls `build_order(phase)` without summary; `ROOT = parents[3]` breaks pip-installed `samples/data` for `coach.py`, `item_coach.py`, `review.py`, `memory.py` — pass summary; move data into package.
26. `src/mirx/dota/gsi.py` default port 8760 vs installer cfg 8780; `scripts/linux/coach_page.py` and bridge default 8780 — align or document.
27. `src/mirx/server/dispatcher.py:125-127,275-280` — heartbeat/result on unknown ids silently returns `{"ok": true}`; `/api/tasks/{tid}/approvals` accepts partial fields (machine/command/rule) — validate or return 404/400 after checking callers.
28. `src/mirx/server/practice.py:21` and `src/mirx/evals/suite.py:28` — fixed checker token literal `"practice-office-checker"` duplicated — import the constant or read from env with default.
29. `src/mirx/evals/suite.py:103-263` — Windows-agent tasks are in the base list on every OS; `--set tuning` on Linux/mac runs tasks that cannot work there (documented in RESULTS.md) — add skip option without changing published counts.
30. `src/mirx/evals/cost_table.py:88-89` — hardcodes 4.60 instead of reading `SKYDIVE_PER_HOUR`; absolute import `mirx.results_doc` — use constant and relative import.
31. `tests/conftest.py:72-78` — folder rule skips ~45 offline tests in `tests/linux` and `tests/mac` on other platforms (desktop modules already carry markers) — narrow the rule after Windows/mac verification.
32. `tests/test_join_and_real_demo.py:64-71` and mac offline tests — still write into repo `runs/` via `guards.RUNS_DIR` / hardcoded OUT — add output-dir flag/env and use `tmp_path`.
33. `tests/test_review_fixes_scripts.py` (fixed literal account id → fake id) and `tests/samples/...` (fixed project names) — done; check for any other personal needles before publishing.
34. Docs contradictions left as content decisions: README Subway "best run 24.7 s" vs DEMO_SCRIPT/SUBMISSION "1,820 points, 36.8 s"; `PROGRESS.md:23` still says review "824 s" (all sources say 816 s; hub-owned file); `docs/MASTER.md` is a planner log with personal paths and a dead `ADVISER.md` link — add "historical log" banner; `docs/DEMO_SCRIPT.md` personal paths; `docs/SUBMISSION.md:3` "private until Franco publishes it".
35. `README_PACK.txt` has zero references anywhere; `MASTER_PROMPT.md` is a retired pointer — recommend `git rm` before publishing.
36. `.env.example` omits optional `MIRX_*` switches; `config/policy.toml` `forbidden_apps` are exact macOS names; `config/prices.toml` plan prices have no source URL; `policy.py:45` comment says `allowed_send_domains` is "informational, for prompts" (unused field) — document/source.
37. `src/mirx/agents/guards.py` — `shift+tab` in `SAFE_DIALOG_KEYS` is refused by `chord_allowed` (linux.py:138, mac.py:58); `MockDesktop.act` silently ignores unknown verbs (mock.py:28); `DotaTarget.burst` does not require `ev["keys"]` to be a list — clean up tables and validate.
38. `src/mirx/agents/mac_iphone.py:131` — hardcoded demo app list; `windows.py:689` hardcoded allow-list text — read from config.
39. `src/mirx/planner.py` / `src/mirx/agents/screenshot.py` — remaining internal ticket ids / unsourced numbers in comments ("WP01 5/5", "y < 720" prompt bound); `browser.py` ImportError catch too broad — cite repo docs or drop numbers; narrow except.
40. `src/mirx/evals/suite.py:542` — unused `router_models_note` parameter; `suite.OfficeServer` live start untested — remove or test with TestClient/uvicorn thread.
41. `scripts/first_run.py` — exits 0 without `--check` even when it prints `NOT READY YET` (no key); documented in round-3 test as current behavior — decide whether to return 1 when not ready.
42. `src/mirx/router.py:130-140` and `blackbox.py:284-293` — fixed in audit (missing key/install hints, hash required); remaining: `verify()` accepts a line whose `hash` was replaced by the recomputed hash of edited content (inherent to unkeyed chain; document).

## Round 3 tests added

`tests/test_audit_round3_entrypoints.py` (52 tests): `first_run.py` main/--check paths, `secret_scan.py`, `check_voice_early.py`
WAV checks, `story_plan.parse_cards`, `side_by_side`, `mirx_voice.read_wav`/`MIRX_AUTOMUTE`, `MIRX_MIC`, hosted STT env,
`MIRX_OVERLAY`, grammar verbs, `replay`/`SkillStore`, `blackbox.verify` errors, `results_doc` CLI, story sheet roundtrip,
`router` cost math, evals CLI `--list`/invalid `--set`/`--only zzz`, `cost_table` parse/pass, dispatcher/practice TestClient routes.

Also new: `tests/test_audit_{toplevel,agents,dota,evals,server_cockpit,config,scripts,docs}.py` and
`tests/test_audit_round2_{toplevel,agents,dota,evals,server,config,scripts,tests,docs}.py`.
