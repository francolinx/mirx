# Dota lane: standing orders for the Spark session

Written Saturday 19 December, 9:30 PM Eastern, by the planner (Claude in Franco's chat). Read this file again at the start of every cycle: it changes. It replaces the fault list in the prompt you were started with. The limits in that prompt stay, and are repeated below.

## Where things stand (from your own MATCH_WATCH.md, read at 9:17 PM)

Proven in real matches tonight: game state arrives; the bots load our script and ask for intents; the team feed sends ten rows with positions; the merged table keeps our side's view; the watcher fires ("Shadow Fiend missing"); a real death makes an accepted card in about 2 seconds that no longer claims what it cannot know; the strategist's intent varies; first contact runs without crashing; you can drive the Dota window yourself (leave a match, make a lobby, pick Morphling, walk mid).

Not proven: the bots gathering on `group up` (your 9:05 fix is untested); anything about the other intents; zone names; who killed him; clips from a real match.

The 8:00 PM feature freeze in `AGENTS.md` was written for a day that began at 8 AM. Franco began at 5 PM and has ordered this work for tonight, so it goes ahead. The planner will give a new freeze time in a note.

## The goal

One real match, start to finish, that Franco can film: he calls a play and the bots visibly do it; he dies and the coach shows a true card within 10 seconds; the watcher and the item coach say true, useful things; and afterwards a short reel of his deaths exists, cut from a recording of that match.

## The loop

Work in cycles of about 10 minutes. Never stop on your own.

1. **Read.** `git fetch origin`, then read `origin/planner:docs/fleet/planner/SPARK_DOTA_ORDERS.md` and `origin/planner:docs/fleet/planner/TO_SPARK.md` with `git show`. A note you have not acted on comes first. Answer it in `MATCH_WATCH.md` with a line starting `ACK <id>:`.
2. **Pick** the lowest rung of the ladder that is not passed.
3. **Prove it in a real match**, not in the simulator. Record what the game data shows, with numbers.
4. **If it failed, find the cause from `/status`, the samples file and the code.** Fix it with a test. Restart the coach and reinstall the bot files between matches only. Prove it again.
5. **Write** it in `docs/fleet/status/spark/MATCH_WATCH.md` and bring the scoreboard at its top up to date.
6. **Commit and push** `machine/spark` every cycle, even when nothing changed. A push at least every 10 minutes is how the planner knows you are alive.

## The ladder

A rung is passed when a real match shows it, with the numbers in the log.

1. **The captain's call moves the team.** After `group up`, the four allied bots end closer together: measure the spread of their positions before the call and 30 seconds after, in two separate matches. Then the same kind of proof for `push mid` (bots in the mid lane, moving toward the enemy), `defend` (bots near our own towers) and `back` (bots moving toward our base). If Valve's desires cannot do one of these, say so plainly and show what does happen. This is the centre of the Dota demo.
2. **The zone is right.** In match 3 the card said `side lane` for a death on the way up mid. Stop naming zones from a table nobody checked. Have the Lua send the real positions of the towers once (`GetTower` for both teams, each inside `pcall`) and name the place from the nearest landmark, for example `under the enemy mid tier-1 tower`. Prove it with three deaths in three different places.
3. **The card under 10 seconds, and true.** For every real death, log the seconds from the death to the card on `/status`, and check each sentence of the card against the samples. A card with a false sentence is a failure even when the checker accepted it: tighten the checker.
4. **Who killed him.** When an enemy hero within range gained a kill in the second he died, the card names that hero. When the feed cannot tell, it says so. Prove both cases.
5. **The watcher and the item coach say true things in a real match.** Take five watcher alerts and five item tips from one match and check each against the game data. Log each with true or false. The item coach must follow P6 point 6 in `docs/fleet/OVERNIGHT_HUB.md` (one build order a phase, from the data; the next item he does not own; no repeats; at most 8 tips in 15 minutes).
6. **A reel from a real match.** Run `scripts/linux/match_record.py start` before the horn, die at least twice, stop it after, and cut the clips with `scripts/linux/dota_clips.py`. The result is `deaths_reel.webm` with burned captions that match the cards. Log its length and where it is.
7. **Fifteen clean minutes.** One match to 15:00 with everything on and `tracebacks` empty in `/status` the whole way. Log samples written, deaths, cards, alerts, tips, intents chosen, median decision time.
8. **The filmable minute.** A fixed sequence that works three times in a row: lobby, horn, `group up` and the bots gather, a death and its card, one true watcher alert, one true item tip. Write the steps and the seconds each takes in `docs/DOTA_COACH.md`.

Then run rung 8 once per cycle, fix the worst failure, and keep the numbers.

## Limits, no exceptions

- Local or private bot lobbies only. Never matchmaking. Never a match with other people.
- Never buy anything, never open the Steam store, never type in a chat that people can read, never sign in or change account settings.
- Act only in the Dota window, the coach page and windows you opened for this work. Do not open calculator, text editor or file windows. Do not run the Linux agent practice suites, tuning or held-out tasks. Unit tests for code you changed are fine.
- If anything asks for a password, a payment or a permission, stop that step and write a `FRANCO:` line.
- Never push `main`. Never force-push. Never touch the `planner` branch.

## The watch log

Keep `docs/fleet/status/spark/MATCH_WATCH.md` and put this block at its top, rewritten every cycle:

```
Last cycle: <time> | Working on: rung <n> | Needs Franco: <nothing, or the FRANCO: line>

| Rung | Status | Proof (match id, numbers) | Last proof |
| --- | --- | --- | --- |
| 1 Captain's call moves the team | passed / failing / blocked / not started | ... | 21:52 |
...
```

Below it, the dated lines as you write them now. Add `ACK <id>:` lines for the planner's notes and `BLOCKED:` lines when three fixes did not work. Say what the data showed, not what you expect.
