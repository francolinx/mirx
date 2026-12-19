# Overnight orders: Mac Mini

Read `docs/fleet/OVERNIGHT.md` first. You own what `docs/fleet/CONTRACT.md` says you own. Work the packages in this order. If one takes twice its size, commit what works behind a switch that is off, write what is left in your Resume note, and move on.

At the start of every package: fetch and merge `origin/main`, read `NOTES_FOR_MAC.md`.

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

## After the list

Repeat until 08:00, each cycle ending in a commit: run `tests/mac/` and `tests/conformance/`, then the Mac tuning and held-out tasks; fix the worst failure or the slowest step; re-measure; update `RESULTS.md`.
