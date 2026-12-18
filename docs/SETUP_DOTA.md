# Dota 2 setup on the Spark (local lobbies and bot matches only)

These are the steps for Franco on the DGX Spark (Linux, user `darkstar`), tested up to the point the
game is needed. Nothing here joins public matchmaking or plays against people. Mirx never starts
Steam or Dota 2; you do, in a **local lobby with bots**.

Everything below was tested on 2026-12-18 with simulated state (`scripts/linux/dota_spark.py`,
`scripts/linux/coach_page.py`): the game was not launched. Steps marked **[you]** are the ones only
you can do with the game open.

## What runs where

| Piece | Address | Started by |
| --- | --- | --- |
| GSI receiver + strategist bridge + coach page | `http://127.0.0.1:8780` | command 1 below |
| Coach page (big text to read beside the game) | `http://127.0.0.1:8780/` | open in your browser |
| Bot script ↔ strategist stub | `POST http://127.0.0.1:8780/intent` | the bot script |
| Match review (after the match) | writes `runs/dota/match_review_<id>.md` | command 3 below |

## 0. Tokens in `.env` (once)

Edit `.env` in the repo root yourself (never paste tokens into a chat, never commit `.env`):

```
GSI_TOKEN=<a long random string you invent>
BOT_TOKEN=<another long random string you invent>
```

If they are absent the services fall back to the local defaults `mirx-gsi` / `mirx-bot`, which is fine
on a loopback-only demo but not for anything shared.

## 1. Start the receiver, bridge and coach page (command 1)

```
cd ~/mirx
.venv/bin/python scripts/linux/coach_page.py --port 8780 --interval 20
```

This one process hosts the GSI receiver (`/gsi?token=<GSI_TOKEN>`), the strategist bridge
(`/intent`, header `X-Bot-Token: <BOT_TOKEN>`) and the page. It reads only its own local state and
logs every model call to `runs/dota_coach_page.jsonl`. Leave it running.

## 2. Game State Integration config file **[you]**

1. Find the game's `gamestate_integration` folder. On a normal Steam Linux install it is:

   ```
   ~/.local/share/Steam/steamapps/common/dota 2 beta/game/dota/cfg/gamestate_integration/
   ```

   Check it exists before creating anything (`ls` the path; the folder can also be under a
   different Steam library, e.g. `.../steamapps/common/dota 2 beta/...`). Valve's Developer Wiki
   page "Dota 2 Game State Integration" is the reference; it answered HTTP 403 from this machine on
   2026-12-18, so the path above was not re-verified against the wiki — confirm the folder with `ls`.

2. Create `gamestate_integration_mirx.cfg` there (put your real `GSI_TOKEN` in the uri):

   ```
   "Mirx Coach"
   {
       "uri"       "http://127.0.0.1:8780/gsi?token=<GSI_TOKEN>"
       "timeout"   "5.0"
       "buffer"    "0.1"
       "throttle"  "0.1"
       "heartbeat" "10.0"
       "data"
       {
           "provider"  "1"
           "map"       "1"
           "player"    "1"
           "hero"      "1"
           "items"     "1"
           "abilities" "1"
           "events"    "1"
       }
   }
   ```

3. Start Dota 2 normally. No special launch option is needed for Dota 2 to read cfg files in that
   folder. In the main menu the page should show posts arriving (`posts` on `/status`).

## 3. Bot script and the Lua stub **[you]**

The Lua stub is `src/mirx/dota/strategy_bridge.lua`. Copy it into the bot script's Lua folder
(for OpenHyperAI or the reference `dota2bot` layout that is the script's `bots/` or `lua/` folder;
check that script's README).

In your copy, set the bridge URL to the coach page (the stub's default is the standalone bridge on
port 8761):

```lua
local BRIDGE_URL = "http://127.0.0.1:8780/intent"
```

Adapt the functions marked `[ADAPT]` to that script's getters and HTTP helper, and call
`MirxThink()` from the bot's think function. The scripted layer keeps doing movement, last-hitting
and spells; the model only chooses one team intent every 10 seconds:
`push_lane | defend | farm | group | retreat | attempt_objective`. Unknown, invalid or late answers
keep the previous intent. The stub is not executed by Mirx; it runs inside the game.

## 4. Start a local lobby with bots **[you]**

In Dota 2: **Play → Local Lobby** (or a bot match in a private lobby), add bots, start. Before you
record, make sure the words **"Local lobby, Valve bot interface"** are on screen — the lobby screen
and the in-game top bar show the lobby type; keep that visible in the recording so the demo is
clearly bot-only.

Open `http://127.0.0.1:8780/` in a browser window next to the game. It shows, in large type:

- the latest coach tip (text only, no voice),
- the current team intent,
- the game clock,
- each model call with served model, tokens, cost and latency.

Tips come from `mirx.dota.coach.LiveCoach` on key events (death, gold swing ≥ 500, item completed)
or every N posts, at most one every 20 seconds with `--interval 20`. Every tip is checked against the
facts in code; a tip that names a hero, item or number not in the facts is dropped and counted in the
ledger (see `runs/dota_spark.json` for the measured rejection rate).

## 5. After the match: review (command 3)

With the match id from OpenDota (a finished public match you played or watched):

```
.venv/bin/python -m mirx.dota.review --match samples/match_9149377385.json --out runs/dota/match_review_9149377385.md
```

The review is checked by the same fact validator; a rejected review is not shown.

## Rules

- Local or private lobbies and bot matches only. Nothing here joins public matchmaking or plays
  against people.
- Game State Integration and replay analysis are read-only and fine in any match you are in.
- No synthetic voice: tips are text on the page.
- Mirx never starts Steam or Dota 2.

## Tips on the phone

If `.env` has `FLEET_URL` and `FLEET_TOKEN` set (the hub's dispatcher), `coach_page.py` also posts each
kept tip to `POST /api/tips` (`source: dota-coach`, clock, text, served model, cost), so it appears as a
card in the phone cockpit. Without them the page works by itself. Tested against a local dispatcher:
the tip arrived in `GET /api/tips` with served model and cost.
