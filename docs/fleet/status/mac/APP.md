# APP.md — Mirx.app on the Mac (M-69 to M-72)

Written by the Mac session, Monday 21 December 2026, 05:56 EST, on the Mac mini, macOS user `x2yx`.

## What is installed now

- `~/mirx/Mirx.app` (built by the planner's `scripts/mac/install_app.sh` at 05:44, box mode:
  `MIRX_APP_MODE=dialog`), with a shortcut `~/Desktop/Mirx.app -> /Users/x2yx/mirx/Mirx.app`.
- The app opens Terminal on `scripts/mac/app_dialog.command`: a small box titled **Mirx** with
  **Quit / Show the best run / Play Subway Surfers**. Play runs
  `.venv/bin/python scripts/mac/phone_subway_play.py --allow-iphone-mirror --runs 3`.
- The icon in `Mirx.app/Contents/Resources/mirx.icns` was built by `make_app.sh` from
  `assets/mirx.png` (the new octagon logo, identical to `origin/planner`). I did not see Finder's
  rendering of it; the pill's mark at rest is the octagon with a face (see `figures/app_pill.png`).
- The files taken from `origin/planner` are identical to it, except `scripts/mac/app_dialog.command`,
  which has one local fix (below).

## The machine

- `sw_vers`: ProductVersion **27.3**, BuildVersion **26C62**.
- `lsappinfo front` (phone in front): `ASN:0x0-0x86e86e:`
- `lsappinfo info -only bundleid "$(lsappinfo front)"` prints the whole info block on macOS 27
  (the `-only` filter is ignored):
  ```
  [ NULL ]  ASN:0x0-0x86e86e: (in front)
      bundleID="com.apple.ScreenContinuity"
      bundle path=[ NULL ]
      executable path=[ NULL ]
   !cgsConnection !signalled type=[ NULL ]  flavor=[ NULL ]  Version=[ NULL ]  Arch=!!none
  ```
- iPhone Mirroring pid 51204; its phone window is (9, 82, 325, 718) on the 1920x1080 screen.

## Why the player said "FAIL: iPhone Mirroring is not the front app" (M-72)

Two causes, both measured on this Mac:

1. **`NSRunningApplication.activateWithOptions_` is ignored from a background process.**
   From Terminal/Claude in front, `PyObjCBackend.activate(pid)` (the old code) left the phone behind
   for the full 6 s I watched (`front_pid` stayed 36947 / 9621, `lsappinfo` showed Claude / Terminal).
   `NSWorkspace.openApplicationAtURL_configuration_completionHandler_` (what `open -b` does) brought
   iPhone Mirroring to the front in **0.06 s**; via `AX.bring_to_front` with the real backend, from
   Terminal in front: **0.05 s**.
2. **`front_pid()` (NSWorkspace.frontmostApplication) is cached inside a process until the run loop
   runs once.** In a background Python that never pumps a run loop, `front_pid()` kept returning the
   front app from the moment the process started, even after `lsappinfo` showed the phone in front.
   One zero-interval spin (`NSRunLoop.currentRunLoop().runUntilDate_(NSDate.dateWithTimeIntervalSinceNow_(0.0))`,
   ~0.1 ms) makes the next read current; a fresh process also reads correctly.

What changed (on `machine/mac`):

- `src/mirx/agents/mac_ax.py`: `PyObjCBackend.activate()` asks LaunchServices
  (`NSWorkspace.openApplicationAtURL_configuration_completionHandler_`) first and falls back to
  `activateWithOptions_`; `front_pid()` pumps the run loop before reading; new `bring_to_front()`
  retries `activate` every 0.4 s up to **4.0 s** with the same strict check (`front_pid() == pid`);
  `hardware_click`, `hardware_drag`, `hardware_scroll` and `hardware_key` use it too (were 1.5 s).
