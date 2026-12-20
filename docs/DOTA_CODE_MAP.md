# Dota code map (src/mirx/dota, scripts/linux)

Written 2026-12-20 by the second Spark session (`machine/spark-b`), reading every file in
`src/mirx/dota/` and `scripts/linux/` plus `scripts/dota_live.py` at commit 23c5833. Nothing was
deleted. "Dead" below means: no caller in `src/`, `scripts/` or `tests/`, or a one-off analysis
script superseded by a later pipeline. Docs that describe the product: `docs/DOTA_COACH.md`,
`docs/SETUP_DOTA.md`, `docs/DOTA_CONTROLS.md`.

Local / private bot lobbies only. Mirx never starts Steam or Dota 2; the game posts Game State
Integration (GSI) to a loopback HTTP service the coach page runs.

## How the pieces fit together

```
Dota 2 (local bot lobby) --GSI POST /gsi--> coach_page.py (127.0.0.1:8780)
   |  bot script strategy_bridge.lua --POST /intent--> coach_page.py
   |                                     --> bridge.Strategist (Nexus auto) -> intent word
   v
live.LiveMatch  (one match object fed by /gsi and /team)
   +-- recorder.sample_from_state -> runs/dota/<match>/samples.jsonl (1 line/s)
   +-- memory.GameMemory -> events.jsonl (item/kill/death events)
   +-- deaths.compute_deaths + death_review.review_match -> death cards (/deaths page)
   +-- watcher.Watcher -> alerts + explain_alert (Nexus auto)
   +-- item_coach.coach_tip -> item tips (Nexus auto)
   +-- hands.Hands -> input events (keys/clicks) when mode is assist/full (rung 0)
   +-- rescue.Rescue -> bounded look-decide-act loop when the fast path is stuck
   +-- blackbox.BlackBox -> runs/dota/<match>/blackbox/trace.jsonl (hash-chained trace)
```

Every model call goes through `mirx.router.Router` with model id `auto`, and every generated tip,
review, alert or answer is checked against the facts it was given by `validator.py` /
`death_review.py` / `item_coach.py`; a rejected answer is dropped, not rewritten.

## src/mirx/dota/ — modules

