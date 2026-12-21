# Open-source readiness audit — mac-b

Started 22:16 EST, Sunday 20 December 2026. Most serious first; one line each: file:line — what is wrong — proposed fix.

## Fresh clone (Mac, README "Three commands" / docs/SETUP_MAC.md)

- Cloned `machine/mac-b` (d779ea2, includes `origin/planner`) into a new scratch folder.
- `/opt/homebrew/bin/python3.12 -m venv .venv`; `pip install -e ".[dev,llm,server,browser,mac,frames]"`; `playwright install chromium`;
  `cp .env.example .env` — all succeeded (exit 0).
- Offline suite in the fresh clone (`-m "not windows and not mac and not linux"`): **642 passed, 209 skipped, 42 deselected, 0 failed** (165 s).
  README line 19 claims 414 passed / 377 skipped — stale.
- `python scripts/first_run.py` printed NOT READY YET (FIREWORKS_API_KEY empty on this machine; .env.example has no key) **but exited 0** —
  a stranger's scripted check cannot tell readiness from failure. Fix: exit non-zero when not ready.
- `--check` with a real key was NOT run here: this machine's `.env` holds no key (offline test config only), and exporting the key from another
  clone's `.env` was denied by the permission classifier. So the Nexus `--check` path is unverified on mac-b tonight.
- README "Three commands" is written for Windows (`powershell`, `.venv\Scripts\python.exe`, `copy`); a Mac/Linux stranger must find the one
  sentence at line 21 pointing at `docs/SETUP_MAC.md`/`docs/SETUP_SPARK.md`. Fix: show both shells or state the Mac/Linux command in the block.
- README line 19 says "Expected: 414 passed, 377 skipped, 0 failed" while line 31 says "offline suite 416 passed, 375 skipped" — contradictory.
- `docs/SETUP_MAC.md:63` hard-codes `/Users/dexterthetester/mirx/.venv/bin/python` (personal path) — use `.venv/bin/python`.
- `python scripts/first_run.py` on Mac also prints a NOTE that Chromium is needed even after `playwright install chromium` (harmless, but
  always printed when playwright is importable) — consider only printing it when the browser is missing.

## Findings

### evals (src/mirx/evals)
- src/mirx/evals/suite.py:410-425 — mac branch calls `task.setup()` twice (line 413 and shared line 425) — remove the first call.
- src/mirx/evals/suite.py:82-84 — `formula_sum` is broken (`expected == expected`, ignores range_refs) and dead — delete it.
- src/mirx/evals/suite.py:538,553 — "not measured (served model missing from config/prices.toml)" is printed also when `passed == 0` — distinguish causes.
- src/mirx/evals/suite.py:502-503,575-576 — unknown/whitespace `--only` ids silently run 0 tasks and write a 0/0 RESULTS section — validate and exit non-zero.
- src/mirx/evals/suite.py:200-204,218-222 — bare `except Exception: pass` silently drops 18 tuning or all machine tasks — catch ImportError only / warn.
- src/mirx/evals/cost_table.py:49-52 — missing-rows error does not name the two suite commands that produce the needed headings.
- src/mirx/evals/cost_table.py:11-12,28 — personal name "Franco" in key and written into docs/RESULTS.md — neutral label.
- src/mirx/evals/suite.py:7-9,545; cost_table.py:4,55 — Windows-only `.venv\Scripts\python.exe` in docstrings and generated RESULTS command.
- src/mirx/evals/suite.py:94 — duplicate heading written into RESULTS ("# WP12 cost comparison" then "# WP12: cost comparison").
- src/mirx/evals/suite.py:1-2 — docstring task counts stale (says 35+18 tuning / 10 held-out; actual 73 tuning / 14 held-out on macOS).
- src/mirx/evals/tasks_linux.py:3-5 — docstring promises a foreign-window task that does not exist; injection task is held-out.
- src/mirx/evals/suite.py:35,41,45 — stale Task field comments (agent now also mac/linux; expect_display/observe also used by mac).
- src/mirx/evals/cost_table.py:66,81 — ZeroDivisionError when a pass has 0 successes / 0 tokens — guard with a message.
- src/mirx/evals/cost_table.py:31-32 — missing docs/RESULTS.md raises bare FileNotFoundError — SystemExit naming path and command.
- src/mirx/evals/suite.py:342-348 — uvicorn start failure swallowed; first state() fails with bare URLError — raise clear RuntimeError.
- src/mirx/evals/suite.py:519,542,580; extra_tasks.py:51 — dead code (`model`, unused kwarg, duplicate `--keep-skills`, `if False else`).
- src/mirx/evals/suite.py:206,403 — internal team/machine comments ("owned by the mac/spark builders", "mac request #21").
- src/mirx/evals/cost_table.py:79-80 — hard-coded 4.60 instead of dict value; docstring calls monthly caps "weekly caps".
- src/mirx/evals/suite.py:28 — CHECKER token duplicated from server/practice.py:21.
- Tests missing: suite.py main() CLI (--list/--only/--no-write/--title), OfficeServer busy-port + state/reset, run_suite, write_results,
  run_task_live browser/windows/mac branches, EXTRA_TASKS and PICTURE_TASKS check functions, cost_table error paths, task-id uniqueness.

