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
