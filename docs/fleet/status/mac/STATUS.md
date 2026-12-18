machine: mac-mini
role: mac
user: dexterthetester (sandbox user; the session line says to treat it as fleet)
branch: machine/mac
last_commit: M08-M10 + M12 docs (M05/M09/M11 live runs in progress)
stop_time: 2026-12-19 08:00 local (EST)
nexus: Claude Code connected through Fireworks, main model auto
tests_offline: 217 passed, 45 skipped, 14 deselected (`.venv/bin/python -m pytest -q -m "not mac"`)
tests_marked: mac marked: 0 passed, 7 skipped (desktop tests skip: AXIsProcessTrusted() False); conformance 7 failed, 1 passed, 6 skipped (blocked on Accessibility)
ready_to_merge: no
requests_open: 3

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

- **M01-M04 offline** (2026-12-18 ~08:23 EST), commit `M01-M04`:
  - Allow-list narrowed to TextEdit and Calculator (`ALLOWED_APPS`, `BUNDLE_IDS`, `DEFAULT_ALLOWED`); Safari, Chrome, Notes and Terminal are refused before anything starts. Offline tests for `launch("safari"|"chrome"|"notes")`.
  - `src/mirx/agents/mac_ax.py` (new, PyObjC backend: AX attributes/actions, CGWindowID matching via CGWindowList, CGEventPostToPid keys/text/clicks, window capture, terminate/force kill) and rewritten `src/mirx/agents/mac.py` (launch, observe, act, save-sheet guard, close/reset) behind an injectable backend.
  - `tree_to_elements` + `_dialog_clean` (save sheet exposes only "Textbox: Save As" and decision buttons); synthetic sample trees in `tests/samples/mac/` (labelled synthetic; real trees need Accessibility).
  - Guards (tests written with the code): owned windows only (pid + bundle id re-check), allow-list, system chords refused before any key is posted (uses `guards.chord_allowed(keys, "mac")`), save sheet confirms only absolute paths inside runs/, typing only into the name field and literal (AXValue, not key codes), unreadable sheet fails closed, stale/changed/moved elements refused, pointer click only inside an owned window, `close()` discards unsaved changes and leaves no process.
  - `tests/mac/fake_ax.py` (fake AX backend with TextEdit and Calculator models), `tests/mac/test_mac_offline.py` (28 tests), `tests/mac/test_mac_desktop.py` (marked `mac`, skip while Accessibility is missing).
  - `src/mirx/evals/tasks_mac.py` (M07): t54-t57 tuning + h11, h12 held-out (one injection), loaded by `evals/suite.py` on macOS.
  - Real probe that needs no Accessibility: `PyObjCBackend.launch` + `CGWindowListCopyWindowInfo` + `CGWindowListCreateImage` captured a 230x408 PNG of a Calculator window this backend launched, and `terminate` ended it.

- **M05 browser on macOS** (2026-12-18 ~08:26 EST): `-m browser` 18 passed, 1 skipped; browser tuning tasks live `auto` (47 text-mode browser tasks) **47/47 passed**, 3695.4 tokens/task, median wall 3.95 s, cost $0.033580 total / $0.000714 per success (list), served `deepseek-v4p1-flash-1214-ultrafast`. Table in `RESULTS.md`.
- **M08 fleet of one** (2026-12-18 ~08:27 EST): `scripts/mac/fleet_of_one.py` ALL PASS on 127.0.0.1 (dispatcher + Practice Office + browser runner + mac runner; instant tasks done; 1Password blocked; send approval approved via API → done; `fleet_check.py` PASS). A desktop task on the mac runner is blocked with "Accessibility permission is not granted" (expected while blocked). FLEET_TOKEN is empty and FLEET_URL unset in `.env` → Needs Franco.
- **M09 picture mode** (2026-12-18): `WindowCaptureProvider` (owned window by CGWindowID) + `MacAgent.click_at` (window coordinates, checked inside the owned window, posted to its process), offline tests; real capture probe captured a launched Calculator window PNG (230x408). Picture-mode tasks on the Practice Phone via `scripts/mac/picture_mode_mac.py` running now (results in RESULTS.md).
- **M10 iPhone Mirroring** (2026-12-18): `src/mirx/agents/mac_iphone.py` + 11 offline tests with a fake window list (confirmation phrase + TTY, bundle-id ownership, picture-only, always ask, replay off, banking/wallet/password/payment labels refused, close never quits it); `docs/IPHONE_MIRRORING.md` rewritten for Franco. Runner flag `--allow-iphone-mirror` requested from hub (REQUESTS item 1).
- **M12 SETUP_MAC.md** rewritten as tested steps (Accessibility grant path, venv, extras incl. frames, browser tests, offline tests, fleet of one, joining the real fleet, not-yet-tested list).
- Offline conformance equivalents (`tests/mac/test_mac_conformance_offline.py`): all 8 CONTRACT section 6 scenarios pass against the fake AX backend.

## In progress

- M11 time to first action: `scripts/first_action.py --no-write --runs 20` on the Mac browser tasks (desktop tasks not measurable while Accessibility is missing).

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
