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
  `I APPROVE TYPING ON THE PHONE WITH MY OWN WORDS` (on top of the phone phrase). With it on,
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

These ten are chores you put off on a phone. Each is a task tagged `phone-chore` in
`src/mirx/evals/tasks_mac.py` (pc1-pc10), written against the Practice Phone pages that exist
today (the Settings list and the Messages list; the hub's fuller practice chores will be added to
the Practice Phone and rehearsed the same way when they land). They were rehearsed 2026-12-19
03:25-03:28 EST through the Practice Phone picture lane (stock `locate` + `PicturePlanner`, live
`auto`), three runs each. The real phone is used only with you there.

| # | Chore in plain words | What Mirx does | Where it stops to ask | Rehearsal (3 runs) |
| --- | --- | --- | --- | --- |
| pc1 | Silence notifications: turn on Do not disturb | Open Settings, tap Do not disturb | Every tap asks on the cockpit phone | 3/3; 5.06 / 5.01 / 5.04 s; 4 model calls |
| pc2 | Night mode: turn on Dark mode | Open Settings, tap Dark mode | Every tap asks | 3/3; 5.18 / 4.61 / 4.97 s; 4 calls |
| pc3 | Save battery/data: turn off Wi-Fi | Open Settings, tap Wi-Fi | Every tap asks | 3/3; 4.77 / 4.98 / 4.77 s; 4 calls |
| pc4 | Connect earbuds: turn on Bluetooth | Open Settings, tap Bluetooth | Every tap asks | 3/3; 4.77 / 4.77 / 5.21 s; 4 calls |
| pc5 | Stop the screen turning: turn on Auto-rotate (below the fold) | Open Settings, scroll down, tap Auto-rotate | Every tap and the scroll ask | 3/3; 5.69 / 5.92 / 5.35 s; 5 calls |
| pc6 | Save battery: turn on Battery saver (below the fold) | Open Settings, scroll down, tap Battery saver | Every tap and the scroll ask | 3/3; 6.20 / 5.71 / 5.89 s; 5 calls |
| pc7 | Clear a message from Sam | Open Messages, tap the message's delete control | Stops at Delete for approval (delete is a risky verb) | 3/3 checks passed; 7.23 / 11.48 / 18.21 s; 5-13 calls; in runs 2-3 the delete was approved and the message gone, then the planner kept scrolling (blocked "cannot" / repeat loop) |
| pc8 | Clear a message from Tom | Open Messages, tap the message's delete control | Stops at Delete for approval | 2/3; 6.00 / 7.94 / 8.22 s; 4-6 calls; run 3 said done without deleting |
| pc9 | Turn on Hotspot and NFC | Open Settings, tap Hotspot and NFC | Every tap asks | 3/3; 5.90 / 5.95 / 5.89 s; 5 calls |
| pc10 | Flight mode: turn off Location and turn on Airplane mode | Open Settings, tap Location and Airplane mode | Every tap asks | 3/3; 6.51 / 5.95 / 6.41 s; 5 calls |

Chores that need text (a reply, a reminder, an event name) are prepared: `type` is built and
switched off (`--allow-phone-typing` plus its own phrase, refused on password/passcode/card/code
screens) and proven on our own test window (47/47 keys, text identical); they will be rehearsed
when the Practice Phone has the pages for them. A chore that ends in sending stops at Send and
asks. Banking, wallet, password and payment apps stay refused on every lane.

## What is not measured yet

- Real clicks and keys on a real mirrored phone (the hardware path is proven only on our own
  windows), real phone screen reading, and real coordinates on a Retina capture.
- If the phone screen is read unreliably, stop and use the Practice Phone (`/phone` on the Practice
  Office) as the demo target instead.
