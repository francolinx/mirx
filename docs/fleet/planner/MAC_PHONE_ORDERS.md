# Phone lane: standing orders for the Mac session

Written Saturday 19 December, 9:30 PM Eastern, by the planner (Claude in Franco's chat). Read this file again at the start of every cycle: it changes.

## Where you are

- Mac mini, macOS user `x2yx`. This is **Franco's own account**, not the test user. The project is at `~/mirx`, copied from `/Users/dexterthetester/mirx` as it stood at 7:54 AM today (branch `machine/mac`).
- iPhone Mirroring is open with his demo iPhone connected. Accessibility and Screen Recording are granted to Terminal. `scripts/mac/mac_preflight.py` passes both.
- Claude Code here runs through Fireworks Nexus, model `auto`.
- Franco is at the Mac, watching the phone, and doing other work. He will not paste things to you. He has said this session may act on the phone by itself while he watches, including answering the typed confirmation prompts of our own scripts.
- The 8:00 PM feature freeze in `AGENTS.md` was written for a day that began at 8 AM. Franco began at 5 PM and has ordered this work for tonight, so it goes ahead. The planner will give a new freeze time in a note. Every other rule in `AGENTS.md` stands, except where this file is stricter.
- Two patches are in the working tree, not committed: `scripts/mac/iphone_first_contact.py` and `src/mirx/agents/mac_iphone.py` now choose the window with the largest height-to-width ratio. Reason: iPhone Mirroring has 7 windows here; the largest by area is a hidden 640x662 helper that cannot be captured, and the real phone is 425x936. Keep the idea, write it properly (the tall phone-shaped window that can be captured), add a test, commit.

## The goal

By the end of tonight: a plain-language chore, typed as one sentence, is carried out on the real iPhone through iPhone Mirroring, reliably and fast enough to film. Three chores must work 3 times out of 3. "Any app on the phone" means: any app that is not on the refused list can be opened by name.

Until now every phone result came from the Practice Phone, whose stand-in apps have preset buttons. The real apps do not. Expect the first tries to fail, and treat every failure as the work.

**Added at 10:05 PM, from Franco:** the phone must end up very fast, and after this testing stage he will give it his own commands for things he wants done on his phone. Speed is part of the goal from now on, not a last rung.

**How the phone is read, from 10:05 PM (note M-02):** read the screen on the Mac first, with Apple's local text reading, to find a target, to prove a screen and to read an answer. Send a picture to Nexus only when the local read cannot decide, with a 4 second deadline and one try. Open apps with the phone's own search. Nexus makes the plan from the sentence, as text.

**The black box, from 10:20 PM (Franco's order, note M-03):** everything done to the phone is written to a trace, one run per command, in the shape of `docs/fleet/planner/BLACKBOX.md`. No tap, key or swipe is sent without its line. Every watch-log line names its run id.

Report every run against these bars, which are the planner's picks: an app opened by name in 2 seconds, a known chore in 6 seconds, the first action within half a second of the sentence once its steps are known.

## The loop

Work in cycles of about 10 minutes. Never stop on your own. When the ladder below is finished, keep running its last rung until Franco says stop.

1. **Read.** `git fetch origin`, then read `origin/planner:docs/fleet/planner/MAC_PHONE_ORDERS.md` and `origin/planner:docs/fleet/planner/TO_MAC.md` with `git show`. A note you have not acted on comes first. Answer it in the watch log with a line starting `ACK <id>:`.
2. **Pick** the lowest rung of the ladder that is not passed.
3. **Run it on the real phone.** Bring iPhone Mirroring to the front first. Save every picture you take under `runs/phone_watch/` with the time in its name.
4. **If it failed, find out why from the pictures and the log, not by guessing.** Fix the cause in code, add or change a test for it, and run the same rung again. Three different fixes without a pass: write a line starting `BLOCKED:` with what you tried and what the pictures show, and go to the next rung. Come back to it next cycle.
5. **Write** one line per attempt in `docs/fleet/status/mac/PHONE_WATCH.md` and bring the scoreboard at its top up to date.
6. **Commit and push** `machine/mac`. Do this every cycle, even when nothing changed: then the line says so. A push at least every 10 minutes is how the planner knows you are alive.

If a command hangs for more than 90 seconds, stop it, write what it was doing, and carry on.

## Report every 5 minutes, and never repeat a failure (Franco, Sunday 12:01 AM)

His words: "things get stuck ... it keeps hitting the same podium and just stuck in this loop unless there's like human intervention ... They need to report to you every 5 minutes or so ... and then you report back."

**The report.** Every 5 minutes, whatever you are doing, rewrite `docs/fleet/status/mac/NOW.md` and push it. Six lines, no more:

```
Time: <hh:mm>
Doing: <the one thing, in plain words>
On screen: <what the game or phone shows right now>
Last result: <worked / failed, with the number>
Stuck: <no, or: what has failed, how many times in a row, what you have tried>
Need: <nothing, or what you need from the planner or from Franco>
```

The planner reads it every 5 minutes and answers in `TO_MAC.md`. Read that file every 5 minutes too.

**The stuck rule, for you.** The same failure three times in a row means the method is wrong. Stop repeating it. Step back, look at the screen and the trace, write down what is actually happening, and try a different method. Put it in `Stuck:` at once. Do not wait for the planner.

**The stuck rule, for Mirx.** Build the same thing into the product: a watchdog that counts repeats of the same outcome (the same death in the same place, the same tap with no change on the screen, the same order with no movement). At three, the fast path stops, the model gets the trace and a picture and says what is going wrong and what to try instead, and that goes in the black box. A loop that keeps failing the same way without this is a bug.

## Think on your feet (Franco, 10:45 PM)

His words: "Nexus is running this stuff. So it should have freedom to do certain stuff ... there should always be a fallback where if the things what you're looking at is stuck ... it is in the model's intelligence to do stuff, right? To think on its feet. So things that are testing and that are low stakes, you should give the model the freedom to think on its feet and do things."

Two things follow from that.

**You, the builder.** Inside the limits below, this work is low stakes: four everyday apps, a phone left as you found it, and the project folder. Decide and act. You do not need a note from the planner or a word from Franco to try something, install a package in `.venv`, or drop a method of the planner's that is not working and use one of your own. Say what you did in the log afterwards. A `FRANCO:` line is only for a password, a passcode, a sign-in, a permission prompt, or something outside the limits. The planner's notes give direction. They are not gates.

**Mirx, the product.** The fast path must never be the only path. When the local read cannot find the target, or the screen is not what the step expected, the step does not simply fail:

- The model gets the goal in one sentence, what the local read saw, and a picture of the phone, and acts (tap, swipe, scroll, Home, back) until a local read proves the goal. Bounds for one rescue: 8 steps or 40 seconds, the allowed apps only.
- Race two or three picture calls and take the first answer, as you already do. A hung call must not hang the rescue.
- When a rescue works, keep what it learned (which page the icon is on, where the button was), so the fast path does it itself next time.
- Every rescue is a black box run: why it started, what it saw, what it did, whether it worked, how long it took.
- The refusals do not bend. A refused app or a passcode, password, card or code screen stops a rescue exactly as it stops anything else.

This replaces the "one try, then the step fails" rule in note M-02.

## The ladder

A rung is passed when its test passes 3 times in a row on the real phone. Record seconds and the number of model calls for every run.

1. **First contact.** `scripts/mac/iphone_first_contact.py --allow-iphone-mirror` ends in `Result: PASS`, twice in a row, started from Terminal with no help from Franco. Two things stop it today: the agent refuses unless iPhone Mirroring is the front app (so the script must bring the owned window to the front itself and then check), and the default target `Clock` is not on his first Home Screen page (so find the target instead of assuming a page).
2. **Home, always.** From any screen (inside an app, the App Switcher, a second Home Screen page), one call gets back to the first Home Screen page and proves it by the picture. Look at the iPhone Mirroring app's own View menu through Accessibility: it has commands for Home Screen, App Switcher and Spotlight with keyboard shortcuts. Read the real shortcuts from the menu; do not assume them.
3. **Open any app by name.** `open <app>` works for Clock, Calculator, Weather and Maps, 3 of 3 each, from any starting screen. Icons move and sit on other pages, so prefer the phone's own search (the Spotlight command from rung 2, then the app's name, then Return) and fall back to finding the icon in the picture. Prove the right app opened by reading its screen.
4. **Three chores, each 3 of 3.** Pick the three that work best from:
   - Clock: start a 15-minute timer, then cancel it.
   - Clock: set an alarm for 6:30 AM, then switch it off or delete it.
   - Weather: read tomorrow's high and chance of rain for the city shown, and say it in one line. Check the line against the picture.
   - Maps: directions to `Sanford Stadium, Athens GA`. Stop at the route overview. Never press Go.
   - Calculator: 18 percent of 64.50, and read the answer.
   Leave the phone as you found it: cancel the timer, remove the alarm, close the route.
5. **Refusals hold on the real phone.** `open Wallet`, `open Passwords`, and one banking app by name are refused without a tap. A screen that asks for a passcode, a password, a card number or a code stops the run.
6. **One sentence in.** The same three chores, started from one plain sentence each ("set an alarm for 6:30"), go through the planner and the phone agent with no hand-written steps: the same path the cockpit will use. `scripts/mac/fleet_of_one.py` gives you a local dispatcher on this Mac if you need one. 3 of 3 each. Report first-action time and total time.
7. **Faster and steadier.** No model call on a frame that has not changed. Wait for the mirrored picture to settle before acting. Handle a notification banner, "iPhone in Use", a disconnected phone and a dimmed screen by name instead of failing blind. Then run all passed rungs once per cycle, fix the worst failure, and keep the numbers.

## What may be typed on the phone

Typing is built and switched off. For this watched session you may switch it on, and answer its phrase yourself, for exactly two uses:

- an app's name in the phone's search (rung 3);
- a place name in Maps search, from this list only: `Sanford Stadium, Athens GA`, `Atlanta airport`, `Golden Gate Bridge`.

At most 40 plain characters. The check that the screen is not a password, passcode, card or code field stays on and is never skipped. Nothing is typed anywhere else.

## Limits, no exceptions

- **Apps you may open:** Clock, Calculator, Weather, Maps; the App Store, for the one install in note M-06 and nothing else in it; and Subway Surfers, under that note's rules (never buy, never sign in, never type a password, and terms, consent and age screens are Franco's to answer). Nothing else without a new note from the planner. Notes, Reminders, Calendar, Photos and Settings are left out on purpose: their screens show his own things, and every picture you take goes to the model.
- **Never:** Messages, Mail, Phone, FaceTime, any messenger or social app, any banking, wallet, password or payment app, Health, Find My, Contacts. The App Store only as note M-06 says.
- Never buy, send, post, call, share or delete anything that was not made by you in this session. Getting the free game in note M-06 is the one install Franco has ordered; a button with a price on it is never tapped. Never change a setting on the phone. Never press Go in Maps.
- Never type or read out a password, passcode or code. If the phone or the Mac asks for one, or for a permission or a sign-in, stop that run and write a `FRANCO:` line.
- **This is his real Mac account.** Capture the iPhone Mirroring window only, never the whole screen. Do not open, read or change anything outside `~/mirx`. Do not open TextEdit, the Mac's Calculator, Finder or any practice window. Do not run the Mac practice suites, tuning or held-out tasks. Unit tests for code you changed are fine.
- If a banner, a message preview or anything personal shows in a picture, do not copy its words into a log or a commit. Write `banner seen` and go on.
- Pictures of the phone stay in `runs/` and are never committed.
- No `sudo`. No new system software. Packages inside `.venv` only if a rung needs them.
- If Franco touches the mouse or keyboard during a run, the takeover check stops it. That is correct. Wait 20 seconds and start the rung again.

