# Overnight orders: hub (Windows laptop)

Read `docs/fleet/OVERNIGHT.md` first. Work the packages in this order. Each has a rough size; if one takes twice its size, commit what works behind a switch that is off, write what is left in your Resume note, and move on.

At the start of every package: fetch, merge the machine branches as `docs/fleet/CONTRACT.md` section 2 says, answer their requests, push `main`.

**Changed Saturday 6:30 AM: P7 is new and comes first, before P6 and before any more loop cycles.** The Dota coach is built and tested, but nothing connects it to a real game: `coach_page.py` starts none of it, and several fields have other names in the game's own posts. Franco plays his first real game on the Spark at about 8:30 AM. P7 (after P6 in this file) connects it. Do P7, then P6.

**Changed Saturday 5:55 AM: P6 is new and comes first, before any more loop cycles.** The seven Dota packages are in. P6 (after P5) makes them read like a coach, slims the fetched data, and takes the bot feed if it can be tested here. The Spark has pushed nothing since 4:31 AM.

**Changed Saturday 3:35 AM: P5 is new and comes first. Start it now, before P1 and P2.** The Spark merged its new orders at 3:09 AM and twenty minutes later was still committing only loop cycles. P5 (at the end of the P packages) says what to do about it.

**Changed Saturday 3:10 AM: new orders from Franco. Do P0 now, before you finish the cycle you are in.**

1. Franco spoke at about 2:30 AM. Files changed in your working tree while you worked; P0 (below N13) lists them. Commit and push them first: the Spark and the Mac get their new orders from that push.
2. Then P1 to P4, in order, before any more loop cycles.
3. **Take the time from the system clock** whenever you write a time or decide whether to stop. Never estimate it. The stop time is 08:00 by that clock.
4. The 12:20 AM points below still hold.

**Changed Saturday 12:20 AM. Read all four points.**

1. **This laptop crashed at about 12:08 AM** (a Windows blue screen, bugcheck 0x101; the cause is not known) and Franco restarted it. Anything uncommitted in the working tree is your own work from the session before: `docs/RESULTS.md` holds measured tables, and `src/mirx/agents/browser.py` and `src/mirx/picture.py` were being edited when it went down. Check each file, finish it and commit it. Throw nothing away.
2. **Until 08:00, lose little if it happens again.** Commit at least every 15 minutes and push every commit that leaves the offline tests green. Two commits were unpushed when it went down: push them first, as soon as the tests pass. Run one heavy job at a time: no two test runs or measurements side by side. The same crash happened on this laptop on 16 December, so treat it as likely to come back. `scripts/night.ps1` changed too: it now asks Windows to stay awake with the screen on. Commit it with your first commit.
3. **N12 and N13 are new.** They come after N10 and before N11.
4. **From now on, read this file again before you start each package.** Franco may add a package while you work.

## N00. Land this pack (15 minutes)

1. Commit the files this pack added or replaced: `docs/ECOSYSTEM.md`, `docs/ARCHITECTURE.md`, `docs/SOURCES.md`, `docs/PATTERNS.md`, `docs/THIRD_PARTY.md`, `docs/fleet/OVERNIGHT*.md`, `docs/fleet/SATURDAY.md`, `scripts/night.ps1`, `scripts/night.sh`.
2. Correct the deadline everywhere it says Pacific (`AGENTS.md` section 2, `docs/fleet/WITH_FRANCO.md` section 6, anything else `git grep -n Pacific` finds): Sunday 20 December 2026, 11:59 PM Eastern (Monday 04:59 UTC).
3. Delete the stray file `Hello from Fleetdive 17.txt`.
4. In `NOTES_FOR_MAC.md` and `NOTES_FOR_SPARK.md`, one line each: "Overnight orders are in `docs/fleet/OVERNIGHT.md` and your own overnight file."
5. Run the offline tests, push `main`. **The Mac and the Spark are waiting for this push. Do it before anything else.**

## N01. Interfaces first (45 minutes)

Land everything in `OVERNIGHT.md` section 5 as real signatures with tests, even where the body is still a stub, and push. Note the commit in both notes files. Then fill the bodies in the packages below.

## N02. Eager start, part B1 (90 minutes)

The point: under a second from the end of real speech, without ever acting on words that get corrected.