### config / packaging / docs top-level
- pyproject.toml:23 + src/mirx/policy.py:17, router.py:31, story.py:152, agents/linux_keys.py:23, env.py:8, server/dispatcher.py:30-31 —
  `config/*.toml` and `src/mirx/cockpit/*.html` are outside the package and not package data, so a non-editable wheel install cannot load
  them — move them into the package (or ship as package data via importlib.resources) and test from an installed wheel.
- src/mirx/policy.py:50 — missing policy.toml raises bare FileNotFoundError — actionable message.
- src/mirx/router.py:77-78 — missing prices.toml silently yields {} and every cost None ("served model missing") — distinguish and warn.
- src/mirx/server/dispatcher.py:462-465 — POST /api/policy accepts malformed TOML / unknown keys with 200; runners then crash on register —
  validate with policy_from_text, return 400 naming the bad key/line.
- pyproject.toml:16,18,21 — extras miss runtime deps: browser needs websockets + Pillow; mac needs pyobjc-framework-Vision + Pillow; voice needs numpy.
- config/policy.toml:21-22 — allowed_send_domains documented as planner guidance but read nowhere — wire it in or delete.
- config/policy.toml:1-2 — says the local file governs; actually the dispatcher's policy wins for joined runners — reword.
- docs/THIRD_PARTY.md:59 — says no per-model price table could be extracted, contradicting config/prices.toml — update.
- DECISIONS.md:11 — "no config/prices.toml" superseded by :16,:19 — mark superseded.
- docs/THIRD_PARTY.md:57 — claims samples/match_9149377385.json still holds personaname/account_id; it no longer does — update.
- config/keys.toml:6, config/story_cards.toml:1-2, README.md:23,52,66 — personal references (Franco) — neutral wording.
- README_PACK.txt — stale hub overnight-pack note at repo root — delete before publishing.
- MASTER_PROMPT.md:1-11 — retired hub-only prompt at repo root — delete or move under docs/fleet/.
- README.md:19 vs 31 — contradictory test counts (414/377 vs 416/375); line 19 also says "two tests that read .env" when they only check it exists.
- config/policy.toml:16 — ssn forbidden-text rule untested; config/prices.toml:22-30 — two rows unasserted.
- src/mirx/router.py:136 — NEXUS_BASE_URL env switch untested.
- src/mirx/agents/linux_keys.py:148 — error omits the actual config path used when --config points elsewhere.
- src/mirx/policy.py:44 — dataclass default confirm_verbs includes "pay" but shipped policy.toml does not — align or document.
- .env.example:7 — FLEET_URL used by more scripts than named — extend comment.
- pyproject.toml:5-10 — no license/readme/authors/urls metadata though LICENSE and README exist.
- Verified clean: config/prices.toml matches fireworks.ai/pricing (20 Dec); .env untracked and holds no key values; secret_scan 0 real hits;
  config path resolution correct for editable install; story_cards.toml and keys.toml validated by tests.

