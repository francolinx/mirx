# Overnight orders: Mac Mini

Read `docs/fleet/OVERNIGHT.md` first. You own what `docs/fleet/CONTRACT.md` says you own. Work the packages in this order. If one takes twice its size, commit what works behind a switch that is off, write what is left in your Resume note, and move on.

At the start of every package: fetch and merge `origin/main`, read `NOTES_FOR_MAC.md`.

**Changed Saturday 3:10 AM: new orders from Franco. Read these four points, then start M-P1 now. M-P1 to M-P3 (below M-N08) come before the loop.**

1. Franco said at about 2:40 AM: Mirx should be able to use **any app on the phone**, and the phone part of the demo should be **chores he has to do on the phone but puts off**. He has not chosen them yet. Your job is to have the ability and a menu of ten rehearsed chores ready for him at checkpoint 2.
2. **Read this file again before each package and each loop cycle.** Franco may add more.
3. **Take the time from the system clock** (`date`) whenever you write a time or decide whether to stop. Never estimate it. The stop time is 08:00 by that clock.
4. What has not moved: nothing tonight touches iPhone Mirroring; the phone lane runs only with Franco present and the typed phrase; every phone action asks for approval; banking, wallet, password and payment apps stay refused. "Any app" means any app outside that list.

Saturday's checkpoint for this machine is the phone: Franco's own iPhone, through iPhone Mirroring, with him at the keyboard. Nothing tonight touches iPhone Mirroring. Everything is proven on windows you launch yourself.

## What is known about iPhone Mirroring (from `docs/ECOSYSTEM.md`)

- Clicks posted to its process (`CGEventPostToPid`, what `mac_ax.py` does today) are ignored. It needs real input while it is the front app.
- The projects that work post at the hardware level (`CGEventPost` with `kCGHIDEventTap`), hold the button for tens of milliseconds, and build the release event after the hold so its timestamp shows the hold.
- Its keyboard shortcuts: Home is Command-1, App Switcher is Command-2, Spotlight is Command-3. Typing an app's name into Spotlight and pressing Return opens the app with no picture at all.
- If the phone asks to unlock, stop and tell the person.

None of this has been tried on this Mac. Saturday will tell.

## M-N01. Taps that land, part F1 (90 minutes)

- In `mac_ax.py`: a hardware-level click. Activate the owned app; confirm it is the front app and the point is inside the owned window's frame, otherwise refuse; move, press, hold (default 60 ms), build the release after the hold, release. Mark every event Mirx posts so takeover detection can ignore it.
- Refusal tests first: not the front app, point outside the frame, window not owned.
- Proof without the phone: a small test window you launch yourself that records each click it receives (position, time down, time up) to `runs/`. Show that the position is right on this display's scale, that the hold is honoured, and that the click arrives. Measure 20 clicks: hits and median milliseconds.
- `mac_iphone.py` uses the hardware-level click. It still runs only with `--allow-iphone-mirror` and the typed phrase.

## M-N02. Phone keys, part F2 (60 minutes)

- In `mac_iphone.py`, accept `press home` (Command-1), `press switcher` (Command-2) and `open "<name>"` (Command-3, the name, Return).
- `open` refuses, before any key is sent: a name that `phone_app_forbidden` matches; a name longer than 30 characters; a name with anything but letters, digits, spaces, `&`, `.` or `-`.
- `type` stays refused on the phone. Every phone action still asks for approval.
- Use the hub's `chord_allowed(keys, "iphone")` when it is on main; until then keep the same four-key table locally.
- Prove key delivery on your own test window. Tests for every refusal.

## M-N03. Takeover detection on the Mac, part E1 (60 minutes)

Detect physical mouse or keyboard input while a task runs, ignoring events Mirx posted, and pause through the hub's `TakeoverWatch` (shim it until it lands). Record only that an event happened and when. Prefer a way that needs no new permission; if the only reliable way needs Input Monitoring, build it, leave it off, and write the exact click path under Needs Franco. Test with a second process posting unmarked events (they count as physical) and with Mirx's own events (they must not).

## M-N04. The held-out task that fails (45 minutes)

`h11` is 0 of 3 because of the Command-O guard. Fix it inside what you own (how the agent presents the open dialog and its fields), or write the exact guard change you need in `REQUESTS.md` and go on. Run tuning and held-out three times each and record the table.

## M-N05. Picture lane on the Mac (60 minutes)