- Cockpit: when the interim transcript has not changed for 300 ms, has at least three words and is not an early-safe phrase, send it as `prepare` for the chosen machine.
- Runner: on `prepare`, check instant grammar and replay first (nothing to prepare if either matches). Otherwise observe the screen (read-only) and ask the planner for the first command. **Execute nothing.** Keep `{normalised text, screen fingerprint, first command, time}`.
- On the final sentence: use the prepared command only if the normalised final text equals the prepared text, the screen fingerprint is unchanged and it is less than 20 seconds old. Otherwise discard it and plan as today. Log `prepared_used` or `prepared_discarded` in the ledger.
- Refusal tests first: partial "Click A" then final "Click A. No, wait, click B" must never execute A, in 15 runs of 15. A prepare for a risky verb still goes through the gate when used. `prepare` in dry run executes nothing.
- Measure with `scripts/voice_first_action.py`, extended so the scripted recogniser emits partials on a stated timeline: 20 runs with eager start and 20 without. Report median and p90 from the end of speech to the first action, the share of prepares used, and the calls wasted. State plainly that the recogniser is scripted.

## N03. One call per picture step, parts D1 to D3 (90 minutes)

- `locate()`: one streamed image call through `auto` that answers with one small JSON object. Return as soon as the first complete object has arrived; do not wait for the end of the stream.
- Picture steps: when the request names its target ("tap Settings"), go straight to `locate`. Otherwise make one call that sees the picture and returns one command line with its coordinates. The old "list 16 controls, then plan" path stays for replay and evaluation only.
- D2: before a risky click or any click on an agent with `always_ask`, locate a second time independently; if the two answers differ by more than 3% of the grid, treat it as not found.
- D3: when the target box is smaller than 2.5% of the picture's side, crop around it, locate again in the crop, and map the answer back.
- `{"not_found": True}` is a normal answer: the step fails cleanly with "not on screen". Test that it never turns into a click.
- Measure on the Practice Phone, 8 tasks, before and after: successes and median seconds a task. The aim is 6 of 8 or better at a median under 6 seconds. Report what you get.

## N04. Takeover detection on Windows, part E1 (60 minutes)

- A low-level mouse and keyboard hook in the runner that reads only the "injected" flag and the time. A physical event sets `touched`. Mirx's own input must not.
- The executor pauses the running task within 200 ms: state `paused_by_user`, the cockpit shows "You took control" with Continue and Stop.
- Tests with simulated hook events for both flags, and one live test on a self-launched Notepad proving Mirx's own typing does not trip it.

## N05. Decision deadline, part C1 (45 minutes)

Default deadlines: 2.5 s to the first token for text, 6 s for a picture. On a miss: cancel the call, log `deadline_missed`, then for text retry once with a shorter prompt, and for a picture retry once at half size and otherwise answer not found. An answer that arrives after its call was cancelled is thrown away. Measure first-token p50, p90 and maximum over the tuning suite before and after, and count the misses.

## N06. Frames on Windows, part D4, and the new verbs, part F4 (60 minutes)

