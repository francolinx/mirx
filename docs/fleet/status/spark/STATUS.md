machine: spark
role: spark
user: darkstar
branch: machine/spark
last_commit: S-99/S-98 (this commit; see git log)
stop_time: 2026-12-19 08:00 Eastern (overnight orders, docs/fleet/OVERNIGHT.md); resumed session 2026-12-19 17:11 EST (system clock) after the stop: working the Spark packages the hub left (S-P2 Lua team feed, S-P9 recording/clips, S-P10 kit) until the 20:00 feature freeze
nexus: Claude Code Connection: on, Provider: Fireworks, Model: auto
tests_offline: 486 passed, 166 skipped on `MIRX_LUA=~/.local/bin/lua5.1 .venv/bin/python -m pytest -q tests` (2026-12-19 19:25 EST, final tree: merged main d2ea290 + item-coach affordable fix + Linux X11 focus fix + dota_clips folder fallback)
tests_marked: conformance Linux 8 passed (21.28 s); tests/linux/test_linux_desktop.py + test_linux_live.py 19 passed (30.31 s); heldout Linux 2/2 twice after the X11 focus fix (18:03-18:04: median wall 12.96 s and 11.62 s); dota P6 sets 39 passed
ready_to_merge: yes
requests_open: 0 (#10 and #11 answered by hub 032d920; P6 point 6 superseded by hub code on main)

## Needs Franco

Saturday checkpoints (in this order):

1. **Stop the night launcher** in its terminal (Ctrl+C) if it is still running; after the 20:00 feature freeze only fixes, measurements and documents go in.
2. **Code:** `main` d2ea290 has everything except three small Spark fixes on `machine/spark` (item-coach affordable-check false rejection, Linux window activation after a file dialog, clip folder fallback). Use this `machine/spark` branch (tree clean, offline suite 486 passed / 166 skipped) or `main` once the hub merges it.
3. **Steam launch option:** Library -> Dota 2 -> right-click -> Properties -> General -> Launch Options: add `-gamestateintegration` (no quotes), close the dialog.
4. **In the Spark's `.env`:** add `DOTA_ACCOUNT_ID=<number on your Dota profile>` (never print it) and in Dota's settings turn on "Expose Public Match Data" (for your own 20-match death note; until then the note ran on 20 fetched professional matches).
5. **Install the Mirx bot files:** `.venv/bin/python scripts/linux/dota_install.py --check` (read-only), then `.venv/bin/python scripts/linux/dota_install.py --apply` (copies the example bots, writes `strategy_bridge.lua` + `team_desires.lua` with your `BOT_TOKEN`, writes the GSI cfg with your `GSI_TOKEN`, prints every path). `--undo` removes them.
6. **Start the coach page:** `.venv/bin/python scripts/linux/dota_start.py` and open `http://127.0.0.1:8780/` in a browser beside the game (leave the terminal running).
7. **Start the desktop recording (optional, for clips):** `.venv/bin/python scripts/linux/match_record.py start` before the horn (it takes the match id from the coach page; prints the file and first-frame time). Stop it after the match with `.venv/bin/python scripts/linux/match_record.py stop`.
8. **Dota lobby:** Play -> Custom Lobby -> Create -> Edit: Server Location "Local Host", tick "Fill empty slots with bots", Radiant and Dire bot script "Local Dev Script", Difficulty any except None -> start. Pick Morphling and go mid.
9. **First contact:** in a second terminal `.venv/bin/python scripts/linux/dota_first_contact.py` — one PASS/FAIL/WARN line each for service, game state, bots asking, intent delivered, hero/side, samples, recorder, team feed fields seen/not seen, death card, first post. On a FAIL paste that line and any Dota console line starting with `[Mirx]`.
10. **Two-minute death test:** walk under the enemy tower once on purpose; the death card must appear on `/deaths` within 10 seconds of the death (re-run first contact to see the seconds). Then play to 15 minutes, stop the recorder, open `/deaths`, and cut the clips: `.venv/bin/python scripts/linux/dota_clips.py <match>`.
11. **Your calls at the screen:** (a) whether the bots visibly respond to each intent — the optional stronger layer is `dota_install.py --apply --stronger-desires`; (b) whether voice-to-keys may be pointed at a local bot match (`docs/SETUP_DOTA.md` section 6b; two-line code change, Dota is refused by name today); (c) whether Mirx may send keys to Dota while a replay plays, to jump to the minute before each death with `demo_gototick` (`docs/DOTA_COACH.md` section "Driving a replay to the minute before a death"; nothing is built, tick arithmetic only).
12. **(optional) `sudo apt install ffmpeg`** for MP4 recordings/clips and H.264 input; today's recording is WebM/VP8 via GStreamer, which is installed. `sudo apt install python3-pyatspi` is also optional.
13. **Join the real fleet (Checkpoint 3):** in `.env` set `FLEET_URL=https://<hub laptop Tailscale Serve name>` (no port) and the same `FLEET_TOKEN` as the hub, then `.venv/bin/python scripts/join_fleet_check.py` (last line must be PASS).

# Spark builder status

## Done

- S-99 + S-98 (2026-12-21 11:30 EST, Spark, no screen work after 11:26): Firefox address read into
  `look["address"]` (combo box in "Navigation" tool bar; live + 4 stand-in tests; 17 passed in test_see_linux);
  mic without sudo via `pw-record` (no `pactl`/PortAudio): `sources_from_pw`, `-D pipewire`, no `--raw`, monitor
  linking, partial-read fix, headless `--listen` fix; `--mic-check` lists USB 2.0 Camera Analog Stereo and
  mirx_test.monitor through pw-record; null-sink listen test heard "Open the calculator." (stt 100 ms,
  since_speech_ms 915) and "go on eBay..." (68 ms, 940), "stop" heard as "So"; 38 voice tests passed. `below`
  instrumented (592-779 nodes, 125-221 ms), wheel notch 113-114 pt, Page Down 750 pt; eBay job with below 5/5 done
  (6-8 steps, 16.0-22.7 s); without below blocked by eBay 403 after ~15 loads. Details in VOICE.md. ACK S-100 in
  MATCH_WATCH.md: loop stopped, no calculator/editor window open, stray Chrome/Firefox closed.
- P6 point 3 (death review wording, 2026-12-19 17:47 EST, spark-23a1, simulator only): first 10-run
  measurement 36/40 accepted (rejections: "Teleport"/"Waveformed" wording, moment without mm:ss);
  REVIEW_SYSTEM prompt now names Town Portal Scroll/Waveform and requires moment as mm:ss (validator
  unchanged); rerun **40/40 accepted, 0 rejected**, pattern 10/10, per-run median 1.9-3.0 s a review.
  P6 point 5 verified on the fixture: missing at 1:48, go at 2:30, nothing while dead, no coordinates
  in alert lines. P6 point 7 docs (DOTA_COACH.md, SETUP_DOTA.md) updated with what exists vs
  simulator only.

- P6 point 6 (item coach, 2026-12-19 17:41 EST, spark-23a1, simulator only): one build order a phase
  from the 60 sampled games (share >= 20%, components folded into the finished item; orders in
  RESULTS.md); tips only about the next build-order item or a component, naming the cause item and
  what a component builds into; repeat rule (same item only after gold dipped below cost and came
  back); opponent omitted unless >= 3 sampled games; live.py uses the tracker and resolves the
  opponent id. Fixture: 7 item calls (limit 8), 4/12 rejected (33%), 2 silent, median 853 ms.
  Tests 15 passed (tests/linux/test_dota_item_coach_p6.py 7 + tests/test_dota_item_coach.py 8, one
  hub assertion updated; REQUESTS #11).

- S-P9 (desktop recording + death clips + reel, 2026-12-19 17:28 EST, spark-23a1, simulator only):
  `scripts/linux/match_record.py start|stop|status` (GStreamer ximagesrc -> VP8/WebM 1280x720 10 fps;
  ffmpeg/MP4 when installed; writes first-frame wall clock to `screen.json`), `scripts/linux/dota_clips.py`
  (death window game clock -> recording seconds via `samples.jsonl`; `death_<n>.webm` + clip-relative
  `death_<n>.vtt`, captions burned with `subtitleoverlay`; 2 s title frames; `deaths_reel.webm`;
  `--video <file> --started-at <time>` for another program's recording). Proof end to end: recorded
  274.8 s of this desktop while the scripted Morphling match ran at 1x with the coach page showing;
  death at 4:10 -> clip 65.0 s, death 60.0 s in, captions burned, reel 67.0 s. Tests 8 passed
  (`tests/linux/test_dota_clips.py`). Frame `docs/fleet/status/spark/figures/dota_clip_frame.png`.

- S-P10 (Saturday kit, partial, 17:28 EST): Needs Franco moved to the top of STATUS in the order to do
  them; `dota_first_contact.py` lines now: service, game state, bots asking, intent delivered, hero/side,
  one sample a second, recorder running, team feed rows, team feed field groups seen/not seen, death card
  with seconds from death (want <=10 s), first post saved; `docs/DOTA_COACH.md` replay-driving section
  (prepared only, `demo_gototick` tick arithmetic + test; nothing sends keys to Dota).

- P6 point 5 (watcher fixture moments, 17:25 EST): `watcher_moments` in `morphling_mid.json` (Lina unseen
  100-116 s -> missing at 108; Axe with low Sven 150-165 s -> go at 150); watcher tests 10 passed.

- P6 point 3 (review wording, 17:26 EST): prompt now says speak as "you", display names (Tango, Waveform),
  no raw distances/coordinates/field names in sentences; validator unchanged (10-run measurement pending).

- S-P2 (Lua team feed, 2026-12-19 17:40 EST, spark-23a1, harness/simulator only): `strategy_bridge.lua`
  sends the ten-row team table once a second of game clock on its own async request
  (`CreateRemoteHTTPRequest("http://127.0.0.1:8780/team")`, else `CreateHTTPRequest(":8780")` path-less
  with `kind:"team"`), one in flight, 3 s timeout, token in header and body; allies/human carry
  x/y/health/max_health/net_worth, visible enemies x/y/health/max_health, unseen enemies
  visible=false + last_seen_s/last_x/last_y (kept when they come back into sight); only the S-P2
  bot API calls, each in pcall; `GetUnitList(UNIT_LIST_ENEMY_HEROES)` once a second. Python side:
  path-less `kind:"team"` dispatch added to `bridge.create_app`/`coach_page.py` (POST /team already
  on main from P7). `dota_first_contact.py` prints team feed field groups seen/not seen and a
  recorder-running line. Harness on Lua 5.1: missing getters, nil handle, human hero, never-seen
  enemy, late/lost callbacks, no transport, fuzz; Think timing 0.0016 ms feed on vs 0.0009 ms off
  (n=2000 each). Tests: 30 passed in the dota/lua/team-feed set; new tests/linux/test_dota_team_feed.py.

- S-N08: Linux lane reliability: save/open dialog field + dialog buttons + gedit document and
  non-text controls unmistakable in the observation (with FILE DIALOG hint, ctrl+a hint); live
  frames use hub deadline_s=6.0. Final measured held-out runs: **l04 10/10, l05 10/10**; live
  frame p90 11,571 ms (n=35, 0 deadline_missed). Full suite 303 passed, 106 skipped.

- S-N07: stronger mode desire files (roam + push) reading Mirx.Current(), ships off
  (`dota_install.py --stronger-desires` opt-in), harness-tested on Lua 5.1.5; suite 301 passed,
  106 skipped.

- S-N06: voice to keys F3 on a test window only: `src/mirx/agents/linux_keys.py`,
  `scripts/linux/voice_keys.py`, `config/keys.toml` (gedit word list; Dota refused by name);
  30 ms taps, partial transcript each word once, 10 idle min auto-off, refuses when focused
  window is not our launched test window; real gedit received "hw"; 9 tests; suite 296 passed,
  106 skipped.

- S-N05: game memory H1: `dota/memory.py` (both GSI shapes, events.jsonl per match, validator-
  checked Q&A for inventory/item time/deaths), receiver tolerates missing fields, simulator emits
  both shapes (237 events in sim), review joins memory timeline with public match data; 8 new
  tests; full suite 287 passed, 106 skipped.

- S-N04: voice captain override on coach page: microphone button + text box map phrases (push
  mid, defend, group up, go Roshan, back, farm) with no model call to the six intents, override
  Nexus 45 s then Nexus resumes, decider + countdown shown, every override logged to
  `runs/dota_overrides.jsonl`; Playwright + simulator tests; strategy token cap 400 -> 1500
  (model was hitting the cap and returning empty); full suite 279 passed, 106 skipped.

- S-N03: `scripts/linux/dota_install.py` (`--check` read-only, `--apply`, `--undo` with manifest
  and backups), `scripts/linux/dota_first_contact.py` (4 PASS/FAIL lines + next hint),
  `docs/SETUP_DOTA.md` rewritten as a numbered checklist with a symptoms table; tests 12 passed;
  full suite 272 passed, 106 skipped.

- S-N01/S-N02: `strategy_bridge.lua` rewritten for the game's asynchronous request objects
  (`CreateRemoteHTTPRequest` / `CreateHTTPRequest(":8780")`, one in flight, 3 s game-time timeout,
  token in header and body, no io.open); Python bridge answers at once from last decision with
  `seq`/`age_s`, decides in a background thread, accepts `/intent` and `/` and header-or-body token;
  first team bot chats "Mirx: <intent>" (<=1/20 s), console `[Mirx]` lines; coach page Bot and
  Game state lines; Lua 5.1.5 built at `~/.local/bin/lua5.1`; harness 84 requests + 12 chats + fuzz;
  `dota_start.py --sim` PASS (max rtt 0.003 s, 3 decisions, 0 fallbacks); full suite 260 passed,
  106 skipped.

- S68: main unchanged. `dota_start.py --sim` PASS; `live_desktop.py` PASS (2 frames, 3,961 tokens,
  cost/min $0.041477 extrapolated).

- S67: main unchanged. `live_fleet_check.py` PASS: 3 live frames, 7,397 tokens, $0.007754, task 11.88 s.

- S66: main unchanged (hub loop ended). Held-out Linux tasks **2/2** (l04 4,739 tok / 10.29 s; l05
  15,405 tok / 25.33 s; median 17.81 s).

- S65: SETUP_DOTA updated for the clock fallback and the 12-call Lua harness count (doc-only review
  pass over the real-game steps; paths and commands still match `--check`).

- S64: merged HLOOP74 (main f5df336; hub loop reached its stop time and ended with main pushed; hub
  merged machine/spark ffd28d4; no new Spark requests). Full suite 248 passed, 107 skipped. Spark loop
  continues to its own stop time Saturday 2026-12-19 08:00 EST.

- S63: held-out Linux tasks **2/2** (l04 4,454 tok / 10.09 s; l05 10,466 tok / 15.3 s; median 12.7 s).

- S62: merged HLOOP67 (main e7a98d1; hub merged machine/spark 43b8232; PROGRESS + end-of-day
  summary; no Spark requests). Full suite 248 passed, 107 skipped.

- S61: conformance (linux) 8 passed (20.79 s); `dota_start.py --sim` **DOTA BRIDGE E2E: PASS**.

- S60: merged HLOOP61 (main cc799a1; hub merged machine/spark 65e06cc and 85bce6b; no new Spark
  requests). Full suite 248 passed, 107 skipped.

- S59: held-out Linux tasks run 3 times: 1/2 (l05: planner tried `type #9`, agent refused "not a text
  field"), 1/2 (l04: planner typed the path into the document instead of the save dialog), **2/2**
  (l04 5,100 tok / 14.3 s; l05 10,906 tok / 33.92 s). Both failures were planner/decider loops; agent
  guards answered correctly. Planner variance is higher this afternoon than the morning's 15-run streak.

- S58: merged HLOOP54 (main 910a4c7; planner prompt tweak, hub merged machine/spark 8b92628); full suite
  248 passed, 107 skipped. Live fleet check was flaky after the merge: image calls measured up to 9.7 s,
  so a frame in flight at task end was sometimes missed by the 3 s wait. `stop_live` wait cap raised to
  8 s, and `live_fleet_check.py` now sends a two-step Calculator task (17+25, then clear and 6*7) so
  the stream has time to deliver; 3/3 PASS (2-3 frames, 4,215-5,475 tokens); live_desktop PASS.

- S57: fixed `strategy_bridge.lua` when `GetGameTime()` is missing: the 5 s rate limit used a
  constant 0 clock, so only the first call ever ran. New `game_now()` falls back to the bot's
  `GetGameTime()` and then `os.time()`; used for both the state clock and the rate limit. Harness
  test 14 added (LUA BRIDGE OK: 12 HTTP calls checked on Lua 5.1.5 and 5.4).

- S56: longer Dota simulator match (14 ticks): PASS; 7 model decisions (1.34-2.61 s, farm -> retreat ->
  group -> attempt_objective), 7 cached, 0 fallbacks; dire towers 9 -> 7; `runs/dota_intent.json` holds
  the last decision.

- S55: merged HLOOP51 (main ede2295; hub merged machine/spark c36ae91; no new Spark requests). Full suite
  247 passed, 107 skipped.

- S54: held-out Linux tasks **2/2** (l04 3,014 tok / 11.93 s; l05 10,240 tok / 24.91 s; median 18.42 s).
  Merged HLOOP47 (main 64f9327, docs-only RESULTS/PROGRESS change).

- S53: fixed a live-mode regression found by `live_fleet_check.py` after the hub's HLOOP29 stop change:
  `LiveStream.stop()` no longer waits for an in-flight image call, so a frame captured just before the
  task ended was dropped from the snapshot (1 captured, 0 sent, errors 0, FAIL twice in a row).
  `LinuxAgent.stop_live` now waits up to 3 s for the stream thread to finish before snapshotting
  `last_live`; live_fleet_check PASS (1 frame, 2,060 tokens, 7.78 s), live_desktop PASS (2 frames);
  new test in tests/linux/test_linux_live.py; full suite 247 passed, 107 skipped.

- S52: merged HLOOP46 (main 02cc92e; hub merged machine/spark 65d4eb6; no Spark requests in
  NOTES_FOR_SPARK). Full suite 246 passed, 107 skipped.

- S51: conformance (linux) 8 passed; `dota_start.py --check` still finds the real snap Dota paths and
  reports the GSI cfg folder and `bots/` as MISSING with exact steps; `dota_start.py --sim` PASS.

- S50: Lua harness also run on Lua 5.1.5 (the game's Lua version; built from lua.org source with
  `make posix` in the scratchpad, since the Ubuntu lua5.1 deb is behind ESM auth): **LUA BRIDGE OK**
  on 5.1.5 and 5.4; added harness test 13 (sandboxed Lua with `io = nil` keeps the previous intent).

- S49: merged HLOOP40 (main f3b3101; hub merged machine/spark 4f76202 and mac real-sample work; no Spark
  requests). Full suite 246 passed, 107 skipped.

- S48: held-out Linux tasks run twice: first run 1/2 (l05 FAIL: planner looped 44 steps / 21,497 tokens /
  41.4 s, repeated ctrl+l+enter and clicked a TabItem, never saved the injected file; agent refusals were
  correct); immediate rerun **2/2** (l04 4,846 tok / 9.99 s; l05 8,193 tok / 14.59 s; median 12.29 s).
  Planner variance, not a Linux agent bug.

- S47: Dota real-game fallback: `Strategist(intent_file=...)` (coach page writes `runs/dota_intent.json`
  atomically on every decision; override with `MIRX_DOTA_INTENT_FILE`); `strategy_bridge.lua` reads that
  file with `io.open` when `HTTPRequest` is missing/returns nil (`INTENT_FILE` at top; guarded by pcall;
  missing file keeps previous intent). Lua harness tests 11-12 added (LUA BRIDGE OK); new Python test;
  sim e2e PASS and wrote `{"intent":"farm","clock":660,"source":"model"}`. Docs updated in SETUP_DOTA
  and DOTA_COACH (honest: untested inside the game). Full suite 246 passed, 104 skipped.

- S46: merged HLOOP39 (main 0babab2; mac desktop first-action work, no Spark requests in NOTES_FOR_SPARK).
  Full suite 245 passed, 104 skipped; sim e2e re-check PASS (3 model calls 0.87-1.21 s, 3 cached);
  live desktop re-check PASS (cost/min $0.0436, typed text seen).

- S00 preflight: aarch64 Ubuntu 24.04.5, Linux 7.0.0-1025-nvidia, Python 3.12.3, hostname spark-23a1.
  Desktop session: X11, DISPLAY=:1, ubuntu:GNOME, user `darkstar` (Franco explicitly allowed real
  actuation as darkstar in this desktop session; see DECISIONS.md).
- AT-SPI: `pyatspi` module was missing from the system; the Ubuntu noble python3-pyatspi deb was
  downloaded with `apt-get download` and its pure-python `pyatspi` copied into
  `.venv/lib/python3.12/site-packages/` (no sudo). `toolkit-accessibility` turned on for darkstar.
- S01 observe: allow-list narrowed to gedit + gnome-calculator; real AT-SPI trees recorded under
  `tests/samples/linux/` (gedit main, gedit Save As dialog, calculator main and 42).
- S02 guards: ownership by pid + /proc exe re-check, allow-list refusal, Linux chord guard via
  `guards.chord_allowed(keys, "linux")`, file-dialog path guard inside runs/ (fail closed, Cancel only
  when the name field is unreadable), literal text via EditableText.
- S03 hands: `act` for click/type/press/open/wait; AT-SPI Action and EditableText; X11 synthetic keys
  only for allowed in-app chords and calculator expressions, focus re-checked immediately before.
- S04 saving: note saved as runs/spark_note.txt through the Save As dialog; home and /tmp refused with
  no file created; `close()` kills the process group and leaves no process.
- S05 browser: Playwright Chromium installed; browser tuning set live `auto` 47/47 (numbers in RESULTS.md).
- S06 conformance: 8/8 pass on Linux (`pytest tests/conformance/test_conformance.py -m linux`).
- S07 desktop tasks: `src/mirx/evals/tasks_linux.py` (l01-l03 tuning, l04-l05 held-out) and
  `scripts/linux/run_linux_tasks.py`; tuning 2/3 (l01 flaky from planner prompt, REQUESTS #3),
  held-out 1/2 (l05 blocked on ctrl+o, REQUESTS #4).
- S08 fleet of one: `scripts/linux/fleet_of_one.py` PASS (linux + browser runners through a local
  dispatcher, never-do blocked on both, approval asked and denied); `scripts/fleet_check.py` PASS.
- S09 Dota coach without the game: `scripts/linux/dota_spark.py` ran coach (7 tips kept, 0 rejected),
  bridge (3 model calls, 0 fallbacks, median 1.17 s) and review (validator passed) on simulated data;
  coach page `scripts/linux/coach_page.py` smoke-tested live; `docs/SETUP_DOTA.md` rewritten for the
  Spark. Tips-to-cockpit cards need a hub endpoint (REQUESTS #5).

- S10 picture mode on the Practice Phone: 5/8 picture vs 0/8 text (live `auto`, Practice Phone canvas).
- S11 time to first action: browser 10/10 per condition, best median 1,004 ms (condition 5), p90 1,137 ms;
  Linux desktop 4/4, median 1,842 ms.
- S12 `docs/SETUP_SPARK.md` rewritten as the steps tested on this Spark (X11, darkstar, pyatspi deb
  copy, Playwright Chromium, tests, fleet, Dota pointer).
- S35 Dota bridge end to end on the simulator: `bridge.Strategist` keeps every real decision with its
  latency (`decisions`, `last_latency_s`, `median_latency_s`, in `/stats`); `/intent` is a plain `def`
  so a 1 s strategy call never blocks GSI posts or the page; coach page strategy interval is 5 s by
  default (`--strategy-interval`); `scripts/linux/dota_sim_e2e.py` starts the real coach page process,
  plays a simulated bot match (GSI posts + `/intent` + intents applied to gold/towers/heroes) with
  live `auto`: PASS, 4 model decisions + 4 cached, median 1.112 s, 0 fallbacks, page shows intent,
  clock and decision latency.
- S36 Dota real-game readiness: `scripts/linux/dota_start.py` one command (`--check`, `--print-config`,
  `--sim`, default starts receiver+bridge+page); found the installed game on this Spark (snap Steam,
  `.../dota 2 beta/game/dota`), exact paths in `docs/SETUP_DOTA.md`; `strategy_bridge.lua` rewritten
  against the installed Valve bot API examples (`bots_example/`) with guarded getters and a
  `transport()` hook; new `team_desires.lua` drop-in mapping the six intents to Valve's five desire
  functions; coach page verified in Playwright (`runs/coach_page_decisions.png`: intent, clock 13:30,
  decision speed 0.90 s / 0.91 s, per-decision table); fixed `LiveCoach.should_ask` to enforce
  `min_interval_s` (tips were not rate-limited before).
- S37 live mode on Linux: `LinuxAgent(router=..., live=...)` with `start_live` / `stop_live` /
  `_live_capture`: `xwd -id <xid>` on the active window only, after checking `_NET_WM_PID` equals an
  owned allow-listed pid (fail closed, never a full-screen grab), pure-Python XWD->PNG; LiveStream
  with a 64x64 grid so typing one line counts as a change. Live run `scripts/linux/live_desktop.py`
  (real gedit, live `auto`): PASS, 2 frames sent (initial + after typing), 2,974 tokens, $0.002239
  ($0.001119/frame), 3.85 s, served deepseek-v4p1-flash-1214-ultrafast; text observation still used.
  REQUESTS #7 filed: runner does not pass its router to the agent, so live mode is off under the
  fleet runner until hub wires `agent.router`.
- S38 live mode through the real runner + dispatcher (`scripts/linux/live_fleet_check.py`): PASS —
  Calculator task done in 7.09 s, 2 live frames streamed (3,693 tokens, $0.003652), "live screen"
  gate row, dispatcher `/api/summary` live tile frames=2 $0.08864/min (2.5 s span); `SETUP_SPARK.md`
  section 8 added.
- S39 merged HLOOP29-HLOOP30 (runner now binds its router to the agent, REQUESTS #7 answered): plain
  `Runner` + `LinuxAgent` live check PASS (1 frame, 2,249 tokens, $0.002309, task done 6.25 s); held-out
  Linux tasks 2/2 (thirteenth consecutive, tokens/task 5,826.5, median 11.61 s); full suite 242
  passed, 18 skipped.
- S40 Lua bridge harness: `tests/linux/lua_bridge_harness.lua` ran `strategy_bridge.lua` +
  `team_desires.lua` on Lua 5.4 (downloaded deb, no sudo) with stubbed Valve API + fake HTTPRequest:
  10 HTTP calls checked, PASS; fixed the require name (`/strategy_bridge`). Longer simulator run
  (14 ticks, 42 s): PASS, 7 model decisions with intents farm -> retreat -> group ->
  attempt_objective, 7 cached, median 1.113 s, towers_dire 9 -> 7 after the objective call.
- S41 merged HLOOP31 (hub answer to #7; change-gate default grid now 48x48; Linux keeps 64x64 with
  its measured margin). Checked `dota_start.py` with a local dispatcher: tip card arrived in
  `/api/tips` (source dota-coach, clock 30, served model, cost $0.0003618), intent `farm` at 1.08 s,
  no token in status. Linux tuning l01-l03 3/3 live (tokens/task 2,526.7, median 5.47 s).
- S42 real-game coach guard: `LiveCoach.on_state` now returns no tip outside `GAME_IN_PROGRESS`
  (menus, hero select, post-game) and when the post has no game clock; test added. Held-out Linux
  tasks 2/2 (fourteenth consecutive; tokens/task 6,702.5, median 11.97 s).
- S43 after the coach guard: Dota simulator e2e still PASS (8 ticks, 4 model calls incl. `retreat`,
  median ~0.92 s); conformance (linux) 8 passed; SETUP_DOTA troubleshooting note for no GSI posts;
  corrected test counts in status/results.
- S44 merged HLOOP32 (hub merged machine/spark 7b09193 and machine/mac; no Spark requests); full
  suite 244 passed, 100 skipped (mac tests skipped on Linux).
- S45 held-out Linux tasks 2/2 (fifteenth consecutive; tokens/task 4,980, median 10.93 s).

## In progress

- Franco's priority (18 Dec 11:13, overrides the old loop picks): the Dota bridge until stop time, then
  live mode on Linux. S35 done (bridge end to end on the simulator). Next: S36 one command + exact
  real-game setup steps + coach page readouts; then S37 live mode on Linux. Check main only between
  packages.

## Blockers

- 2026-12-19 18:02 — Steam is open on the desktop (active window "Steam Settings", Franco's session), so Linux desktop tests that launch gedit are paused to avoid disturbing it; held-out Linux suite last passed 2/2 twice (17:52-17:56). Offline, simulator and in-process replay work continue.
- Earlier: None. REQUESTS #9 was fixed by the hub (4d4d97c, merged N13); Linux suite runs again (cycle 19 heldout 2/2, cycle 20 tuning 3/3, cycle 21 heldout 2/2). Hub H08 answered REQUESTS #1-#4; H13 answered #5 (tips endpoint wired into coach_page) and #6 (picture tasks flaky, known).

## Loop cycles

- SLOOP01: merged H08-H12; full suite 204 passed, 18 skipped; dialog walk finds the ctrl+l location
  entry; Linux tuning 3/3 and held-out 2/2 through the real suite (live `auto`).
- SLOOP02: conformance 3x stable (8/8 each, ~20-22 s); added send/delete/pay ownership refusal tests and
  empty-observe test (tests/linux offline 30 passed). Main unchanged (no new hub commits).
- SLOOP03: held-out Linux tasks 2/2 passed again (l04 8.53 s, l05 16.95 s; tokens/task 5,640.5).
- SLOOP05: SETUP_SPARK updated for hub H08 (no pytest ignores, open-file works, suite loads tasks_linux).
- SLOOP34: merged HLOOP18-HLOOP20 (held-out 12/12 on hub); full suite re-run green.
- S36 (package): full suite 232 passed, 18 skipped.
- S37 (package): merged HLOOP25-HLOOP28; full suite 242 passed, 18 skipped; marked desktop 7 and
  conformance 8 passed.
- S38 (package): live runner check PASS; full suite unchanged (242 passed, 18 skipped).
- S39 (package): merged HLOOP29-HLOOP30; plain-runner live check PASS; held-out 2/2.
- S40 (package): Lua bridge harness PASS; longer simulator e2e PASS.
- S41 (package): merged HLOOP31; tips-to-dispatcher via dota_start PASS; Linux tuning 3/3.
- S42 (package): coach guard for non-game GSI states; held-out 2/2.
- S43 (package): simulator re-check PASS; conformance 8 passed.
- S44 (package): merged HLOOP32; full suite 244 passed, 100 skipped.
- S45 (package): held-out 2/2.
- S35 (package): merged HLOOP21-HLOOP24 (Franco's priority change: Dota bridge first on Spark, then
  live mode on Linux); full suite 226 passed, 18 skipped.
- SLOOP33: held-out Linux tasks 2/2 (twelfth consecutive; tokens/task 5,991.5, median 11.7 s).
- SLOOP32: merged HLOOP12-HLOOP13; marked desktop tests 7 passed.
- SLOOP31: merged HLOOP10-HLOOP11 (hub merged machine/spark f940958); offline Linux + Dota tests pass.
- SLOOP30: held-out Linux tasks 2/2 (eleventh consecutive; tokens/task 5,540, median 15.21 s).
- SLOOP29: merged HLOOP07-HLOOP09; secret scan 0 hits.
- SLOOP28: merged HLOOP04-HLOOP06 (picture-mode gate-bypass fix, rubric, fleet rehearsal script);
  full suite 216 passed, 18 skipped.
- SLOOP27: held-out Linux tasks 2/2 (tenth consecutive; tokens/task 10,010, median 17.59 s).
- SLOOP26: merged hub H13; coach_page posts kept tips to dispatcher /api/tips (live check: 1 tip card with
  model and cost); SETUP_DOTA updated; marked desktop 7 passed, conformance 8 passed.
- SLOOP25: picture mode second run 7/8 (was 5/8), text mode 0/8; cost/success $0.006155, median 11.53 s.
- SLOOP24: held-out Linux tasks 2/2 (ninth consecutive; tokens/task 7,402, median 13.39 s).
- SLOOP23: full tuning set 54/62: Linux l01-l03 3/3; browser 51/53 (hub picture tasks p4/p5 failed,
  REQUESTS #6); cost $0.061754; served deepseek-v4p1-flash-1214-ultrafast, glm-5p3.
- SLOOP22: `scripts/linux/run_linux_tasks.py --set tuning --only l02` still passes (tokens 2,777, 5.13 s);
  main unchanged.
- SLOOP21: held-out Linux tasks 2/2 (eighth consecutive; tokens/task 5,735.5, median 10.77 s).
- SLOOP20: full suite `pytest -q tests` 210 passed, 18 skipped; main unchanged.
- SLOOP19: coach page tolerates sparse GSI posts ({} and clock-only) without breaking /status or /;
  test added (tests/linux/test_dota_coach_page.py 5 passed); main unchanged.
- SLOOP18: held-out Linux tasks 2/2 (seventh consecutive; tokens/task 6,464, median 13.95 s).
- SLOOP17: refusal tests for `type` on a non-Textbox and on a non-editable Textbox (tests/linux offline
  30 passed); main unchanged, no hub tips endpoint yet.
- SLOOP16: fleet of one re-run after hub H05-H12 merge: PASS (linux done, browser done, both never-do
  blocked, approval asked and denied); main unchanged.
- SLOOP15: held-out Linux tasks 2/2 (sixth consecutive; tokens/task 6,290.5, median 11.48 s).
- SLOOP14: added offline test that the Lua stub only talks to 127.0.0.1 and names all six intents
  (tests/test_dota.py 10 passed); main unchanged.
- SLOOP13: `scripts/secret_scan.py`: 1 .env secret value checked against history, 0 hits; restored a
  test-generated change to hub-owned docs/figures/cockpit_fleet_390.png.
- SLOOP12: held-out Linux tasks 2/2 (fifth consecutive; tokens/task 5,669, median 12.73 s).
- SLOOP11: coach page rendered in Playwright at 1280x720 (screenshot runs/coach_page.png); readable
  tip/intent/clock/call table; hero shown with display name; tests 4 passed.
- SLOOP10: l01 stability 3/3 after H08 prompt fix (was flaky before).
- SLOOP09: held-out Linux tasks 2/2 (fourth consecutive; tokens/task 4,445.5, median 11.38 s).
- SLOOP08: full suite `pytest -q tests` 207 passed, 18 skipped; main unchanged.
- SLOOP07: added marked desktop test that key-code-like text (`a{ENTER}b~c+d^e%f(g)[h]`) and its path are
  saved literally by gedit through the dialog (passed in 10.77 s); `tests/linux -m linux` 7 passed.
- SLOOP06: held-out Linux tasks 2/2 again (third consecutive; tokens/task 4,373.5, median 10.23 s).
- SLOOP04: coach page live smoke on synthetic posts: 8 posts -> 6 calls, $0.001764 total, 0.8-1.1 s per call,
  /status answered in 2-32 ms; page shows tip, intent, clock, per-call model/cost.

## Resume note

Resumed 2026-12-19 17:11 EST after the 08:00 overnight stop (system clock). Merged origin/main
twice: H16 (1c1cbe1) and d2ea290 (hub H17-H19: own death-review worker queue; hub's P6 points
3/5/6/4/7 on main; answers #10/#11). Branch machine/spark at affe0b6 (19:29 EST), tree clean:
- Merged on main (hub took P6 points 3/4/5/6/7 and the S-P9/S-P2/S-P10 work): S-P2 Lua team feed,
  S-P9 recording + clips/reel + proof, S-P10 first-contact lines + replay tick prep.
- Spark fixes after the merge (on this branch, pushed; hub to merge):
  1. item_coach.py: the affordable check skips a parent named only as builds_into (e.g. "You can
     afford Blade of Alacrity; it builds into Yasha" with gold 1146, Yasha 2000 was falsely
     rejected); prompt tightened (afford only for can_afford items; never name items outside
     allowed_items/builds_into). Fixture rejection rate 30-67% -> 20-33% over runs A-F (7/31
     rejected, 2 item tips each, 5-6 silent). Test tests/linux/test_dota_item_coach_afford.py.
  2. linux.py: _x11_activate_pid (EWMH _NET_ACTIVE_WINDOW, only a window whose _NET_WM_PID is our
     launched pid, X11 only) called from _focus_owned; l05 failed after the Open dialog closed
     because AT-SPI grabFocus does not raise the window under GNOME. Heldout 1/2 -> 2/2 three times
     (final run median 16.82 s; earlier 12.96 / 11.62 s); conformance 8 passed; marked desktop+live
     19 passed; regression test added in tests/linux/test_linux_desktop.py.
  3. dota_clips.py: when the recording folder has no samples/deaths (recorder started before the
     first post), uses the sibling match folder whose first sample is closest to the recording
     start, or --match-data <folder>; test added (clips tests 9 passed).
  4. Earlier Spark-only: bridge strategy max_tokens 4000 -> 8000 (10x cycles 18-19/19 valid, 0
     fallbacks, 451/451 answered); watcher explain payload strips x/y; first-contact success line
     "All checks PASS"; docstrings and docs updated.
- Merged-main measurements (RESULTS.md): live replay all cases 4/4 accepted, /gsi median 2.8 ms,
  real-speed death 4:10 -> card 7.5 s; death review 10 runs 38-40/40 accepted over six sessions
  (237/240 = 99%), pattern 10/10; watcher explain 9/9 (8/9 once), median 922-1,051 ms; item coach
  2 item tips; 10x cycles 451/451 answered, median 1,282-1,642 ms; sim e2e 12 and 30 ticks PASS;
  dota_start --sim PASS; first-contact e2e 12/12 PASS (death card on /deaths 9.0 s); Lua fuzz OK.
- Full offline suite 486 passed / 166 skipped (MIRX_LUA=lua5.1, 19:25 EST).
- Steam is running on the desktop (no Dota); Linux desktop tests work again after the X11 fix
  (heldout 2/2 three times, conformance 8, marked 19).
- Nothing open for the Spark before the 20:00 feature freeze. After the freeze: fixes, measurements
  and documents only. Hub note: next is the real game (dota_install.py --apply, dota_start.py,
  dota_first_contact.py, two-minute death test, paste first_post.json).
Never start Steam or Dota; never drive the game. Results in RESULTS.md, heartbeat in HEARTBEAT.md.
