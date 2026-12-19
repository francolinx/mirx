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