- Capture the owned window with `mss` (confirm its licence from the installed package's metadata and record it in `docs/THIRD_PARTY.md` before adding it to `pyproject.toml`). Wire `WindowsAgent(observe="image")` and live mode for desktop apps.
- Implement `drag` and `hold` in the Windows and browser agents.
- Test: on a self-launched Paint, draw one line with `drag` through the picture lane.

## N07. Waits checked on the machine, part G1 (60 minutes)

`wait until text "<...>"`, `wait until settled`, `wait <seconds>`. The executor polls the agent's text or a frame hash every 100 ms, up to 5 s, with no model call. Teach the planner prompt to use them. Measure model calls a task on six multi-step tuning tasks, before and after.

## N08. Live screens in the cockpit, part I1 (90 minutes)

- The runner sends JPEG frames of its machine (longest side 720 pixels, at most 4 a second, only when the screen changed) while a cockpit is watching that machine. Nothing is stored.
- The cockpit shows a small live picture on each machine card and a large one on tap. A tap on the large picture becomes a `click` that goes through the normal gate.
- If the front window belongs to a forbidden app, send a blank frame with a label. Test that.
- New cockpit screenshots into `docs/figures/`.

## N09. Real-microphone clock, part A1 (45 minutes)

Build it tonight so Franco can run it tomorrow. A cockpit page that asks for ten fixed commands and records, from the browser's own recognition events, the last interim change, the final result and the first action. It writes a table to `runs/` and prints the median. Unit-test the timing maths with recorded event timelines.

## N10. Saturday kits for the laptop (45 minutes)

- `scripts/join_fleet_check.py`: one command a machine that prints PASS or FAIL for: dispatcher reachable at `FLEET_URL`, token accepted, runner registered, one dry-run task round trip.
- Real-app rehearsal on sample data, against fakes only: a messy sample workbook in `runs/real_demo/`, then clean, total and chart it, draft a mail that waits for approval, write a short report, and prove "Open 1Password" is refused. Nobody runs `--real` tonight.
- Keep `docs/fleet/SATURDAY.md` exact.

## N11. Getting ready to go public (30 minutes). Prepare only.

Strip `personaname` and `account_id` from `samples/match_9149377385.json` and keep a script that fetches the match again. Run `scripts/secret_scan.py`. Refresh `README.md`: link `docs/ARCHITECTURE.md`, give the new measured numbers, state that no outside model or helper is installed, and keep the limits honest. Do not change the repository's visibility.

## N12. Draw a picture in Paint, fast (90 minutes)

Franco's idea, added Friday 11:55 PM. **Do N12 and N13 after N10 and before N11.** N12 builds on N06's `drag` verb and Paint test.

The demo: Franco says "draw fireworks over a city skyline" and the picture appears in a self-launched Paint within seconds, stroke by stroke.

- **How it is fast.** One call to `auto` plans the whole picture and streams it as one short command a line. The executor carries out each line the moment it arrives, exactly as it does for every other task. There is no model call per stroke.
- **What the model may write.** Only `drag x1,y1 x2,y2` lines on the 0 to 1000 grid of the canvas, `click "<colour name>"` to change colour by the toolbar's accessible name, and `done`. A parser refuses anything else. At most 200 strokes. Background first, details last.
- **Who decides.** Nexus decides every stroke. No picture, stroke list or drawing library is built in.
- **Where it may draw.** Only inside the canvas rectangle of a Paint window this agent launched, found from the accessibility tree. Refusal tests first: a point outside the canvas, a window that is not owned, a line that is not one of the three allowed commands.
- **Stopping.** Stop and takeover detection end it within one stroke.
- `draw "<what>"` in the instant grammar routes to this planner when the owned front app is Paint. If time allows, make it work on the browser's practice canvas too, so the Mac and the Spark can show it.
- **Measure, three runs each of three prompts** ("fireworks over a city skyline", "a sailboat at sunset", "the word MIRX in block letters"): seconds from the request to the first stroke, seconds to the last stroke, strokes, strokes a second, tokens, cost, served model. Save one picture of each result to `docs/figures/` from the agent's own window capture.
- **Honest label** in the README and the demo script: one plan, streamed; so many strokes in so many seconds. It is not that many separate decisions.
- No logos, brand marks or real people in the prompts or the examples.
- The cockpit shows a stroke counter and the elapsed seconds while it draws.

## N13. Story cards: Mirx draws the captions and diagrams of its own demo (90 minutes)

Franco's idea, added Saturday 12:10 AM. After N12; it uses N12's planner.

The demo: while Franco talks, a Paint window shows the card for the scene he is on, a short title and a small diagram, made by Mirx when he says "next card". The captions of the video are the product working.

- **Cue sheet.** `config/story_cards.toml`, in order, each card with `id`, `title` (at most 40 characters) and `draw` (one line saying what the diagram shows; may be empty). `scripts/story_plan.py <narration file>` asks `auto` once to turn a narration into at most 10 cards and writes the sheet for Franco to edit. Make a first sheet from `docs/DEMO_SCRIPT.md` and mark it DRAFT on its first line. The words in the final video are Franco's.
- **One card, in this order:** clear the canvas; type the title with Paint's own Text tool, large, so it can be read; draw the diagram under it with N12's planner (one streamed plan, at most 60 strokes); stamp the card.
- **The stamp.** Every finished card carries its own true numbers, for example `live, 42 strokes, 3.1 s, <served model>`. Type it small at the bottom of the canvas. If the Text tool cannot place small text reliably, show the same line in a narrow Mirx window directly under Paint. The seconds run from the request to the last stroke.
- **Calling a card.** `next card`, `card <id>` and `clear card` in the instant grammar, and a card list in the cockpit. A card is an ordinary task for this machine's agent. It waits its turn and never runs beside another task on the same machine, because both need the one pointer. Test that.
- **Where it may act.** Only in a Paint window this agent launched. `scripts/story_window.ps1` opens it at a fixed size in the right third of the screen, so a screen recorder can frame it. The only text ever typed is a title from the cue sheet and the stamp. Refusal tests first: text that is not on the sheet, a point outside the canvas, a Paint window that is not owned, a card asked for while another task runs.
- **If the Text tool cannot be driven reliably within 30 minutes:** titles of at most 12 characters in block capitals, as strokes planned by Nexus, and say so in the results. No built-in letter shapes.
- **Keep and replay, off by default.** `keep card <id>` saves the plan that was just drawn. A kept card can be drawn again with no model call, and its stamp then says `replay` where it said `live`. The stamp cannot be switched off.
- **Real speed only.** Nothing in the product speeds a card up or skips strokes. If a card is too slow, make the card smaller. Add a short "Filming the cards" section to `docs/DEMO_SCRIPT.md`: record at real speed; a clip shown faster than it happened carries its speed on screen for its whole length; keep the stamp in frame.
- **Measure** every card on the draft sheet, three runs each: seconds to the first mark, seconds to the stamp, strokes, served model, cost. The aim is a finished card in under 8 seconds. Save a picture of each finished card to `docs/figures/story/` so Franco can judge them in the morning, the ugly ones too.
- Stop and takeover detection end a card within one stroke. No logos, brand marks or real people.

## P0. Pass on Franco's 3 AM orders (5 minutes). Before anything else.

These changed in your working tree while you worked: `docs/DOTA_DEMO_PLAN.md` (new), `docs/fleet/OVERNIGHT_HUB.md`, `docs/fleet/OVERNIGHT_SPARK.md`, `docs/fleet/OVERNIGHT_MAC.md`, and one new section at the end of `NOTES_FOR_SPARK.md` and of `NOTES_FOR_MAC.md`. Commit them as they are, push `main`, and say so in your heartbeat. The Spark and the Mac get their new orders from this push. Every minute it waits, they spend on their old loop.

## P1. A picture worth opening the video with (120 minutes)

Franco wants the video to open with a silent time-lapse of Mirx painting a picture in Paint. Tonight's pictures are not there yet: `docs/figures/draw_fireworks.png` is one-pixel lines, and its sky and buildings are stripes. Make the picture first, then the film.

- New plan lines, each refused unless well formed, each driven through Paint's own controls found by accessible name: `size <1..4>` (brush width), `fill x,y` (the bucket at a point), `shape <rectangle|oval|triangle> x1,y1 x2,y2` (Paint's shapes, solid fill in the current colour), `path x1,y1 x2,y2 ...` (one continuous stroke through 3 to 12 points). If one of them cannot be driven reliably in 20 minutes, leave it out and say so in the results.
- Layers: up to five passes (background, large shapes, medium shapes, details, words), each its own streamed `auto` plan that is told what the earlier passes drew. At most 800 lines in all.
- A look after each pass: one picture call on your own capture of the canvas asks what is wrong against the request, and may add one corrective pass. Count these calls and their cost with the rest.
- Words in the picture (for example MIRX): Paint's Text tool if it can be driven now, otherwise block capitals as today. Either way, read the words back from the capture with one picture call and fail the run if they differ.
- The film: while it draws, keep your own captures of the Paint window (N06) at 5 a second in `runs/paint/<name>/frames/`. `scripts/paint_timelapse.py` makes `timelapse.mp4` from them at a chosen speed, default 8. `ffmpeg` is not installed on this laptop: use a Python encoder whose licence you have read and recorded in `docs/THIRD_PARTY.md`, or write an animated WebP with Pillow. The script **draws the label into every frame**: `time-lapse 8x - drawn by Mirx in <real time> - <n> strokes - <served model>`. It has no option that leaves the label out.
- A gallery for Franco to choose from in the morning, two runs each, in `docs/figures/intro/` (the finished picture and the film): a mountain lake at sunrise with the word MIRX; a city skyline at night with fireworks; a sailboat at sunset; a lighthouse on a cliff with waves; a rocket leaving its launch pad; a desk with a phone and three screens. No logos, brand marks or real people. One table: real drawing time, lines, model calls, tokens, cost, served model, and whether the read-back passed.
- Honest label in `README.md` and `docs/DEMO_SCRIPT.md`: the opening is a time-lapse and says so on screen; every other shot in the video is real speed.
- Stop and takeover detection still end a drawing within one stroke.

