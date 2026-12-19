# Dota demo plan: Morphling mid, the first 15 minutes, the death review

Written Saturday 19 December 2026, about 3 AM Eastern, from what Franco said by voice at about 2:30 AM and from what was checked straight after. The orders that build it are S-P1 to S-P10 in `docs/fleet/OVERNIGHT_SPARK.md`. What already exists is described in `docs/DOTA_COACH.md`.

## 1. What Franco asked for

1. He plays **Morphling in the mid lane**, against bots, in a local lobby he starts.
2. The demo game is the **first 10 to 15 minutes**: the lane and the start of the mid game. Be very good there rather than cover a whole match.
3. **Item advice** that fits the phase of the game (starting items, early lane, mid game, late game), the hero, and the hero he faces in lane.
4. **Know the whole game**: who is where, who is ahead, who is dying.
5. **Something that watches the map all the time** and calls out chances and danger: an ally chasing an enemy who is low, a hero missing from a lane.
6. **The match review is about his own deaths.** For each death: the 60 seconds before it, the decisions that led to it, the other choices he had. Each one plays in a loop.
7. **Across his last 10 to 20 matches**: what his deaths have in common, written as a coach's note with an assessment.
8. **Clips**: record the minute before each death, splice the clips and caption them, so he sees exactly what the coach means.
9. The video **opens with a silent time-lapse** of Mirx painting a picture in Paint. The laptop builds this (P1 in `OVERNIGHT_HUB.md`).
10. On the phone: **any app**, and a demo made of chores he puts off. The Mac and the laptop build this (M-P1 to M-P3, P3).

## 2. Rules that do not change

- Live help (coach, watcher, captain) runs only in a local lobby against bots or in a private lobby, never in matchmaking. Valve has said it does not support third-party modifications during matchmade games, and it has permanently banned accounts for tools that expose hidden information [6][7][8].
- Reviews of finished public matches use public match data and are fine for any match.
- Builders never start Steam or Dota, never send input to them and never write into the game folder. Franco runs the install script and starts the lobby.
- Every sentence the coach shows is checked by `validator.py` against the facts it was given. A sentence that names a hero, item, ability or number that is not in the facts is dropped, not rewritten.
- No generated voice in the demo video. Alerts are text on the coach page.
- Every number says where it came from: the simulator, the harness, or the real game.

## 3. What was checked tonight

| Question | Finding | Checked how |
| --- | --- | --- |
| Does the game state feed show other heroes to a player? | No. While you play, it carries your own player and hero. All ten appear when spectating. | [1]; `gsi.py` already accepts both shapes |
| Can the bots report the rest? | In the scripts we read, yes: allies' position, health, level and net worth; every player's kills, deaths and assists; visible enemies; where and how long ago an unseen enemy was last seen. | Counted in three working bot scripts (below). Not yet seen in the real game for a human's hero or for enemy ids. |
| Where are deaths in public match data? | In the killer's `kills_log` (time and victim hero). `killed_by` gives totals by killer. `teamfights` gives windows and death positions. Gold, experience and last hits come once a minute. | The parsed sample `samples/match_9149377385.json` and the interface description [2] |
| Is there item data by phase? | Yes: counts for start, early, mid and late game for a hero, from professional games. The first 10 minutes count as early. | [2] |
| Is there item data by lane opponent? | Not in the free interface. Matchups give games and wins only. | [2] |
| How much may we ask? | About 60 calls a minute on the free tier. Sources disagree on the larger cap: 50,000 a month or 2,000 a day. Twenty matches need about 25 calls; a parse request counts as 10. | [2][3][4] |
| Can a replay be driven to a time? | The game's console has `demo_gototick`, reported in use on Dota replays. It means sending keys to the game. | [5] |
| Do bot-lobby games appear in public data? | Not expected. Not checked. | |

Bot calls counted on 19 December in `vendor/` and two other working scripts (number of uses): `GetHeroLastSeenInfo` 56, `GetHeroDeaths` 23, `GetHeroKills` 24, `GetHeroAssists` 5, `GetUnitList` 321 (`UNIT_LIST_ENEMY_HEROES` 64), `GetTeamMember` 179, `IsPlayerBot` 64, `GetTeamPlayers` 283, `GetOpposingTeam` 257, `GetSelectedHeroName` 49, `GetNetWorth` 194, `GetLocation` 4,002, `GetHealth` 1,065, `GetMaxHealth` 359, `GetLevel` 811, `IsAlive` 385. Found in none of them: `InstallDamageCallback`, `InstallRoshanDeathCallback`, `InstallCourierDeathCallback`.