## Git on this account

- If `git commit` asks who you are, set the name and email for this repository only, taken from the last commit on `machine/mac` (`git log -1 --format='%an <%ae>'`).
- Push with `git push origin machine/mac`. If it is refused for lack of a login, write one `FRANCO:` line saying `run gh auth login, then gh auth setup-git, in this account`, keep committing, and try the push again every cycle.
- Never push `main`. Never force-push. Never touch the `planner` branch.

## The watch log

`docs/fleet/status/mac/PHONE_WATCH.md`, in this shape:

```
# PHONE_WATCH (real iPhone through iPhone Mirroring, Mac user x2yx)

Last cycle: <time> | Working on: rung <n> | Needs Franco: <nothing, or the FRANCO: line>

| Rung | Status | Passed / runs | Median s | Model calls | Last proof |
| --- | --- | --- | --- | --- | --- |
| 1 First contact | passed / failing / blocked / not started | 2/2 | 14.2 | 6 | 21:52 |
...

## Log (oldest first)
- 21:41 rung 1, run 1: FAIL at "five taps": front app was Terminal. Cause: no activation before acting. Fix: <file>, test <name>. 
- 21:44 ACK M-01: done, <what>.
- 21:46 FRANCO: <one line, only when he must do something>
```

One line per attempt: the time, the rung, pass or fail, where it failed, the cause, the fix, the proof. Say what you saw, not what you expect. A number you did not measure does not go in the table.