| File | Lines | What it does | How it is run / used | Dead code or notes |
| --- | --- | --- | --- | --- |
| `__init__.py` | 1 | Package docstring only. | imported | — |
| `bars.py` | 89 | Local pixel read of unit health bars (enemy red, ally green) in a Dota frame; `find_bars`, `pick_target`. | Used by `scripts/linux/dota_screen_calibrate.py` and `tests/linux/test_dota_bars.py`. | Live only through calibration/tests; not called by `live.py`. |
| `blackbox.py` | 113 | Hash-chained JSONL trace writer (`BlackBox`) and `verify()` for hands/scout runs under `runs/dota/<match>/blackbox/`. | Constructed in `live.LiveMatch`. | — |
| `bridge.py` | 404 | HTTP app for the bot script: `POST /intent` (or `/`) with compact bot state -> `Strategist` picks one of `push_lane, defend, farm, group, retreat, attempt_objective`; `parse_intent`; `main()`. | `python -m mirx.dota.bridge` or embedded in `coach_page.py`. Tests: `tests/linux/test_dota_bridge_e2e.py`, `test_dota_strategist_prompt.py`. | — |
| `coach.py` | 156 | Live coach: `facts_from_state`, `key_events`, `LiveCoach`, `validate_tip` — one short tip per interval from Nexus auto (`kind=strategy`). | Used by `coach_page.py`, `death_page.py`, `scripts/dota_live.py`, `dota_spark.py`. | — |
| `death_page.py` | 201 | Renders the `/deaths` HTML page: mini-map SVG from coordinates, health line, facts, review, clips. | Called by `live.py`, `coach_page.py`, `dota_deaths_demo.py`. | — |
| `death_review.py` | 252 | One `auto` call per death window (what happened / moment / three other choices / habit) + one pattern call; strict validation (`validate_review`, `validate_pattern`, `wording_problems`). | Used by `live.py`, `death_page.py`, `watcher.py` (import), `dota_deaths_demo.py`. | — |
| `deaths.py` | 347 | Death windows (60 s before to 5 s after each death, merged if <60 s apart) and all facts computed in code from samples/team table: `zone_name`, `place_name`, `compute_deaths`, `write_deaths`. | Used by `live.py`, `death_page.py`, `watcher.py`, `dota_live_replay.py`, `dota_deaths_demo.py`. | Zone table is approximate until real map coordinates are seen. |
| `gsi.py` | 266 | GSI receiver: token check, rolling state (`StateStore`), `extract`, `extract_players`, `create_app`, `main`. Accepts player and spectator shapes. | `python -m mirx.dota.gsi` or embedded in `coach_page.py`. | — |
| `gsi_sim.py` | 353 | Synthetic GSI posts (`post`, `spectator_post`, `synthetic_match`, `synthetic_spectator_match`, `replay`) and the scripted 15-min Morphling match (`morphling_mid_samples`, 901 samples). | Tests, demos, `dota_live_replay.py`, `dota_match_cycle.py`, `dota_sim_e2e.py`, `dota_deaths_demo.py`, `dota_item_coach_demo.py`, `dota_first_contact_e2e.py`. | Simulator-only helper; not imported by production `live.py`. |
| `hands.py` | 756 | Rung-0 "fast hands": pure decision logic returning action dicts (skill points, buy parts, last hits, camera lock, buy via shop search, key bindings). `Hands`, `skill_actions`, `buy_action`, `lane_actions`, `buy_events`, `camera_lock_events`, `load_bindings`, `default_build_parts`. | Called by `live.py`, `coach_page.py`, `scripts/linux/hands_replay.py`, tests `test_dota_hands.py`, `test_dota_pixels.py`, `test_dota_rescue_blackbox.py`. | Input sending lives in `live.make_dota_sender`, not here. |
| `item_coach.py` | 411 | Item coach for Morphling mid by phase and lane opponent; loads `data/*.json` and `samples/*.json`; `build_order`, `live_facts`, `validate_item_tip`, `coach_tip`. | Called by `live.py`, `hands.py`, `patterns.py`, `dota_item_coach_demo.py`, `dota_patterns.py`. | `mid_games()` has no caller in src/scripts/tests (dead helper; kept). |
| `live.py` | 1298 | P7 `LiveMatch`: one object fed by `/gsi`, `/team`, `/creeps`; samples, deaths, cards, alerts, item tips, hands queue, watchdog, rescue, blackbox, reviews worker thread. Also `merge_team_tables`, `clean_team_row`, `make_dota_sender`. | Instantiated by `coach_page.py`, `dota_live_replay.py`, `dota_first_contact_e2e.py`, `dota_pick_morphling.py`, calibration scripts, `dota_match_cycle.py`. | Core of the live path. |
| `memory.py` | 356 | `GameMemory`: change events (`item_gained`, `item_lost`, `kill`, `death`, ...) appended to `runs/dota/<match>/events.jsonl`; queries `inventory_at`, `item_acquired_at`, `deaths_at`, `answer_question` (validator-checked). | Used by `live.py`, `review.py`, `coach_page.py`, `dota_live_replay.py`, tests. | `now_stamp()` has no caller (dead helper; kept). |
| `patterns.py` | 166 | S-P8 "twenty matches, one note": `deaths_in_match`, `counts_from_matches`, `write_note` (one `auto` call, validated). | `scripts/linux/dota_patterns.py`, `tests/test_dota_patterns.py`. | — |
| `pixels.py` | 45 | Pixel reads on the Dota window: `shop_is_open`, `console_is_open` (dark-panel checks). | `live.py` before typing in shop; `tests/linux/test_dota_pixels.py`. | — |
| `recorder.py` | 89 | One sample a second: `sample_from_state`, `append_sample`, `record_samples` -> `runs/dota/<match>/samples.jsonl`. | `live.py`, `tests/test_dota_recorder.py`. | — |
| `rescue.py` | 153 | Rescue path when the fast path is stuck: bounded look-decide-act loop with a picture through auto (`Rescue`, `parse_rescue`, `events_for`). | `live.py`; `tests/linux/test_dota_rescue_blackbox.py`. | — |
| `review.py` | 218 | Match review from finished match data: `build_timeline`, `make_review`, `render_markdown`, `main` (`python -m mirx.dota.review <match json>`). | `scripts/dota_live.py`, `scripts/linux/dota_spark.py`, tests. | — |
| `screen_map.py` | 91 | Homography screen <-> ground for hands (`fit_homography`, `apply_homography`, `invert`, `world_to_screen`) and minimap fit (`fit_minimap`, `world_to_minimap`). | `live.py`, calibration scripts, `tests/linux/test_dota_screen_map.py`. | — |
| `validator.py` | 163 | Fact validator: `allowed_from`, `known_dota_names`, `validate_text` — rejects any hero/item/player/number not in the facts. | `coach.py`, `watcher.py`, `review.py`, `patterns.py`, `memory.py`, `death_review.py`. | — |
| `watcher.py` | 258 | Detectors over the team table (enemy mid missing, enemies grouping, rune, danger on enemy side of river...), 30 s de-duplication; `Watcher`, `place_phrase`, `explain_alert` (one validated auto call). | `live.py`, `dota_match_cycle.py`, `dota_watcher_demo.py`, tests. | — |

