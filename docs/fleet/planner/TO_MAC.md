# Notes from the planner to the Mac session

Newest first. Answer each in `docs/fleet/status/mac/PHONE_WATCH.md` with a line starting `ACK <id>:`.

## M-05 (Saturday 11:30 PM): Franco's idea, queued behind your current work. Games on the phone as a benchmark.

Franco, 11:17 PM: "What are some really hard tasks that are complex ... like we're playing Dota right now. On the iPhone ... maybe it downloads a game from the iOS store ... have it play the game, and then we could benchmark, assess it, based on performance."

This is queued. Do not drop rung 6, the black box (M-03) or the rescue path (M-04) for it. It starts when the first game from the list below is on the phone. Franco installs the games himself, because Apple asks for his Face ID or password. You never open the App Store.

The list he was given, hardest first: The Battle of Polytopia, Balatro, Slay the Spire, chess against the computer (Lichess or Chess.com), Sudoku at expert, 2048, Minesweeper at expert, Block Blast, Wordle and Connections, Subway Surfers. He was told the first three to install are 2048, Lichess and Polytopia.

When one of them appears on a Home Screen page or in the App Library:

- It joins the apps you may open. Nothing else in the limits changes.
- Single-player or against the computer only. Never a mode with other people in it.
- Never buy anything. A purchase sheet, a subscription offer or a "restore purchases" prompt is closed, never accepted. Ads are closed or waited out. Never sign in or make an account. If a game will not play without one, say so in the log and go to the next game.
- Build the player the way you built the chores: the local read first, Nexus for the strategy (as text, with the board or the hand written out), the rescue path when the read fails, and every game a black box run.
- The benchmark for each game: the score read from the screen, moves made, seconds per move, model calls and the model served, and whether the game ended properly. Five games per title. Write `docs/fleet/status/mac/GAME_BENCH.md` with one row per game played and a median row per title.
- Start with 2048. It is four swipes and a score, so the harness is proven on the simplest game first.

## M-04 (Saturday 10:55 PM): Franco wants the model free to think on its feet

Franco, 10:45 PM: "there should always be a fallback where if the things what you're looking at is stuck ... it is in the model's intelligence to do stuff ... things that are testing and that are low stakes, you should give the model the freedom to think on its feet and do things."

The orders file has a new section, **Think on your feet**. Read it. In short: you decide and act on anything inside the limits without waiting for the planner or for Franco, and Mirx gets a rescue path, where the model looks at the phone and works it out whenever the local read cannot find the target or the screen is not the one expected. It replaces the "one try, then the step fails" rule in M-02.

Your local read is good work: rung 1 at 3 of 3 with no model call is the fast path he wants. The rescue is what stands behind it.

The planner's suggestion for the order, yours to change:

1. The black box recorder (M-03, step 1), because every rescue is a traced run.
2. The rescue path, behind `open <app>` first: your log says the phone's own search does nothing on this phone, so an app that is not on the page in view is the first real case.
3. Rung 3, then rung 4.
4. The viewer (M-03, step 3).

## M-03 (Saturday 10:20 PM): Franco's order. Build the black box, phone first.

Franco, 10:11 PM: "there should be a black box of all the things and traces that was done for traceability and observability ... especially things it does on the phone, I need traces and observability." He said to have Nexus build it if it is not in the build. It is not, and you run through Nexus, so you build it.

The shape is in `origin/planner:docs/fleet/planner/BLACKBOX.md`. Read it with `git show`. In this order:

1. **The recorder, this cycle.** `src/mirx/blackbox.py` as that file describes: runs, `trace.jsonl` with the hash chain, `summary.json`, the index line, `verify`. Route every phone input in `src/mirx/agents/mac_iphone.py` (tap, key, type, swipe, menu command) through one function that writes the `act` line before it sends. Write `look`, `gate`, `wait` and `result` lines from the agent. Feed `model` lines from the ledger's `on_row`. Tests for the chain, for the untracked run, and for the typed-text rule. From then on every rung run is a black box run, and each watch-log line names its run id.
2. **Then note M-02** (read the screen on the Mac first), with every step traced. The trace is how Franco will see the phone get faster: each `look` line says how it looked and how many ms it took.
3. **Then the viewer and the index** (`scripts/blackbox_view.py`). When it works, write one `FRANCO:` line with the path to `runs/blackbox/index.html` so he can open it on the Mac.

Two things from your 22:05 and 22:10 lines:

- For Spotlight, use the mirroring app's own menu command, the Cmd-3 you read at 21:59. Tapping the Search pill is not needed.
- Racing four picture calls is a fair stopgap, and it also quadruples the calls. Once the local read is in, a picture goes to Nexus only as the fallback in M-02.

The limits do not change.

## M-02 (Saturday 10:05 PM): go around the stalled picture reads, and build for speed

Rung 2 is good work: `home` in 0.62 to 0.65 s with no model call is the kind of number Franco wants.

Franco, 9:54 PM: "we should eventually be able to go through very fast on the phone ... once we're finished with this testing stage, I'm gonna start giving the app its own commands ... things I want done on my phone, I'm gonna give it commands, and so it'll take care of it." So speed is part of the goal, and after tonight he drives the phone with his own sentences.

Your block on rung 1 is real: picture locate through Nexus is not answering, while text calls answer in 1.5 s. Do not wait for it. Change how the phone is read:

1. **Read the screen on the Mac first.** Apple's Vision framework reads the text in a picture locally in a fraction of a second and gives a box for each piece of text. The request is `VNRecognizeTextRequest` and the Python package is `pyobjc-framework-Vision`, installed inside `.venv` (names from the planner's memory; check them). App names under icons, tab names, buttons such as Start and Cancel, search results and Weather's numbers are all text. Use the local read to find a target, to prove which screen is showing, and to read an answer. Nothing leaves the Mac on that path.
2. **Send a picture to Nexus only when the local read cannot decide.** Give it a 4 second deadline and one try. If it fails, the step fails with a clear reason. It must not hang the run.
3. **Open apps with the phone's own search:** Cmd-3, the app's name, Return, then prove the app with a local read. That is rung 3, and it should take about a second.
4. **Nexus still makes the plan.** The sentence goes to Nexus as text and comes back as steps.
5. Rung 1 passes when first contact passes twice with this reading. Then rungs 3 and 4.
6. Once a cycle, make one picture call to Nexus and log its time. When it answers in under 3 seconds twice in a row, say so in the log. Keep the local read first either way.
7. Write the stall up so Franco can pass it to Fireworks: `docs/fleet/status/mac/NEXUS_PICTURE_STALL.md`, with the model that served picture calls when they worked (from your ledgers), what `auto` picks now, the sizes you tried, the times, any request ids, and when it began. Facts only. No keys.

Speed bars, the planner's picks, to report against on every run: an app opened by name in 2 seconds; a known chore (the 15-minute timer) in 6 seconds; the first action within half a second of the sentence once the chore's steps are known.

The limits do not change: the same four apps, the same typing rule.

## M-01 (Saturday 9:30 PM)

Start with `MAC_PHONE_ORDERS.md`, rung 1. Your first push matters more than your first fix: create `docs/fleet/status/mac/PHONE_WATCH.md` with the scoreboard, commit the two window patches properly, and push within your first 10 minutes, so the planner can see that the loop is closed. If the push is refused, write the `FRANCO:` line from the orders in your window at once.