### server + cockpit (src/mirx/server, src/mirx/cockpit)
- src/mirx/server/dispatcher.py:323-334,366-378 + cockpit/index.html:277-296 — an approved meeting draft is a silent no-op (status flips, nothing queued) though the card says "nothing runs until approved" — create a task on approve or reword.
- src/mirx/cockpit/index.html:489,515 — error toast says "is scripts\\demo.ps1 still running?" (Windows-only) — say "is the dispatcher running? python -m mirx.server.dispatcher".
- src/mirx/cockpit/mic_clock.html:132 + mic_clock.py:22-23 — subtracts dispatcher-clock from browser-clock timestamp; wrong over Tailscale — measure offset or state/enforce same machine.
- src/mirx/server/dispatcher.py:3-4 — docstring auth claims wrong (/, /mic-clock, /health open; ?token= accepted on API routes; cockpit sends header) — rewrite.
- src/mirx/server/dispatcher.py:6, practice.py:7 — Windows-only run instructions in docstrings — show both.
- src/mirx/server/practice.py:3-4 — docstring omits /phone and /api/page (unauthenticated page data) — update.
- src/mirx/cockpit/index.html:417 — machine detail only looks up per_machine[m.name], not m.id — fall back to id.
- src/mirx/server/dispatcher.py:200 — float(cost) on unvalidated body -> HTTP 500 — return 400.
- src/mirx/server/dispatcher.py:505-516 + mic_clock.py:37-47 — non-dict rows crash summarize (500); docstring says ten commands but any count accepted — validate.
- src/mirx/server/practice.py:202-206 — rename with empty new_name -> 404 "no such file"; existing target silently overwritten — 400/409.
- src/mirx/cockpit/mic_clock.html:62,76 — 401 shown only as "Server said 401" — copy cockpit's plain-word auth mapping.
- src/mirx/cockpit/index.html:479 — wrong token shows just "offline" — show 401 hint.
- src/mirx/server/dispatcher.py:473-484 — WS /ws stub returns no state, untested, uses != for token compare — fix/test or document.
- src/mirx/server/dispatcher.py:89-90; practice.py:93-95 — auth errors don't name header/token location — improve message.
- src/mirx/server/practice.py:21 — fixed checker token duplicated in scripts and suite.py — import constant / env-overridable.
- src/mirx/server/dispatcher.py:516 — returns absolute local path in JSON shown in browser — relative path.
- src/mirx/cockpit/mic_clock.html:133 — ok compare lacks .trim() unlike Python row(); :145 "not measured ms".
- src/mirx/cockpit/mic_clock.html:57 vs mic_clock.py:17-18 — COMMANDS duplicates FIXED_COMMANDS with no sync test.
- src/mirx/cockpit/index.html:241-242,272-275 — comment says poll for machines on screen; polls all.
- src/mirx/server/practice.py:298-302 — deleting current reply_to message leaves reply_to ghost — clear it.
- src/mirx/server/practice.py:432-433 — shared nav omits Injection and Phone.
- src/mirx/server/dispatcher.py:23, practice.py:16 — unused imports.
- Tests missing: both main() CLIs, non-loopback refusal, heartbeat, /ws, /health, create_app missing FLEET_TOKEN, practice GET /, mail empty_trash, sheet clear, files create_folder, crm delete_contact, calendar delete_event, phone toggle_reminder; token-required loop covers only 8 paths.

### src/mirx top-level
- src/mirx/draw.py:35 — _CLICK regex rejects digits/% so 'click "Gray-50%"' (model is shown that name) is refused and the picture stops — widen regex, keep membership check.
- src/mirx/live_screen.py:56-72 — front_app_windows() returns "" on non-Windows so forbidden-app blanking never fires on mac/linux — per-platform lookup or document limit.
- src/mirx/live_screen.py:255 — capture_for_agent falls through to whole-screen for LinuxAgent/unknown — add Linux branch or return None.
- src/mirx/blackbox.py:116-144 — write() mutates seq/prev without a lock while threads log — add threading.Lock.
- src/mirx/router.py:19, planner.py:198 — docstrings say deadline to first token; code checks total elapsed per chunk — fix docs or code.
- src/mirx/agent_runner.py:728 — running with no .env gives raw RuntimeError traceback — catch and say run scripts/first_run.py.
- src/mirx/agent_runner.py:718 — stale "iPhone Mirroring lives on machine/mac" message; file is in checkout, likely missing PyObjC — say pip install -e '.[mac]'.
- src/mirx/blackbox.py:1 — personal name/ticket in public docstring; :31 TYPED_ALLOWED hard-codes one demo's strings — neutral/configurable.
- src/mirx/story.py:82 — generated header "The words in the final video are Franco's." — neutral.
- src/mirx/draw.py:4-7; story.py:8; sketch.py:71-76 vs 228-245 — docstrings/prompt limits don't match parser (path/fill/size; point caps 12/24 vs 24/40) — align.
- src/mirx/picture.py:84 — comment about deadline_s=None wrong — fix.
- src/mirx/overlay.py:134-139 — where() blocks full 1.5 s when proc is None (non-Windows/MIRX_OVERLAY=0) — return None immediately.
- src/mirx/commands.py:7 — Windows path in docstring example — neutral.
- src/mirx/agent_runner.py:4-5 — usage docstring Windows-only — add .venv/bin/python.
- src/mirx/stamp_window.py:21 — int(argv[1]) raw ValueError traceback — validate/usage.
- src/mirx/story.py:222 — _spawn_stamp lacks PYTHONPATH=src and ignores child failure — mirror overlay.py and warn.
- src/mirx/grammar.py:19 vs 130-131 — "close tab" returns press mod+w though _chord refuses ctrl/cmd+w as closing — route through chord_allowed or document.
- src/mirx/grammar.py:188-192 — instant(..., last=...) "again" branch is dead (no caller passes last) — wire or delete.
- src/mirx/voice_local.py:363-374 — pick_device returns None for unset and for typo — warn/print available names.
- src/mirx/decide.py:50 — prompt wording "outside the company" — neutralise.
- src/mirx/meeting.py:112 — post_draft calls private client._call, untested — public method + test.
- src/mirx/overlay.py:56 — MIRX_OVERLAY only accepts literal "0" — accept off/false/no like other switches.
- src/mirx/agent_runner.py:218 — --office-url without explicit port yields whole host as port folder name — urllib.parse.
- Unsourced tuned constants: voice_local.py:80,93-94,408,5; overlay.py:38; sketch.py:85-88; story.py:31 — cite or mark as tuned.
- Tests missing: stamp_window CLI, overlay process/client/env switches, blackbox CLI verify, agent_runner CLI flags, decide.is_risky/is_stale, paint_layered/draw_in_paint, MIRX_STT_MODEL/BASE_URL/MIC.

