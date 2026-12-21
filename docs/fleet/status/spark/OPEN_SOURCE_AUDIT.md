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