When `locate()` is on main: `MacAgent(observe="image")` uses it with the hardware-level click. Measure on a 12-target grid in your own test window and on the Practice Phone page: hits and median milliseconds a tap. Until `locate()` lands, do M-N06 and M-N07 and come back.

## M-N06. Saturday kit for the phone (45 minutes)

- `scripts/mac/iphone_first_contact.py`, for Franco to run with the phone connected. It checks, one PASS or FAIL line each: the iPhone Mirroring window exists and has the right bundle id; its frame and scale; one approved tap on a harmless target changes the picture within 1.5 s; `press home` returns to the Home Screen; `open "Weather"` opens it; `open "Wallet"` is refused.
- Rewrite `docs/IPHONE_MIRRORING.md` as a ten-minute checklist. Say plainly that iPhone Mirroring needs the Mac user signed in to the same Apple Account as the phone, the phone nearby and locked, and that the sandbox user `dexterthetester` is not signed in. Give Franco the two choices (sign this user in with iCloud syncing off, or run the phone lane from his own user) without choosing for him.
- `scripts/mac/join_check.sh`: PASS or FAIL for `FLEET_URL`, `FLEET_TOKEN`, runner registration and one dry-run round trip.

## M-N07. Housekeeping (20 minutes)

Delete the seven stray probe files you created in `~/Documents` (only the ones listed in your status file, by exact name). Bring `docs/SETUP_MAC.md` up to date.

## M-N08. First action on the Mac desktop (30 minutes, after the hub's eager start is on main)

Twenty runs of the Mac desktop tasks: median and p90 to first action, with the success rate, next to today's 1,292 ms.

## Franco's 3 AM orders: any app on the phone, and the chores

## M-P1. Moving around any app (60 minutes)

- `open "<name>"` already opens any app that is not refused. Add what a real app needs after that, on the phone surface, with the hardware-level events from M-N01 and only inside the owned window: `scroll up` and `scroll down` (a swipe), `drag <from> <to>` (the hub's verb), and going back (a swipe from the left edge). Each goes through the gate and each asks, like every phone action.
- Refusal tests first: a start or end point outside the window, a window that is not owned, not the front app.
- Proof without the phone: your own test window records what it received. Twenty swipes: did the content move the right way and how far, median milliseconds.
- With the picture lane: on the Practice Phone page, open a list, scroll to an item that starts off screen, and tap it. Ten runs: successes and seconds.

## M-P2. Typing on the phone, built and switched off (60 minutes)

Chores need text (a reply, a reminder, an event name). Tonight's reading was that `type` stays refused on the phone, and it does by default.

- A switch `--allow-phone-typing`, off, that needs its own typed phrase on top of the phone phrase. With it on, `type "<text>"` on the phone shows the exact text and waits for approval before a single key is sent.
- Refused before any key, switch or no switch: text longer than 200 characters; anything but letters, digits, spaces and ordinary punctuation; and any screen that looks like a password, passcode, card number or verification-code field. Ask that last question with one picture call that answers yes, no or unsure, and treat everything but a clear no as a refusal.
- `send`, `pay` and `delete` stay risky verbs: a chore that ends in sending stops at the Send button and asks.
- Tests for every refusal. Prove key delivery on your own test window.
- If the switch needs a line in the hub's policy file, ask for it in `REQUESTS.md` and keep a local table until it answers.

## M-P3. The chore menu (60 minutes)

- The hub is adding ten practice chores to the Practice Phone (package P3 in its file). When they are on main, run all ten through your picture lane, three runs each: successes, seconds, model calls. Until then, write the ten as tasks in `tasks_mac.py` against the Practice Phone pages that exist.
- In `docs/IPHONE_MIRRORING.md`, add the menu for checkpoint 2: the ten chores in plain words, what Mirx does in each, where it stops to ask, and how each looked in rehearsal. Franco picks three. The real phone is used only with him there.
- Update `scripts/mac/iphone_first_contact.py`: after the existing checks, one approved swipe that moves a list, and `open "<name>"` for an app Franco names when he runs it.

## After the list

Repeat until 08:00 by the system clock, each cycle ending in a commit. Read this file again first. Then run `tests/mac/` and `tests/conformance/`, the Mac tuning and held-out tasks and the ten chores; fix the worst failure or the slowest step; re-measure; update `RESULTS.md`. A cycle that only repeats a passing run does not count.