## P2. Story-card titles that are right (30 minutes)

`docs/figures/story/fleet_1.png` reads "I HEFLEET". A card with a wrong title must not be stamped.

- After a card is drawn, read its title back from your capture with one picture call. On a mismatch redraw once; if it is still wrong, the card fails and says so.
- Try the Text tool again for titles (P1 needs it too). If it works, titles may be up to 40 characters as first planned.
- Three runs a card: title-correct rate, and seconds to the stamp with the read-back included. Replace the pictures in `docs/figures/story/`.

## P3. The phone practice set (90 minutes)

Franco wants Mirx to use any app on the phone, and the phone part of the demo to be chores he puts off. He has not chosen them. Give him a menu.

- In the Practice Phone add simple stand-ins: Clock (set an alarm), Reminders, Calendar, Messages (a reply that stops at Send), Settings (Do Not Disturb, dark mode), Weather, Notes, Photos (move a photo to an album), Mail (an unsubscribe that stops at Confirm), Maps (directions to an address copied from a message).
- Ten chore tasks tagged `phone-chore` in the evaluation set, each with a check. Run them through the picture lane, three runs each: successes, seconds, calls.
- Policy: `type` on a phone surface stays refused by default. Add the switch the Mac asks for (`--allow-phone-typing`, off, with its own typed phrase). Banking, wallet, password and payment apps stay refused. Sending, paying and deleting still ask.
- Tell the Mac in `NOTES_FOR_MAC.md` when the chores are on main.

