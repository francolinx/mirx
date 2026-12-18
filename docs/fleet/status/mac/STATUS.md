machine: mac-mini
role: mac
user: dexterthetester (sandbox user; the session line says to treat it as fleet)
branch: machine/mac
last_commit: M00 preflight
stop_time: 2026-12-19 08:00 local (EST)
nexus: Claude Code connected through Fireworks, main model auto
tests_offline: 163 passed, 45 skipped, 8 deselected (`.venv/bin/python -m pytest -q -m "not mac"`)
tests_marked: mac marked tests blocked: AXIsProcessTrusted() is False (Accessibility permission missing)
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

## In progress

- M01 observe (offline: allow-list narrowing, tree_to_elements against synthetic macOS trees; real trees blocked by Accessibility).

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
