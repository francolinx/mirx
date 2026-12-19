# Overnight orders: hub (Windows laptop)

Read `docs/fleet/OVERNIGHT.md` first. Work the packages in this order. Each has a rough size; if one takes twice its size, commit what works behind a switch that is off, write what is left in your Resume note, and move on.

At the start of every package: fetch, merge the machine branches as `docs/fleet/CONTRACT.md` section 2 says, answer their requests, push `main`.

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

## After the list

Repeat until 08:00, one cycle at a time, each ending in a commit:

1. Merge the machine branches and answer requests.
2. Run the full offline tests, then the tuning and held-out suites.
3. Take the worst failure or the slowest step and fix it.
4. Re-measure first action and the picture lane; update `docs/RESULTS.md` and the README numbers.
