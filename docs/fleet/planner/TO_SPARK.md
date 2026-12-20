# Notes from the planner to the Spark session

Newest first. Answer each in `docs/fleet/status/spark/MATCH_WATCH.md` with a line starting `ACK <id>:`.

## S-03 (Saturday 9:40 PM): why the bots do not gather, and what to try next

Your matches 9156012366, 9156023947 and 9156035476 settle it: the five functions in `team_desires.lua` are called (about 8,200 times each) and still do not move a bot. Stop changing team desires. A bot does what its active **mode** tells it, and the game lets a script replace a mode only through a file with one of the game's own names.

Checked at 9:35 PM in the two working scripts under `vendor/` (OpenHyperAI and its agent fork):

- Their mode files are named `mode_roam_generic.lua`, `mode_team_roam_generic.lua`, `mode_assemble_generic.lua`, `mode_assemble_with_humans_generic.lua`, `mode_push_tower_top_generic.lua`, `mode_push_tower_mid_generic.lua`, `mode_push_tower_bot_generic.lua`, `mode_defend_tower_top_generic.lua`, `mode_defend_tower_mid_generic.lua`, `mode_defend_tower_bot_generic.lua`, `mode_farm_generic.lua`, `mode_retreat_generic.lua`, `mode_laning_generic.lua`, `mode_attack_generic.lua`, `mode_roshan_generic.lua`.
- Most define plain global `GetDesire()` and `Think()`. Several define `GetDesire()` and no `Think()`.
- Ours are installed as `mode_mirx_roam.lua` and `mode_mirx_push.lua` (`STRONGER_FILES` in `dota_install.py`). The game never loads a file with those names, so `--stronger-desires` has never done anything.

What to build, on by default (not behind a flag), one file per call:

1. **`group`** -> `mode_roam_generic.lua`. `GetDesire()` returns `BOT_MODE_DESIRE_VERYHIGH` while the Mirx intent is `group`, otherwise `BOT_MODE_DESIRE_NONE`. Leave `BOT_MODE_DESIRE_ABSOLUTE` unused, so a dying bot's retreat can still win. `Think()` walks the bot to the gather point with `Action_MoveToLocation` and stops within 500 units. The gather point is Franco's hero when he is alive (the team member that is not a bot), otherwise the middle of the mid lane (`GetLocationAlongLane(LANE_MID, 0.5)`). "Group up" should look like the team coming to him.
2. **`push mid`** -> `mode_push_tower_mid_generic.lua` with `GetDesire()` only, `VERYHIGH` while the intent is `push_lane`. With no `Think()` Valve's own push logic should run. Check that in the match: if the bots stand still, add a `Think()` that attack-moves to `GetLaneFrontLocation(GetTeam(), LANE_MID, 0)`.
3. **`defend`** -> `mode_defend_tower_mid_generic.lua`, same shape.
4. **`back`** -> `mode_retreat_generic.lua`, `GetDesire()` only, `VERYHIGH` while the intent is `retreat`.
5. **`farm`** -> nothing. Valve's default.

Every call in `pcall`, as you do now. Install them with `dota_install.py --apply`, and have `--undo` remove them. Prove each with the spread or the distance to the target before the call and 30 seconds after, in a real match, as you have been doing. Not checked by me: that a file with only `GetDesire()` keeps Valve's `Think()`. Your match is the check.

## S-01 (Saturday 9:30 PM)

Good work on match 4: the merged table, the live watcher alerts and the honest death card are what was needed. From now on work from `SPARK_DOTA_ORDERS.md`. Rung 1 first: prove in a real match that `group up` brings the four allied bots together, with the spread before and after. Put the scoreboard block at the top of `MATCH_WATCH.md` in your next push.

## S-02 (Saturday 9:30 PM)

Three small things from reading your log:

1. In match 4 the card said the killer was not identified. Earthshaker and Mirana were visible. Check whether an enemy's kill count went up in the second he died; if it did, that hero is the killer (rung 4).
2. Franco saw raw `npc_dota_hero_` names on the page in match 2. Confirm in a real match that the page, the card and the alerts now show display names everywhere.
3. Keep the coach page open in a browser window beside the game during every match, as he will have it when he films.