### Lua and data files

| File | What it is | Installed by |
| --- | --- | --- |
| `strategy_bridge.lua` (858 L) | Bot-script side: posts compact state to `http://127.0.0.1:8780/intent`, reads back one team intent; async HTTP with timeout and safe fallbacks. Never run inside the game by Mirx; names verified against vendor bot scripts. | `dota_install.py --apply` (with `BOT_TOKEN` patched in). |
| `team_desires.lua` (94 L) | Drop-in replacement for Valve's `bots_example/team_desires.lua`: raises push/defend/farm/roam/Roshan desires for the chosen intent. | `dota_install.py --apply`. |
| `hero_selection.lua` (80 L) | Replacement for `bots/hero_selection.lua`: same roster, but only picks for bot slots (`IsPlayerBot`), never a human slot. | `dota_install.py --apply`. |
| `ability_item_usage_generic.lua` (42 L) | Group-movement hook: while intent is `group`, bots walk toward a teammate / mid. | `dota_install.py --apply`. |
| `modes/mode_mirx_roam.lua` (53 L), `modes/mode_mirx_push.lua` (47 L) | Optional stronger desires (absolute desire for group/push). | `dota_install.py --apply --stronger-desires` (off by default). |
| `templates/pick_battle_morphling.png`, `pick_name_morphling.png` | Screen templates for `dota_pick_morphling.py`. | — |
| `data/` | `manifest.json` (fetch date), `item_popularity_10.json`, `matchups_10.json`, `benchmarks_10.json`, `recent_matches_10.json`, `matches/*.json` (60 slimmed OpenDota match dumps). Loaded by `item_coach.py`, `patterns.py`. | `scripts/linux/dota_fetch_items.py`, `scripts/linux/slim_dota_data.py`. |

## scripts/linux/ — scripts (and `scripts/dota_live.py`)

### Live path and entry points

