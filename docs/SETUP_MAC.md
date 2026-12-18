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

- **Screen Recording**: `True` on this machine. Needed to capture a window's picture (M09).
- **Accessibility**: `False` on this machine. Without it every AX call returns `-25211` and the Mac
  agent cannot launch, observe or act on TextEdit/Calculator; `launch()` refuses with
  "Accessibility permission is not granted to this Python". Grant it by hand on the Mac:

  1. System Settings → Privacy & Security → Accessibility.
  2. Click **+**, press Cmd+Shift+G, paste `/Users/dexterthetester/mirx/.venv/bin/python`, click Open.
  3. Switch its toggle ON (and add **Terminal** if it is not listed).
  4. Start a new terminal and run `.venv/bin/python scripts/mac/mac_preflight.py`; Accessibility must say `PASS` and the script exit 0.

  Do not script or bypass these prompts.

## 5. Tests on this machine (tested)

```bash
.venv/bin/python -m pytest -q -m "not mac"      # offline tests (includes tests/mac/test_mac_offline.py, test_mac_iphone.py)
```

Offline tests include the Mac agent's guards and actions against a fake AX backend
(`tests/mac/fake_ax.py`): allow-list, owned windows only, system chords, save-sheet path guard,
literal dialog text, unreadable sheet, stale elements, close/reset, window capture provider, clicks
by window coordinates, and the iPhone Mirroring session with a fake window list.

`tests/mac/test_mac_desktop.py` and `tests/conformance/` need Accessibility; they are the real
desktop checks once step 4 is done.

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

## 8. Joining the real fleet (needs Franco)

Once Accessibility is granted and `.env` has `FLEET_URL` and `FLEET_TOKEN` (the same token as the
laptop dispatcher):

```bash
.venv/bin/python -m mirx.agent_runner --agent mac --name mac-mini --url "$FLEET_URL"
```

The dispatcher binds to `127.0.0.1` only; the Mac reaches it through Tailscale Serve that Franco
turns on himself (private to his tailnet; never Tailscale Funnel, never a public bind).

## 9. Not yet tested on this machine

- Real TextEdit and Calculator actuation (`MacAgent.launch/observe/act` with live AX) and the eight
  conformance scenarios — blocked on Accessibility (step 4).
- Live Mac desktop tasks (`src/mirx/evals/tasks_mac.py`, t54–t57 and held-out h11, h12) — blocked on
  Accessibility.
- `scripts/first_action.py` desktop tasks — blocked on Accessibility. The browser-task table was
  measured on this Mac (see `docs/fleet/status/mac/RESULTS.md`).
- iPhone Mirroring on a real mirrored phone — prepared and not run; see `docs/IPHONE_MIRRORING.md`
  and `docs/fleet/status/mac/REQUESTS.md` item 1 (`--allow-iphone-mirror` in the hub's runner).
- Picture mode on the Practice Phone through the browser agent — see
  `docs/fleet/status/mac/RESULTS.md` for the measured table.
