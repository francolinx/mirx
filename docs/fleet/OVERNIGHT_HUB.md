# Overnight orders: hub (Windows laptop)

Read `docs/fleet/OVERNIGHT.md` first. Work the packages in this order. Each has a rough size; if one takes twice its size, commit what works behind a switch that is off, write what is left in your Resume note, and move on.

At the start of every package: fetch, merge the machine branches as `docs/fleet/CONTRACT.md` section 2 says, answer their requests, push `main`.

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

## After the list

Repeat until 08:00, one cycle at a time, each ending in a commit:

0. Read this file again. A package added since you started comes first.
1. Merge the machine branches and answer requests.
2. Run the full offline tests, then the tuning and held-out suites.
3. Take the worst failure or the slowest step and fix it.
4. Re-measure first action and the picture lane; update `docs/RESULTS.md` and the README numbers.