| Script | What it does / how to run | Status |
| --- | --- | --- |
| `dota_start.py` | One command for the live bridge: `dota_start.py` starts receiver + bridge + page; `--check` (read-only paths); `--sim` runs `dota_sim_e2e`; `--print-config` prints the GSI cfg with a placeholder token. Also holds `GSI_CONFIG_TEMPLATE` and `find_dota()`. | Live. |
| `coach_page.py` | The one local service on `127.0.0.1:8780` hosting `/gsi`, `/team`, `/creeps`, `/intent`, `/deaths`, `/` status page and live controls. Run: `.venv/bin/python scripts/linux/coach_page.py [--port 8780] [--interval 20] [--every-n-posts 2] [--strategy-interval 5] [--ledger ...]`. | Live (the product). |
| `dota_install.py` | `--check` / `--apply` / `--undo` (plus `--dota-dir`, `--port`, `--manifest`, `--stronger-desires`): copies bots_example, writes the Lua files with `BOT_TOKEN` and the GSI cfg with `GSI_TOKEN`; never prints tokens. | Live (Franco runs it). |
| `dota_first_contact.py` | First-contact check against a running coach page: `dota_first_contact.py [--url http://127.0.0.1:8780] [--timeout 5]` — one PASS/FAIL/WARN line per check. | Live. |
| `match_record.py` | `start [--match] [--display] [--fps]` / `stop` / `status` / `record --dir --match --display --fps`: records the desktop (GStreamer ximagesrc -> VP8/WebM, MP4 if ffmpeg) to `runs/dota/<match>/screen.webm` and writes first-frame wall clock. | Live (optional). |
| `dota_clips.py` | `dota_clips.py <match> [--video FILE --started-at TIME] [--no-burn] [--title-seconds 2] [--root] [--match-data]`: cuts each death window, burns captions, makes `deaths_reel.webm`. | Live (post-match). |
| `dota_live_replay.py` | Simulated proof of the live path through real routes: `[--no-write]`; posts the scripted match to `/gsi` and `/team` of the real coach page app. | Simulator/demo. |
| `dota_match_cycle.py` | One 10x Morphling match through the bridge HTTP endpoint: `[--speed 10] [--interval 5] [--no-write]`. | Simulator/demo. |
| `dota_sim_e2e.py` | Full end-to-end on the simulator: `[--port 18780] [--tick 2] [--ticks 8] [--strategy-interval 5] [--tip-interval 20] [--no-captain] [--ledger] [--out]`; prints `DOTA BRIDGE E2E: PASS/FAIL`. | Simulator/demo. |
| `dota_first_contact_e2e.py` | Simulated first-contact kit test: `[--port 18790]`. | Simulator/demo. |
| `dota_desktop.py` | Look at / act in the running Dota window through `LinuxAgent` with `MIRX_DOTA_LOCAL_LOBBY=1` set for itself: `dota_desktop.py info\|shot\|press\|type\|click [args] [--picture]`. | Live helper (needs game window). |
| `dota_pick_morphling.py` | Clicks the Morphling portrait in the 6-row pick layout and confirms the name panel. Needs `MIRX_DOTA_LOCAL_LOBBY=1`, coach running, game window. | Live helper (needs game window). |
| `dota_hands_calibrate.py` | Fits the screen->ground homography (rung 0c) from right-click move clicks; needs `MIRX_DOTA_LOCAL_LOBBY=1`, coach running, camera lock. | Live helper (needs game window). |
| `dota_minimap_calibrate.py` | Fits world -> minimap pixel from two or three right-clicks on the minimap. | Live helper (needs game window). |
| `dota_screen_calibrate.py` | Fits the near-hero screen map from health bars (`bars.py`). | Live helper (needs game window). |
| `hands_replay.py` | Replays a recorded match's `samples.jsonl` through `hands.py` offline in full mode (no game). | Offline analysis. |
| `dota_spark.py` | S09: runs the coach pipeline on simulated data: `gsi.StateStore` + `LiveCoach` + bridge + match review, prints numbers. | Simulator demo. |
| `../dota_live.py` | WP14-16: live coach tips + strategist + match review on simulated data and a saved public match; writes `docs/RESULTS.md`/figures (hub-owned; use carefully). | Older simulator demo. |

### Demos and measurements (simulator, live `auto`)

| Script | What it does / how to run |
| --- | --- |
| `dota_deaths_demo.py` | `[--runs 10] [--no-write]`: death reviews on the scripted 15-min match, 10 runs. |
| `dota_item_coach_demo.py` | `[--no-write]`: item coach on the scripted match (P6 point 6). |
| `dota_watcher_demo.py` | `[--no-write]`: watcher alerts + explanations on the scripted match. Note: file starts with a UTF-8 BOM (U+FEFF); it still runs in Python 3, harmless. |
| `dota_patterns.py` | `--hero 10 --matches 20 [--no-write]`: S-P8 "why he dies" note from OpenDota match data (his own if `DOTA_ACCOUNT_ID` is set, else 20 pro matches). |
| `dota_fetch_items.py` | `[--matches 20]`: fetch OpenDota item/matchup/benchmark data once into `src/mirx/dota/data/`. |
| `slim_dota_data.py` | One-off: keep only fields the code reads in `data/matches/*.json` (strips names, chat, cosmetics). |
| `run_linux_tasks.py` | `--set tuning\|heldout [--only ids] [--port 8791]`: Linux desktop tasks through the real executor with live auto. |
| `first_action_desktop.py` | `[--runs 4] [--port 18792]`: S11 time-to-first-action for the Linux desktop agent. |
| `live_desktop.py` | Live mode on the Linux desktop (gedit frames through LiveStream -> auto). |
| `live_fleet_check.py` | Live mode through the real runner and local dispatcher on 127.0.0.1. |
| `fleet_of_one.py` | S08: local dispatcher + linux runner + browser runner on 127.0.0.1. |
| `picture_spark.py` | `[--port 18794] [--only ids]`: S10 picture mode vs text mode on the Practice Phone. |
| `voice_keys.py` | `[--app gedit] [--config ...] [--tap-ms 30] [--idle-minutes 10] [--demo]`: F3 voice-to-keys on its own test window (Dota is refused by name). |

