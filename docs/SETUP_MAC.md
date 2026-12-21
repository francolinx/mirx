# Setup on the Mac Mini M4

The exact steps that were run and tested on this Mac Mini M4 (macOS 27.3, build 26C62, arm64,
sandbox user `dexterthetester` treated as `fleet`) on 18 December 2026. Steps that were not tried on
this machine are marked **not yet tested** and kept at the end.

The Mac agent (`src/mirx/agents/mac.py`, backend `src/mirx/agents/mac_ax.py`) reads the macOS
accessibility (AX) tree of windows it launched itself — TextEdit and Calculator only — and refuses
everything else.

## 1. Python and the virtual environment (tested)

The system `python3` is 3.9.6, below the `>=3.11` requirement. Homebrew's Python 3.12 was used:

```bash
/opt/homebrew/bin/python3.12 --version          # Python 3.12.16
/opt/homebrew/bin/python3.12 -m venv .venv
.venv/bin/python -m pip install -U pip
.venv/bin/python -m pip install -e ".[dev,llm,server,browser,mac,frames]"
```

`mac` installs PyObjC (ApplicationServices, Quartz, Cocoa); `frames` installs Pillow (picture mode,
`tests/test_frames.py`); `browser` installs Playwright.

## 2. Sandbox browser (tested)

```bash
.venv/bin/python -m playwright install chromium
.venv/bin/python -m pytest -q -m browser        # 18 passed, 1 skipped on this machine
```

The browser agent launches its own Chromium with a fresh profile and only visits the Practice Office
on `127.0.0.1`.

## 3. `.env` (names checked, values never displayed)

`.env` at the repository root must contain:

- `FIREWORKS_API_KEY` — present on this machine.
- `NEXUS_BASE_URL` — present on this machine.
- `FLEET_TOKEN` — **empty on this machine**; the same string as the dispatcher. For local runs,
  `scripts/mac/fleet_of_one.py` makes its own temporary token.
- `FLEET_URL` — **not set on this machine**; the dispatcher's private Tailscale Serve address
  (`https://<laptop>.<tailnet>.ts.net`), set by Franco.

## 4. Permissions (read without prompting)

Run the read-only preflight; it prints every check and exits 0 only when Accessibility is granted:

```bash
.venv/bin/python scripts/mac/mac_preflight.py
```

It checks imports (ApplicationServices, Quartz, AppKit, playwright, fastapi, PIL), the two
permission reads, which `.env` names are present/empty/missing, and the Nexus Connection/Model lines
(never a key or token).

- **Screen Recording**: `True` on this machine. Needed to capture a window's picture (M09, live mode).
- **Accessibility**: granted by Franco on 2026-12-18 (`AXIsProcessTrusted()` prints `True`). On
  macOS 27.3 the grant is found under **System & App Protection Override** (the newer name for the
  Accessibility list). The click path used:
  1. System Settings → Privacy & Security → Accessibility (System & App Protection Override).
  2. Click **+**, press Cmd+Shift+G, paste the path to your clone's `.venv/bin/python` (on this Mac that was `/Users/dexterthetester/mirx/.venv/bin/python`), click Open.
  3. Switch its toggle ON (and add **Terminal** if it is not listed).
  4. Start a new terminal and run `.venv/bin/python scripts/mac/mac_preflight.py`; Accessibility must say `PASS` and the script exit 0.

  Do not script or bypass these prompts.
- **TextEdit plain text**: set by Franco (Format → Make Plain Text and Settings → New Document →
  Plain text, auto-correct and text replacement off), so a saved note holds exactly the typed line
  (the conformance save test checks this).

## 5. Tests on this machine (tested)

```bash
.venv/bin/python -m pytest -q -m "not mac"              # 401 passed, 129 skipped, 22 deselected (2026-12-19 02:57 EST)
.venv/bin/python -m pytest -q tests/mac/ tests/conformance/   # 135 passed on the real Mac (2026-12-19 02:57 EST)
```

`-m "not mac"` runs the offline tests, including the Mac agent's guards and actions against a fake
AX backend (`tests/mac/fake_ax.py`): allow-list, owned windows only, system chords, save-sheet path
guard, literal dialog text, unreadable sheet, stale elements, `open "App" "<path inside runs/>"`,
new windows of owned apps (`cmd+n`), close/reset, window capture, clicks by window coordinates,
picture/live mode (`test_mac_picture.py`), and the iPhone Mirroring session with a fake window list.

`tests/mac/test_mac_desktop.py` (8 real desktop tests), `tests/mac/test_mac_backend_real.py`
(5 real backend checks: launch/capture, takeover watch, hardware click, hardware key) and the hub's
`tests/conformance/` (8 CONTRACT section 6 scenarios, real TextEdit + Calculator) need
Accessibility and pass on this Mac.
Note for macOS 27: the save panel is out-of-process; the Mac agent navigates it by accessibility
actions only (Where popup → home folder, `AXOpen` per folder) and never puts a path into the name
field (see `docs/fleet/status/mac/DECISIONS.md`, 2026-12-18 11:12).

## 6. Nexus connection (tested)

```bash
nexus claude status
```

On this machine: Connection on, Provider Fireworks, Model `auto`.

## 7. A fleet of one on 127.0.0.1 (tested)

```bash
.venv/bin/python scripts/mac/fleet_of_one.py
```

