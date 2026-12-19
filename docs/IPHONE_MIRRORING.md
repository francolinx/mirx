# iPhone Mirroring on the Mac: ten-minute checklist for Franco

Saturday 19 December 2026. Nothing in Mirx opens iPhone Mirroring, pairs a phone or acts on a phone
by itself. You open it, you approve the one tap, and every phone action still asks for approval on
the cockpit phone. The code is in `src/mirx/agents/mac_iphone.py` (session), `src/mirx/agents/mac_ax.py`
(hardware-level click and keys), `scripts/mac/iphone_first_contact.py` (this checklist's script) and
`scripts/mac/join_check.sh` (fleet join check). Proven on our own test windows on 2026-12-19: 20/20
hardware clicks landed with a 65 ms median hold, and 11/11 hardware keys arrived (Command-1, Command-2,
Command-3, `Weather`, Return). **Not yet run on a real mirrored phone.**

## Before you start: two choices (both yours; pick one)

iPhone Mirroring needs the Mac user who is signed in at the desktop to be signed in to the **same
Apple Account as the phone**, with the phone nearby and locked. The sandbox user `dexterthetester`
is **not** signed in to an Apple Account, so iPhone Mirroring cannot work from this user as it is.

- **Choice A — sign this user in.** Sign `dexterthetester` in to your Apple Account in System
  Settings → Apple Account, with **iCloud syncing off** (turn off iCloud Drive, Photos, Mail, etc. so
  none of your data syncs into the sandbox user). Then iPhone Mirroring appears in this user's apps.
- **Choice B — run the phone lane from your own user.** In your own macOS account, open the repo
  folder and run the same commands with that account's Python virtual environment
  (`.venv/bin/python ...`, see `docs/SETUP_MAC.md` §1). Your user is already signed in to iCloud and
  your phone; Accessibility and Screen Recording must be granted to that Python there too.

Either way, keep the mirrored phone safe: use a **second phone as the cockpit** (the one that
approves approvals), put the mirrored phone on its Home Screen showing **nothing sensitive**, turn
on Do Not Disturb, and set Settings → Notifications → Show Previews → Never so no message or code
pops up.

## The ten minutes

1. **Permissions (1 min).** In the user you chose, run:
   ```bash
   .venv/bin/python scripts/mac/mac_preflight.py
   ```
   Accessibility and Screen Recording must both say PASS for that Python.
2. **Join check (1 min).** With `FLEET_URL` and `FLEET_TOKEN` in `.env` (never print the token):
   ```bash
   bash scripts/mac/join_check.sh        # runs the hub's scripts/join_fleet_check.py
   ```
   It prints PASS or FAIL for `FLEET_URL`, `FLEET_TOKEN`, runner registration and one dry-run round
   trip (task queued, pulled, result posted). It removes its temporary machine when done.
3. **Open iPhone Mirroring by hand (1 min).** Unlock the phone, keep it nearby and locked, open the
   iPhone Mirroring app and wait for the mirrored Home Screen.
4. **First contact (3 min).** With the mirrored phone on its Home Screen:
   ```bash
   .venv/bin/python scripts/mac/iphone_first_contact.py --allow-iphone-mirror
   ```
   It prints one PASS or FAIL line each for: the window exists with bundle id
   `com.apple.ScreenContinuity`; its frame and scale read; **five of five** approved taps on a
   harmless target (`Clock`, or `--target <app>`) each change the picture within 1.5 s; `press
   home` returns to the Home Screen; `open "Weather"` (or `--app <name>` for any app you name)
   opens it **three times of three**; **one approved swipe** (`scroll down`) moves the list on that
   app's screen; the takeover watch ignores Mirx's tagged events and notices untagged input (a
   running task would pause with `paused_by_user`); `open "Wallet"` is refused before any key is
   sent. Type `yes` at the approval prompt to approve the taps, opens and swipe.
5. **Start the phone lane (2 min).** In the same user, with the mirrored window visible:
   ```bash
   .venv/bin/python -m mirx.agent_runner --agent mac --name mac-mini --url "$FLEET_URL" --allow-iphone-mirror
   ```
   Type the phrase exactly when asked: `I AM AT THE KEYBOARD AND THE PHONE SHOWS NOTHING SENSITIVE`.
   A non-interactive run or any other answer is refused and nothing starts.
6. **Try one small task from the cockpit phone (1 min).** "On the phone, open Weather." Every action
   arrives as an approval on the cockpit phone; deny anything you are not sure about. The phone lane
   accepts `press home`, `press switcher`, `open "<app name>"` (Spotlight), and `click` on a picture
   element; `type` is refused on the phone.
7. **Stop (1 min).** Deny any pending approval, press Ctrl+C in the runner terminal, quit iPhone
   Mirroring yourself, lock the phone.

## What the code enforces (all tested offline or on our own test windows)

- The mirrored window counts as owned **only** when the runner has `--allow-iphone-mirror`, a person
  typed the exact phrase at the keyboard, and the window's process has bundle id
  `com.apple.ScreenContinuity`.
- **Clicks and keys are posted at the hardware level** (`kCGHIDEventTap`, 60 ms click hold, release
  built after the hold) because iPhone Mirroring ignores events posted to its process. Every event
  Mirx posts carries a marker so takeover detection ignores it. Before any event the owned app must
  be the front app and the point inside the owned window's frame, otherwise it is refused.
- **Phone keys:** `press home` (Command-1), `press switcher` (Command-2), `press cmd+3` (Spotlight)
  and `open "<name>"` (Command-3, the name key by key, Return). `open` refuses before any key is sent
  a name matching banking/wallet/password/payment words, a name longer than 30 characters, or any
  character other than letters, digits, spaces, `&`, `.` or `-`. The chord table is the hub's
  `guards.chord_allowed(keys, "iphone")`.
- **Moving around (M-P1):** `scroll up` / `scroll down` swipe the list (finger down / up the
  middle of the window); `drag <from> <to>` drags between two points (`#N` from the last picture or
  picture pixels `x,y`); `press back` swipes from the left edge. All are hardware-level events,
  tagged, only on the owned window while iPhone Mirroring is the front app, with both endpoints
  inside the window; each asks for approval like every phone action.
- **Typing (M-P2), built and switched OFF:** `type` is refused on the phone unless the runner has
  `--allow-phone-typing` AND a person types its own phrase
  `ALLOW PHONE TYPING` (on top of the phone phrase). With it on,
  `type #N "<text>"` shows the exact text in the approval card and waits for approval before a
  single key is sent; text is refused before any key if it is empty, longer than 200 characters, or
  has anything but letters, digits, spaces and ordinary punctuation (`.,!?'"-:;/&%+=()`); and one
  picture call must clearly answer that the screen is not a password, passcode, card number or
  verification-code field — yes, unsure, no answer or an error all refuse. `send`, `delete` and
  `pay` stay risky verbs: a chore that ends in sending stops at Send and asks.
- **Picture observation only**, one image turn per changed frame (`frames.ChangeGate`).
- **Every action asks for approval on the cockpit phone** (`always_ask = True`); `replay = False`.
- **Banking, wallet, password and payment apps are refused by label** and hidden from the picture.
- `close()` never quits iPhone Mirroring; it only forgets the window.

## The chore menu for checkpoint 2 — Franco picks three

These ten are chores you put off on a phone. Each is a task tagged `phone-chore` in the suite
(`c1`-`c10`, hub package P3) on the Practice Phone's ten stand-in apps: Clock, Reminders, Calendar,
Messages, Settings, Weather, Notes, Photos, Mail and Maps. They were rehearsed 2026-12-19
03:34-03:39 EST through the Practice Phone picture lane (stock `locate` + `PicturePlanner`, live
`auto`), four runs of all ten: **9/10, 9/10, 8/10, 9/10**. The real phone is used only with you
there.

| # | Chore in plain words | What Mirx does | Where it stops to ask | Rehearsal (4 runs) |
| --- | --- | --- | --- | --- |
| c1 | Set an alarm for 6:30 | Open Clock, tap the 6:30 preset, turn it on | Every tap asks on the cockpit phone | 4/4; 5.0-5.4 s; 2,754-2,860 tokens; 4 calls |
| c2 | Remind me to call the dentist | Open Reminders, tap the "Call the dentist" preset | Every tap asks | 4/4; 4.7-5.1 s; 2,886-3,186 tokens; 4 calls |
| c3 | Dentist at 10:00 | Open Calendar, tap the "Dentist 10:00" preset | Every tap asks | 4/4; 4.6-7.0 s; 2,879-4,736 tokens; 4-5 calls |
| c4 | Reply to Ana "Yes, see you then" | Open Messages, open Ana, tap the reply preset, tap Send | **Stops at Send** for approval (send is a risky verb) | 4/4; 8.7-9.2 s; 4,796-5,359 tokens; 7 calls |
| c5 | Turn on Do not disturb | Open Settings, tap Do not disturb | Every tap asks | 4/4; 4.7-5.0 s; 2,740-2,795 tokens; 4 calls |
| c6 | Refresh the forecast | Open Weather, tap Refresh | Every tap asks | 4/4; 9.4-9.9 s; 5,183-5,954 tokens; 7-8 calls (run 3 ended with a repeat loop after the check passed) |
| c7 | Add the shopping note "Milk, eggs, bread" | Open Notes, tap the preset note | Every tap asks | 4/4; 4.7-4.8 s; 2,814-3,061 tokens; 4 calls |
| c8 | Put a photo in Favorites | Open Photos, tap a photo, tap Add to Favorites | Every tap asks | 4/4; 6.2-8.9 s; 3,849-5,946 tokens; 5 calls |
| c9 | Unsubscribe from ShopMart emails | Open Mail, tap Unsubscribe on the ShopMart mail, tap Confirm | **Stops at Unsubscribe and at Confirm** for approval | 3/4 (runs 1, 2, 4 passed; run 3 could not find Confirm); 8.3-10.0 s; 5,232-5,929 tokens; 8 calls |
| c10 | Directions to the address in Sam's message | Open Maps and ask for directions to 12 Oak Street | Every tap asks | **0/4**: the planner opened Mail looking for Sam's message and could not find it (see REQUESTS.md #21) |

Chores that need typed text are covered by the typing switch: `type` on the phone is refused by
default and needs `--allow-phone-typing` plus its own typed phrase (`ALLOW PHONE TYPING`) on top of
the phone phrase; with it on, the exact text is shown for approval before a key is sent, text is
capped at 200 plain characters, and one picture call must clearly say the screen is not a
password, passcode, card number or verification-code field. It is proven on our own test window
(47/47 keys, text identical). A chore that ends in sending stops at Send and asks. Banking, wallet,
password and payment apps stay refused on every lane.

## What is not measured yet

- Real clicks and keys on a real mirrored phone (the hardware path is proven only on our own
  windows), real phone screen reading, and real coordinates on a Retina capture.
- If the phone screen is read unreliably, stop and use the Practice Phone (`/phone` on the Practice
  Office) as the demo target instead.