- `scripts/mac/phone_subway_play.py`: the 1.5 s activate loop is replaced by
  `AX.bring_to_front(backend, pid, budget_s=4.0)`; the refusal text and the check are unchanged.
- `tests/mac/test_mac_phone_front.py`: 8 offline tests with a fake backend (retry, already front,
  strict refusal when another pid comes front, 4 s budget, LaunchServices first, fallbacks, pump
  before read). All pass.
- `scripts/mac/app_dialog.command` (planner's file, local fix): `front_app()` did
  `sed -e 's/.*=//' -e 's/"//g'` on the multi-line `lsappinfo info -only bundleid` output, so it
  returned several lines and `phone_is_front` was never true; the box always waited its full
  4 + 12 s before running the player. Now it takes just the `bundleID="..."` line. **Please take this
  into planner** (`scripts/mac/app_dialog.command`); the next installer run from planner would
  overwrite it.

## Button tests (real phone, from the box)

- **05:50, box before the `front_app` fix:** pressed **Play Subway Surfers** in the box
  (accessibility press on our own dialog, osascript pid 63501). The player started **17.66 s**
  after the press (box waited 4 s + 12 s), brought the phone to the front itself in ~0.05 s, and the
  set ran: run 1 score 197, run 2 score 257, run 3 score 1975, `Result: PASS`.
- **05:54, box with the fixed `front_app`:** box pid 66593 started 05:54:10; pressed **Play Subway
  Surfers** at ~05:54:17; player pid 66652 started **05:54:18** (under 1 s, no 16 s wait). The player
  then printed `You have the mouse. Waiting.` — the mouse was moving and the front app was
  switching (OBS Studio, Finder, Terminal) at the time, so the human-takeover guard held. The box and
  player then ended without a set (no `Result:` line). This was not a front-app failure.

## The pill (M-72 item 3)

Pythons on this Mac:

| Python | Version | Tk |
| --- | --- | --- |
| `.venv/bin/python` | 3.12.16 | no tkinter |
| `/opt/homebrew/bin/python3.12` | 3.12.16 | no tkinter |
| `/usr/bin/python3` | 3.9.6 | 8.5 (draws nothing) |
| `~/.local/bin/python3.11` (uv-managed CPython) | 3.11.15 | **9.0** |

`uv` is not on PATH (its Python lives in `~/.local/share/uv/python/...`), and the installer's search
list does not include `~/.local/bin/python3.11`. With it, the pill works:

```
MIRX_APP_PYTHON=$HOME/.local/bin/python3.11 $HOME/.local/bin/python3.11 scripts/mirx_app.py --seconds 12
```

- Pill window: (793, 35) 335x120, layer 19 (floating), top centre — it does **not** overlap the
  phone window (9, 82, 325, 718).
- It shows the octagon-face logo, **Mirx**, "Click a button", the mic / square / X buttons and the
  two buttons **Play Subway Surfers** and **Show the best run**.
- Screenshot of the pill window only (no phone, no other window): `figures/app_pill.png`. The
  window frame (title "Mirx pill") is visible, not see-through, as the planner already knew.
- Observed while the pill was up: the pill window moved left on two runs (to x=66, then to x=7).
  Only a drag on the pill or an `avoid` message moves it, and `mirx_app.py` sends no `avoid`; the
  mouse and front app were changing at the same time (something or someone else was using the
  machine). Not explained; noted here.

**Mirx.app stays in box mode.** The pill app is a new app to macOS and would need Screen Recording
and Accessibility granted to `Mirx.app` itself (the box runs from Terminal, which already has
them). Switching the installed app to the pill without those grants would cost the game its
capture and keys, and testing it would raise permission prompts that are Franco's to answer. To
switch: `MIRX_APP_PYTHON=$HOME/.local/bin/python3.11 MIRX_APP_MODE=pill bash scripts/mac/make_app.sh ~/mirx`,
then grant `Mirx.app` Screen Recording and Accessibility in System Settings, then open it.

## M-75: the crash of 06:31 and 06:32, and the bar's loop (Monday 06:59 EST)

**Not my uncommitted edits.** Since 05:57 my work was committed (`da2ea5c2`); the only unstaged file
was `GAME_BENCH.md` (rows the player appends). The files in the tree at 06:30-06:31 were the
planner's, put there by the installer (`runs/app/installed_from` = `f26adb2e`). The crash is in code
that predates `da2ea5c2`: `guard_input()` was already in `hardware_key`.

**The crash.** `runs/app/subway.log` (06:32) and the blackbox traces `063122_d568ff5273` /
`063202_c545e8a8bb`: 570-608 ms after the player started it sent `press switcher` (cmd+2) and
`hardware_key` raised `mirx.agents.mac_ax.HumanTakeover: human has the mouse/keyboard`. Cause:

- Franco's click on the bar's **Play** button is a mouse event a moment before the player acts, so
  the hands-off watch sees a person on the mouse.
- The phone was on the Home Screen (not the game), so `handle_non_run` found nothing it knew and
  called `kill_and_relaunch()` -> `session.act(Command("press", "switcher"))` -> `hardware_key` ->
  `guard_input()` -> `HumanTakeover`. `_click_scaled` and `drag()` caught `HumanTakeover`; the
  `session.act`/`session.swipe` calls inside `kill_and_relaunch` did not, so it left `main()` as a
  traceback and the bar logged `failed: Traceback (most recent call last):`.

**What changed in `scripts/mac/phone_subway_play.py`** (planner-owned file, local fix — take it):

1. `_swipe_scaled` and `_act_waits` catch `AX.HumanTakeover`: print `You have the mouse. Waiting.`,
   `backend.wait_for_human()`, `Resuming.`, and return False so the sequence stops there (nothing
   is sent). The two second half-taps of `side_double_tap` are guarded too.
2. M-75 item 3: `kill_and_relaunch()` (press switcher, swipe the card, App Switcher taps — what
   lost the phone in the camera at 05:58-06:00) is **removed**. A screen the player does not know
   (camera, Home Screen, another app, an ad with no known X) raises `NotTheGame` and the player
   stops with `FAIL: the phone is not showing the game` (exit 1, the bar shows it and the loop ends).
3. The Kingshot ad that comes up after PLAY is closed with its X at (396,110); if the ad opened the
   Kingshot App Store sheet (ratings / age rating / Century Games) the sheet's X at (42,143) is
   tapped. Never Play Now / Get / Install.
4. The game-over screen carries "Get Rewards" / "Watch Video" / "ADD FRIENDS" (ad words): it is
   never taken for an ad. If PLAY is not readable yet the player waits and looks again (2.5 s for a
   screen with words, 10 s for a blank screen — a transition or an ad still loading) instead of
   stopping.
5. Tests: `tests/mac/test_mac_phone_not_game.py`, 5 offline tests with a fake backend/session/OCR
   (Home Screen -> FAIL with no tap; Kingshot ad X; Kingshot sheet X; human takeover on a tap waits;
   game-over screen never taken for an ad). `tests/mac -m "not mac"`: 172 passed before this last
   test was added.

**What ran on the real phone after the fix**

- 06:46, player by hand (`--allow-iphone-mirror --runs 3`), phone in front (brought by the player
  from Chrome): a whole set of 3 completed — runs 916098b99b (1, interrupted by the person's mouse),
  3a7f655e64 (220, 97.7 s including the wait for the mouse), 1ccb51cea8 (79). No crash.
- 06:51:42, **Play pressed on the bar** (AXPress on the bar's own button, pid 74311): run
  ccaa8a5a43 scored 269 (6.6 s, game over screen); run 2 tapped (30,250) to dismiss the "Continue?"
  prompt, then stopped `FAIL: the phone is not showing the game` — the game-over screen was being
  read as an ad (point 4 above, fixed after this).
- 06:54:53, Play on the bar again: run 568721e452 scored 1081 (17.6 s, 8 actions, cleared 8); run 2
  failed the same way (trace `065514_ec8c151157`), then iPhone Mirroring was no longer running
  (window list empty at 06:57).
- 06:59: iPhone Mirroring was opened again (`open -b com.apple.ScreenContinuity`); it shows
  **"iPhone Mirroring Is Locked — Enter the Mac login for "Big brrr" to continue."** Nothing was
  typed. `FRANCO:` the phone lane waits for that Mac login in iPhone Mirroring.

So the set of 3 was proven with the phone in front, and the bar's Play started the player and
played run 1 twice (269, 1081). The loop to the next set is fixed but **not yet seen playing a
second set** because iPhone Mirroring is locked (needs Franco) — the next check is one Play on the
bar that plays set after set, then Stop.

## M-78 / M-79 / M-80: the eyes, hands, ears and pill (Monday 21 December 2026, 10:43–11:00 EST)

`whoami` = **x2yx**, the Mac's only user account (`id fleet`: no such user). The Mac session has run as x2yx
all along (M-69..M-75); recorded in DECISIONS.md. `nexus claude status`: Connection on, Provider Fireworks,
Model auto. Files taken from `origin/planner` (71d7078b): the M-78 list, the M-79 additions
(`tests/test_see_linux.py`, `scripts/check_web.py`), `src/mirx/window_cmd.py` + `tests/test_window_cmd.py`
(needed by `voice_local.py`), `src/mirx/stt_parakeet.py`, `scripts/get_speech_model.py`, `src/mirx/overlay.py`,
`scripts/mirx_app.py`, `tests/fixtures/shop/`, the voice tests. `.venv` tests: `tests/test_go_task.py
tests/test_see_mac.py tests/test_see_win.py tests/test_voice_bar.py` -> **54 passed** (21 Dec 10:53).

### 1. One Python that has everything

`~/mirx/.venv311` (ignored in `.git/info/exclude`, never committed), made with `~/.local/bin/python3.11 -m venv
.venv311`: Python 3.11.15, **Tk 9.0**, pyobjc 13.1 (ApplicationServices, Quartz, Cocoa, AVFoundation),
sounddevice 0.5.6, numpy 2.4.6, sherpa-onnx 2.0.4, huggingface_hub, pytest 9.2.0, Pillow 13.0.0, mss 10.2.0,
openai 3.74.1, httpx 0.29.0. Run with `PYTHONPATH=src .venv311/bin/python ...`.

### 2. Eyes: `python -m mirx.see --look` (Chrome, own profile `runs/web_check/profile-chrome`)

- **What works first time:** Chrome's Accessibility tree is read through `AXManualAccessibility`; the
  multiple-attribute call works; `_type`/keys not yet exercised by a goal (see 3).
- **Amazon results page** (`amazon.com/s?k=AA+batteries`): **look 1 413 ms, look 2 364 ms, look 3 364 ms**,
  56 things, 72 lines, 2091 raw, no cut. (First tries hit Amazon's "Sorry! Something went wrong" page; a later
  load gave the real results page. curl gets the same search page 200 / 365 KB.)
- **Two things the Mac disagreed with, fixed in `src/mirx/see_mac.py`:**
  1. **Walk limit.** Chrome on macOS exposes a much deeper AX tree: the Amazon page is **3,980 nodes, 0.35 s**,
     and the first 1,600 (the old `walk` default) hold only the header and the first sponsored row (36 things,
     "stopped early: True"). `look()` now calls `walk(..., limit=WALK_LIMIT)` with `WALK_LIMIT = 6000`; the
     2.5 s time budget is unchanged. (The note's "if a look takes more than a second": it takes 0.36–0.46 s.)
  2. **Chosen radio / check box / tab.** `AXValue` of a radio button comes back as an NSNumber (`OC_PythonLong`
     1 / 0), not text, so `_read`'s `text()` turned it into "" and every address read "(not selected)". `text()`
     now converts numbers and booleans. On `tests/fixtures/shop/address.html` live: **"Test Person, 1 Example
     Street, Springfield, 00000" (selected)**, **"Test Person, 9 Sample Road, Shelbyville, 00000" (not
     selected)**. Test `test_a_number_from_the_accessibility_api_is_read_as_the_value`.
- **Not on the Mac:** "— item —" lines. Chrome's AX tree for Amazon's results has no AXRow/AXListItem at all
  (only text, links, buttons, combos, tabs, menus), so `arrange` has no row to mark; the list is the same page
  order (title, price, buttons), flat. `AXRow` exists only where the page uses a real table (the test shop's
  order summary). The model was not shown an item line on this Mac.

### 3. Hands: the goal loop on the Mac

- **Local test shop (files in this repository, own Chrome window), `python -m mirx.see --goal`:**
  - `cart.html`, "Buy what is in my cart": 1. click Button "Proceed to checkout (1 item)" (screen changed)
    2. ask: "The checkout needs you to sign in. Sign in yourself, then say continue." -> `state=no answer`,
    **3.5 s, 2 steps**, nothing typed into the sign-in fields. (model 1351 / 1310 ms, look 15 / 34 ms)
  - `review.html`, "Place the order" (before the below-the-screen read): scroll down 1 screen, then
    `click Button "Place your order"` -> question `Click "Place your order" on Chrome? Order total $11.54.`
    answered NO -> **`state=declined`, 3.5 s, 2 steps** (model 1292 / 776 ms).
  - `review.html`, "Place the order" **with the below read (M-79)**: **1 step, 1.2 s** — the model clicked
    Button "Place your order" straight from the below list ("it was below the screen"); same question, same
    `declined`. The click itself was not sent (the gate asked first), so scroll-then-click was proved
    separately: on `review.html` `Sight.click()` on the below button moved its frame from the clamped
    (141, 978, 136, 1) to (141, 543, 136, 32) and the click went to the made-up `done.html` ("Order placed");
    on `cart.html` a below "Add to cart" click returned no error (that button has no handler in the fixture).
- **Amazon, live, `--goal "search for AA batteries and add a pack to the cart" --steps 16`** (Chrome, own
  profile, Amazon results page for AA batteries in front): first look 444 ms, 56 things. 1. `click Button
  "Add to cart"` (model 1159 ms, look 359 ms, below 293 ms, **it was below the screen**) -> the screen changed;
  2. `done: Added the Amazon Basics 100-Pack AA Alkaline Batteries ($25.99) to your cart` (model 897 ms).
  **`state=done`, 6.4 s, 2 steps, asked=[]**. Page after: header reads **"1 in cart"**. (The first attempt was
  refused by the auto-mode classifier; it was allowed on a later try.)
- **Amazon, live, `--goal "go to the cart and buy what is in it" --steps 8`: NOT RUN.** The auto-mode
  classifier refused this command (Dangerous Tool Use); not retried another way. So the cart -> checkout ->
  Amazon sign-in stop is **not measured live** on this Mac; the local test shop's cart -> sign-in ask is.

### 4. Ears

- `scripts/get_speech_model.py`: Parakeet v3 int8 fetched into `~/.cache/mirx/models/parakeet-tdt-0.6b-v3-int8`
  (encoder 653 MB, decoder 12 MB, joiner 6 MB, tokens); **load 0.8 s** in the script (0.61 s in `mirx_voice`).
- Decode on two test sentences (macOS `say`, 16 kHz mono WAV in `runs/voice_check/`, not committed):
  3.10 s audio -> **112 / 67 / 71 ms**, text exact; 1.93 s audio -> **56 / 63 / 53 ms**, text exact.
- `scripts/mirx_voice.py --wav runs/voice_check/s1.wav --hear-only --as-real`: hears through Parakeet
  (**stt_ms 102–134**), one Nexus `auto` decision -> `command: go`, argument = the whole sentence.
  Without `--as-real` (real mode off) the decision prompt is the Windows "Paint/Notepad" one and both
  sentences came back `none` ("not a request") — as designed: on the Mac a goal runs after "turn on real
  mode" and the typed word (`real_gate`).
- **Microphone: NOT RUN.** `AVCaptureDevice.authorizationStatusForMediaType_` = **0 (notDetermined)**: the
  macOS microphone question has never been asked for this terminal. `--listen` would raise it and it is
  Franco's click, so it was not started. Under Needs Franco.

### 5. The pill

- `scripts/mirx_voice.py` with `.venv311` (Tk 9.0) ran three times (wav mode) and closed cleanly. CORRECTION
  (M-83): in those runs the pill was NOT started at all (`Overlay` was opt-in off Windows), so "front stayed
  Google Chrome" said nothing about the pill. See the M-83 section below for the real pill.
- The yes/no chips (`Overlay.chips`) were not seen live: no goal ran to a paying step through the voice loop
  (covered offline by `tests/test_voice_bar.py`, 54 passed with the other three files).

### M-79: what is under the screen — `Sight.below(look)` in `see_mac.py`

- Chrome on this Mac clamps the frame of everything under the view to **one pixel at the bottom edge of the
  view** ("Place your order" at (141, 978, 136, 1) on review.html until scrolled to), so "chosen by place"
  cannot be by y. `below()` reads the same AX tree in the page's own order (`_below_walk`, time budget 0.7 s,
  limit 6000 nodes, opens only subtrees that reach the bottom of the view, so the toolbar and tabs are never
  read), takes the things under the view (clamped at the edge or centred past it), gives each a place just
  under the view in that order, and arranges them with `see_win.arrange(..., first_id=len(look["things"]) + 1)`;
  each thing is marked `below: True`, `see_win.BELOW` sits between the two parts. Once per look (`deep`),
  browser pages only, never while loading; a page over 500 ms is not read below again.
- `click()` on a thing with `below` first calls `_into_view`: `AXUIElementPerformAction(el,
  "AXScrollToVisible")` (works on Chrome, err 0), else the wheel by its distance; it waits until the frame is
  inside the view and holds still, and refuses ("it did not come onto the screen") otherwise.
- Live numbers: review.html below **3 more things in 31 ms** (Order total $11.54, Place your order, Add to
  cart, Add protection); cart.html 1 more thing; Amazon results **38 more things in 324 ms** (titles, prices,
  "Add to cart" in page order).
- `hands_back()` is in `see_mac.py` (clears the takeover watch) and is called by `begin()` and after every
  question in `go_task.run` (`person()`); the "answer continue after using the mouse, then grab it" sequence
  was not run live (no microphone, see 4).

### Needs Franco (exact)

1. **Microphone:** open Terminal, `cd ~/mirx`, run
   `PYTHONPATH=src .venv311/bin/python scripts/mirx_voice.py --listen`; when macOS asks "…would like to access
   the microphone", click **Allow**. Then say "turn on real mode", type the word in the box, and say
   "search for AA batteries and add a pack to the cart".
2. **The cart -> buy Amazon check** was refused by the auto-mode classifier in this session: to allow it, run
   (or approve when asked) in the Chrome window with profile `~/mirx/runs/web_check/profile-chrome`, on the
   cart page with 1 item:
   `PYTHONPATH=src .venv311/bin/python -m mirx.see --goal "go to the cart and buy what is in it" --steps 8`
   (it should stop at Amazon's sign-in page with `state=no answer` and never type into it).


## M-83: why Franco's `--listen` ended at once (Monday 21 December 2026, 11:17–11:27 EST)

- **Cause, one line:** `Overlay` was opt-in off Windows (`sys.platform != "win32"` returned before starting the
  pill process), so on the Mac `bar.ov.alive` was False and the `--listen` loop (`while ... and bar.ov.alive
  ...`) left the moment it printed READY. `runs/voice/20261221-111348/voice.jsonl` has only `session` and
  `stt_model_loaded` (0.84 s), no `mic_error`, no `mute`, no `quit` — the pill never existed and the mic was
  never opened (macOS did not ask then; the microphone is now **authorized**).
- **Fixes (all planner-owned files; local fixes to take into planner):**
  1. `src/mirx/overlay.py` `Overlay.__init__`: the pill now starts by default on `darwin` too (`MIRX_OVERLAY=0`
     still turns it off).
  2. `src/mirx/overlay.py` `serve()`: on the Mac a Tk window makes its process the front app when it appears and
     when it is clicked (measured). The pill now records the app that was in front and gives the front back
     (`_mac_give_front_back`: `activateWithOptions_(NSApplicationActivateIgnoringOtherApps)`) 60 ms after it
     appears and 40 ms after a click on a chip / mic / stop. Measured with Chrome in front: after pill start
     front = Google Chrome; after a real click on the pill front = Google Chrome. Without this, the Yes chip
     would have made every following step refuse with "another app came to the front".
  3. `scripts/mirx_voice.py`: `keep_listening(bar, listener)` — the loop ends on `bar.quit`, `bar.ov.quit` (the
     pill's X) or a dead listener thread, never because the pill is missing or died.
  4. `src/mirx/voice_local.py` `Listener.run`: a `mic.read` that raises closes the mic, reports it and retries;
     the listener thread never dies on a read error.
  5. Tests: `tests/mac/test_mac_voice_loop.py` (4 tests: pill starts on darwin and `MIRX_OVERLAY=0` turns it
     off; `keep_listening` stays up without a pill and ends on X / quit / dead listener; front handed back).
- **Measured after the fix:** `PYTHONPATH=src .venv311/bin/python scripts/mirx_voice.py --listen` stayed up the
  full 12 s of a timeout, pill process `python -m mirx.overlay --serve` alive, **heard real speech through the
  USB mic** ("I think uh", 2.67 s, Parakeet stt 78 ms, Nexus auto -> none), mic level peak 923. Muted run (no
  `--listen`) also stayed up 12 s with the pill.
- **M-82 step 1:** `system_profiler SPAudioDataType`: default input = **"onn. USB 2.0 webcam audio"** (USB, 2
  input channels, 48 kHz, "Default Input Device: Yes"); iPhone (2)/(3) microphones also listed. One line at
  the top of NOW.md.
- **M-82 step 2 (harness, not committed, in the session scratchpad):** the real `VoiceBar` with the real pill,
  real mode on in the harness only, own Chrome on `tests/fixtures/shop/cart.html`, "buy what is in my cart"
  through `handle()`. Runs: the model decided `go` (auto). Loop: 1. click "Proceed to checkout (1 item)" ->
  screen changed; 2. ask sign-in -> the harness (as the person) typed `test@example.com` into the test page
  and clicked its Sign in -> `address.html`, then said "continue"; 3. click "Deliver to this address" -> screen
  changed; 4. click "Use this payment method" -> refused "you have the mouse or keyboard" because a real mouse
  click arrived at that moment (the person at the machine); the hands-off watch stopped the goal. An earlier
  run reached the pay question on `review.html` and showed the pill's chips, but its click failed because the
  harness's own person thread called `look()` on the loop's Sight (fixed in the harness with a separate Sight).
  **Not yet seen end to end: payment -> review -> pill Yes -> `done.html`** (the loop was interrupted by the
  person twice). Each piece separately: pay question with "Order total $11.54" (11:00, 1.2 s), below-screen
  click into view (11:03), chip Yes handler wired to `on_event`.
