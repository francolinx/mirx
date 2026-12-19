# Overnight orders: DGX Spark

Read `docs/fleet/OVERNIGHT.md` first. You own what `docs/fleet/CONTRACT.md` says you own. Work the packages in this order. If one takes twice its size, commit what works behind a switch that is off, write what is left in your Resume note, and move on.

At the start of every package: fetch and merge `origin/main`, read `NOTES_FOR_SPARK.md`.

**Changed Saturday 3:10 AM: new orders from Franco. Read these five points, then start S-P1 now. S-P1 to S-P10 (below S-N08) come before the loop.**

1. Franco decided this by voice at about 2:30 AM: he plays **Morphling, mid lane, against bots**; the demo game is the **first 10 to 15 minutes**; the review is about **his own deaths**, each with the 60 seconds before it. Read `docs/DOTA_DEMO_PLAN.md` before you write code. It holds what he asked for, what was checked tonight and what is still unknown.
2. **Read this file again before each package and each loop cycle.** Franco may add more.
3. **Take the time from the system clock** (`date`) whenever you write a time or decide whether to stop. Never estimate it. The stop time is 08:00 by that clock.
4. The rules have not moved. You never start Steam or Dota, never send input to them and never write into the game folder. Everything below is proven on the simulator, the Lua harness and recordings of your own desktop, and every result says so.
5. Proof, not volume. A package is done when its measured table is in your `RESULTS.md` and its tests pass. One of these packages is worth more than thirty more cycles of the old loop.

**Saturday's first test is yours: Dota against bots in a local lobby that Franco starts.** Everything below exists so that the first ten minutes with the game open either work or say exactly what is wrong. You still never start Steam or Dota, never send input to them, and never write into the game folder.

## Why the bots would not hear Nexus today

Found by reading `src/mirx/dota/strategy_bridge.lua` and `docs/SETUP_DOTA.md` on 18 December:

1. **The transport does not exist in the game.** `transport()` calls a global `HTTPRequest(url, "POST", body, headers)` and expects the answer back at once. The bot script machine has no such function. What it has is an asynchronous request object.
2. **The file fallback cannot work.** The bot script machine is a limited Lua 5.1 with no IO functions.
3. **Some state getters are not real names.** `GetGameTime`, `GetTeamPlayersAlive` and `GetTeamGold` appear nowhere in a full working bot script; the clock there is `DotaTime()` and `GameTime()`.
4. **The setup notes miss what the game needs:** the `-gamestateintegration` launch option, and a lobby with Server Location "Local Host", "Fill empty slots with bots" ticked, and both teams' bot script set to "Local Dev Script".

## The call shape the game does have

Confirmed in two working projects, `vendor/Dota-OpenHyperAI-Agent` (`bots/FunLib/llm_gateway.lua`) and https://github.com/2aius/d2ai (`src-client/bots/bot_generic.lua`). Read them for the shape; copy nothing.

- `CreateHTTPRequest(":8780")`: localhost only, and the address is given as a colon and a port.
- `CreateRemoteHTTPRequest("http://127.0.0.1:8780/intent")`: a full address. Present in some builds; test for it with `~= nil`.
- On the request object: `SetHTTPRequestHeaderValue(name, value)`, `SetHTTPRequestRawPostBody("application/json", body)`, then `Send(function(result) ... end)`.
- The callback runs later. `result` is a table with `Body` and `StatusCode`; accept a plain string too.
- d2ai measured 50 to 400 ms a round trip. The game thread must never wait for it.

Check every other game function name you use against `vendor/dota2bot-OpenHyperAI/bots` (run `python scripts/fetch_vendor.py` if `vendor/` is empty) and the game's own `bots_example` folder. A name found in neither goes.

## S-N01. A bridge the game can call, part F5 (90 minutes)

- `strategy_bridge.lua`: asynchronous transport as above. Try `CreateRemoteHTTPRequest` when it exists, otherwise `CreateHTTPRequest(":8780")`. One request in flight. If no callback has come after 3 seconds of game time, allow a new one. Send the token in a header and also in the body. Remove the `io.open` fallback.
- The Python bridge: accept the post on `/intent` and on `/` (the port-only form may not carry a path). Take the token from the header or the body. **Answer at once from the last decision**; decide in the background from the state stream so a request never waits on a model. Include `seq` and `age_s` so the script can drop a stale answer.
- Clock: `DotaTime()`, then `GameTime()`, then `RealTime()`. State from real names only (for example `GetTeamPlayers`, `IsHeroAlive`, `GetHeroLevel`, `GetHeroKills`, `GetTower`, `GetBarracks`, `GetLaneFrontAmount`, `GetRoshanKillTime`), each still inside `pcall`.
- Lua harness: fake request objects whose callbacks fire on a later tick. Cases: callback never comes, comes late, comes with a status other than 200, comes with a broken body, neither function exists. In every case the bots keep their last intent and the script never raises.
- `dota_start.py --sim` still passes, with the simulator calling the bridge the way the game will.