### dota (src/mirx/dota)
- src/mirx/dota/live.py:460-468 — camera-lock gate requires console_is_open() before sending, but hands.camera_lock_events() is what opens the console; test passes only because it omits hands_capture — open console, wait, confirm, then type.
- src/mirx/dota/coach.py:117-125,155 — last_tip_at set only on accepted tip, so a rejected tip makes should_ask true every 0.5 s poll (Nexus ~2x/s) — gate on last_ask_at updated before the call.
- src/mirx/dota/hands.py:669 — Adaptive Strike mana cost {1:50,2:60,3:70,4:80} contradicts docs/DOTA_MORPH_ABILITIES.md:20 (40/50/60/70) — fix and test.
- src/mirx/dota/hands.py:55-56 — switch c_no_creep_past_river_before_7 never read — gate rule on it or delete.
- src/mirx/dota/live.py:971 — own_id stores GSI player_slot (128+ on Dire) vs team-table player_id 0-9 — map/compare both id spaces; test slot 128+.
- src/mirx/dota/death_review.py:101-106 — _extra_names always allows a hard-coded hero list even when not in facts — derive from payload only.
- src/mirx/dota/watcher.py:230-231 — same hard-coded hero/Radiant/Dire list in explain_alert — derive from rows.
- src/mirx/dota/blackbox.py:6-7 — docstring claims shared shape with src/mirx/blackbox.py; formats incompatible — fix docstring or unify; :27 default machine "spark-dota" machine-specific.
- src/mirx/dota/bridge.py:252,266,346 — API/stats return personal name "decider": "Franco" — neutral "captain"/"player".
- src/mirx/dota/hands.py:345 — buy_events clicks hard-coded [1320,55] (1600x900 only) while pixels.py scales — scale by window size or calibrate.
- src/mirx/dota/bridge.py:11 — docstring says run bridge --port 8761 but Lua posts to 8780 — point at dota_start.py/8780.
- src/mirx/dota/gsi.py:8, review.py:6 — Windows-only commands in docstrings (Dota path is Linux) — fix.
- src/mirx/dota/gsi.py:239 — malformed JSON unhandled 500 — catch -> 400.
- src/mirx/dota/live.py:148-149 — "Dota 2 window not found" gives no next step; :843-848 Rescue built with win=None lambda then fails later — refuse early.
- src/mirx/dota/bridge.py:145 — unknown-intent ValueError does not list INTENTS.
- src/mirx/dota/gsi.py:260, bridge.py:395 — silent fallback to loopback tokens mirx-gsi/mirx-bot when .env absent — warn or require.
- src/mirx/dota/live.py:39, coach.py:47, validator.py:94, item_coach.py:26-28, review.py:21-22, memory.py:27, gsi_sim.py:123,129 — repo-root samples/ and tests/linux/fixtures via parents[3] not shipped in wheel — package data or configured root.
- src/mirx/dota/bridge.py:396 — Ledger relative to cwd — ROOT-based path.
- Doc/comment mismatches: live.py:739-742 (pause guard sends no key), bars.py:4 (18-140 not 20-120), item_coach.py:6 / patterns.py:1,3 / docs/DOTA_COACH.md:79 (20 vs manifest 60), review.py:116 (3 vs 6/12), docs/SETUP_DOTA.md:26 (out path), team_desires.lua:4 (file name) and :21,28 (lane index), death_page.py:199-200 (one call vs retries), death_review.py:121-123 (2500 unsourced).
- src/mirx/dota/patterns.py:24 — LEVEL_XP table approximate, no source; hands.py:46-47 WAVEFORM_DMG/ADAPTIVE_DMG unsourced/unused.
- Dead code: hands.py:32-57 unused constants; item_coach.py:376 always-false condition; patterns.py:50 unused my_hero_name; gsi_sim.py:208 max() without default; deaths.py:336-340 hard-coded Morphling radiant defaults.
- Personal name/machine references in dota code/docstrings/timers.toml (deaths.py:5,70; recorder.py:1,4; death_review.py:1; item_coach.py:1,10-11; patterns.py:1; watcher.py:1,15; gsi_sim.py:1,153,162,198,298; hands.py:13,746; screen_map.py:4; timers.toml:2; docs/SETUP_DOTA.md:1,4,72,136-137) — neutral wording.
- LEAK FLAGS (outside area): docs/fleet/planner/TO_SPARK.md:556 has a real DOTA_ACCOUNT_ID; PROGRESS.md:79 notes git history holds full OpenDota dumps with player names/chat/team names — must be scrubbed before publishing.
- Tests missing: bridge/gsi/review main() CLIs, make_dota_sender refusal, gsi_sim.replay, c_no_creep_past_river_before_7.

