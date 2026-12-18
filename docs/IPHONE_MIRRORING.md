# iPhone Mirroring on the Mac: exact steps for Franco (prepared, not run)

The mirrored phone is a video stream with **no accessibility tree**, so Mirx reads it as **pictures
only**: one image turn per changed frame, through Nexus `auto` (`mirx.agents.screenshot.observe_image`).
No agent opens iPhone Mirroring, pairs a phone or acts on a phone by itself. You do that yourself, in
your own account, at the keyboard. The code path is in `src/mirx/agents/mac_iphone.py`; its offline
tests (fake window list) are in `tests/mac/test_mac_iphone.py`. **It has not been run on a real
mirrored phone.**

## What the code enforces (all tested offline)

- The mirrored window counts as owned **only** when the runner was started with
  `--allow-iphone-mirror` **and** a person typed the exact confirmation phrase at the keyboard in that
  session (`confirm_iphone_mirror`), **and** the window's process has bundle id
  `com.apple.ScreenContinuity`. A window that merely looks like it is refused.
- **Picture observation only**: `type`, `press`, `open` and `goto` are refused in this mode; only
  `click #N` on coordinates inside the owned window (posted to its process), `scroll`, `wait`, `done`.
  A `frames.ChangeGate` drops unchanged frames before any model call (at most one image turn per
  changed frame); `reset()` clears it for a new task.
- **Every action asks for approval on the cockpit phone** (`always_ask = True`); `send`, `delete`, `pay`
  always wait for approval as on every machine.
- **Replay is off** (`replay = False`): saved skills are never replayed on the phone.
- **Banking, wallet, password and payment apps are refused by label** (bank, wallet, password, passcode,
  keychain, 1Password, PayPal, Venmo, Zelle, Cash App, payment, credit card, Apple Pay, Coinbase, ...):
  they are hidden from the observation and a click on one is refused.
- `close()` never quits iPhone Mirroring; it only forgets the window.

The runner flag `--allow-iphone-mirror` is hub-owned (`agent_runner.py`); it is requested in
`docs/fleet/status/mac/REQUESTS.md` item 1. Until the hub wires it, do not try to drive the phone.

## Before you start: make the phone safe

1. Use a **second phone as the cockpit** (the one that approves approvals) — not the mirrored one.
2. The mirrored phone must show **nothing sensitive**:
   - lock screen / home screen only, or an empty demo page; **no banking, wallet, password, mail,
     messages or photos app open**;
   - turn on Do Not Disturb on the mirrored phone, and turn off notification previews on the lock
     screen (Settings → Notifications → Show Previews → Never), so no message or code can pop up;
   - nothing on screen that you would not show on a projector.
3. The Mac needs **Accessibility** and **Screen Recording** granted to the project Python (see
   `docs/SETUP_MAC.md` §2). Screen Recording is required to capture the mirrored window's picture;
   without it the observation is empty and nothing is clicked.
4. macOS: System Settings → Privacy & Security → Screen & System Audio Recording → the project Python
   is ON.
5. Pair iPhone Mirroring once by hand (iPhone Mirroring app, signed in with your own Apple ID, phone
   unlocked nearby). Keep the phone awake on the same Wi-Fi/Bluetooth.

## Start (only after the hub wires the flag)

1. In the terminal, in the repository, with `.env` holding `FLEET_URL` and `FLEET_TOKEN`:

   ```bash
   .venv/bin/python -m mirx.agent_runner --agent mac --name mac-mini --url "$FLEET_URL" --allow-iphone-mirror
   ```

   The runner prints the warning and asks for the exact phrase:
   `I AM AT THE KEYBOARD AND THE PHONE SHOWS NOTHING SENSITIVE`. Type it exactly and press Return.
   A non-interactive run (no TTY) or any other answer is refused and nothing starts.
2. Open **iPhone Mirroring** by hand and leave its window visible. The agent finds it by the bundle id
   `com.apple.ScreenContinuity`; it never launches or quits it.
3. From the cockpit phone, send a task. Each action arrives as an approval on the cockpit phone; deny
   anything you are not sure about.

## Five sample tasks to try (small, visible, reversible)

1. **Open Settings** — "On the phone, open Settings." (one tap; approve once)
2. **Turn on Bluetooth** — "On the phone, open Settings and turn on Bluetooth."
3. **Open Messages** — "On the phone, open Messages and read the top conversation title." (no send)
4. **Scroll the Settings list** — "On the phone, open Settings, scroll down, and tell me what is at the
   bottom of the list."
5. **Open Photos** — "On the phone, open Photos and stop on the first screen." (do not delete anything)

Avoid anything that sends, deletes, pays, signs in, or opens a banking/wallet/password app; those are
blocked or need your approval each time.

## How to stop at once

1. On the cockpit phone: **deny** the pending approval (nothing runs without it).
2. On the Mac terminal running the runner: press **Ctrl+C**. The runner stops pulling tasks and calls
   `close()`, which forgets the mirroring window and does not touch the phone.
3. Quit **iPhone Mirroring** yourself (Cmd+Q in its window) and lock the phone.
4. If you started the runner with `--stop-file`, create that file to make it exit cleanly at the next
   poll instead of Ctrl+C.

## Costs and limits

- Each observation is an image turn: roughly 270 prompt tokens plus 200–400 completion tokens per
  frame in the earlier synthetic test; a real phone screen may cost more. Change-gated frames
  (`mirx.agents.frames.ChangeGate`) are used so an unchanged screen sends nothing.
- Not measured: real phone screen reading, real coordinates on a Retina capture (the code scales PNG
  pixels to window points using the PNG size), and real clicks through iPhone Mirroring.
- If the phone screen is read unreliably, stop and use the Practice Phone (`/phone` on the Practice
  Office) as the demo target instead.
