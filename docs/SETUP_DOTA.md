# Dota 2 setup on the Spark (local lobbies and bot matches only)

These are the steps for Franco on the DGX Spark (Linux, user `darkstar`). Nothing here joins public
matchmaking or plays against people. Mirx never starts Steam or Dota 2; you do, in a **local lobby
with bots**.

What was tested on 2026-12-18 without the game: the whole loop on the simulator
(`scripts/linux/dota_sim_e2e.py`, `dota_start.py --sim`), the one-command service, the coach page
in Playwright, and the **exact install paths** below by listing the installed game files
(`dota_start.py --check`). What was **not** tested: the Lua files running inside the game and the
game posting GSI to the receiver, because Mirx never starts Dota. Steps marked **[you]** are the
ones only you can do with the game open.

## What runs where

| Piece | Address / location | Started by |
| --- | --- | --- |
| Receiver + strategist bridge + coach page (one process) | `http://127.0.0.1:8780` | command 1 below |
| Coach page (big text to read beside the game) | `http://127.0.0.1:8780/` | open in your browser |
| GSI receiver the game posts to | `POST http://127.0.0.1:8780/gsi?token=<GSI_TOKEN>` | the game |
| Bot bridge the bot script asks | `POST http://127.0.0.1:8780/intent`, header `X-Bot-Token` | the bot script |
| Game State Integration config | `.../dota 2 beta/game/dota/cfg/gamestate_integration/gamestate_integration_mirx.cfg` | you (step 2) |
| Bot scripts | `.../dota 2 beta/game/dota/scripts/vscripts/bots/` | you (step 3) |
| Match review (after the match) | writes `runs/dota/match_review_<id>.md` | command 3 below |

## 0. Tokens in `.env` (once)

Edit `.env` in the repo root yourself (never paste tokens into a chat, never commit `.env`):

```
GSI_TOKEN=<a long random string you invent>
BOT_TOKEN=<another long random string you invent>
```

If they are absent the services fall back to the local defaults `mirx-gsi` / `mirx-bot`, which is
fine on a loopback-only demo but not for anything shared. Mirx never prints a token: every command
below shows `<GSI_TOKEN>` / `<BOT_TOKEN>` as placeholders.

## 1. One command that starts everything

```
cd ~/mirx
.venv/bin/python scripts/linux/dota_start.py
```

That one process hosts the GSI receiver, the strategist bridge, the coach-tip poller and the page
on `127.0.0.1:8780`, and logs every model call to `runs/dota_coach_page.jsonl`. Leave it running
and open `http://127.0.0.1:8780/` beside the game.

- Nexus `auto` picks one team intent **every 5 seconds** (`--strategy-interval 5`; change with the
  flag). Between calls the bridge answers `cached` with the previous intent, so the bot script can
  ask as often as it likes. Coach tips are at most one every 20 s (`--interval 20`).
- Without the game, `.venv/bin/python scripts/linux/dota_start.py --sim` plays the whole loop on
  the simulator (real Nexus calls, simulated bot, simulated GSI posts) and prints PASS/FAIL.
- `.venv/bin/python scripts/linux/dota_start.py --check` is read-only and prints the exact folders
  on this machine, what exists, and the copy commands.
- `.venv/bin/python scripts/linux/dota_start.py --print-config` prints the GSI config text below.

## 2. Game State Integration config file **[you]**

On this Spark Dota 2 is installed through **snap Steam**. `--check` found (2026-12-18):

```
Steam library:      /home/darkstar/snap/steam/common/.local/share/Steam
Dota folder:        /home/darkstar/snap/steam/common/.local/share/Steam/steamapps/common/dota 2 beta/game/dota
GSI cfg folder:     .../game/dota/cfg/gamestate_integration          (does not exist yet; the cfg folder does)
Bot scripts folder: .../game/dota/scripts/vscripts/bots               (does not exist yet)
Valve example bots: .../game/dota/scripts/vscripts/bots_example       (present, 8 files)
```

1. Create the folder and the file (exact commands for this Spark):

   ```
   D="$HOME/snap/steam/common/.local/share/Steam/steamapps/common/dota 2 beta/game/dota"
   mkdir -p "$D/cfg/gamestate_integration"
   ```

   Create `$D/cfg/gamestate_integration/gamestate_integration_mirx.cfg` with the text from
   `--print-config`, replacing `<GSI_TOKEN>` with the `GSI_TOKEN` value from `.env`:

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

   If your Dota 2 lives in another Steam library, point the same steps at
   `<that library>/steamapps/common/dota 2 beta/game/dota`. Valve's Developer Wiki page "Dota 2
   Game State Integration" answered HTTP 403 from this machine on 2026-12-18; the path above comes
   from the installed game, not from the wiki. `--check` confirms whether the folder and file exist.

2. Start Dota 2 normally **[you]**. In the main menu the page should show posts arriving (`posts`
   on `/status` and in the meta line under the clock). If no posts arrive: check `--check` shows the
   cfg file as present, check the `uri` line has the real `GSI_TOKEN` and port 8780, and check the
   coach page is running on 8780 (`curl http://127.0.0.1:8780/status`). The snap-packaged Steam runs
   Dota in the same network namespace as the desktop, so `127.0.0.1:8780` is reachable from the game;
   this was not tested with the game open (Mirx never starts Dota).

## 3. Bot scripts **[you]**

Valve's bot interface reads Lua bot scripts from the game folder. On this Spark the game ships its
examples in `.../game/dota/scripts/vscripts/bots_example/` (`team_desires.lua`,
`mode_defend_ally_generic.lua`, `hero_selection.lua`, ...); the game does not have a `bots/` folder
yet.

