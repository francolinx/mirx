# Dota 2 setup on the Spark (local lobbies and bot matches only)

These are the steps for a Linux desktop machine such as the DGX Spark (the tested machine used user `darkstar`). Nothing here joins public
matchmaking or plays against people. Mirx never starts Steam or Dota 2; you do, in a **local lobby
with bots**. Steps marked **[you]** are the ones only you can do with the game open.

What was tested on 2026-12-18/19 without the game: `scripts/linux/dota_first_contact_e2e.py` (real coach page app + scripted match over /gsi, /team and /intent, then `dota_first_contact.py` as a subprocess: all 12 lines PASS, death card on /deaths 9.0 s after the death, exit 0, simulator only), the whole loop on the simulator
(`scripts/linux/dota_start.py --sim`, `scripts/linux/dota_sim_e2e.py`), the Lua files in a harness
with the game's asynchronous request objects on Lua 5.1.5 (`tests/linux/lua_bridge_harness.lua`),
`dota_install.py --check/--apply/--undo` on a temporary fake game tree, the coach page in
Playwright, and the install paths below (`dota_start.py --check`). What was **not** tested: the
Lua files running inside the game and the game posting GSI to the receiver, because Mirx never
starts Dota.

## What runs where

| Piece | Address / location | Started by |
| --- | --- | --- |
| Receiver + strategist bridge + coach page (one process) | `http://127.0.0.1:8780` | step 3 |
| Coach page (big text to read beside the game) | `http://127.0.0.1:8780/` | open in your browser |
| GSI receiver the game posts to | `POST http://127.0.0.1:8780/gsi?token=<GSI_TOKEN>` | the game |
| Bot bridge the bot script asks | `POST http://127.0.0.1:8780/intent` (also `/`), header `X-Bot-Token` or body token | the bot script |
| Game State Integration config | `.../dota 2 beta/game/dota/cfg/gamestate_integration/gamestate_integration_mirx.cfg` | `dota_install.py --apply` |
| Bot scripts | `.../dota 2 beta/game/dota/scripts/vscripts/bots/` | `dota_install.py --apply` |
| First-contact check | `scripts/linux/dota_first_contact.py` | step 5 |
| Match review (after the match) | writes `docs/figures/match_review_<id>.md` by default (section 7 passes `--out runs/dota/match_review_<id>.md`) | section 7 |

## Checklist

### 0. Tokens in `.env` (once)

Edit `.env` in the repo root yourself (never paste tokens into a chat, never commit `.env`):

```
GSI_TOKEN=<a long random string you invent>
BOT_TOKEN=<another long random string you invent>
```

If they are absent the services fall back to the loopback defaults `mirx-gsi` / `mirx-bot`.
Mirx never prints a token: `dota_install.py --apply` writes the real values from `.env` straight
into the installed files, and every command below shows placeholders only.

### 1. Steam launch option **[you]**

In Steam: **Library → Dota 2 → right-click → Properties → General → Launch Options**, enter:

```
-gamestateintegration
```

Without it the game does not post Game State Integration data at all.

### 2. Install the Mirx files **[you]**

```
cd <your clone of mirx>
.venv/bin/python scripts/linux/dota_install.py --check     # read-only: shows paths, changes nothing
.venv/bin/python scripts/linux/dota_install.py --apply     # copies example bots + Mirx Lua + GSI config
```

`--apply` copies Valve's example bots into `.../game/dota/scripts/vscripts/bots/`, writes Mirx's
`strategy_bridge.lua` (with your `BOT_TOKEN` patched in) and `team_desires.lua` beside them, writes
`.../game/dota/cfg/gamestate_integration/gamestate_integration_mirx.cfg` with your `GSI_TOKEN`,
and prints every path it wrote. It also writes `runs/dota_install_manifest.json` in the repo.
`.venv/bin/python scripts/linux/dota_install.py --undo` removes what `--apply` created (and
restores any file it replaced).

On the tested Spark the game was installed through snap Steam; `--check` finds paths like:

```
Steam library:      <home>/snap/steam/common/.local/share/Steam
Dota folder:        .../steamapps/common/dota 2 beta/game/dota
GSI cfg folder:     .../game/dota/cfg/gamestate_integration
Bot scripts folder: .../game/dota/scripts/vscripts/bots
Valve example bots: .../game/dota/scripts/vscripts/bots_example
```

If your Dota 2 lives elsewhere, pass `--dota-dir "<that library>/steamapps/common/dota 2 beta/game/dota"`.

### 3. Start the bridge and open the coach page

```
.venv/bin/python scripts/linux/dota_start.py
```

