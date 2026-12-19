# Dota 2: strategist, live coach and match review

Franco built an earlier Dota 2 coaching agent (Morphling Coach, and before it ReplaySense) that used Game State Integration. Its main unsolved problem was the model inventing hero names. This design carries that lesson: **the model never supplies a fact; it only reasons over facts handed to it.**

## What the demo shows

1. **A short burst of play** on the Spark: scripted bots in a local lobby, with Nexus Auto choosing team strategy. This is the attention-getter and lasts seconds.
2. **Then the useful part:** the coach watching a match and reviewing it afterwards. What went well, the mistakes with timestamps, what to practise.

## Rules

- Local or private lobbies and bot matches only. Nothing here joins public matchmaking or plays against people.
- Game State Integration and replay analysis are official, read-only features; they are fine in any match the player is in or watching.
- Do not launch the game during unattended work. Everything is tested against simulated or recorded data.

## Three parts

### 1. Strategist bridge (`dota/bridge.py`, `strategy_bridge.lua`, `team_desires.lua`)
- The bot script posts a compact state to a local HTTP service; the service asks Nexus Auto (ledger kind `strategy`) once every few seconds (5 s in the coach page service, `--strategy-interval`) for one team intent from a fixed list: push lane, defend, farm, group, retreat, attempt objective. Between calls it answers `cached` with the previous intent.
- The scripted layer does movement, last-hitting and spells at game speed. A model cannot click fast enough and should not try. `team_desires.lua` is a drop-in for Valve's `bots_example/team_desires.lua` and maps each intent to the bot's desire functions (`UpdatePushLaneDesires`, `UpdateDefendLaneDesires`, `UpdateFarmLaneDesires`, `UpdateRoamDesire`, `UpdateRoshanDesire`); install steps are in `docs/SETUP_DOTA.md`. If the bot script has no HTTP helper, `strategy_bridge.lua` falls back to reading `runs/dota_intent.json`, which the coach page rewrites on every decision.
- Unknown, invalid or late answers fall back to the previous intent. Every decision keeps its latency (`Strategist.decisions`, `/stats`), and the coach page shows the current strategy, the game clock and how fast each decision came back.

### 2. Live coach (`dota/gsi.py`, `dota/coach.py`)
- Game State Integration: the game posts JSON to a local endpoint when a config file is placed in the game's `gamestate_integration` config folder. Check Valve's current documentation for the exact path, launch option and fields before writing `docs/SETUP_DOTA.md`; do not rely on memory.
- The receiver keeps a rolling state: clock, hero, level, gold, items, abilities, map events.
- On a timer or on key events (death, big gold swing, item completed), structured facts go to Nexus Auto and one short tip comes back.
- Tips are text on screen. No synthetic voice.

### 2b. Game memory (`dota/memory.py`, part H1)
- The receiver accepts both GSI shapes: one player (`player` + `hero`, when playing) and all ten (`allplayers`, when spectating); missing fields never raise.
- Every change is appended to `runs/dota/<match>/events.jsonl`: `item_gained`/`item_lost`, `kill`, `death` (with `where` from position fields when present), `gold_xp` each minute, `ability_level`, `buyback`.
- `memory.answer_question(text, events)` answers "what did I have at minute 12", "when did I get Blink Dagger" and "when and where did I die" from the timeline; every answer is checked by `validator.py` before it is shown.

### 3. Match review (`dota/review.py`)
- Input: a finished match's data. Easiest source is the OpenDota public API by match id; a local replay parser is a stretch. When `runs/dota/<match_id>/events.jsonl` (game memory) exists, its timeline is joined with the public match data (`--memory-events` overrides the path).
- Build a timeline from the data first, in code: deaths, objectives, gold and experience swings, item timings.
- Ask Nexus Auto for the review over that timeline: what went well, three mistakes with timestamps, three things to practise.
- Every claim carries the data field or timeline row it came from.

## The validator (do this before anything else in Phase D)

- Build the set of allowed names and numbers from the data: heroes, items, players, timestamps, values.
- After every model answer, extract the names and numbers it used and check them against that set.
- Anything not in the data means the answer is rejected and dropped. It is not rewritten by another model call.
- Count rejections in the ledger note and report the rejection rate in `docs/RESULTS.md`.
- Tests must include an answer with a hero that is not in the match, and it must be rejected.

## What to measure

- Strategist: share of valid intents, latency per call, tokens per minute of game.
- Coach: rejection rate, tips per minute, tokens per tip.
- Review: rejection rate, whether each of the three mistakes points at a real timeline row.

## P5 (3:35 AM order): the Morphling mid match, death review, watcher, item coach, patterns (built on the laptop for the Spark, simulator only)

The Spark was still committing only loop cycles after 03:09 (no commit named S-P), so the hub built the plain-Python packages on the laptop: **S-P1, S-P3, S-P4, S-P5, S-P6, S-P7, S-P8**. The Spark keeps **S-P2 (the Lua team feed), S-P9 (screen recording on its desktop) and S-P10 (its Saturday kit)**. Everything below is proven on the simulator / public data only; no Steam or Dota was opened.