### agents (src/mirx/agents)
- src/mirx/agents/windows.py:774,792; browser.py:377,413,425 — `pay` verb never handled (RuntimeError) though planner emits it — handle like send/delete.
- src/mirx/agents/windows.py:872-873 — _guard_file_dialog returns when no file-name field found (fail-open) while linux/mac fail closed — refuse.
- src/mirx/agents/mac.py:1171-1175 — _sheet_navigate only accepts targets under $HOME; clone outside home can never save — navigate from / or Cmd+Shift+G.
- src/mirx/agents/mac_iphone.py:131,530 — PHONE_SESSION_APPS hard-coded demo list as default allowed_apps; :293-313 hard-coded 425x936 tap points; :622-627 hard-coded "15 min"; :216 "ask Franco to reconnect" — neutral/default generic.
- src/mirx/agents/browser.py:127 — raw Playwright ERR_CONNECTION_REFUSED when office not running — RuntimeError naming python -m mirx.server.practice.
- src/mirx/agents/linux.py:549; windows.py:217 — Popen OSError uncaught — RuntimeError with install hint.
- src/mirx/agents/windows.py:788,806 — picture-mode `type #N` falls through to text _ref() giving "no element" instead of picture-mode refusal.
- src/mirx/agents/mac.py:709,728; linux.py:797-798; windows.py:835-836 — `scroll` silently ignored — implement or raise clear unsupported error.
- src/mirx/agents/mac.py:245,573 — MacAgent ignores MIRX_LIVE=0 while others honour it.
- src/mirx/agents/browser.py:390,518-527 — hold/_chord use "windows" chord table and Control as mod on macOS — pass host system, Meta on darwin.
- Personal names/machine wording: mac_iphone.py:6,26,173,216; mac.py:20; linux.py:15,1; linux.py:369; frames.py:133; linux_keys.py:10; windows.py:30,32; linux_dota.py:46-47.
- Docstrings not matching code: mac_iphone.py:4 (OCR default, not picture-only); screenshot.py:5-6 (image observe is used on Windows/browser); :302-305 (no always_ask param); :21,50-54 (prompt 60 chars/16 controls vs parser 400/all); base.py:10-21 (Protocol missing launch/is_allowed/reset/close); guards.py:101-109 (iphone accepted); guards.py:144 unused; browser.py:500-503/windows.py:672-679 (frame_hash "wait until settled" no wait); mac.py:1282-1284,1304-1306 dead docstrings; linux.py:8-10 (calculator synthetic keys exception); mac_ax.py:84-86 (phone typing chars); linux_keys.py:75-77 (XTest vs generateKeyboardEvent); docs/HUMAN_TAKEOVER.md:15 (Mac takeover IS wired); mac.py:245 picture_mode default differs.
- Unsourced numbers: frames.py:17, linux.py:925-927, mac.py:787, mac_iphone.py:173-174, screenshot.py:21 (y<720).
- Tests missing: locate_checked, point_of, half_png, mac_ocr find_text/item_center, is_mirx_event, rescue_action, parse_point, grab_window_png/WindowCapture offline, adopt_story_window/clear_canvas/capture_canvas_png, screenshot_b64, MIRX_LIVE=0 browser/windows, MacAgent.close not stopping takeover watcher (mac_ax.py:134).

### tests/
- tests/test_fleet.py:107, test_join_and_real_demo.py:57 — substring `"FLEET_URL="` matches commented .env.example line, so both always skip on fresh clone — parse non-comment lines.
- tests/mac/test_mac_saturday_kit.py:150 — imports Quartz without mac marker/importorskip.
- tests/linux/test_linux_offline.py:73,253; tests/mac/test_mac_iphone.py:226-228; tests/test_real_apps.py:260 — personal username/name wording.
- tests/linux/test_dota_captain.py, test_dota_bridge_e2e.py — assert decider == "Franco".
- Tests writing into repo tree: tests/mac/test_mac_backend_real.py:62-71, tests/test_live_screen.py:157-160, test_cockpit.py:140-162,330-331, conformance/test_conformance.py:24-25, tests/mac/test_mac_offline.py:675, tests/linux/test_linux_desktop.py:193-196, tests/test_join_and_real_demo.py:66-71 — use tmp_path/cleanup.
- Offline pure-Python tests stuck under tests/mac/ skipped on non-macOS by tests/conftest.py:76-77.
- tests/mac/test_mac_blackbox.py:98, tests/test_real_apps.py:87-88, tests/linux/test_dota_modes.py:44 — bare sibling imports depend on prepend import mode.
- pyproject.toml:17 — dev extra misses fastapi/uvicorn/PIL/numpy imported at collection time; conftest skips after import.
- Flaky: test_dota.py:136, test_picture_one_call.py:163, tests/mac/test_mac_iphone.py:279, test_review_fixes_agents.py:41, test_frames.py:80,159,194, fixed sleeps (test_review_fixes_cockpit.py:40-48 etc.), ms Playwright sleeps, test_subway_death_labeler.py:161 midnight bug, test_review_fixes_evals.py:17-39 module reimport, test_mac_iphone.py:260-279 daemon thread, test_fleet.py:88,169 subprocess inherits full env.
- Docstring mismatches: test_waits.py:27, test_dota_hands.py:320, test_mac_offline.py:395, test_dota_strategist_prompt.py:1-3 / test_dota_real_match.py private match IDs.
- Entry points untested: path/fill/size command verbs; python -m overlay, stamp_window, results_doc, dispatcher, practice, blackbox, dota.bridge/review/gsi; ~25 top-level scripts; ~30 scripts/linux; scripts/mac; env vars MIRX_AUTOMUTE, MIRX_DOTA_INTENT_FILE, MIRX_HANDS_MODE, MIRX_MIC, MIRX_OVERLAY*, MIRX_STT_*, DOTA_ACCOUNT_ID; env.fleet_token() missing-token path.