One process hosts the GSI receiver, the strategist bridge, the coach-tip poller and the page on
`127.0.0.1:8780`, and logs every model call to `runs/dota_coach_page.jsonl`. Leave it running and
open `http://127.0.0.1:8780/` in a browser window beside the game.

- Nexus `auto` picks one team intent every 5 seconds (`--strategy-interval 5`) in the background;
  `/intent` answers at once from the last decision with `seq` and `age_s`.
- Coach tips are at most one every 20 s (`--interval 20`).
- Without the game, `.venv/bin/python scripts/linux/dota_start.py --sim` plays the whole loop on
  the simulator (real Nexus calls, simulated bot, simulated GSI posts) and prints PASS/FAIL.

### 4. Start a local lobby with bots **[you]**

In Dota 2: **Play → Custom Lobby → Create**, then **Edit**:

- **Server Location:** `Local Host`
- **Fill empty slots with bots:** ticked
- **Radiant bot script:** `Local Dev Script`
- **Dire bot script:** `Local Dev Script`
- **Difficulty:** any except `None`

Then start the game. The words **"Local lobby"** / the custom lobby screen stay visible, so the
recording clearly shows this is bot-only. Keep `http://127.0.0.1:8780/` open beside the game.

### 5. First contact check **[you]**

With the game running, in a second terminal:

```
cd <your clone of mirx>
.venv/bin/python scripts/linux/dota_first_contact.py
```

It prints one PASS or FAIL line each, and the next thing to try after a FAIL:

```
PASS  service up — coach page answered on /status
PASS  game state arriving — posts 42, last 0.4 s ago
PASS  bots asking — 18 requests, last 1.2 s ago, 17 req/min
PASS  intent delivered in the last 10 seconds — farm (seq 3, model) 2.1 s ago
```

Within ten seconds of the horn the coach page shows three things: **Game state** posts arriving,
**Bots** connected with requests/min and the last intent delivered, and the **Current team intent**.
In team chat the first bot says `Mirx: <intent>` when the intent changes (at most once every 20 s),
and the Dota console shows lines starting with `[Mirx]` for every decision.

## Symptoms

| What you see | Likely cause | What to do |
| --- | --- | --- |
| No game-state posts (page Game state stays "posts 0", `dota_first_contact.py` FAILs line 2) | Steam launch option missing, or the GSI config file is absent / has the wrong token | Add `-gamestateintegration` to Dota 2's Steam launch options; run `dota_install.py --check` to confirm the cfg file is present; rerun `dota_install.py --apply` if the token changed; restart Dota 2 |
| Bots never ask (page Bots "not connected", FAIL line 3) | Bot script not loaded (lobby bot script not "Local Dev Script" or `bots/` folder incomplete) | In lobby Edit set both teams to `Local Dev Script`; run `dota_install.py --check`; in the Dota console look for lines starting with `[Mirx]` and paste them to the Spark builder |
| Bots ask but nothing changes on the map (Bots connected, intent changes, game looks the same) | Team desires not reaching Valve's default bots | Next step is the stronger mode-desire files (S-N07, shipped off until Saturday shows whether they are needed); tell the Spark builder |
| Bots ask but no `[Mirx]` console line appears | Reply not accepted (token mismatch, or the request object returned non-200) | Rerun `dota_install.py --apply` so the bot token matches `.env`; check the page's Strategy decisions table |
| Bots asked during the pre-game then stopped after heroes spawned; no `/team` post arrived | A team feed error (now caught): the feed runs in its own `pcall`, the intent stream keeps going | In the Dota console look for `[Mirx] team feed error: <text>` and paste that line to the Spark builder; `[Mirx] team feed ok again` means it recovered |
| A bot hero was picked for your slot in hero selection (e.g. Anti-Mage) | Valve's example `hero_selection.lua` picks for every slot, including humans | Rerun `dota_install.py --apply`: Mirx's `hero_selection.lua` calls `SelectHero` only where `IsPlayerBot(id)` is true, so your slot stays open for Morphling |

## What the bot script does

- `strategy_bridge.lua` uses the request object Valve's bot script machine actually has:
  `CreateRemoteHTTPRequest("http://127.0.0.1:8780/intent")` when present, otherwise
  `CreateHTTPRequest(":8780")`. It sets the `X-Bot-Token` header and the raw JSON body (which also
  carries the token), sends asynchronously and never blocks the game thread.
- One request is in flight at a time. If no callback arrives after 3 seconds of game time the
  request is abandoned and the next one may go out; a late callback is ignored. A reply with a
  status other than 200, a broken body, an unknown intent or a `seq` not newer than the last one is
  ignored, and the bots keep their previous intent (`farm` at start).
