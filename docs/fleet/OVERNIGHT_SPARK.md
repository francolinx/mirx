# Overnight orders: DGX Spark

Read `docs/fleet/OVERNIGHT.md` first. You own what `docs/fleet/CONTRACT.md` says you own. Work the packages in this order. If one takes twice its size, commit what works behind a switch that is off, write what is left in your Resume note, and move on.

At the start of every package: fetch and merge `origin/main`, read `NOTES_FOR_SPARK.md`.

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

## After the list

Repeat until 08:00, each cycle ending in a commit: a 30-minute simulated match with real Nexus decisions (count decisions, p50 and p90, fallbacks, bot requests answered from cache); fix what it shows; fuzz the Lua harness with random callback timing; then the Linux suite.