## S-N02. Proof you can see in the game (45 minutes)

- When the intent changes, the first team bot says it in team chat ("Mirx: group"), at most once every 20 seconds. `ActionImmediate_Chat` is used this way in OpenHyperAI; guard it with `pcall`. Every decision also goes to the console with `print("[Mirx] ...")`.
- The coach page gets a bot line: connected or not, seconds since the last request from the bots, requests a minute, the last intent delivered. And a game-state line: posts received, seconds since the last one.
- So within ten seconds of the horn Franco can see three things: game state arriving, bots asking, intent delivered.

## S-N03. Ten-minute setup, written for Franco (45 minutes)

- `scripts/linux/dota_install.py`: `--check` (read-only), `--apply` (copies the example bots to `bots/`, adds Mirx's two files, writes the game-state config with the token from `.env`, prints every path it wrote) and `--undo`. **Franco runs `--apply`. You run only `--check` and the tests.** Test `--apply` and `--undo` against a fake game tree in a temporary folder.
- Rewrite `docs/SETUP_DOTA.md` as a numbered checklist: Steam launch option `-gamestateintegration`; `dota_install.py --apply`; start `dota_start.py`; open the coach page; in Dota: Play, Custom Lobby, Create, then Edit: Server Location "Local Host", "Fill empty slots with bots" ticked, Radiant and Dire bot script "Local Dev Script", any difficulty but None; start the game.
- A table of symptoms: no game-state posts (launch option or config file); bots never ask (script not loaded: check Local Dev Script and the `bots/` folder; ask for the console lines that start with `[Mirx]`); bots ask but nothing changes on the map (team desires not reaching the default bots: next step is S-N07).
- `scripts/linux/dota_first_contact.py`: Franco runs it with the game open. One PASS or FAIL line each for: service up, game state arriving, bots asking, intent delivered in the last 10 seconds; then the next thing to try.

## S-N04. Voice captain (60 minutes)

On the coach page: a microphone button and a text box. "Push mid", "defend", "group up", "go Roshan", "back", "farm" map with no model call to the six intents and override Nexus for 45 seconds, then Nexus takes over again. Show who is deciding (Franco or Nexus) and the seconds left. Log every override. Tests in Playwright and in the simulator.

## S-N05. Game memory, part H1 (90 minutes)

- The receiver accepts both shapes of game state: one player (when playing) and all ten (when spectating). Be tolerant: nothing may raise on a missing field.
- Keep every change on disk as lines in `runs/dota/<match>/events.jsonl`: items gained and lost with the game time, kills, deaths, gold and experience each minute, ability levels, buybacks.
- Questions the coach can answer from it, each answer checked by `validator.py`: what did I have at a given minute, when did I get a given item, when and where did I die.
- Match review joins the public match data with this timeline when both exist.
- The simulator emits both shapes so all of this is tested without the game.

## S-N06. Voice to keys, part F3, on a test window only (60 minutes)

`src/mirx/agents/linux_keys.py` and `scripts/linux/voice_keys.py`: each spoken command word presses its key once, from the partial transcript, using a per-app word list in `config/keys.toml`. A tap holds 30 ms. It switches itself off after 10 idle minutes. **Keys go only to a test window you launched; refuse when the focused window is not yours. Dota is not on the list.** Write in `docs/SETUP_DOTA.md`, in two lines, exactly what Franco would change to allow it for a local bot match, and that it is his decision.

## S-N07. If team desires are not enough (60 minutes)

Team-level desires may move Valve's default bots only gently. Prepare a second, stronger way to carry an intent, still through the bot interface and still switchable off: for example mode desire files for the roam and push modes that read `Mirx.Current()`. Verify each function name as above. Test in the harness. It ships off until Saturday shows whether it is needed.

## S-N08. Linux lane reliability (60 minutes)

The held-out tasks pass about half the time because the planner types the path into the document or tries to type into a button. Inside `linux.py`, make the save dialog's field and the non-text controls unmistakable in the observation. Ten runs each of `l04` and `l05`; the aim is 9 of 10. When the hub's decision deadline is on main, use it for live frames and report p90.

## Franco's 3 AM orders: Morphling mid, the first 15 minutes, the death review

Stay inside what you own: code in `src/mirx/dota/`, scripts in `scripts/linux/`, tests and fixtures in `tests/linux/`, pictures in `docs/fleet/status/spark/figures/` (ask the hub to copy them), words in `docs/DOTA_COACH.md` and `docs/SETUP_DOTA.md`.

## S-P1. The simulator plays Franco's game (45 minutes)

`gsi_sim.py` and the Lua harness get one scripted match, fixed seed, 15 minutes of game time, playable at 1x and at 10x.

- Franco is `npc_dota_hero_morphling`, mid lane, in the player shape (his own hero only), two posts a second. Four allied bots and five enemy bots, with positions that move.
- Four deaths are scripted so that later packages have exact expected answers: (a) 4:10, alone in lane, after 40 seconds under 35% health against the enemy mid; (b) 8:30, three enemies, two of them unseen for 25 seconds before they arrive, no teleport scroll ready; (c) 12:00 and 12:40, which must share one window; (d) 14:20, no enemy hero near (tower and creeps).
- Purchases, last hits, levels and ability cooldowns move as they would in a lane. Write the script as data (`tests/linux/fixtures/dota/morphling_mid.json`), not as branches in code.

This is the fixture for every package below and for the loop.

## S-P2. What the bots can see: the team feed (60 minutes)

As a player, the game state feed carries only Franco's own hero. The bots on his team can report the rest of what his team sees.

- `strategy_bridge.lua`: once a second, as its own request (one in flight, same transport as the intent request), send a small table with one row a player: player id, team, hero name, bot or human, alive, level, kills, deaths, assists. For allies add x, y, health, max health, net worth. For enemies add x, y, health and max health while they are visible; otherwise where and how long ago they were last seen.
- Use only calls that working bot scripts use. Counted tonight in three of them: `GetTeamPlayers`, `GetOpposingTeam`, `GetTeamMember`, `IsPlayerBot`, `GetSelectedHeroName`, `IsHeroAlive`, `GetHeroLevel`, `GetHeroKills`, `GetHeroDeaths`, `GetHeroAssists`, `GetHeroLastSeenInfo`, `GetUnitList(UNIT_LIST_ENEMY_HEROES)`, and on a hero handle `GetLocation`, `GetHealth`, `GetMaxHealth`, `GetLevel`, `GetNetWorth`, `IsAlive`, `GetUnitName`, `GetPlayerID`. Check each against `vendor/` as before. `InstallDamageCallback` and the Roshan and courier callbacks appeared in none of them: do not use them. Every call goes inside `safe`; a call that fails leaves its field out.
- At most one `GetUnitList` call a second. Measure the harness time of one `Think` with the feed on and with it off.
- The Python bridge accepts the table on `POST /team` (and on the path-less form with a `kind` field), keeps the latest one and serves it on `GET /team`. The coach page shows a ten-row scoreboard from it: who is ahead, who has died most.
- Harness cases: a getter missing, a nil handle, the human's hero in the list, an enemy never seen, callbacks late or lost. The script never raises and the bots keep playing.
- Nobody knows yet whether the game returns these values for a human player's hero and for enemy player ids. `dota_first_contact.py` prints, for each group of fields, seen or not seen, so the first minute with the game open settles it.

## S-P3. One line a second: the match recorder (45 minutes)

`runs/dota/<match>/samples.jsonl`: one line a second with the game clock and the wall clock. From the game state: Franco's x, y, health, max health, mana, level, gold (reliable and unreliable), last hits, denies, alive, respawn seconds, buyback, every ability with level, cooldown and can-cast, every item slot including the teleport slot and the neutral slot with cooldown and charges. Plus the latest team table. Check that the config `dota_install.py` writes asks the game for those sections every half second or faster; if you change it, write under Needs Franco that `--apply` must be run again. A 40-minute match stays under 20 MB. A missing field never raises.

## S-P4. Death windows and facts (60 minutes)

For each death of Franco's hero: the window from 60 seconds before it to 5 seconds after. Deaths less than 60 seconds apart share one window. For each window, compute these facts in code (the model computes nothing) into `runs/dota/<match>/deaths/<n>.json`:

- where he died, as coordinates and as a plain zone name from a small table you test (own side of mid, river, enemy side of mid, side lane, jungle); mark the zone table approximate until real coordinates have been seen;
- health and mana at 60, 30, 10 and 5 seconds before and at the death, and the second his health began the fall it never recovered from;
- every enemy: distance to him through the window while visible; when and where each was last seen; how many were within 1,200 units at 10, 5 and 0 seconds; who was unseen, and for how long, before arriving;
- allies within 1,500 units at 10 and 0 seconds;
- what he had: items, unspent gold, teleport scroll ready or not, each ability ready or on cooldown at 10 seconds before and at the death, his level against the enemy mid's;
- what he did in the window: items bought, abilities used, levels gained;
- who killed him: the enemies within 1,200 units at the death whose kills went up; otherwise "no enemy hero near".

Tests carry the exact expected values for the four scripted deaths, the shared window included.

## S-P5. The death review (60 minutes)

- One `auto` call a window (kind `strategy`): the facts go in and four short parts come out. **What happened**, two sentences at most. **The moment**: the clock time in the window when another choice was still open. **Three other choices**, one sentence each. **The habit**, one line. After the last death, one more call for the pattern across this match's deaths, three lines at most.
- `validator.py` checks every hero, item, ability, zone, number and time against the facts. Add ability and zone names to what it knows. A rejected review is retried once and then shown as "no review (rejected)". Count both.
- Page `/deaths` on the coach page, one card a death, in order. Each card has a small map you draw yourself from the coordinates (his path for the 60 seconds, enemy sightings, allies; lines and dots, no game art), a health line, the facts, the review, and the clip when one exists (S-P9), playing in a loop.
- Measure ten runs over the fixture: reviews accepted and rejected, seconds a review, tokens, cost, served model. Save a picture of the page.

## S-P6. Item coach for Morphling mid, by phase and by lane opponent (60 minutes)

- Fetch once from the public OpenDota interface and keep under `src/mirx/dota/data/` with the date fetched: `/heroes/10/itemPopularity` (start, early, mid and late game, counted from professional games; it calls the first 10 minutes early), `/heroes/10/matchups`, `/benchmarks?hero_id=10`, and 20 recent professional matches with Morphling (`/heroes/10/matches`, then `/matches/<id>`, parsed ones only). Morphling is hero id 10 in `samples/heroes.json`. At most one request a second, every answer cached, nothing fetched twice. Remove `personaname`, `account_id` and player names from everything you keep. Add the source to the hub's list through `REQUESTS.md`.
- From the matches where Morphling was mid: purchases with their times in the first 15 minutes, last hits at 5 and 10 minutes, level at 10. Group by the enemy mid hero where there are at least 3 games, otherwise pool them. Print N beside every number.
- Live, the coach knows the phase from the game clock (before the horn; 0 to 10 minutes; 10 to 15 minutes), Franco's gold and items from the game state, and the enemy mid from the team feed or from Franco saying it. A tip may name only an item from the phase list or the sampled purchases that he does not already own, with its cost from `samples/items.json`. It may say he can afford it only when his gold covers the cost.
- Lane opponent: the facts handed to `auto` are the opponent's row from `samples/heroes.json` and the counts from sampled games against that hero when there are at least 3. Label it wherever it is shown: reasoning over hero facts and N sampled games, not a statistics table.
- For this demo the coach talks only about the first 15 minutes: last hits and denies against the sampled medians, regeneration and when to walk back, the next item and when it is affordable, the teleport scroll, the enemy mid missing. At most one tip every 20 seconds. Silence is better than a repeat.
- Tests: an item outside the lists is rejected; an owned item is never suggested; "affordable" never fires below the cost. Measure on the fixture: tips a minute, rejection rate, and seconds from the second that caused a tip to the tip.

## S-P7. The watcher: chances and danger (60 minutes)

Franco asked for something that watches the map all the time. With our bots on his team the map facts arrive in the team feed, exact, every second, with no screen reading.

- Detectors in code, each tested on the fixture, each firing at most once in 30 seconds:
  1. the enemy mid unseen for 8 seconds: "<hero> missing";
  2. two or more enemies closing on him (distance falling over 3 seconds, inside 2,500 units), or side-lane enemies unseen for 15 seconds while he stands on the enemy side of the river: "back";
  3. an ally within 1,800 units has an enemy under 40% health in reach: "go, <ally> has <enemy> low";
  4. he is under 35% health with an enemy visible within 1,500 units and no ally within 1,500: "back";
  5. on request ("who is ahead"), the scoreboard answer from the team table.
- The alert line is built in code, so it is on the coach page within the same second. In parallel one `auto` call adds one line of why and what to do; if the validator rejects it the alert stands alone. Measure both delays.
- Rune and other timers go in `src/mirx/dota/timers.toml`, marked UNVERIFIED for the current patch, with that detector off until Franco confirms the times in the game.
- No spoken alerts. Text on the page and at most a short beep: the demo video may not contain a generated voice.
- A watcher that reads the minimap picture is not tonight's work, because you cannot open the game. Write in `docs/DOTA_COACH.md`, in three lines, what it would need if the team feed turns out not to work in the real game.

## S-P8. Twenty matches, one note: why he dies (60 minutes)

- `scripts/linux/dota_patterns.py --hero 10 --matches 20`: his recent matches from `/players/<account>/matches?hero_id=10&limit=20`, then `/matches/<id>` for each. For a match that is not parsed, ask once with `POST /request/<id>` (it counts as ten calls) and report "parse requested". Cache under `runs/dota/public/`, which is never committed.
- A death is an entry naming his hero in an enemy player's `kills_log` (time and killer). Deaths with no hero killer are counted from `killed_by` and reported apart. For each death: minute, killer, inside a `teamfights` window or not, seconds since his last purchase, his level against the enemy mid's at that minute (from `xp_t`), gold and last hits at that minute.
- Patterns are counts made in code, each with the matches and times behind it: by phase (0 to 10, 10 to 20, after 20), caught alone or in a fight, behind in levels, within 30 seconds of buying, two deaths inside two minutes, time spent dead.
- One `auto` call writes the coach's note from the counts: the top three patterns, each with its evidence (N of M games, which matches, which minutes), and one habit for the next game. Validator against the counts. Output `death_patterns.md` and a `/patterns` page.
- His account number comes from `.env` as `DOTA_ACCOUNT_ID`. Never commit it and never print it. Until he adds it, prove the whole path on the 20 professional matches from S-P6, with the Morphling player in each as the subject and the names removed.
- Needs Franco: the account number, and "Expose Public Match Data" switched on in Dota's settings. Say in the note what public data cannot show: no positions second by second, and games in a local lobby are not expected to be there.

## S-P9. Clips and the reel (60 minutes)

- `scripts/linux/match_record.py start` and `stop`: record this desktop to `runs/dota/<match>/screen.mp4` and write the wall-clock time of the first frame. Use what is already installed (`ffmpeg`, GStreamer, the desktop's own recorder). Install nothing with `sudo`: if nothing here can record, write the one command under Needs Franco and build the rest against a recording made another way. It records only. It sends no input. Franco starts and stops it himself on Saturday.
- `scripts/linux/dota_clips.py <match>`: cut each death window out of the recording, write the review as captions beside it (`.vtt`), burn the captions in when the encoder can, and join the clips into `deaths_reel.mp4` with a title frame before each ("Death 2 of 4 - 8:30 - the last 60 seconds"). Also accept a recording made by another program: `--video <file> --started-at <time>`.
- Prove it tonight end to end: record your own desktop while the S-P1 match runs with the coach page showing. Each clip must be the right length to within a second, with the death 60 seconds in.
- Ask the hub, through `REQUESTS.md`, to record every encoder's licence in `docs/THIRD_PARTY.md`.

## S-P10. Saturday kit, again (30 minutes)

- `docs/SETUP_DOTA.md` and `dota_first_contact.py`: Morphling mid; one line each for game state arriving, bots asking, intent delivered, team feed fields seen or not seen, one sample a second being written, recorder running. Then a two-minute death test: Franco walks under the enemy tower once on purpose, and his death card must be on `/deaths` within 10 seconds of the death.
- Bring `docs/DOTA_COACH.md` up to date with what now exists.
- Put Needs Franco at the top of your status file, in the order he should do them.
- Prepare only, as a section of `docs/DOTA_COACH.md`: driving a downloaded replay to the minute before each death (`demo_gototick` in the game's console, the tick arithmetic with a test). It would mean sending keys to Dota while a replay plays, so it is Franco's decision and none of it is built.

## After the list

Repeat until 08:00 by the system clock, each cycle ending in a commit. Read this file again first. Then one run of the Morphling mid match (S-P1) at 10x with real Nexus decisions, and move one measured number: reviews rejected, seconds a review, tips rejected, alert delay, bot requests answered. A cycle that only repeats a passing run does not count. Then fuzz the Lua harness with random callback timing, then the Linux suite.