- The state comes from real Valve bot API names only (`DotaTime`, `GameTime`, `RealTime`,
  `GetTeamPlayers`, `IsHeroAlive`, `GetHeroLevel`, `GetHeroKills`, `GetTower`, `GetBarracks`,
  `GetLaneFrontAmount`, `GetRoshanKillTime`), each inside `pcall`.
- Every request stream runs in its own `pcall` inside `Think`: a failure in the team feed prints
  one `[Mirx] team feed error: <text>` line (at most once every 10 s of game clock, then
  `[Mirx] team feed ok again` when it recovers) and never stops the intent requests or the bot script.
- `hero_selection.lua` replaces Valve's example file of the same name with the same roster, but
  calls `SelectHero` only for slots where `IsPlayerBot(id)` is true: a human player's slot is left
  open so the player picks their own hero (Morphling mid).
- `team_desires.lua` replaces the example file of the same name and maps each intent:

| Mirx intent | Bot behaviour in `team_desires.lua` |
| --- | --- |
| `push_lane` | push-lane desires 1.0 on all three lanes |
| `defend` | defend-lane desires 1.0 |
| `farm` | farm-lane desires 1.0 |
| `group` | roam desire 1.0 |
| `retreat` | push/roam/Roshan 0.0, farm 0.8, defend 0.1 |
| `attempt_objective` | Roshan desire 1.0 |

- **Stronger optional layer (ships off):** if the team desires move Valve's bots only gently,
  `dota_install.py --apply --stronger-desires` also installs `mode_mirx_roam.lua` and
  `mode_mirx_push.lua`, custom modes in Valve's bot-script shape whose `GetDesire()` returns
  `BOT_MODE_DESIRE_ABSOLUTE` while `Mirx.Current()` is `group` or `push_lane`. `--undo` removes
  them. Not run inside the game; harness-tested on Lua 5.1.5.