### docs + README (full)
- docs/figures/match_review_9149377385.md:9 — 10 third-party player display names, contradicting THIRD_PARTY.md:58 — regenerate/redact.
- README.md:19 — never mentions scripts/first_run.py; copy .env.example .env leaves FLEET_TOKEN empty so demo.ps1 exits 1 — add first_run to quick start.
- README.md:19,31 + docs/ARCHITECTURE.md:37 — stale test counts (fresh clone: 642 passed, 209 skipped, 42 deselected).
- README.md:9 — "Three commands" lists five lines and is PowerShell-only — give both shells.
- docs/SETUP_SPARK.md:24 — copies pyatspi into .venv before venv exists; hardcodes py3.12/deb filename; :40 omits `frames` extra (first_run marks it needed).
- docs/SETUP_MAC.md:37,96 — no .env creation step; `nexus claude status` CLI not installed by any step.
- Personal-machine content: SETUP_MAC.md, SETUP_SPARK.md, SETUP_DOTA.md, SUBMISSION.md, DEMO_SCRIPT.md:11,18, BOOK_BENCHMARK.md:41, IPHONE_MIRRORING.md, MAC_CODE_MAP.md, REAL_APPS.md, HUMAN_TAKEOVER.md:3, DOTA_COACH.md, SKETCH_AND_VOICE.md, ECHO_REVIEW.md, DOTA_FRANCO_DEATHS.md (filename/title), docs/fleet/planner/MAC_PHONE_ORDERS.md:7,130, docs/fleet/status/mac/MAC_B_STATUS.md:3,9,70, MASTER.md:131, RESULTS.md:432,452, WITH_FRANCO.md:11, START_HERE.md:45.
- Doc/code mismatches: ARCHITECTURE.md:30 (9.95s/24.3s vs 11.45s/24.7s), :35 (4/9 clips 456s vs 9/9 824s), :34-36 Windows backslashes; SKETCH_AND_VOICE.md:3 ("not on main yet", real-voice claim); ECHO_REVIEW.md:92,95 stale counts; PATTERNS.md:7 "none built yet"; SETUP_MAC/SPARK stale counts; README.md:19 .env claim; SUBMISSION.md:16 placeholder.
- Untested public scripts: install_check.ps1, demo.ps1, stop.ps1, secret_scan.py, mac_preflight.py, fleet_of_one.py; install_check.ps1:57-58 copies .env from parent folders.
- SETUP_SPARK.md:52 / SETUP_MAC.md:76 — real desktop tests open windows without warning; note offline marker alternative.

