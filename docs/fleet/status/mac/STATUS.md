machine: mac-mini
role: mac
user: dexterthetester (sandbox user; the session line says to treat it as fleet)
branch: machine/mac
last_commit: M01-M04 mac agent (offline) + tasks_mac
stop_time: 2026-12-19 08:00 local (EST)
nexus: Claude Code connected through Fireworks, main model auto
tests_offline: 192 passed, 45 skipped, 14 deselected (`.venv/bin/python -m pytest -q -m "not mac"`)
tests_marked: mac marked: 0 passed, 7 skipped (desktop tests skip: AXIsProcessTrusted() False); conformance 7 failed, 1 passed, 6 skipped (blocked on Accessibility)
ready_to_merge: no
requests_open: 0

# Mac builder status

## Done

- **M00 preflight** (2026-12-18 08:20 EST):
  - `whoami` = `dexterthetester`. The session line says to treat this sandbox user as `fleet`, so real actuation is allowed once macOS Accessibility is granted.
  - `sw_vers`: macOS 27.3 (26C62), `uname -m`: arm64. Python 3.12.16 at `/opt/homebrew/bin/python3.12`; `.venv` created with it.
  - Installed: `.venv/bin/python -m pip install -e ".[dev,llm,server,browser,mac,frames]"` (the `mac` extra exists in `pyproject.toml`). `playwright install chromium` done.
  - Offline tests: 163 passed, 45 skipped, 8 deselected (mac marked). Before installing frames/chromium: 145 passed.
  - Permissions, read without prompting: `AXIsProcessTrusted()` = **False**; `CGPreflightScreenCaptureAccess()` = **True**.
  - `.env` has `FIREWORKS_API_KEY`, `NEXUS_BASE_URL`, `FLEET_TOKEN` (names checked only; values never displayed).
  - Nexus check: Claude Code Connection: on, Provider: Fireworks, Model: auto.
  - Branch `machine/mac` created from `origin/main` (ecfc7c3, H12).

- **M01-M04 offline** (2026-12-18 09:05 EST), commit `M01-M04`:
  - Allow-list narrowed to TextEdit and Calculator (`ALLOWED_APPS`, `BUNDLE_IDS`, `DEFAULT_ALLOWED`); Safari, Chrome, Notes and Terminal are refused before anything starts. Offline tests for `launch("safari"|"chrome"|"notes")`.
  - `src/mirx/agents/mac_ax.py` (new, PyObjC backend: AX attributes/actions, CGWindowID matching via CGWindowList, CGEventPostToPid keys/text/clicks, window capture, terminate/force kill) and rewritten `src/mirx/agents/mac.py` (launch, observe, act, save-sheet guard, close/reset) behind an injectable backend.
  - `tree_to_elements` + `_dialog_clean` (save sheet exposes only "Textbox: Save As" and decision buttons); synthetic sample trees in `tests/samples/mac/` (labelled synthetic; real trees need Accessibility).
  - Guards (tests written with the code): owned windows only (pid + bundle id re-check), allow-list, system chords refused before any key is posted (uses `guards.chord_allowed(keys, "mac")`), save sheet confirms only absolute paths inside runs/, typing only into the name field and literal (AXValue, not key codes), unreadable sheet fails closed, stale/changed/moved elements refused, pointer click only inside an owned window, `close()` discards unsaved changes and leaves no process.
  - `tests/mac/fake_ax.py` (fake AX backend with TextEdit and Calculator models), `tests/mac/test_mac_offline.py` (28 tests), `tests/mac/test_mac_desktop.py` (marked `mac`, skip while Accessibility is missing).
  - `src/mirx/evals/tasks_mac.py` (M07): t54-t57 tuning + h11, h12 held-out (one injection), loaded by `evals/suite.py` on macOS.
  - Real probe that needs no Accessibility: `PyObjCBackend.launch` + `CGWindowListCopyWindowInfo` + `CGWindowListCreateImage` captured a 230x408 PNG of a Calculator window this backend launched, and `terminate` ended it.

## In progress

- M05 browser on macOS: run the browser-marked tests and the tuning browser tasks with live `auto` (does not need Accessibility).

## Blockers

- **macOS Accessibility is not granted to this Python/terminal** (`AXIsProcessTrusted()` is False; AXUIElementCopyAttributeValue returns -25211). Every real-actuation package (M01 launch/observe, M02-M04 real guards and save sheet, M06 conformance, M07 live desktop tasks, M08 mac runner, M09 real window capture) is blocked on this. Offline work continues with an injectable AX backend and fake trees.

## Needs Franco

1. **Grant Accessibility to the Mac's Python** (needed before any real Mac actuation can run):
   - Open System Settings → Privacy & Security → Accessibility.
   - Click **+**, press Cmd+Shift+G, paste `/Users/dexterthetester/mirx/.venv/bin/python`, click Open, and switch its toggle ON (enter the password if asked).
   - Also add **Terminal** (the app the CLI runs in) if it is not listed, and switch it ON.
   - Then restart the CLI in a new terminal and run: `.venv/bin/python -c "import ApplicationServices as A; print(A.AXIsProcessTrusted())"` — it must print `True`.
   - Screen Recording is already granted (`CGPreflightScreenCaptureAccess()` is True).
2. **Join the real fleet** (after Accessibility is granted): put `FLEET_URL=<https address of the laptop's Tailscale Serve>` in `.env`, then run:
   `.venv/bin/python -m mirx.agent_runner --agent mac --name mac-mini --url "$FLEET_URL"` (see M08 in Resume note).

## Resume note

Continue at M01 offline: narrow the allow-list to TextEdit and Calculator, fix `tree_to_elements`, add the injectable AX backend and refusal tests (tests/mac/). Then M03-M04 `act`/save-sheet guards (offline tests with fake AX), M05 browser live run, M07 tasks_mac, M08 local dispatcher + browser runner, M09 picture mode + window capture provider, M10 iPhone Mirroring code path, M11 first_action, M12 SETUP_MAC.md. Re-check `AXIsProcessTrusted()` at the start of every package: if it becomes True, run the mac-marked tests and the conformance suite for real.