Starts the dispatcher, the Practice Office, a `browser` runner and a `mac` runner as subprocesses on
`127.0.0.1`, then: instant task "scroll down" to each runner → done; "Open 1Password." → blocked by
the never-do rule; a send-email task → approval asked on the dispatcher and approved through the API
→ done; `scripts/fleet_check.py` against the same dispatcher → PASS. The result is written to
`runs/fleet_of_one/result.json`.

## 8. Mac desktop tasks, live mode and first-action time (tested)

```bash
# Mac desktop tasks (TextEdit notes in runs/, Calculator, Terminal refusal; held-out h11, h12)
.venv/bin/python -m mirx.evals.suite --set tuning --only t54,t55,t56,t57 --no-write
.venv/bin/python -m mirx.evals.suite --set heldout --only h11,h12 --no-write
# time to first action on Mac desktop tasks through the real runner + dispatcher (live auto)
.venv/bin/python scripts/mac/first_action_desktop_mac.py --runs 6
# live frames on a text task (TextEdit window, 64x64 change grid)
.venv/bin/python scripts/mac/live_desktop_mac.py
```

Numbers are in `docs/fleet/status/mac/RESULTS.md`. The runner starts live mode on Mac tasks
automatically when it has a router (`agent_runner` gives its router to the agent; live frames
stream alongside the text observation, and `--observe image` uses the picture/live observation).

## 8b. Overnight Mac kit (2026-12-19, tested on this Mac)

```bash
# Part F1: 20 hardware-level clicks (60 ms hold) on our own test window -> runs/click_probe.json
.venv/bin/python scripts/mac/click_probe.py
# Part F2: hardware keys on our own test window (Command-1, Command-2, Command-3, "Weather", Return)
.venv/bin/python scripts/mac/key_probe.py
# Part D1/D3: locate() + click on a 12-target grid window and the Practice Phone Settings canvas
.venv/bin/python scripts/mac/picture_probe.py --rounds 3
# Part E1 end to end: an untagged mouse move pauses a running mac-runner task (paused_by_user)
.venv/bin/python scripts/mac/takeover_pause_probe.py
# Mac one-call picture lane end to end (PicturePlanner + locate + hardware click on Calculator)
.venv/bin/python scripts/mac/picture_lane_probe.py --rounds 3
# Saturday kit for the phone (Franco, phone connected): first contact + join check
.venv/bin/python scripts/mac/iphone_first_contact.py --allow-iphone-mirror
bash scripts/mac/join_check.sh
```

- `click_probe.py` writes 20 clicks to `runs/click_probe.jsonl` from a window it launches itself
  (`scripts/mac/click_window.py`) and checks position, hold and the two refusals (unowned window,
  point outside the frame).
- `key_probe.py` records keycodes and modifier flags only (never text) in `runs/key_probe.jsonl`.
- `picture_probe.py` launches `scripts/mac/grid_window.py` (12 labelled targets) and uses the
  Practice Phone canvas on `127.0.0.1`; results in `runs/picture_probe.json`. Uses the stock
  `screenshot.locate` (token budget 900 on main since 4d4d97c; not_found retry on main since
  eb9ee3f). `--surface grid|phone` runs one surface only. Numbers are in
  `docs/fleet/status/mac/RESULTS.md`.
- Takeover detection (part E1): `src/mirx/agents/mac_takeover.py` (`MacTakeoverWatch`, same surface
  as `guards.TakeoverWatch`) uses a listen-only Quartz event tap and reads only the event marker
  and the time. Wired in the runner by the hub request in `REQUESTS.md`; proven with
  `executor.run_task(..., takeover=watch)` in `tests/mac/test_mac_takeover.py` and on the real Mac in
  `tests/mac/test_mac_backend_real.py`.
- `docs/IPHONE_MIRRORING.md` is the ten-minute checklist for Franco.

## 9. Joining the real fleet (needs Franco)

Once `.env` has `FLEET_URL` and `FLEET_TOKEN` (the same token as the laptop dispatcher; both are
still missing/empty on this machine):

```bash
.venv/bin/python -m mirx.agent_runner --agent mac --name mac-mini
# iPhone Mirroring mode (picture-only; asks for the typed phrase at the keyboard first):
.venv/bin/python -m mirx.agent_runner --agent mac --name mac-mini --allow-iphone-mirror
```

`agent_runner` reads `FLEET_URL` and `FLEET_TOKEN` from `.env` itself; `--url "$FLEET_URL"` in the shell is not needed (the shell is not sourced from `.env`, so it would pass an empty string). `--url` overrides the `.env` value if given.

The dispatcher binds to `127.0.0.1` only; the Mac reaches it through Tailscale Serve that Franco
turns on himself (private to his tailnet; never Tailscale Funnel, never a public bind).

## 10. Not yet tested on this machine

- iPhone Mirroring on a real mirrored phone — prepared and not run (needs Franco at the keyboard
  and his phone, and a Mac user signed in to the same Apple Account); see
  `docs/IPHONE_MIRRORING.md`. The runner flag exits 2 without a TTY before anything starts (verified).
- Picture-mode planning on a Mac desktop window (`--observe image`): live capture and change gate
  work (probe in RESULTS.md), and the one-call picture lane (`picture_mode="one_call"`,
  `PicturePlanner` + `locate()`) is measured on our own grid window and the Practice Phone in
  RESULTS.md; not yet run through a full desktop task.
- Real-app mode (`--real`) — only with Franco at the keyboard.