Morphling is hero id 10 (`npc_dota_hero_morphling`) in `samples/heroes.json`. Item names and costs are in `samples/items.json`.

## 4. How the parts fit

1. **Two feeds.** The game sends Franco's own hero to the receiver, at least twice a second. The bots on his team send a table of all ten players to the bridge once a second.
2. **The recorder** joins both into one line a second (`samples.jsonl`).
3. **While he plays:** the watcher turns the lines into alerts (rules in code, shown in the same second; Nexus adds one line of why). The item coach turns the phase, his gold and his lane opponent into the next purchase (Nexus words it; the validator checks it).
4. **When he dies:** the 60 seconds before the death become a set of facts computed in code. Nexus writes the review from those facts. The validator checks it. The result is one death card.
5. **After the game:** the screen recording Franco started is cut at each death window, captioned from the review, and joined into a reel.
6. **Across matches:** his recent public matches give a list of deaths; counts made in code become the patterns; Nexus writes the coach's note from the counts.

## 5. What each part can honestly claim

- The death review of the demo game comes from our own recording of that game, second by second.
- The twenty-match note comes from public data: minutes, killers, fights, gold and levels. It has no positions second by second.
- Lane-opponent item advice is model reasoning over hero facts and N sampled professional games. It is not a statistics table, and it says so where it is shown.
- The watcher sees what his team sees, through the bots. In a game without our bots on his team it has his own hero only.
- Every timing made tonight is from the simulator.

## 6. Saturday 8 AM, in order (Franco)

1. Stop the Spark's launcher with Ctrl+C. Read the Needs Franco list at the top of the Spark's status file.
2. Steam launch option `-gamestateintegration`, then `python scripts/linux/dota_install.py --apply`.
3. In `.env` on the Spark: `DOTA_ACCOUNT_ID=` followed by the number on your Dota profile. In Dota's settings, turn on "Expose Public Match Data".
4. Start `dota_start.py`, open the coach page, start the screen recorder.
5. Custom lobby: Local Host, fill empty slots with bots, Local Dev Script on both teams. Pick Morphling and go mid.
6. Run `dota_first_contact.py`. Each line says PASS or FAIL. The team feed lines tell us whether the bots can see for us.
7. Two-minute death test: walk under their tower once. The death card must appear.
8. Play to 15 minutes. Stop the recorder. Open `/deaths`.
9. Decide whether Mirx may send keys to Dota while a replay plays, for clips of public matches. Until then, clips come from our own recording.

## 7. Not verified

- That the bot calls return values for a human player's hero and for enemy ids in today's game build.
- The table that turns map coordinates into zone names.
- Rune and other timers for the current patch. The watcher's timer detector ships off.
- Whether the Spark can record its screen at a usable rate while Dota runs.
- How Dota itself runs on the Spark. No builder has opened it.
- How the reviews read to a real player. Franco is the judge of that.

## Sources

1. MrBean355, dota2-gsi wiki, Library Guide: https://github.com/MrBean355/dota2-gsi/wiki/Library-Guide
2. OpenDota interface description: https://api.opendota.com/api
3. OpenDota blog, "Changes to the API" (2018): https://blog.opendota.com/2018/04/17/changes-to-the-api
4. python-opendota-sdk, rate limit table: https://deepbluecoding.github.io/python-opendota-sdk/latest/getting-started
5. dotabuff/manta, issue 176, read through a mirror: https://gh.r-mj.com/dotabuff/manta/issues/176
6. esports.gg on Valve's update against third-party tools: https://esports.gg/news/dota-2/dota-2-update-kills-third-party-applications-including-overwolf/
7. Silicon Republic on the 40,000 bans: https://www.siliconrepublic.com/business/valve-dota-2-bans-cheaters-trap
8. Strafe on the Overplus bans: https://www.strafe.com/news/read/valve-handed-lifetime-ban-to-overplus-users/
