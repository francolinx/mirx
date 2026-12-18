machine: mac-mini
role: mac
user: dexterthetester (sandbox user; the session line says to treat it as fleet)
branch: machine/mac
last_commit: MLOOP05 (all offline packages done; M06/M07/M04 real blocked on Accessibility)
stop_time: 2026-12-19 08:00 local (EST)
nexus: Claude Code connected through Fireworks, main model auto
tests_offline: 228 passed, 45 skipped, 16 deselected (`.venv/bin/python -m pytest -q -m "not mac"`)
tests_marked: `.venv/bin/python -m pytest -q tests/mac` -> 67 passed, 6 skipped (test_mac_desktop.py skips itself: AXIsProcessTrusted() False); includes 2 real PyObjC backend tests (launch/capture/terminate, no Accessibility needed). Hub conformance: 7 failed, 1 passed, 6 skipped (blocked on Accessibility)
ready_to_merge: no
requests_open: 3

# Mac builder status

## Done

- **M00 preflight** (2026-12-18 08:16–08:20 EST):
  - `whoami` = `dexterthetester`. The session line says to treat this sandbox user as `fleet`, so real actuation is allowed once macOS Accessibility is granted.
  - `sw_vers`: macOS 27.3 (26C62), `uname -m`: arm64. Python 3.12.16 at `/opt/homebrew/bin/python3.12`; `.venv` created with it.
  - Installed: `.venv/bin/python -m pip install -e ".[dev,llm,server,browser,mac,frames]"` (the `mac` extra exists in `pyproject.toml`). `playwright install chromium` done.
  - Offline tests after install: 163 passed, 45 skipped, 8 deselected (`-m "not mac"`).
  - Permissions, read without prompting: `AXIsProcessTrusted()` = **False**; `CGPreflightScreenCaptureAccess()` = **True**.
  - `.env` names: `FIREWORKS_API_KEY` (present), `NEXUS_BASE_URL` (present), `FLEET_TOKEN` (**present but empty**), `FLEET_URL` (absent). Values never displayed.
  - Nexus check: Claude Code Connection: on, Provider: Fireworks, Model: auto.
  - Branch `machine/mac` created from `origin/main` (ecfc7c3, H12).

- **M01–M04 offline** (2026-12-18 ~08:23 EST), commit `M01-M04`:
  - Allow-list narrowed to TextEdit and Calculator (`ALLOWED_APPS`, `BUNDLE_IDS`, `DEFAULT_ALLOWED`); Safari, Chrome, Notes and Terminal refused before anything starts.
  - `src/mirx/agents/mac_ax.py` (PyObjC backend: AX attributes/actions, CGWindowID matching via CGWindowList, CGEventPostToPid keys/text/clicks, window capture, terminate/force kill) and rewritten `src/mirx/agents/mac.py` (launch, observe, act, save-sheet guard, close/reset) behind an injectable backend.
  - `tree_to_elements` + `_dialog_clean` (save sheet exposes only "Textbox: Save As" and decision buttons); synthetic sample trees in `tests/samples/mac/` (labelled synthetic; real trees need Accessibility).
  - Guards, each with refusal tests: owned windows only (pid + bundle id re-check), allow-list, system chords refused before any key is posted (`guards.chord_allowed(keys, "mac")`), save sheet confirms only absolute paths inside runs/, typing only into the name field and literal (AXValue, not key codes), unreadable sheet fails closed, stale/changed/moved elements refused, pointer click only inside an owned window, keys only to the owned pid, `close()` discards unsaved changes and leaves no process.
  - `tests/mac/fake_ax.py` (fake AX backend with TextEdit and Calculator models), `tests/mac/test_mac_offline.py` (40 tests), `tests/mac/test_mac_conformance_offline.py` (all 8 CONTRACT section 6 scenarios against the fake backend: 8 passed), `tests/mac/test_mac_desktop.py` (marked `mac`, skips itself while Accessibility is missing).
  - `src/mirx/evals/tasks_mac.py` (M07): t54–t57 tuning + h11, h12 held-out (one injection); loaded by `evals/suite.py` on macOS; import-order fix so direct import of tasks_mac still registers them.

- **M05 browser on macOS** (2026-12-18 ~08:26 EST): `-m browser` 18 passed, 1 skipped; browser tuning tasks live `auto` (47 text-mode browser tasks) **47/47 passed**, 3695.4 tokens/task, median wall 3.95 s, cost $0.033580 total / $0.000714 per success (list), served `deepseek-v4p1-flash-1214-ultrafast`. Table in `RESULTS.md`.

- **M08 fleet of one** (2026-12-18 ~08:27 EST): `scripts/mac/fleet_of_one.py` ALL PASS on 127.0.0.1 (dispatcher + Practice Office + browser runner + mac runner; instant tasks done; 1Password blocked; send approval approved via API → done; `fleet_check.py` PASS). A desktop task on the mac runner is blocked with "Accessibility permission is not granted" (expected while blocked). Real-fleet join is under Needs Franco.

- **M09 picture mode** (2026-12-18 ~08:32 EST): `src/mirx/agents/mac_capture.py` (`WindowCaptureProvider` for one owned window by CGWindowID, `frame_path`/`save_frame` only under runs/) and `MacAgent.click_at` (window coordinates, checked inside the owned window, posted to its process), with tests. Real capture probe captured a launched Calculator window as a 230x408 PNG. Picture-mode tasks on the Practice Phone (`scripts/mac/picture_mode_mac.py`, live `auto`): **picture 4/8 passed, text 0/8**; tokens/task 10348.9 vs 10488.0; cost per success $0.012528 (picture), not measured (text). Table and per-task results in `RESULTS.md`.