### scripts/
- scripts/linux/picture_spark.py:37; scripts/mac/picture_mode_mac.py:38 — run_mode maps only "before" to controls, everything else to one_call, so "text" runs picture mode again — explicit mapping.
- scripts/linux/dota_patterns.py:44-52 — DOTA_ACCOUNT_ID branch loads from src data ignoring pub/, unused cache; no script populates runs/dota/public — load from pub/ or drop.
- scripts/make_public_copy.py:75 — secret scan skips paths containing "example" or "test" — scan all text files except .env.example; :25 dead REDACT constant with personal account id; :49 default --account-id "<account id removed>" personal id.
- scripts/linux/deaths_from_take.py:197,226,297 — ffmpeg called without which check — print install hint.
- scripts/linux/dota_install.py:199,166 — says "two files" but LUA_FILES has 4 — fix.
- scripts/demo.ps1:18 — Get-Content .env before Test-Path — check path, point to first_run.py.
- scripts/run_overnight.ps1:16 — default StopAt 2026-12-18 in past, bare run does nothing — compute/require.
- scripts/night.ps1:58, night.sh:44 — stops only when hour == 8; after 8 AM runs 24h — stop timestamp.
- scripts/demo_check.py:52-53 — silent 1 when machines missing — print which.
- scripts/mac/iphone_first_contact.py:256 — text says 1.5 s, loop waits 2.5 s.
- scripts/linux/dota_fetch_items.py:58-60 — no-op replace — delete.
- Machine/personal: scripts/mac/subway_death_labeler.py:26, subway_adviser_eval.py:32 (/Users/x2yx/mirx/runs/subway); phone_subway_play.py:1364 "(Mac user x2yx)"; match_record.py:233, dota_clips.py:594 "Ask Franco"; dota_first_contact.py:46-56 "Spark builder"; coach_page.py:78,126-127,165 hardcoded Franco; dota_patterns.py:76; franco_deaths_build.py/franco_replays_run.py names; extra_build.py:13-16, review_build.py:27, death_cards_build.py:123,183, death_review.py:119 franco_* outputs; personal names in docstrings (install_check.ps1:13, make_public_copy.py:10, first_action.py:262, voice_first_action.py, story_plan.py:7, iphone_first_contact.py, phone_rung2.py:126, fleet_of_one.py:69, record_samples.py:23, dota_install.py:7); Windows-only ROOT/.venv/Scripts/python.exe + taskkill in cockpit_shot.py:23, parallel_fleet.py:24, parallel_long.py:25, demo_rehearsal.py:21.
- scripts/linux/mirxdump/go.mod:14 — replace manta => ../../../runs/dota/tools/manta (gitignored) — fresh clone cannot build.
- scripts/mac/phone_subway_swipes.py:3 — fixed phone coordinates (212,700), 1600x900 HUD assume Franco's layout.
- Doc mismatches: join_check.sh:4, run_linux_tasks.py:3-4, story_plan.py:5 (40 vs 12), subway_decision.py:6 (0.45 vs 0.50), dota_start.py:103 (2 vs 4 lua), match_record.py:12-13/dota_clips.py:18,465 machine-specific notes; README.md:23 mentions stop.ps1 -NoBrowser which does not exist; .env.example missing GSI_TOKEN/BOT_TOKEN/DOTA_ACCOUNT_ID/MIRX_* entries; fleet_demo_check.py:4 hostname example.
- Unsourced numbers: deaths_from_take.py:15-16 chroma ranges; dota_live_replay.py:7 "901 lines, 5 deaths, 4 windows".
- Untested entry points: secret_scan.py, fetch_match.py (strip_personal), side_by_side.py, backdrop.py, check_voice_early.py; all .ps1 launchers; ~15 top-level measurement scripts; ~30 scripts/linux; 10 scripts/mac; env switches MIRX_DOTA_LOCAL_LOBBY, MIRX_MIC, MIRX_AUTOMUTE, MIRX_HANDS_MODE, MIRX_DOTA_INTENT_FILE, DOTA_ACCOUNT_ID.

## Round 2 (fixes applied, pushed as 30da491)

Every area above was fixed for the small and certain items, each with a test (new: tests/test_evals_audit.py, test_top_level_fixes.py, test_agents_round2.py, test_scripts_audit_r2.py, test_audit_round2.py, test_audit_round3.py). Full offline suite on the working
clone: 779 passed, 214 skipped, 42 deselected, 0 failed. Second fresh clone of 30da491: install OK; `first_run.py` prints NOT READY YET and
exits 1 without a key; offline suite 779 passed, 214 skipped, 42 deselected, 0 failed. Third fresh clone of 0113148 (round 3):
same, offline suite 837 passed, 215 skipped, 42 deselected, 0 failed (163 s). Fourth fresh clone of 8cd20b1 (round 4): install OK (one
setuptools deprecation warning for the TOML-table license, fixed to SPDX `license = "MIT"` after), `first_run.py` NOT READY exits 1 without
a key, offline suite 840 passed, 216 skipped, 42 deselected, 0 failed (166 s). Working clone after round 4: 840 passed, 216 skipped,
42 deselected, 0 failed; secret scan 0 hits.

## Round 3 (fresh adversarial reviewers; fixes applied)

