# Dota 2 setup notes (local lobbies and bot matches only)

Fleetdive's Dota work has three parts: a **strategist bridge** a bot script calls, a **live coach** that reads Game State Integration, and a **match review** from OpenDota data. Nothing here joins public matchmaking or plays against people; bot scripts run only in a local lobby, a bot match or a private lobby with a consenting friend (Valve's bot scripting interface).

Unattended tests run against simulated state (`fleetdive.dota.gsi_sim`) and a saved public match (`samples/match_9149377385.json`). The steps below are for Franco to do with the game open.

## 1. Strategist bridge

```
.venv\Scripts\python.exe -m fleetdive.dota.bridge --port 8761
```

Set `BOT_TOKEN` in `.env` (never commit it). The service listens on `127.0.0.1:8761` only.

- `POST /intent` with header `X-Bot-Token: <BOT_TOKEN>` and a JSON state. Returns `{"intent": "...", "source": "model|cached|fallback"}`.
- Intents: `push_lane`, `defend`, `farm`, `group`, `retreat`, `attempt_objective`.
- At most one Nexus Auto call (`auto`, ledger kind `strategy`) every 10 seconds. Invalid, unknown or failed answers keep the previous intent.

Lua stub: `src/fleetdive/dota/strategy_bridge.lua`. Copy it into the bot script's Lua folder (for OpenHyperAI and the reference `dota2bot` layout that is the script's `bots/` or `lua/` directory; check the script's README), adapt the two functions marked `[ADAPT]` to that script's getters and HTTP helper, and call `FleetdiveThink()` from the bot's think function. The scripted layer keeps doing movement, last-hitting and spells; the model only chooses the team intent.

## 2. Live coach (Game State Integration)

1. Find the game's `game/dota/cfg/gamestate_integration/` folder. Valve's current documentation for Game State Integration is the Developer Wiki page "Game State Integration"; check it for the exact path and launch option for the installed game version — do not rely on memory.
2. Create `gamestate_integration_fleetdive.cfg` there:

```
"Fleetdive Coach"
{
    "uri"       "http://127.0.0.1:8760/gsi?token=<GSI_TOKEN>"
    "timeout"   "5.0"
    "buffer"    "0.1"
    "throttle"  "0.1"
    "heartbeat" "10.0"
    "data"
    {
        "provider" "1"
        "map"      "1"
        "player"   "1"
        "hero"     "1"
        "items"    "1"
        "abilities" "1"
        "events"   "1"
    }
}
```

3. Put `GSI_TOKEN=<long random string>` in `.env` and start the receiver:

```
.venv\Scripts\python.exe -m fleetdive.dota.gsi --port 8760
```

4. In a local lobby, start a bot match. The receiver keeps rolling state (clock, hero, level, gold, items, abilities, kills/deaths, alive, recent events). The coach (`fleetdive.dota.coach.LiveCoach`) asks `auto` for one short tip on key events (death, gold swing >= 500, item completed) or every N posts. Every tip is checked against the facts; a tip that names anything not in the facts is dropped and counted in the ledger. Tips are text only — no synthetic voice.

## 3. Match review

```
.venv\Scripts\python.exe -m fleetdive.dota.review --match samples/match_9149377385.json
```

Fetches nothing itself: pass any OpenDota match JSON (download with `curl https://api.opendota.com/api/matches/<id> -o samples/match_<id>.json`). The timeline is built in code; the review cites the data field for every claim; the validator rejects any hero, item, player or number not in the facts. A sample review is in `docs/figures/match_review_9149377385.md`.

## What was not done unattended

- The game was never launched. No live GSI post from the real client, no Lua run inside a real bot script, and no local lobby match were tested; only simulated posts and one real strategist call on simulated state.
- Fields in a real GSI post vary by game version; `extract()` reads the common ones and leaves missing ones as `None`.