- **M10 iPhone Mirroring** (2026-12-18): `src/mirx/agents/mac_iphone.py` + `tests/mac/test_mac_iphone.py` (11 tests with a fake window list: TTY + exact phrase confirmation, bundle-id ownership, picture-only, always ask, replay off, banking/wallet/password/payment labels refused, close never quits it); `docs/IPHONE_MIRRORING.md` rewritten as Franco's exact steps. Runner flag `--allow-iphone-mirror` requested from the hub (REQUESTS item 1).

- **M11 time to first action** (2026-12-18 ~08:40 EST): `scripts/first_action.py --no-write --runs 20 --port 8792` on the Mac browser tasks: 100/100 runs succeeded; median ttfa 1494 → 1445 → 1109 → 1026 → 1104 ms across conditions 1–5 (p90 1830 / 1565 / 1427 / 1428 / 1471), served `deepseek-v4p1-flash-1214-ultrafast`. Desktop tasks not measured (Accessibility). Table in `RESULTS.md`.

- **M12 SETUP_MAC.md** rewritten as the steps that were run and tested on this machine (venv, extras incl. frames, browser install, `.env` names, permission checks and the Accessibility grant path, tests, Nexus, fleet of one, joining the real fleet) with a not-yet-tested list.

- **Loop hardening** (MLOOP01–02, ~08:41 EST): extra guard tests (keys only to the owned pid with two apps open, sheet preferred when another app is active, typing into a non-text element refused, synthetic window id, goto refused); real backend test `tests/mac/test_mac_backend_real.py` (launch Calculator, CG window list, capture PNG, terminate — no Accessibility needed) 2 passed.

## In progress

- Mac loop (MLOOPnn) until stop time: re-check `AXIsProcessTrusted()` each cycle; if it becomes True, run the mac-marked tests, conformance and the Mac desktop tasks for real. Otherwise: more guard/close/reset edge tests, keep SETUP_MAC.md and STATUS.md current, and fetch/merge `origin/main` to read `NOTES_FOR_MAC.md`.

## Blockers

- **macOS Accessibility is not granted to this Python/terminal** (`AXIsProcessTrusted()` is False; `AXUIElementCopyAttributeValue` returns -25211). Blocked real work: M01 real trees/samples, M02–M04 real guards and save sheet, M04 plain-text preference (permission classifier denied `defaults write`), M06 real conformance (hub suite: 7 failed, 1 passed, 6 skipped), M07 live desktop tasks t54–t57 and held-out h11/h12, M11 desktop first-action numbers. Offline work continues behind the injectable AX backend.
- **TextEdit plain text preference not set** (needed for a saved note to hold exactly the typed line; see Needs Franco item 2).

## Needs Franco

1. **Grant Accessibility to the Mac's Python** (needed before any real Mac actuation can run):
   - Open System Settings → Privacy & Security → Accessibility.
   - Click **+**, press Cmd+Shift+G, paste `/Users/dexterthetester/mirx/.venv/bin/python`, click Open, and switch its toggle ON (enter the password if asked).
   - Also add **Terminal** (the app the CLI runs in) if it is not listed, and switch it ON.
   - Then restart the CLI in a new terminal and run: `.venv/bin/python -c "import ApplicationServices as A; print(A.AXIsProcessTrusted())"` — it must print `True`.
   - Screen Recording is already granted (`CGPreflightScreenCaptureAccess()` is True).
2. **Make TextEdit save plain text (not RTF) for this user** (M04 step 1). `defaults write com.apple.TextEdit RichText -bool NO` was denied by the permission classifier. Either run that in Terminal, or open TextEdit → Format menu → Make Plain Text, and in TextEdit Settings → New Document → Format choose Plain text. Without it a saved note is RTF and the conformance check that the file holds exactly the typed line will fail.
3. **Join the real fleet** (after items 1 and 2). In `.env` set `FLEET_TOKEN=<same token as the laptop dispatcher>` (it is empty now) and `FLEET_URL=<https address of the laptop's Tailscale Serve>` (not set now). Then, in the repository on the Mac:
   ```
   .venv/bin/python -m mirx.agent_runner --agent mac --name mac-mini --url "$FLEET_URL"
   ```
   and for the browser side of the same Mac (separate terminal, same `.env`):
   ```
   .venv/bin/python -m mirx.agent_runner --agent browser --name mac-browser --url "$FLEET_URL"
   ```
   The dispatcher binds to `127.0.0.1` only; the Mac reaches it through Tailscale Serve that you turn on yourself (never Tailscale Funnel).

## Resume note

A fresh session: read this file, `docs/fleet/MAC_PROMPT.md`, `AGENTS.md`, `docs/fleet/CONTRACT.md`, `docs/fleet/MAC_PLAN.md`. Everything offline is done and pushed on `machine/mac` (last MLOOP02). First re-check `AXIsProcessTrusted()`: if True, run `.venv/bin/python -m pytest -q tests/mac/ tests/conformance/` for real, then the Mac desktop tasks (`python -m mirx.evals.suite --set tuning --only t54,t55,t56,t57 --no-write`) and record results in `RESULTS.md`, then set `ready_to_merge: yes` once mac-marked and conformance pass. If still False, continue the Mac loop: merge `origin/main`, read `docs/fleet/status/hub/NOTES_FOR_MAC.md`, add refusal tests for guards that lack one, test close()/reset() edges, update `docs/SETUP_MAC.md`, run the held-out Mac tasks every third cycle (they will report blocked on Accessibility) and keep committing as `MLOOPnn`.