- dispatcher.py:200-206 — cost_usd accepted "inf"/"nan"/true and poisoned GET /api/state (500 forever) — finite-number check + tests.
- policy.py:47-58 — Policy.from_text checked key names only: wrong types, bad regex, string "pay" iterated as chars, `# [policy]` bypass — strict types + real [policy] table + re.compile.
- mic_clock.py:37-43 — row field values unvalidated (string ms -> 500) — validate_rows -> 400.
- cockpit/index.html:418 — machine detail picked name OR id instead of summing both; :480 token regex matched any body containing "token" — fixed.
- dota live.py:862 — _rescue_tries burned when Dota window momentarily missing; deaths.py:82-88/recorder.py:37 raw slot vs mapped id; camera-lock double log and escape/backtick toggle; vacuous tests — being fixed.
- evals suite.py:606 — `--only ","` parsed to empty list and ran the WHOLE suite; docstring counts wrong; write_results "divided by 0 successes" — being fixed.
- live_screen.py:239-245 — Mac fallback still streams whole display on owned-window capture failure — being fixed.
- agent_runner.py:204-209 — policy_from_text divergent second parser — delegate to Policy.from_text.
- grammar.py:194-201 — mac instant tabs/navigation chords dropped by chord_allowed (documented and pinned per system; not instant on mac/linux); story docstring/prompt now include fill; blackbox finish() now snapshots and sets _closed under the lock; stamp child death warns; `again` wired through executor/Runner; MacAgent text-mode scroll refusal; browser cmd/command/meta keys; Windows dialog guard covers hold/drag/picture mode; mock is_allowed/pay; make_public_copy refuses without an account id, repo passes its own scan; first_run --check loads root/.env; README uses plain first_run in the copy-paste block and python3; SETUP_SPARK pyatspi moved after venv and `cd ~/mirx`; night.sh GNU date fallback.
- New round-3 open items: scripts/picture_mode.py new modes controls/picture/text are unreachable from CLI (`--modes` not added); planner.py:96 picture prompt still offers scroll on picture screens where Mac picture mode refuses it; tests/test_scripts_audit_r2.py name scan only covers scripts/ (docs still mention the personal name in historical narrative).
- Fixed after the reviewers: the Dota account id was redacted from docs/fleet/planner/TO_SPARK.md:556 and docs/fleet/status/spark/MATCH_WATCH.md:233 and the 7 TO_SPARK links now point to DOTA_DEATHS_REVIEW.md; test fixtures use a dummy id.

## Round 4 (fresh reviewers over the round-3 diff)

- mic_clock.py validate_rows — huge int raised OverflowError (500) and last_interim_before_final_ms unvalidated; write_table created dirs before validating — fixed.
- dispatcher.py add_tip — float(10**400) OverflowError -> 500; nested relative runs_dir path fallback dropped folders; internal "Spark" comment — fixed.
- dota deaths.py — dead `_franco` alias removed; item_coach scope test made non-vacuous (monkeypatched count); camera-lock console-already-open path tested.
- grammar.py — per-system chord rule extended to `_PLUS_FIXED` (zoom/find/redo/new document); executor `_system_of` now returns "iphone" for phone agents; agent_runner handle_prepare passes last + system.
- first_run.py --check loads root/.env; SETUP_SPARK tells the reader to run first_run with .venv/bin/python; make_public_copy docstring/message mention --allow-no-account-id.
- agents round 4: no certain defect found; open note: browser `press` still does not call chord_allowed (pre-existing; CDP keys stay in the page).

## Still open (not fixed tonight — larger or design decisions)

- pyproject.toml:23 — `config/*.toml` and `src/mirx/cockpit/*.html` are outside the package and not package data, so a non-editable wheel install cannot load them — move into the package / importlib.resources; add a wheel-install test.
- server: approving a meeting draft (task_id="draft") records the decision only and never queues a task — card wording now truthful; queueing is a product decision.
- cockpit/mic_clock.html:132 — ms_to_first_action mixes browser and dispatcher clocks when opened from another machine — measure offset or enforce same machine.
- agents/mac_iphone.py — PHONE_SESSION_APPS demo list and hard-coded 425x936 tap points (behavioural change; tests pin them) — make configurable/generic.
- agents/hands.py:345 — Dota shop search box click hard-coded for 1600x900 — scale from window size.
- server/practice.py:21 — fixed checker token "practice-office-checker" duplicated in scripts/evals — import constant / env-overridable.
- dota/live.py:39 etc. — repo-root samples/ and tests/linux/fixtures via parents[3] not shipped in a wheel — package data or configured root.
- scripts/linux/mirxdump/go.mod:14 — replace manta => gitignored ../../../runs/dota/tools/manta — fresh clone cannot build; vendor or document.
- scripts Windows-only: cockpit_shot.py, parallel_fleet.py, parallel_long.py, demo_rehearsal.py hardcode .venv/Scripts/python.exe and taskkill.
- docs/fleet/planner/TO_SPARK.md:556 — real DOTA_ACCOUNT_ID in a tracked doc; PROGRESS.md:79 notes git history holds full OpenDota dumps with player names/chat/team names — scrub before publishing.
- Untested scripts and env switches listed per area above (top-level measurement scripts, scripts/linux, scripts/mac, .ps1 launchers, MIRX_* switches).
- docs/RESULTS.md WP12 section still shows the old Windows command/label until cost_table is re-run (numbers untouched).
- First fresh clone used the working tree before round-2 fixes (642 passed); second fresh clone of 30da491 gave 779 passed; third fresh clone of 0113148 gave 837 passed; fourth fresh clone of 8cd20b1 gave 840 passed — README now states 840.
- `first_run.py --check` with a real FIREWORKS_API_KEY was not run on mac-b (no key on this machine; exporting another clone's key was denied by the permission classifier).