### Replay / review research scripts (one-off, historical)

These were written for the S-25..S-79 replay study and the death-review video. Most read
`runs/dota/replays/` dumps that are not in git (git-ignored) and are not wired into the product.
They still run if their input files exist; treat as analysis tools, not dead files to delete.

| Script | What it does |
| --- | --- |
| `dota_replay_selftest.py` | S-25: download/decompress/parse one public replay with `mirxdump`, print counts. |
| `mirxdump/` (Go) | `main.go`, `go.mod`, `README.md`: small Go dumper that turns a `.dem` into JSONL events (`scripts/linux/mirxdump_bin` is built locally, not committed). |
| `morph_study_candidates.py` | S-31: list public high-rank Morphling mid games on current patch -> `runs/dota/replays/study_candidates.json`. |
| `morph_study_public.py` | S-32: find 5 public Morphling games with replays via `/api/publicMatches`. |
| `morph_study_run.py` | S-34: download/decompress/parse those 5 games with mirxdump. |
| `franco_replays_run.py` | S-43: download/decompress/parse Franco's 10 Morphling replays. |
| `morph_death_review.py` | S-38/S-40: per-death timeline review from a parsed replay dump. |
| `death_review.py` | S-40: write `docs/DOTA_DEATH_REVIEW_SAMPLE.md` for the first three Morphling deaths. |
| `franco_deaths_build.py` | S-48: build `docs/DOTA_FRANCO_DEATHS.md` from 1 s stat rows. |
| `deaths_from_take.py` | Find Morphling's deaths in a recorded replay take from the top-bar portraits (`--probe IMAGE`, `--side`, `--slot`, `--x0`, `--icon`). |
| `death_cards_build.py` | S-55..S-57: build death cards, patterns card and closing card from per-death timelines. |
| `review_build.py` | S-79: assemble `runs/dota/review/franco_deaths_review.mp4` from `docs/fleet/planner/death_cards.json` and proven clips. |

## Dead code (kept, not deleted)

- `src/mirx/dota/item_coach.py: mid_games()` — no caller anywhere in `src/`, `scripts/` or `tests/`.
- `src/mirx/dota/memory.py: now_stamp()` — no caller anywhere.
- `src/mirx/dota/gsi_sim.py` is used only by tests/demos/scripts, never by the live service.
- `src/mirx/dota/bars.py` is used only by `dota_screen_calibrate.py` and its test; `live.py` does
  not call it directly.
- `scripts/linux/` historical review scripts above (S-25..S-79) depend on `runs/dota/replays/`
  artifacts that are not in the repo; they are superseded for the product by
  `match_record.py` -> `dota_clips.py` -> `review_build.py`, but are kept for reproducing the
  earlier measurements.
- `scripts/dota_live.py` (repo root of scripts) and `scripts/linux/dota_spark.py` are the
  original simulated-data demos; `coach_page.py` + `dota_sim_e2e.py` / `dota_live_replay.py` are
  the current live and simulated paths.
- `docs/DOTA_DEATH_REVIEW_SAMPLE.md`, `docs/DOTA_FRANCO_DEATHS.md`, `docs/DOTA_MORPH_*.md` are
  generated research notes, not code.

## Tests

- `tests/test_dota*.py`: offline unit tests for deaths, death review, item coach, patterns,
  recorder, watcher, live, bridge helpers (`test_dota.py`).
- `tests/linux/test_dota_*.py`: Linux/Spark-marked tests (bridge e2e, coach page, clips, hands,
  install, lua, memory, pixels, real match, rescue/blackbox, screen map, start, strategist
  prompt, team feed, watcher P6, captain, first contact, modes, item coach afford, target).
- Fixtures: `tests/linux/fixtures/dota/morphling_mid.json` (the scripted 15-minute match).