- Offline checks on 2026-12-18/19: `tests/linux/lua_bridge_harness.lua` ran both files on Lua
  5.1.5 (the game's Lua version) with fake asynchronous request objects whose callbacks fire on a
  later tick: callback never comes, late callback, non-200, broken body, plain-string body,
  neither request function, `CreateRemoteHTTPRequest` nil/throws, missing getters, clock
  fallbacks, team chat rate limit, and a 300-step random callback-timing fuzz. They have **not**
  been run inside the game.

## 6. Voice captain on the coach page

The coach page has a microphone button and a text box. Say or type "push mid", "defend", "group
up", "go Roshan", "back" or "farm": it maps with no model call to one of the six intents and
overrides Nexus for 45 seconds, then Nexus takes over again. The page shows who is deciding
(you or Nexus) and the seconds left, and every override is logged to `runs/dota_overrides.jsonl`.

## 6b. Voice to keys (test window only, not Dota)

`scripts/linux/voice_keys.py` presses one key per spoken command word on a test window it launches itself (gedit, `config/keys.toml`), holding each tap 30 ms, switching off after 10 idle minutes, and refusing whenever the focused window is not its own; Dota is refused by name and is not in the list.
To allow it for a local bot match you would change two lines in `src/mirx/agents/linux_keys.py` (drop `dota` from `FORBIDDEN_APP_WORDS`, add `dota` to `TEST_WINDOW_APPS`), add a `[apps.dota]` word list to `config/keys.toml`, and run `voice_keys.py --app dota`; that is your decision at the screen.

## 7. After the match: review

With the match id from OpenDota (a finished public match you played or watched):

```
.venv/bin/python -m mirx.dota.review --match samples/match_9149377385.json --out runs/dota/match_review_9149377385.md
```

The review is checked by the same fact validator; a rejected review is not shown. Game memory
(`runs/dota/<match>/events.jsonl`) records items gained/lost, kills, deaths, gold and experience
each minute, ability levels and buybacks for both one-player and ten-player (spectator) GSI posts.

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

## What now exists (P7, 07:15 Saturday) and what is still simulator only

- **Connected to a real game:** `dota_start.py` starts `scripts/linux/coach_page.py`, which starts the live match object (`src/mirx/dota/live.py`). Every post to `/gsi` and every table to `/team` feeds it. It reads the game's own field names (`hero.xpos/ypos/respawn_seconds/buyback_cost/max_mana`; `items` slot0-8, teleport0, neutral0 with `empty`; `item_tpscroll`; `player.team_name`), records one sample a second to `runs/dota/<match>/samples.jsonl`, works out deaths, purchases and ability uses from the posts, and 5 game-seconds after a death reviews the window with `auto` and writes the card to `/status` and the `/deaths` page (no `SIMULATED MATCH` banner on your own match).
- **With no bot feed** the team table is your own row from the post only; the facts say `enemy positions: not available (bot feed not connected)`, no enemy hero is named and the watcher detectors that need other heroes stay silent. Everything else (samples, windows, facts, review, card, low-health back alert) works.
- `dota_first_contact.py` prints PASS/FAIL/WARN for: service up, game state arriving, bots asking, intent delivered, his hero and side as read from the game, one sample a second being written, the recorder file, the team feed (`rows N of 10` or WARN) and its field groups seen/not seen, the death card (armed / shown), **the two-minute death test** (his death card on `/deaths` within 10 seconds of the death; walk under the enemy tower once and check this line is PASS), and the first post saved to `runs/dota/first_post.json`.
- **P6 (day session, 19 Dec):** the death review speaks to you in plain words with display names and no coordinates or field names; watcher alerts name the place and stay silent while you are dead; the item coach follows one build order a phase from the sampled games (next item or its components, no repeats, opponent only with 3+ sampled games); scripted deaths fall over 6 s; the death review has its own worker so tips and explains never queue ahead of it.
- Still simulator only: the scripted Morphling match, the death-review and item-coach measurements, the 10x cycle and the Lua harness (never run inside the game). On the Spark: merge `main` before starting `dota_start.py`; the Lua half of S-P2 (the team feed in `strategy_bridge.lua`, sent to `POST /team` or `/` with `kind: "team"`) is in the repo now; S-P9 (screen recording and clips) is merged (section below).


## Recording the death clips (S-P9, Spark)

1. Before the game (or right after the horn): `.venv/bin/python scripts/linux/match_record.py start` — it takes the match id from the coach page when one is running, else names the folder `desktop-<date>-<time>`; pass `--match <id>` to choose. It prints the file and the wall-clock time of the first frame (written to `runs/dota/<match>/screen.json`). The tested Spark had no ffmpeg, so the file is `screen.webm` (GStreamer VP8, 1280x720, 10 fps); with ffmpeg installed it is `screen.mp4` (H.264). Nothing is installed with sudo; `sudo apt install ffmpeg` is the one command if you want MP4.
2. Play the match. Stop afterwards: `.venv/bin/python scripts/linux/match_record.py stop`.
3. Cut the clips and the reel: `.venv/bin/python scripts/linux/dota_clips.py <match>` (if the recorder was started before the first post and landed in `desktop-<date>-<time>`, pass the live match folder as `<match>` or add `--match-data <live-match-folder>`; dota_clips also finds it automatically by first-sample time) writes `death_<n>.webm`, `death_<n>.vtt`, `title_<n>.png/.webm`, `deaths_reel.webm` and `clips.json` in `runs/dota/<match>/`. Another recorder's file works too: `--video <file> --started-at <ISO time of the first frame>`; the tested Spark's GStreamer decodes VP8/VP9/Theora WebM/MKV (no H.264 decoder: convert to WebM with ffmpeg first, or install ffmpeg).

### Driving a replay to the minute before a death (prepared only, S-P10; NOT built)

Dota's console has `demo_gototick <tick>`, which jumps a replay to a tick. A replay ticks 30 times a second (`REPLAY_TICKS_PER_SECOND = 30` in `scripts/linux/dota_clips.py`). The tick for a death at game second `t` is `round(t * 30)`; the minute before it is `round(max(0, t - 60) * 30)`. Example: a death at 4:10 (250 s) is tick 7500; 3:10 (190 s) is tick 5700. `dota_clips.tick_for_second` and `replay_tick_before_death` hold that arithmetic with a test (`tests/linux/test_dota_clips.py::test_replay_tick_arithmetic`). Nothing sends that command: typing in the game's console would mean sending keys to Dota while a replay plays, which is your decision.

## 6b. Letting the Linux agent act in Dota (local bot lobbies only, off by default)

The Linux agent refuses Dota 2 by default. For local bot lobbies only, start it with the flag:

```
MIRX_DOTA_LOCAL_LOBBY=1 .venv/bin/python scripts/linux/dota_desktop.py shot --picture
```

or `LinuxAgent(allow_dota_local_lobby=True)`. With the flag on it attaches to the already-running
Dota 2 window (`dota2` process), reads it through the picture lane and sends single keys, literal
text and clicks inside that window only, after confirming the Dota window is active. It still
refuses to launch Dota 2 or Steam, refuses system chords, and is refused again as soon as the flag
is off. Never use it for matchmaking, public chats, the store or account screens.

`dota_install.py --apply` also writes `ability_item_usage_generic.lua`: while the strategist or the
captain picks `group`, each bot walks to the first team member (so the team actually gathers);
every call is inside `pcall` and it does nothing for any other intent. `strategy_bridge.lua` adds
`desire_calls` and `diag` fields to the intent state for debugging (`/status` `bot.latest_state`).
