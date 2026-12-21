# Dota 2: strategist, live coach and match review

An earlier Dota 2 coaching agent (Morphling Coach, and before it ReplaySense) built by the maintainer used Game State Integration. Its main unsolved problem was the model inventing hero names. This design carries that lesson: **the model never supplies a fact; it only reasons over facts handed to it.**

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
- Game State Integration: the game posts JSON to a local endpoint when a config file is placed in the game's `gamestate_integration` config folder. Valve's current documentation is the reference for the exact path, launch option and fields; see `docs/SETUP_DOTA.md` for the tested steps.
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

- one row a player (ten rows; the human player's row has `player_id` 0, `human` true). `team` is `radiant` or `dire`.
- allies (and the human player): `x`, `y`, `health`, `max_health`, `net_worth` always. enemies: `x`, `y`, `health`, `max_health` while `visible` is true; when not visible `visible` is false, `last_seen_s` is the seconds since they were last seen and `last_x`/`last_y` is where. When an enemy comes back into sight, `last_seen_s` still says how long it was unseen (the watcher reads that to say "unseen for 25 s before arriving").
- `lane` (optional, e.g. `"mid"`): the hub's simulator includes it; the watcher falls back to the enemy nearest the mid-lane diagonal when the feed has no `lane`.
- Only the calls listed in `docs/fleet/OVERNIGHT_SPARK.md` S-P2 (each inside `safe`); a missing getter leaves its field out.

**What now exists (all in `src/mirx/dota/`):**
- `gsi_sim.py: morphling_mid_samples()` + `tests/linux/fixtures/dota/morphling_mid.json` (S-P1): the scripted 15-minute match as data, five deaths at 4:10, 8:30, 12:00, 12:40 (shared window) and 14:20.
- `recorder.py` (S-P3): one line a second to `runs/dota/<match>/samples.jsonl` with every section and the team table; a missing field never raises; the GSI config already asks every section at throttle 0.1 s (`--apply` need not be run again).
- `deaths.py` (S-P4): death windows and facts computed in code (zone table approximate, marked so); `tests/test_dota_deaths.py` carries the exact expected values.
- `death_review.py` + `death_page.py` (S-P5): one `auto` call per window + one pattern call, validator-checked, one retry; `/deaths` page with mini map, health line, facts, review and clip slot (`scripts/linux/dota_deaths_demo.py`).
- `item_coach.py` + `src/mirx/dota/data/` (S-P6): OpenDota itemPopularity, matchups, benchmarks and 60 fetched professional Morphling matches (none mid: pooled and labelled); tips validated (item outside the lists rejected, owned item never suggested, "affordable" never below cost) (`scripts/linux/dota_item_coach_demo.py`).
- `watcher.py` + `timers.toml` (S-P7): five detectors in code (missing, back, go, back, who is ahead) with a validated `auto` explain line; timers ship OFF (UNVERIFIED) (`scripts/linux/dota_watcher_demo.py`).
- `patterns.py` + `scripts/linux/dota_patterns.py` (S-P8): counts in code over the 20 fetched matches, one `auto` note, `death_patterns.md` and `/patterns` on the coach page. Needs `DOTA_ACCOUNT_ID` in `.env` (never printed) and "Expose Public Match Data" on.
- If the team feed turns out not to work in the real game, the fallback is reading the minimap picture: the agents already read pictures (`screenshot.locate`, `PicturePlanner`), it would need a capture of the minimap corner at 1 Hz, a trained/pointed detector for hero icons, and the same watcher detectors fed from those positions — not built tonight because the game cannot be opened.

## What works with the bot feed and what works without it (P7, 07:15 Saturday)

- **With the team feed (`POST /team` once a second from the Lua side, S-P2):** the full coach: deaths with enemy positions, who was near and who was unseen before arriving, the killers, the watcher detectors (enemy mid missing, back, go, who is ahead) with a validated `auto` explain line, the item coach with the enemy mid named when the samples hold at least 3 games against that hero, and the scoreboard on the coach page.
- **Without the feed (first real game today may have none):** the same /gsi-only path works: samples.jsonl one line a second, death windows and facts from his own hero (health, mana, gold, items, abilities, teleport scroll ready, the zone), the death review, the death card on /status and /deaths, and the low-health "back" alert. The facts carry the line `enemy positions: not available (bot feed not connected)`; no enemy hero is named and the detectors that need other heroes stay silent.
- `dota_start.py` runs `scripts/linux/coach_page.py`, which now starts the live match object (`live.py`): `/status` carries `deaths` (newest first, with the review or "no review this time", ms and served model), `alerts`, `item_tip` and `team`; `/deaths` serves the live match's page once a death is reviewed (a page rendered from the scripted match carries the banner `SIMULATED MATCH`); `/patterns` serves the death-pattern note. `/gsi`, `/team` and `/intent` answer at once whatever the model is doing.
- **S-P2 Lua team feed (Spark, 19 Dec evening):** `strategy_bridge.lua` now sends the table above once a second of game clock on its own async request (`CreateRemoteHTTPRequest("http://127.0.0.1:8780/team")`, else `CreateHTTPRequest(":8780")` to `/` with `kind: "team"`), one request in flight, 3 s game-time timeout, token in the `X-Bot-Token` header and the body. Only the bot API calls listed in `OVERNIGHT_SPARK.md` S-P2 are used, each in `pcall`; a missing getter or nil handle leaves its field out. Enemies that come back into sight keep `last_seen_s`/`last_x`/`last_y` from when they were last unseen. `GetUnitList(UNIT_LIST_ENEMY_HEROES)` is called once per table (at most once a second). The harness (`tests/linux/lua_bridge_harness.lua` on Lua 5.1) covers missing getters, nil handles, the human's hero, an enemy never seen, late/lost callbacks and no transport; measured Think cost 0.0016 ms with the feed on vs 0.0009 ms off (n=2000 each, Lua 5.1). Still simulator/harness only: never run inside the game.
- Still simulator only: the scripted Morphling match, the death-review measurement and the 10x cycle. On the Spark: merge `main` before starting `dota_start.py`; S-P9's recording and clips are merged (section below).

## P6 (day session, 19 Dec): the coach reads like a coach

- **Death review wording:** the review speaks to you ("you", never the hero's name or he/his); places are named in words ("in the river", "on your side of mid", "in the side lane"); no coordinates, distances or field names ("within 1200", "x=386", "tp_ready"); items and abilities use their display names ("Tango", "Waveform"), never "Item Tango" or "Morphling Waveform"; the facts payload carries a `names` map for the model. The validator stays strict and now also rejects third-person wording, raw keys, coordinates/distances and "Item X". A rejected review shows "no review this time" on the card; the checker's reason goes to the ledger. Unspent gold is a number in the facts and the facts table.
- **Watcher:** alerts name the place ("back, low health, you are in the river"), nothing fires while he is dead, and the explain line is validated for the same wording rules. Hero and side come from the team table (`on_table(clock, rows, hero, side)`), so Dire flips the river and side checks. The fixture scripts one "missing" moment (Lina unseen 8 s from 9:20) and one "go" moment (Axe has Sven low at 10:20); both fire in `tests/test_dota_watcher.py`.
- **Item coach:** one build order a phase from the 60 sampled pro games (items bought in at least 20% of games, ranked by share, printed with counts in `docs/RESULTS.md`); a tip is about the next item on that order he does not own, or one of its components, and must say what it builds into; the item named is the item recorded as the cause; the same item is not suggested twice unless his gold fell below its cost and came back; the lane opponent is named only when the facts hold at least 3 sampled games against that hero (the fixture's Lina has none, so the opponent is left out).
- **Scripted deaths:** health falls over 6 seconds into each death (was full to dead in one second), so the health line and the reviews have something to say.
- **First contact (`dota_first_contact.py`):** lines for his hero and side, one sample a second, the recorder file, the team feed (`rows N of 10` or WARN) and its field groups seen/not seen, the death card, the two-minute death test (his card on `/deaths` within 10 s of the death), and the first post saved to `runs/dota/first_post.json`.
- **Still simulator only:** the scripted match, the death-review and item-coach measurements, the 10x cycle and the Lua harness. The real game has not been seen by this laptop; the first real post's shape will be saved by `dota_first_contact.py` for comparison. S-P9 (screen recording and clips on the Spark) is merged (section below).


## S-P9 recording and clips (Spark, 19 Dec evening; merged by the hub)

- `scripts/linux/match_record.py start|stop|status` records the Spark's desktop (GStreamer ximagesrc -> VP8/WebM at 1280x720 10 fps; ffmpeg -> MP4 when installed) to `runs/dota/<match>/screen.webm` and writes the wall-clock time of the first frame to `screen.json`. `scripts/linux/dota_clips.py <match>` maps each death window (deaths/<n>.json) from game clock to recording seconds through `samples.jsonl`, cuts `death_<n>.webm` (captions from the review in `death_<n>.vtt`, burned in with GStreamer `subtitleoverlay`), makes a 2 s title frame (`Death n of N - m:ss - the last 60 seconds`) and joins `deaths_reel.webm`; `--video <file> --started-at <time>` takes another program's recording. It records only, sends no input, never touches the game. Proof: see RESULTS.md (S-P9). The hub merged this and kept its own P6 code on main (Spark's parallel P6 edits were superseded; see NOTES_FOR_SPARK.md).

## Real match 2 fixes (19 Dec evening): strategist state, Dota target flag, first-contact crash

- **Strategist repeating `farm`:** the strategy system prompt listed the six intents with no criteria, and the state sent to the model had no memory of the previous intent, so the model kept answering `farm`. The prompt now gives a state-based criterion for each intent (heroes alive, kills, towers, lane front, clock, Roshan) and says not to repeat out of habit; every model call carries `previous_intent`. Test: `tests/linux/test_dota_strategist_prompt.py`.
- **Dota 2 as an agent target, behind a flag that is off by default:** `LinuxAgent(allow_dota_local_lobby=True)` or the environment variable `MIRX_DOTA_LOCAL_LOBBY=1` lets the Linux agent attach to the one running Dota 2 window (`dota2` executable, `WM_CLASS` containing `dota2`), read it through the picture lane (`screenshot.observe_image` on an `xwd` window capture) and act inside that window only: single keys, literal printable-ASCII text, clicks inside the window bounds. Without the flag `attach_dota_local_lobby()` is refused; Mirx never launches Dota 2 or Steam; system chords and unsupported characters are refused; every key/click re-checks that the Dota window is active. **Local or private bot lobbies only** — never matchmaking, never a chat other people can read, never the store or account screens. Script: `scripts/linux/dota_desktop.py info|shot [--picture]|press|type|click`. Tests: `tests/linux/test_linux_dota_target.py`.
- **`dota_first_contact.py` KeyError `next`:** `format_report` reads the next step with `.get("next") or DEFAULT_NEXT` and every live check carries one (commit 8185853); test `test_format_report_when_every_check_fails_never_raises`.
- **Captain call of `group`:** `team_desires.lua` maps `group` to `UpdateRoamDesire` `{1.0, GetTeamMember(1)}`; whether the bots actually moved is checked in a real match from the team-feed ally positions before/after the call (recorded in `docs/fleet/status/spark/MATCH_WATCH.md`). The optional stronger layer (`dota_install.py --apply --stronger-desires`) installs `mode_mirx_roam.lua`/`mode_mirx_push.lua` if the default desires are too gentle.

## Real match 4 fixes (19 Dec evening): team table merge, group movement, watcher and unseen killer

- **Team table from both teams:** every bot posts the table with `poster_team` (`radiant`/`dire`). `live.py:merge_team_tables(tables, side)` keeps each team's own row for every player (complete ally stats `x, y, health, max_health, net_worth`) and takes the enemy rows' visibility (`visible`, `last_seen_s`, `last_x`, `last_y`) from our own side's table; our own rows are always `visible: true`. `team_status()` fills his own row's position/health from the latest GSI post, so `/status` and the page show them. Lua omits `net_worth` when `GetNetWorth()` returns -1 (enemy units) and treats a 0,0 last-seen location as no location.
- **Unseen enemy at death:** `deaths.py` says `killer: not known (enemy heroes unseen)` and `no_enemy_near: false` when any enemy was unseen at the death; `no enemy hero near` only when every enemy was visible and far, `not known (bot feed not connected)` without a feed.
- **Watcher:** skips dead enemies for `missing` (a dead hero is not missing); with the merged table the `missing` and `back_low_hp` detectors see real `visible`/`last_seen_s` values and fire in real matches.
- **Group really moves the bots:** `GetBot()` is nil inside `team_desires.lua`, so a move order there never fired (`diag` field in the intent state showed `grp_bot=0`). New `src/mirx/dota/ability_item_usage_generic.lua` is installed by `dota_install.py --apply`: Valve's bot script loads it from the bots folder and calls `AbilityUsageThink`/`ItemUsageThink` for each bot every frame with `GetBot()` set. While `Mirx.Current() == "group"` each living bot calls `bot:Action_MoveToLocation` toward the first team member (fallback: mid lane centre). Proven in match 9156052587: during a captain `group up`, Bloodseeker moved from (-746,-493) to (-7023,-6041) and Crystal Maiden from (5373,-5990) to (-7050,-6094), next to Morphling at (-7104,-6088); spread shrank from 12477x11641 to 429x5007, then the bots returned to their lanes after the 45 s override. `team_desires.lua` also returns `{0,1,0}` (mid) for the lane desires while grouping and counts which desire functions the game calls (`desire_calls` and `diag` in the intent state, shown on `/status` `bot.latest_state`). Harness: `tests/linux/lua_ability_harness.lua`.