**The team table (S-P2 shape, fixed here so the Lua side can match it).** Once a second the Lua bridge sends a small JSON table to the bridge (`POST /team`, or the path-less form with a `kind` field), and the bridge keeps the latest one and serves it on `GET /team`:

```json
[{"player_id": 0, "team": "radiant", "hero": "npc_dota_hero_morphling", "bot": false, "human": true,
  "alive": true, "level": 3, "kills": 0, "deaths": 0, "assists": 0, "x": -729, "y": -729,
  "health": 277, "max_health": 925, "net_worth": 1500, "visible": true,
  "last_seen_s": null, "last_x": null, "last_y": null}]
```

- one row a player (ten rows; Franco's own row has `player_id` 0, `human` true). `team` is `radiant` or `dire`.
- allies (and Franco): `x`, `y`, `health`, `max_health`, `net_worth` always. enemies: `x`, `y`, `health`, `max_health` while `visible` is true; when not visible `visible` is false, `last_seen_s` is the seconds since they were last seen and `last_x`/`last_y` is where. When an enemy comes back into sight, `last_seen_s` still says how long it was unseen (the watcher reads that to say "unseen for 25 s before arriving").
- `lane` (optional, e.g. `"mid"`): the hub's simulator includes it; the watcher falls back to the enemy nearest the mid-lane diagonal when the feed has no `lane`.
- Only the calls listed in `docs/fleet/OVERNIGHT_SPARK.md` S-P2 (each inside `safe`); a missing getter leaves its field out.

**What now exists (all in `src/mirx/dota/`):**
- `gsi_sim.py: morphling_mid_samples()` + `tests/linux/fixtures/dota/morphling_mid.json` (S-P1): the scripted 15-minute match as data, five deaths at 4:10, 8:30, 12:00, 12:40 (shared window) and 14:20.
- `recorder.py` (S-P3): one line a second to `runs/dota/<match>/samples.jsonl` with every section and the team table; a missing field never raises; the GSI config already asks every section at throttle 0.1 s (`--apply` need not be run again).
- `deaths.py` (S-P4): death windows and facts computed in code (zone table approximate, marked so); `tests/test_dota_deaths.py` carries the exact expected values.
- `death_review.py` + `death_page.py` (S-P5, P6 point 3): one `auto` call per window + one pattern call, validator-checked, one retry; `/deaths` page with mini map, health line, facts, review and clip slot (`scripts/linux/dota_deaths_demo.py`). The review speaks to him as "you", uses display names (Tango, Waveform, Town Portal Scroll), no raw distances/coordinates/field names in sentences, and the moment must be a clock time mm:ss in the window. Measured on the Spark 2026-12-19: 10 runs, **40/40 reviews accepted**, 0 rejected, pattern 10/10, median 2.0-3.0 s a review (per run; results in `docs/fleet/status/spark/RESULTS.md`).
- `item_coach.py` + `src/mirx/dota/data/` (S-P6, P6 point 6): OpenDota itemPopularity, matchups, benchmarks and 60 fetched professional Morphling matches (none mid: pooled and labelled). One build order a phase from the sampled games (items bought in that phase by >= 20% of games, ranked by share, components folded into their finished item: start Circlet/Tango/Faerie Fire/Magic Wand; early Power Treads 59/60, Tango 28/60, Magic Wand 22/60, Infused Raindrops 18/60, Vladmir's Offering 13/60; mid Yasha 33/60, Vladmir's Offering 32/60, Town Portal Scroll 24/60, Clarity 16/60, Broadsword 12/60). A tip is about the next item on that order he does not own or one of its components and says what it builds into; the item named must be the cause item; the same item is not suggested twice unless gold fell below its cost and came back; the opponent is named only with >= 3 sampled games against that hero; "affordable" never fires below cost. Measured on the fixture: 7 item calls in 15 min (limit 8), 4/12 rejected, 2 silent, median 853 ms (`scripts/linux/dota_item_coach_demo.py`, results in `docs/fleet/status/spark/RESULTS.md`).
- `watcher.py` + `timers.toml` (S-P7, P6 point 5): five detectors in code (missing, back, go, back, who is ahead) with a validated `auto` explain line; no coordinates in any sentence (place names or plain "back"); nothing fires while he is dead; the fixture scripts one missing moment (Lina unseen 100-116 s -> "Lina missing" at 1:48) and one go moment (Axe with low Sven 150-165 s -> "go, Axe has Sven low" at 2:30); timers ship OFF (UNVERIFIED) (`scripts/linux/dota_watcher_demo.py`).
- `patterns.py` + `scripts/linux/dota_patterns.py` (S-P8): counts in code over the 20 fetched matches, one `auto` note, `death_patterns.md` and `/patterns` on the coach page. Needs Franco: `DOTA_ACCOUNT_ID` in `.env` (never printed) and "Expose Public Match Data" on.
- If the team feed turns out not to work in the real game, the fallback is reading the minimap picture: the agents already read pictures (`screenshot.locate`, `PicturePlanner`), it would need a capture of the minimap corner at 1 Hz, a trained/pointed detector for hero icons, and the same watcher detectors fed from those positions — not built tonight because the game cannot be opened.

## What works with the bot feed and what works without it (P7, 07:15 Saturday)

- **With the team feed (`POST /team` once a second from the Lua side, S-P2):** the full coach: deaths with enemy positions, who was near and who was unseen before arriving, the killers, the watcher detectors (enemy mid missing, back, go, who is ahead) with a validated `auto` explain line, the item coach with the enemy mid named when the samples hold at least 3 games against that hero, and the scoreboard on the coach page.
- **Without the feed (first real game today may have none):** the same /gsi-only path works: samples.jsonl one line a second, death windows and facts from his own hero (health, mana, gold, items, abilities, teleport scroll ready, the zone), the death review, the death card on /status and /deaths, and the low-health "back" alert. The facts carry the line `enemy positions: not available (bot feed not connected)`; no enemy hero is named and the detectors that need other heroes stay silent.
- `dota_start.py` runs `scripts/linux/coach_page.py`, which now starts the live match object (`live.py`): `/status` carries `deaths` (newest first, with the review or "no review this time", ms and served model), `alerts`, `item_tip` and `team`; `/deaths` serves the live match's page once a death is reviewed (a page rendered from the scripted match carries the banner `SIMULATED MATCH`); `/patterns` serves the death-pattern note. `/gsi`, `/team` and `/intent` answer at once whatever the model is doing.
- **S-P2 Lua team feed (Spark, 19 Dec evening):** `strategy_bridge.lua` now sends the table above once a second of game clock on its own async request (`CreateRemoteHTTPRequest("http://127.0.0.1:8780/team")`, else `CreateHTTPRequest(":8780")` to `/` with `kind: "team"`), one request in flight, 3 s game-time timeout, token in the `X-Bot-Token` header and the body. Only the bot API calls listed in `OVERNIGHT_SPARK.md` S-P2 are used, each in `pcall`; a missing getter or nil handle leaves its field out. Enemies that come back into sight keep `last_seen_s`/`last_x`/`last_y` from when they were last unseen. `GetUnitList(UNIT_LIST_ENEMY_HEROES)` is called once per table (at most once a second). The harness (`tests/linux/lua_bridge_harness.lua` on Lua 5.1) covers missing getters, nil handles, the human's hero, an enemy never seen, late/lost callbacks and no transport; measured Think cost 0.0016 ms with the feed on vs 0.0009 ms off (n=2000 each, Lua 5.1). Still simulator/harness only: never run inside the game.
- **S-P9 recording and clips (Spark, 19 Dec evening):** `scripts/linux/match_record.py start|stop|status` records this desktop (GStreamer ximagesrc -> VP8/WebM at 1280x720 10 fps; ffmpeg -> MP4 when installed) to `runs/dota/<match>/screen.webm` and writes the wall-clock time of the first frame to `screen.json`. `scripts/linux/dota_clips.py <match>` maps each death window (S-P4/P7 `deaths/<n>.json`) from game clock to recording seconds through `samples.jsonl`, cuts `death_<n>.webm` (captions from the review in `death_<n>.vtt`, burned in with GStreamer `subtitleoverlay`), makes a 2 s title frame (`Death n of N - m:ss - the last 60 seconds`) and joins `deaths_reel.webm`; `--video <file> --started-at <time>` takes another program's recording. It records only, sends no input, never touches the game. Proof: see RESULTS.md (S-P9).
- Still simulator only: the scripted Morphling match, the death-review measurement and the 10x cycle. On the Spark: merge `main` before starting `dota_start.py`.


## Driving a replay to the minute before a death (prepared only, S-P10; NOT built)

Dota's console has `demo_gototick <tick>`, which jumps a replay to a tick. A replay ticks 30 times a
second (`REPLAY_TICKS_PER_SECOND = 30` in `scripts/linux/dota_clips.py`; verify with the game's own
console if it is ever used). The tick for a death at game second `t` is `round(t * 30)`; the minute
before it is `round(max(0, t - 60) * 30)`. Example: a death at 4:10 (250 s) is tick 7500; 3:10
(190 s) is tick 5700. `dota_clips.tick_for_second` and `replay_tick_before_death` hold that
arithmetic with a test (`tests/linux/test_dota_clips.py::test_replay_tick_arithmetic`).

Nothing sends that command: typing in the game's console would mean sending keys to Dota while a
replay plays, which is Franco's decision. Clips today come from our own desktop recording
(`match_record.py` + `dota_clips.py`). If Franco allows it later, a downloaded replay would be
opened in Dota, the console given `demo_gototick <tick>`, and the same clip cutter pointed at the
recording with `--video <file> --started-at <time>`.