1. Copy the examples into the custom `bots/` folder and put Mirx's two files there:

   ```
   D="$HOME/snap/steam/common/.local/share/Steam/steamapps/common/dota 2 beta/game/dota"
   cp -r "$D/scripts/vscripts/bots_example" "$D/scripts/vscripts/bots"
   cp ~/mirx/src/mirx/dota/strategy_bridge.lua ~/mirx/src/mirx/dota/team_desires.lua "$D/scripts/vscripts/bots/"
   ```

   `team_desires.lua` replaces the example file of the same name. It keeps Valve's five desire
   functions and their return shapes (`UpdatePushLaneDesires`, `UpdateDefendLaneDesires`,
   `UpdateFarmLaneDesires`, `UpdateRoamDesire`, `UpdateRoshanDesire`) and raises the one the
   strategist picked:

   | Mirx intent | Bot behaviour in `team_desires.lua` |
   | --- | --- |
   | `push_lane` | push-lane desires 1.0 on all three lanes |
   | `defend` | defend-lane desires 1.0 |
   | `farm` | farm-lane desires 1.0 |
   | `group` | roam desire 1.0 |
   | `retreat` | push/roam/Roshan 0.0, farm 0.8, defend 0.5 (the bot script's own retreat logic takes over) |
   | `attempt_objective` | Roshan desire 1.0 |

2. `strategy_bridge.lua` posts a compact state to `http://127.0.0.1:8780/intent` every 5 s of game
   time and reads one intent back; unknown, invalid or late answers keep the previous intent
   (`farm` at start). Its getters are guarded with `pcall` and follow the Valve bot API used by the
   examples (`GetBot()`, `GetTeam()`, `GetTeamMember()`, `GetGameTime()`).
   - **Token:** the file has `local BRIDGE_TOKEN = "mirx-bot"`. If you changed `BOT_TOKEN` in
     `.env`, paste the same value there (the file is in your game folder, outside the repo).
   - **HTTP helper:** Valve's example bot scripts ship no HTTP function. `strategy_bridge.lua`'s
     `transport()` uses a global `HTTPRequest(url, "POST", body, headers)` if your bot script
     provides one.
   - **File fallback:** if `HTTPRequest` is missing or returns nil, `strategy_bridge.lua` reads
     `INTENT_FILE` (near the top of the file, default `/home/darkstar/mirx/runs/dota_intent.json`)
     with `io.open`. The coach page (`dota_start.py`) rewrites that file atomically on every
     strategy decision with `{"intent", "clock", "at", "source"}`; override the path with
     `MIRX_DOTA_INTENT_FILE` for the coach page and `INTENT_FILE` in the Lua if the repo lives
     elsewhere. If the game's Lua has no `io` or cannot read the file, the bots keep the previous
     intent (`farm` at start). Whether the game process may read that path is untested; check the
     coach page: a decision changing there is not proof the bot saw it, so watch the bots.
   - Adapt the marked `[ADAPT]` functions (`build_state`, `transport`) to your bot script's own
     getters and HTTP helper if it has them.
   - **Clock:** the posted state clock and the 5 s rate limit use `GetGameTime()`, else the bot's
     own `GetBot():GetGameTime()`, else `os.time()`.
   - Offline checks on 2026-12-18: the harness `tests/linux/lua_bridge_harness.lua` ran both files
     on Lua 5.4 and on Lua 5.1.5 (the game's Lua version; built from source in a scratch folder on
     this Spark) with the Valve API functions stubbed and a fake `HTTPRequest` (12 HTTP calls checked:
     state JSON, every intent's desires, cached answers, unknown answer, nil/error HTTP, missing
     getters, the intent-file fallback, a missing file, a sandbox without `io` and the bot-clock
     rate limit). They have **not** been run inside the game (Mirx never starts Dota 2).

3. The scripted bots keep doing movement, last-hitting and spells; the model only chooses one team
   intent every few seconds. The Lua files are never executed by Mirx.

## 4. Start a local lobby with bots **[you]**

In Dota 2: **Play → Local Lobby** (or a bot match in a private lobby), add bots, start. Before you
record, make sure the words **"Local lobby, Valve bot interface"** are on screen — the lobby screen
and the in-game top bar show the lobby type; keep that visible in the recording so the demo is
clearly bot-only.

Open `http://127.0.0.1:8780/` in a browser window next to the game. It shows, in large type:

- the latest coach tip (text only, no voice),
- **the current team intent** (what the bots are playing),
- **the game clock**,
- **how fast each decision came back**: last and median latency in seconds, and a "Strategy
  decisions" table with one row per call (clock, strategy, source, came back in seconds, served
  model),
- the model calls table: served model, tokens, cost and milliseconds per call.

Checked in Playwright on 2026-12-18 against the running service with the simulator (screenshot
`runs/coach_page_decisions.png`, `/status` in `runs/coach_page_status.json`): intent `retreat`,
clock 13:30, "Decision speed 0.90 s / 0.91 s", 4 strategy decisions at 0.90-1.20 s each.

Tips come from `mirx.dota.coach.LiveCoach` on key events (death, gold swing ≥ 500, item completed)
or every N posts, at most one every 20 seconds with `--interval 20`. Every tip is checked against
the facts in code; a tip that names a hero, item or number not in the facts is dropped and counted
in the ledger (see `runs/dota_spark.json` for the measured rejection rate).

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

If `.env` has `FLEET_URL` and `FLEET_TOKEN` set (the hub's dispatcher), `dota_start.py` /
`coach_page.py` also posts each kept tip to `POST /api/tips` (`source: dota-coach`, clock, text,
served model, cost), so it appears as a card in the phone cockpit. Without them the page works by
itself. Tested against a local dispatcher: the tip arrived in `GET /api/tips` with served model
and cost.