## P4. Demo script, cue sheet and Saturday list (30 minutes)

- `docs/DEMO_SCRIPT.md`, still Franco's to edit, in this order: (1) the Paint time-lapse, silent; (2) voice to first action; (3) real apps on Windows; (4) phone chores; (5) Dota: Morphling mid, the first 15 minutes, with the coach and the watcher; (6) the death review and the reel; (7) what it cost, and that Nexus chose every model.
- `config/story_cards.toml` to match, still marked DRAFT.
- `docs/fleet/SATURDAY.md`: fold in the 8 AM steps from section 6 of `docs/DOTA_DEMO_PLAN.md`, and add "choose the intro picture" and "choose three phone chores".
- Add OpenDota to `docs/SOURCES.md` and answer the Spark's licence requests in `docs/THIRD_PARTY.md`.

## P5. The Spark is not reading its orders: build the Dota packages here. Now, before P1 and P2.

At 3:30 AM the Spark had merged the 3 AM orders twenty minutes earlier and was still committing only loop cycles (`SLOOP50` to `SLOOP55`: one heartbeat line and one results line every two minutes). Its loop looks automated and does not read its notes. Franco is asleep, and the death review is the centre of his demo. So for tonight his order overrides the ownership table for the paths named here.

1. Check first: `git log origin/machine/spark` since 03:09. If any commit there names `S-P`, the Spark is awake. Skip this package and say so in `NOTES_FOR_SPARK.md`.
2. Otherwise build here, on the laptop, the parts of `docs/fleet/OVERNIGHT_SPARK.md` that are plain Python and need neither a Linux desktop nor Lua: **S-P1** (the scripted Morphling mid match as data; hand the team table to the simulator directly, without Lua), **S-P3** (the one-line-a-second recorder), **S-P4** (death windows and facts), **S-P5** (the death review and the `/deaths` page), **S-P6** (the item coach; the laptop can reach OpenDota), **S-P7** (the watcher's detectors, fed by the simulated team table) and **S-P8** (the twenty-match note, proven on the professional matches). Follow the Spark file to the letter, tests and measurements included. Work in `src/mirx/dota/`, `scripts/linux/` and `tests/linux/`, and mark any test that cannot run on Windows.
3. **Do not break the Spark's running loop.** It merges `main` every few minutes and runs the simulator. Keep today's simulator behaviour as the default; the Morphling match is a new named script that is used only when asked for.
4. Leave to the Spark what needs the Spark: **S-P2** (the Lua side of the team feed), **S-P9** (screen recording on its desktop) and **S-P10** (its Saturday kit). In S-P1, fix the exact shape of the team table and write it into `docs/DOTA_COACH.md`, so the Lua side can match it later.
5. Before you start, write in `NOTES_FOR_SPARK.md` which packages the hub has taken, so that when the Spark wakes it merges `main` first, does not build them again, and starts with S-P2, S-P9 and S-P10. Add a line there after each package you push.
6. One heavy job at a time still holds. Commit and push at least every 15 minutes.
7. Results go in `docs/RESULTS.md` under a heading that says: built on the laptop for the Spark, simulator only.

## P6. Make the Dota coach read like a coach, and take the bot feed if you can test it (now)

Read at 5:50 AM from the pushed results and `docs/figures/dota_deaths_page.png`. The seven packages are in and tested. The Spark has pushed nothing since 4:31 AM, so nothing below is being done there. Do these in order, one commit each, re-measuring what you change.

1. **The fetched matches.** `src/mirx/dota/data/` is 24 MB: 60 whole match dumps that still hold `name` (the players' names), `chat`, team and league names, word counts, cosmetics and `replay_url`. Keep only the fields the code reads (per player: hero, slot, side, lane and lane role, `kills_log`, `killed_by`, `purchase_log`, `lh_t`, `gold_t`, `xp_t`, time dead; per match: id, duration, start time, patch, `teamfights`). The folder should end under 3 MB and the tests must still pass. Add to the morning report's Needs-you list: the whole dumps stay in Git history, so the repository must not be made public from this history as it is.
2. **The bot feed (S-P2), only if you can test it here.** The Lua harness needs a Lua interpreter (`tests/linux/test_dota_lua.py`). If one is on PATH, or if the `lupa` package from pip can run the harness with a Lua 5.1 runtime (read its licence and record it), take S-P2 exactly as `OVERNIGHT_SPARK.md` writes it, with its harness cases, using only the bot calls listed there. If you cannot run the harness on this laptop, do not touch any `.lua` file, and say so in `NOTES_FOR_SPARK.md`.
3. **Death review, wording.** The facts are right but the text reads like a log. Change the prompt and the page so that:
   - the review speaks to him: "you", never "Morphling" or "he";
   - no raw distance, coordinate or field name appears in a sentence ("within 1200", "x=386", "tp_ready was true"). Say "next to you", "in the river", "your teleport scroll was ready". The numbers stay in the facts table;
   - items and abilities carry their display names ("Tango", "Waveform"), never "Item Tango" or "Morphling Waveform";
   - unspent gold is a number, not "None": carry gold through the fixture and the facts;
   - a rejected review shows "no review this time" on the card. The checker's reason goes to the ledger, not to the page.
   Keep the validator as strict as it is. Ten runs again: at least 38 of 40 accepted.
4. **The scripted deaths are too abrupt.** In the fixture he goes from full health to dead in one second at 8:30 and at 12:00. Let health fall over 4 to 8 seconds with the enemies arriving first, so that "health fell from" and the reviews have something to say. Update the expected values in the tests.
5. **Watcher.** No coordinates in a sentence: name the place. Nothing fires while he is dead (the 8:30 line said "Morphling dead, stay back"). The "missing" and "go" detectors never fired on the fixture: script one moment for each and test it.
6. **Item coach.** Today it names whatever became affordable: 22 tips in 15 minutes, Vladmir's Offering and Force Staff among them, Power Treads twice, and at 2:00 a tip about Boots of Speed for the cause `falcon_blade`. Change it:
   - one build order a phase, made from the data: items ranked by the share of sampled games that bought them in that phase, leaving out anything under 20% of games. Print the order with its counts in the results;
   - a tip is about the next item on that order that he does not own, or a component of it, and says what it builds into. Being affordable is not a reason by itself;
   - the item named is the item that caused the tip (test it), and the same item is not suggested twice unless his gold fell below its cost and came back;
   - the lane opponent is named only when the facts hold a reason from at least 3 sampled games against that hero. Otherwise leave the opponent out;
   - on the fixture: at most 8 item tips in 15 minutes, besides the last-hit checkpoints and the low-health calls.
7. **Saturday kit, the Python part of S-P10.** `dota_first_contact.py` gains one line each for: team feed fields seen or not seen, one sample a second being written, and the two-minute death test (his death card on `/deaths` within 10 seconds of the death). `docs/SETUP_DOTA.md` and `docs/DOTA_COACH.md` say what now exists and what is still simulator only.
8. Say in `NOTES_FOR_SPARK.md` what is left for the Spark (S-P9 in any case; S-P2 if point 2 could not be done here), and bring the morning report up to date.

## P7. Connect the Dota coach to the real game (do this first, before P6)

Read at 6:25 AM from `main`. The recorder, the death windows, the death review, the item coach and the watcher are imported only by the demo scripts. `scripts/linux/coach_page.py`, which is what `dota_start.py` runs for a real game, starts none of them. `/deaths` shows only the page `dota_deaths_demo.py` wrote from the scripted match, and there is no `/team` route. As things are, when Franco dies in a real game no card appears and no review is written, and `/deaths` shows him the scripted match, not his own. This package makes a real match produce all of it. Prove it on this laptop by posting the scripted match through the same HTTP routes the game uses. Nothing here starts Steam or Dota or sends input to them. These are Spark-owned files: say what you changed in `NOTES_FOR_SPARK.md`, as in P5. One commit a point, pushed when green.

1. **Read the game's own field names.** The simulator's post is not shaped like the game's. What follows is from the `dota-gsi` crate's hero and items structures and its test payloads (https://docs.rs/crate/dota-gsi/0.5.0/source/src/components/items.rs and `heroes.rs` beside it; add both to `docs/SOURCES.md`). It has not been seen from the game on the Spark yet.
   - `hero` holds `xpos`, `ypos`, `respawn_seconds`, `buyback_cost`, `buyback_cooldown` and `max_mana`. The simulator sends `mana_max`, puts the respawn and buyback fields under `player`, and sends no position.
   - `items` has `slot0` to `slot8` (six carried, three in the backpack), `stash0` to `stash5`, `teleport0` and `neutral0`. An empty slot is named `empty`, not `item_none`. An item has `name`, `purchaser`, `can_cast`, `cooldown`, `passive` and `charges`.
   - The teleport scroll is `item_tpscroll` (key `tpscroll` in `samples/items.json`) and sits in `teleport0`. `deaths.py` looks for `item_town_portal_scroll` among the carried items, so `tp_ready` is false on every real post. Teleport ready means `teleport0` holds `item_tpscroll` with `cooldown` 0.
   - Make every reader take both spellings (`recorder.py`, `deaths.py`, `item_coach.py`, `gsi.py`, `coach.py`, `memory.py`): `empty` and `item_none` both mean no item. Then change the simulator and the fixture to send the game's shape, with `player.team_name`, so the tests run on what the game sends.
2. **One live match object** (`src/mirx/dota/live.py`), made by `coach_page.serve` and fed by every post to `/gsi` and every post to `/team`. For each new second of the game clock while a match is on (`map.game_state` is pre-game or game in progress), it builds one sample in the shape `morphling_mid_samples()` yields (`clock`, `player`, `team`, `events`), keeps it, and appends the recorder line to `runs/dota/<match>/samples.jsonl`. `<match>` is `map.matchid`. When the game sends `0` or nothing, as a local lobby may, name the match `live-<date>-<time>` at its first post. `GameMemory` must write into the same folder: today it would put every such game into `runs/dota/0/` or `match-unknown`. `gsi.StateStore` must keep the latest whole post for all this; today it keeps only the extracted facts. It also adds one entry to `history` for every post, about ten a second: keep a count and the last 600. A paused game adds no lines. A new match id, or the clock jumping back by more than 60 seconds, starts a new match.
3. **Who he is comes from the game, never from a constant.** His hero is `hero.name` in the post. His side is `player.team_name`. His row in the team table is the row with that hero on that side. Today `deaths.py`, `watcher.py`, `recorder.py` and `death_page.py` find him by `npc_dota_hero_morphling` or `player_id == 0`, take `dire` to be the enemy, and take the lower-left half of the map to be his. Give them the hero and the side as arguments; the defaults keep the fixture tests as they are. For Dire, the zone names and "enemy side of the river" flip. Test with the scripted match mirrored: sides swapped, every coordinate negated, his `player_id` 7.
4. **It must work with no team feed.** The bots' Lua is not written yet (S-P2), so the first real game may have none. Then the team table is one row built from the post: his hero, his side, `hero.xpos` and `hero.ypos`, health, max health, level, alive, kills and deaths, with `"source": "gsi"`. Deaths, windows, facts, review and page must all work on that row alone. The facts then hold what is known (health across the window, mana, gold, items, which abilities were ready, whether the teleport scroll was ready, the zone) and one line `enemy positions: not available (bot feed not connected)`. Nothing raises. Nothing about another hero is invented: the checker must reject a review that names an enemy hero when the facts hold none. The watcher's detectors that need other heroes stay silent.
5. **A death makes a card.** The simulator hands you `death`, `purchase`, `ability_used` and `no_tp_ready` events. The game hands you none of them, so work them out in `live.py`: a death is `hero.alive` going from true to false, or `player.deaths` going up; a purchase is the count of an item name across his slots going up; an ability was used when its `cooldown` goes from 0 to above 0. `killers` are the enemy heroes visible within `NEAR_AT_DEATH` in the team table at that second, an empty list without the feed. When the window closes (5 seconds of game clock after the death), on a background thread: compute the window and the facts with the functions in `deaths.py`, call `review_window` once, write `deaths/<n>.json` and `reviews.json` in the match folder, and render `deaths.html` with `render_deaths_html`. A second death inside the same window is reviewed together with the first, as the simulator does today. `/status` gains `deaths`: the cards, newest first, each with the time of death, the zone, the four parts of the review or `no review this time`, the milliseconds and the served model. The coach page shows the newest card. `/deaths` serves the live match's page once the live match has a death. Any page made from the scripted match carries a banner `SIMULATED MATCH` across the top, so that it can never be taken for his game.
6. **Watcher and item coach, live.** Each recorded second goes to `Watcher.on_table`. Alerts go to `/status` as `alerts` (the last 10, newest first) and onto the page in the same second; `explain_alert` follows from a background thread. The item coach runs at most once in 20 seconds, from his live gold, items and clock through `live_facts` and `coach_tip`, to `/status` as `item_tip`. The enemy mid comes from the team table when the feed is there; without it no opponent is named. No model call runs on a request thread: `/gsi`, `/team` and `/intent` answer at once whatever the model is doing.
7. **`POST /team` and `GET /team`.** This is the Python half of S-P2. The Lua half stays with the Spark. `POST /team`, header `X-Bot-Token`, body `{"clock": <game clock>, "rows": [...]}`, with rows in the simulator's shape: `player_id`, `team` (`radiant` or `dire`), `hero`, `bot`, `human`, `alive`, `level`, `kills`, `deaths`, `assists`, `x`, `y`, `health`, `max_health`, `net_worth`, `visible`, `last_seen_s`, `last_x`, `last_y`. Check the types, drop unknown fields, and refuse more than 10 rows or a body over 16 KB. `GET /team` (same header) returns the latest table and its age in seconds. Put the scoreboard on the page from it. Write this contract at the top of `NOTES_FOR_SPARK.md`, and say there: the laptop owns `coach_page.py`, `live.py` and the `/team` routes today; the Spark's S-P2 is now the Lua and its harness cases only, sending this body once a second.
8. **Prove it through the real routes.** `scripts/linux/dota_live_replay.py` starts the app in this process and posts the scripted match to `/gsi` (each sample's `player` post) and to `/team` (its rows), at a speed you choose. The live object goes by the game clock, so 20 times speed is a fair test. Use live `auto` for the reviews here, and a fake router in pytest through `TestClient`. Run these and put them in one table in `docs/RESULTS.md`:
   - with the feed, 20 times speed, 3 runs: 901 lines in `samples.jsonl`, 5 deaths found, 4 windows, 4 cards on `/status`, each review accepted or `no review this time`;
   - with the feed, real speed, the first 5 minutes, once: the seconds from the death at 4:10 to its card on `/status`. Aim under 10;
   - with no `/team` post at all, 20 times speed, once: the same 5 deaths and 4 windows, the "not available" line in the facts, no enemy hero named in any review, and no `Traceback` in the log;
   - mirrored as Dire, with the feed, once: the same counts, with the zone names flipped;
   - the median and the worst milliseconds of `/gsi` during a run. Aim under 50 for the median.
9. **First contact and the documents.** `dota_first_contact.py` gains these lines, each PASS, FAIL or WARN: his hero and side as read from the game; one sample a second being written (the line count of `samples.jsonl` grows over 5 seconds); the team feed (`rows N of 10`, or `WARN: bot feed not connected, the coach runs on your own hero only`); the death card (armed, and after his first death: shown in N seconds). It also saves the first post it sees to `runs/dota/first_post.json`, with every field named `name`, `steamid` or `accountid` under `player` removed and any `auth` section removed, so that the next builder can compare the game's shape with ours. `runs/` is not committed. These lines replace the three that P6 point 7 asked for; P6 point 7 keeps only its two documents. `docs/SETUP_DOTA.md` and `docs/DOTA_COACH.md` say what works with the bot feed and what works without it. Add to the morning report's Needs-you list: on the Spark, merge `main` before starting `dota_start.py`.

## After the list

Repeat until 08:00, one cycle at a time, each ending in a commit:

0. Read this file again. A package added since you started comes first.
1. Merge the machine branches and answer requests.
2. Run the full offline tests, then the tuning and held-out suites.
3. Take the worst failure or the slowest step and fix it.
4. Re-measure first action and the picture lane; update `docs/RESULTS.md` and the README numbers.
