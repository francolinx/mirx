# Overnight orders: hub (Windows laptop)

Read `docs/fleet/OVERNIGHT.md` first. Work the packages in this order. Each has a rough size; if one takes twice its size, commit what works behind a switch that is off, write what is left in your Resume note, and move on.

At the start of every package: fetch, merge the machine branches as `docs/fleet/CONTRACT.md` section 2 says, answer their requests, push `main`.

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

## After the list

Repeat until 08:00, one cycle at a time, each ending in a commit:

0. Read this file again. A package added since you started comes first.
1. Merge the machine branches and answer requests.
2. Run the full offline tests, then the tuning and held-out suites.
3. Take the worst failure or the slowest step and fix it.
4. Re-measure first action and the picture lane; update `docs/RESULTS.md` and the README numbers.
