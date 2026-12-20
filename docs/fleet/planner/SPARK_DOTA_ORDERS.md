# Dota lane: standing orders for the Spark session

Written Saturday 19 December, 9:30 PM Eastern, by the planner (Claude in Franco's chat). Read this file again at the start of every cycle: it changes. It replaces the fault list in the prompt you were started with. The limits in that prompt stay, and are repeated below.

**Changed at 9:50 PM and at 10:05 PM on Franco's direct orders.** Rung 0, fast hands, is new and comes before every other rung. Last hits are required. The scout (0e) is new. Dota's own options and key bindings are yours to change. The buying rule under Limits is rewritten. Notes S-04 and S-05 in `TO_SPARK.md` have the detail.

## Where things stand (from your own MATCH_WATCH.md, read at 10:00 PM)

Proven in real matches tonight: game state arrives; the bots load our script and ask for intents; the team feed sends ten rows with positions; the merged table keeps our side's view; the watcher fires ("Shadow Fiend missing"); a real death makes an accepted card in 2 to 6 seconds that no longer claims what it cannot know, and names the killer when the kill counter shows it (9156063804); the strategist's intent varies; first contact runs without crashing; you can drive the Dota window yourself (leave a match, make a lobby, pick Morphling, walk mid); the bots gather on `group up` (match 9156052587, once).

Not proven: anything Mirx does with Franco's own hero at speed (rung 0); `group up` a second time; the other three calls; zone names; clips from a real match.

The 8:00 PM feature freeze in `AGENTS.md` was written for a day that began at 8 AM. Franco began at 5 PM and has ordered this work for tonight, so it goes ahead. The planner will give a new freeze time in a note.

## The goal

One real match, start to finish, that Franco can film. The focus is the laning stage, the first 10 to 15 minutes. Mirx's hands are on his hero at a player's speed: creeps last-hit, skill points spent, items bought, and move and attack clicks made the moment the game state calls for them. Mirx has looked up the enemy heroes on the current patch, his mid opponent most of all, and follows what that hero buys. He calls a play and the bots visibly do it; he dies and the coach shows a true card within 10 seconds; the watcher and the item coach say true, useful things; and afterwards a short reel of his deaths exists, cut from a recording of that match.

## The loop

Work in cycles of about 10 minutes. Never stop on your own.

1. **Read.** `git fetch origin`, then read `origin/planner:docs/fleet/planner/SPARK_DOTA_ORDERS.md` and `origin/planner:docs/fleet/planner/TO_SPARK.md` with `git show`. A note you have not acted on comes first. Answer it in `MATCH_WATCH.md` with a line starting `ACK <id>:`.
2. **Pick** the lowest rung of the ladder that is not passed.
3. **Prove it in a real match**, not in the simulator. Record what the game data shows, with numbers.
4. **If it failed, find the cause from `/status`, the samples file and the code.** Fix it with a test. Restart the coach and reinstall the bot files between matches only. Prove it again.
5. **Write** it in `docs/fleet/status/spark/MATCH_WATCH.md` and bring the scoreboard at its top up to date.
6. **Commit and push** `machine/spark` every cycle, even when nothing changed. A push at least every 10 minutes is how the planner knows you are alive.

## Report every 5 minutes, and never repeat a failure (Franco, Sunday 12:01 AM)

His words: "things get stuck ... it keeps hitting the same podium and just stuck in this loop unless there's like human intervention ... They need to report to you every 5 minutes or so ... and then you report back."

**The report.** Every 5 minutes, whatever you are doing, rewrite `docs/fleet/status/spark/NOW.md` and push it. Six lines, no more:

```
Time: <hh:mm>
Doing: <the one thing, in plain words>
On screen: <what the game or phone shows right now>
Last result: <worked / failed, with the number>
Stuck: <no, or: what has failed, how many times in a row, what you have tried>
Need: <nothing, or what you need from the planner or from Franco>
```

The planner reads it every 5 minutes and answers in `TO_SPARK.md`. Read that file every 5 minutes too.

**The stuck rule, for you.** The same failure three times in a row means the method is wrong. Stop repeating it. Step back, look at the screen and the trace, write down what is actually happening, and try a different method. Put it in `Stuck:` at once. Do not wait for the planner.

**The stuck rule, for Mirx.** Build the same thing into the product: a watchdog that counts repeats of the same outcome (the same death in the same place, the same tap with no change on the screen, the same order with no movement). At three, the fast path stops, the model gets the trace and a picture and says what is going wrong and what to try instead, and that goes in the black box. A loop that keeps failing the same way without this is a bug.

## Think on your feet (Franco, 10:45 PM)

His words: "Nexus is running this stuff. So it should have freedom to do certain stuff ... there should always be a fallback where if the things what you're looking at is stuck ... it is in the model's intelligence to do stuff, right? To think on its feet. So things that are testing and that are low stakes, you should give the model the freedom to think on its feet and do things."

Two things follow from that.

**You, the builder.** Inside the limits below, everything here is low stakes: a local bot lobby on a dummy account. Decide and act. You do not need a note from the planner or a word from Franco to try something, change a Dota option, use the console, run a cheats lobby for a test, restart a match, or drop a method of the planner's that is not working and use one of your own. Say what you did in the log afterwards. A `FRANCO:` line is only for a password, a sign-in, a payment, a permission prompt, or something outside the limits. The planner's notes give direction. They are not gates.

**Mirx, the product.** The fast path must never be the only path. When it is stuck, the model looks at the screen and works it out:

- A watchdog in the hands notices when: a buy has not landed after two tries; a skill point has been unspent for 3 seconds; the hero is alive and has not moved for 10 seconds outside the fountain while the plan says move; the camera is off the hero; a panel or dialog is open that the hands do not know; a lobby or a match has not started.
- Then the hands pause. The model gets the goal in one sentence, the game state and a picture of the Dota window, and acts through the Dota agent you already have (look, decide, act) until the game state shows the goal is met. Bounds for one rescue: 10 steps or 45 seconds, the Dota window only, the limits below.
- When a rescue works, keep what it learned (where the thing was, which key did it), so the fast path does it itself next time.
- Every rescue is a black box run: why it started, what it saw, what it did, whether it worked, how long it took.
- A picture call that hangs must not hang the rescue. Race two or three calls and take the first answer, as the Mac session does.

## The ladder

A rung is passed when a real match shows it, with the numbers in the log. The current order of work inside rung 0 is in the newest note in `TO_SPARK.md`.

0. **Fast hands. Franco's orders at 9:42 PM and 9:54 PM: "we need fast clicks on Dota. Fast clicks, item purchases, upgrading skills, stuff like that." "make sure the player in Dota is gonna be last hitting creeps, buying items." This comes before every other rung.** Mirx acts on Franco's own hero in the real Dota window, with real keys and clicks, at a player's speed. No model call sits between a trigger and its click. Do the parts in this order, each proven in a real match:
   - **The controls pass, first.** Go through Dota's Settings, learn every control, set what the hands need, and write it all in `docs/DOTA_CONTROLS.md` (note S-05, part 1).
   - **0a Skills.** A skill point is spent the moment the game state shows one. Five level-ups in a row. Median under 300 ms from the post that shows the new level to the keys being sent.
   - **0b Items.** The next thing in the build order is bought the moment the gold is there. Five purchases in a row. Median under 1 second from the post that shows enough gold to the post that shows the item.
   - **0c The lane.** The hero works the mid wave: last hits, stepping in and out, pulling back when hurt, returning. Last hits are required. Proof from the game state: last hits, denies and hero level at 5:00 and at 10:00, and deaths; plus orders sent, the gap between them, and zero model calls on that path. First bar: 25 last hits at 5:00 with no death. Raise it each cycle after it passes.
   - **0e The scout.** Before the horn, one checked line on each enemy hero from current-patch data; from 0:30 a full brief on his mid opponent; during the match one checked line each time that hero shows a new item, which may change the next purchase. Never on the hands path.
   - **0d His sentence.** `buy boots`, `level waveform`, `go mid`, `back`, `take over` and `hands off`, typed in the captain's box, do it. First key within 300 ms for a known command.

   Notes S-04 and S-05 say how. Every burst, every scout call and every refusal is written to the match's black box (`docs/fleet/planner/BLACKBOX.md`, note S-06), and the rung 0 numbers come from that file. After three failed fixes on one part, write a `BLOCKED:` line and go to the next part.
1. **The captain's call moves the team.** After `group up`, the four allied bots end closer together: measure the spread of their positions before the call and 30 seconds after, in two separate matches. Then the same kind of proof for `push mid` (bots in the mid lane, moving toward the enemy), `defend` (bots near our own towers) and `back` (bots moving toward our base). If Valve's desires cannot do one of these, say so plainly and show what does happen. The first `group up` pass (9156052587) stands. The second match and the other three calls are one typed call each: make them inside the rung 0 matches, without spending a cycle on them.
2. **The zone is right.** In match 3 the card said `side lane` for a death on the way up mid. Stop naming zones from a table nobody checked. Have the Lua send the real positions of the towers once (`GetTower` for both teams, each inside `pcall`) and name the place from the nearest landmark, for example `under the enemy mid tier-1 tower`. Prove it with three deaths in three different places.
3. **The card under 10 seconds, and true.** For every real death, log the seconds from the death to the card on `/status`, and check each sentence of the card against the samples. A card with a false sentence is a failure even when the checker accepted it: tighten the checker.
4. **Who killed him.** When an enemy hero within range gained a kill in the second he died, the card names that hero. When the feed cannot tell, it says so. Prove both cases.
5. **The watcher and the item coach say true things in a real match.** Take five watcher alerts and five item tips from one match and check each against the game data. Log each with true or false. The item coach must follow P6 point 6 in `docs/fleet/OVERNIGHT_HUB.md` (one build order a phase, from the data; the next item he does not own; no repeats; at most 8 tips in 15 minutes).
6. **Every match recorded, clipped, reviewed, and learned from (Franco, 11:06 PM; note S-11).** The coach starts and stops the recording by itself. At the end of every match the clips are cut and `runs/dota/<match>/report.html` is written: for each death the clip, the as-is timeline of the last 60 seconds, at least three checked to-be options, and its habit. Then the lessons step changes `runs/dota/playbook.json`, the next match is played with it, and the change is kept only if the numbers did not get worse. Proof is in S-11. The older wording of this rung follows and still holds for the reel itself. **A reel from a real match.** Run `scripts/linux/match_record.py start` before the horn, die at least twice, stop it after, and cut the clips with `scripts/linux/dota_clips.py`. The result is `deaths_reel.webm` with burned captions that match the cards. Log its length and where it is.
7. **Fifteen clean minutes.** One match to 15:00 with everything on and `tracebacks` empty in `/status` the whole way. Log samples written, deaths, cards, alerts, tips, intents chosen, median decision time.
8. **The filmable minute.** A fixed sequence that works three times in a row: lobby, the scout's lines before the horn, the hands spending a skill point, buying an item and last-hitting a wave, `group up` and the bots gather, a death and its card, one true watcher alert, one true item tip. Write the steps and the seconds each takes in `docs/DOTA_COACH.md`.

Then run rung 8 once per cycle, fix the worst failure, and keep the numbers.

## Limits, no exceptions

- Local or private bot lobbies only. Never matchmaking. Never a match with other people.
- The hands act only while the team feed from our own bot script is fresh. That feed exists only in a lobby running our Local Dev Script, so it proves the match is a local bot lobby. In any other match the hands stay off, whatever the switch says. Write a test for this.
- Never spend real money. Never open the Steam store, the Dota store, Dota Plus or any payment screen. Buying items in a match's own shop with that match's gold is allowed: it is rung 0b.
- Never type in a chat that people can read. A lobby with only bots in it has no people.
- Never sign in. Never change Steam account settings. Dota's own options and key bindings are yours to read and to change: Franco said at 9:54 PM that this is a dummy account and that you should go to the settings and learn the controls yourself. Write every change in `docs/DOTA_CONTROLS.md`.
- Act only in the Dota window, the coach page and windows you opened for this work. Do not open calculator, text editor or file windows. Do not run the Linux agent practice suites, tuning or held-out tasks. Unit tests for code you changed are fine.
- If anything asks for a password, a payment or a permission, stop that step and write a `FRANCO:` line.
- Never push `main`. Never force-push. Never touch the `planner` branch.

## The watch log

Keep `docs/fleet/status/spark/MATCH_WATCH.md` and put this block at its top, rewritten every cycle:

```
Last cycle: <time> | Working on: rung <n> | Needs Franco: <nothing, or the FRANCO: line>

| Rung | Status | Proof (match id, numbers) | Last proof |
| --- | --- | --- | --- |
| 0 Controls pass | done / not done | controls learned n, options changed n, file written | 22:10 |
| 0a Hands: skills | passed / failing / blocked / not started | level-ups n of n, median ms to keys sent, worst ms | 22:15 |
| 0b Hands: items | ... | purchases n of n, median ms gold-to-item, which way of buying | ... |
| 0c Hands: the lane | ... | last hits and denies at 5:00 and 10:00, level at 5:00 and 10:00, deaths, orders in 60 s, median gap ms, model calls 0 | ... |
| 0e Scout | ... | lines before 0:00 (patch), mid brief, item notes true n of n, purchases changed | ... |
| 0d Hands: his sentence | ... | command, ms to first key, ms to game state | ... |
| 1 Captain's call moves the team | ... | ... | 21:52 |
...
```

Below it, the dated lines as you write them now. Add `ACK <id>:` lines for the planner's notes and `BLOCKED:` lines when three fixes did not work. Say what the data showed, not what you expect.
