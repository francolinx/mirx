machine: mac-mini
role: mac
user: dexterthetester (sandbox user; the session line says to treat it as fleet)
branch: machine/mac
last_commit: MLOOP21 (merge main 0babab2; tuning 4/4 x3 = 12/12; held-out 1/2 x3: h12 3/3, h11 0/3)
stop_time: 2026-12-19 08:00 local (EST)
nexus: Claude Code connected through Fireworks, main model auto
tests_offline: 256 passed, 79 skipped, 18 deselected (`.venv/bin/python -m pytest -q -m "not mac"`)
tests_marked: `.venv/bin/python -m pytest -q tests/mac/ tests/conformance/` -> 97 passed (89 in tests/mac incl. 8 real desktop tests, 3 real-sample tests and 7 picture/live tests + 8 hub conformance scenarios on the real Mac)
ready_to_merge: yes
requests_open: 0 (items 1-7 answered on main)

# Mac builder status

## Done

- **M00–M12 + MLOOP01–06 offline** (2026-12-18 08:16–08:45 EST): see git log `machine/mac` for the
  per-package commits. Summary: Mac agent (`src/mirx/agents/mac.py` + `mac_ax.py` PyObjC backend)
  with allow-list TextEdit/Calculator, ownership by window id/pid/bundle id, save-sheet guard,
  chords, close/reset; `mac_capture.py`, `mac_iphone.py` (picture-only session, `always_ask=True`,
  `replay=False`); `tasks_mac.py`; tests/mac (fake AX backend + conformance offline + iPhone);
  browser 47/47 tuning, fleet-of-one ALL PASS, picture mode 4/8 vs 0/8 text, first-action 100/100
  (browser tasks), SETUP_MAC.md, IPHONE_MIRRORING.md. Tables in RESULTS.md.

- **MLOOP07 (2026-12-18 11:08–11:18 EST): real Mac conformance 8/8.**
  - Accessibility granted (`AXIsProcessTrusted()` True), TextEdit plain text set by Franco.
  - Real Calculator labels: symbol + word (`Button: + (Add)`), so the hub conformance clicks work.
  - Real macOS 27 save panel is out-of-process: the agent now navigates it by accessibility actions
    only (Where popup -> home, `AXOpen` each folder, Where verified each step), sets the name field
    to the plain file name, and the Save guard checks the navigated folder is inside `runs/` and the
    Where popup still shows it. (Before this, setting a full path in `AXValue` made the panel save
    to `~/Documents` with colons; see Needs Franco cleanup.)
  - `tests/conformance/` 8 passed; `tests/mac/test_mac_desktop.py` 6 passed.

- **Merge `origin/main` at a1a9daa** (HLOOP12–HLOOP25): read `docs/fleet/status/hub/NOTES_FOR_MAC.md`.
  Hub answered requests 1 (`--allow-iphone-mirror` wired; verified: no TTY -> exit 2, nothing
  started; `IPhoneMirrorSession.always_ask` True, `replay` False) and 2 (`_mac_ok()` requires
  Accessibility). New Franco priorities: cost not a limit, speed/demo first (first action < 1 s from
  end of speech), live mode is the main path, voice, real-app mode; Mac: live mode + first-action
  speed on the Mac, then iPhone Mirroring prepared.

- **MLOOP08 (2026-12-18 ~11:20–11:33 EST): Calculator fixes + real desktop task measurements.**
  - macOS Calculator restores the previous session's display; `launch` presses its Clear button so
    each task starts at 0. `type #N "expr"` accepts any ref of the current observation of the owned
    window (menu items are numbered and can be disabled).
  - Live desktop tasks (3 runs each after fixes): tuning **3/4, 4/4, 4/4** (t54 2/3, t55 3/3,
    t56 3/3, t57 3/3); held-out **1/2, 1/2, 0/2** (h11 0/3 blocked by the cmd+o guard, h12 2/3).
    Table and causes in RESULTS.md.
  - Tests: `tests/mac/ tests/conformance/` 83 passed; offline 240 passed, 57 skipped, 16 deselected.

- **MLOOP09 (2026-12-18 ~11:40–11:55 EST): Mac picture/live mode + desktop first-action time.**
  - `MacAgent(router=..., observe="image")` with picture observation (`frames.PictureStream`) and
    `start_live`/`stop_live` (`frames.LiveStream` on the owned window capture); `tests/mac/test_mac_picture.py`
    7 passed. Real probe on Calculator: 1 frame streamed, 2123 tokens, $0.00215508, 0 errors.
    Hub wiring in `suite.py`/`agent_runner.py` requested (REQUESTS item 6).
  - `scripts/mac/first_action_desktop_mac.py`: Mac desktop tasks, live `auto`, 6 runs (unique intents,
    no replay): **5/6 succeeded, median ttfa 2112 ms, p90 4242 ms** (browser tasks: 1104 ms median).
  - Tests: `tests/mac/ tests/conformance/` 90 passed.

- **MLOOP10 (2026-12-18 ~12:00–12:04 EST): faster launch.** Fixed sleeps in `launch` trimmed
  (poll 0.25->0.05 s, post-window 0.3->0.1 s, Clear 0.25->0.1 s): Calculator launch 1077 -> ~650 ms,
  TextEdit 625 -> ~385 ms. Desktop first-action re-measured twice: 5/6 median 1572 ms (p90 1947)
  and 6/6 median 1563 ms (p90 1851); combined 11/12, median ~1.56 s (was 2112 ms). Real tests:
  90 passed.

- **MLOOP11 (2026-12-18 ~12:05–12:30 EST): hub #4–#6 merged.**
  - `open "TextEdit" "<abs path inside runs/>"` (save_path_allowed + file must exist; real probe
    opened a fixture); new windows of owned apps (`cmd+n`) become owned and active; vanished
    windows dropped; live frames stream during text tasks too (64x64 grid).
  - Held-out 3 runs: 1/2 each (h12 3/3; h11 0/3 now on planner behavior: relative path once,
    open/cmd+n alternation otherwise). Tuning 4/4. Tests: mac+conformance 92 passed; offline 252.
  - Live mode via real runner/dispatcher (6 runs): 6/6, median ttfa 1588 ms, p90 1724 ms;
    24 live frame calls, 29630 tokens, $0.025759. Picture-mode probe: 49 captured, 1 sent,
    $0.00110508; planner did not solve the task in picture mode.

- **MLOOP12 (2026-12-18 ~12:15 EST): live mode on a Mac text task.** `scripts/mac/live_desktop_mac.py`:
  TextEdit typing produced a changed frame each time (3 captured / 3 sent, 2802 tokens,
  $0.00214721, 0 errors), text observation kept the typed line. `scripts/mac/fleet_of_one.py`
  re-run after the merge: ALL PASS.

- **MLOOP13 (2026-12-18 ~12:25–12:35 EST): save-panel observation shows the full target path.**
  After navigation the observation shows `Textbox: Save As = <folder>/<name>` (guard unchanged).
  t54 3/3 (11–16 s); held-out h12 3/3, h11 0/3 (planner re-opens the vendor note after cmd+n
  instead of typing into the new owned active document — probed real: 2 owned windows, active is
  Untitled). Tests: mac+conformance 92 passed; offline 252 passed, 79 skipped.

- **MLOOP14 (2026-12-18 ~12:40–12:50 EST): merge main b78b977; tuning 4/4 x3 (12/12); save-panel
  navigation made robust (settle + poll each step; one flaky real failure under load fixed); tests
  92 mac+conformance (twice), 253 offline.

- **MLOOP15 (2026-12-18 ~12:55–13:05 EST):** held-out 3 runs 1/2, 0/2, 1/2 (h12 2/3, h11 0/3 on
  planner behavior); desktop first-action 6/6, median 1488 ms, p90 1812 ms; `mac_preflight.py`
  exits 0; hub `tests/test_real_apps.py` 9 passed.

- **MLOOP16 (2026-12-18 ~12:45 EST):** merged main b17ba51 (hub #7 PICTURE prompt); picture-mode
  probe: live stream 84 captures / 1 frame sent / 1883 tokens / $0.00186708, planner did not solve
  the Calculator task (clicks + refused `press`); tests 92 mac+conformance, 253 offline.

- **MLOOP17 (2026-12-18 ~12:50–13:00 EST):** tuning 4/4 x3 (12/12, t54 11–17 s); held-out 1/2 x3
  (h12 3/3, h11 0/3 — planner alternates open vendor note / cmd+n).

- **MLOOP18 (2026-12-18 ~13:00 EST):** two more real desktop tests in `tests/mac/test_mac_desktop.py`
  (open a file inside runs/ loads its text; cmd+n opens a second owned, active window). Full
  `tests/mac/ tests/conformance/` 94 passed (8 clean runs after one unnamed flake in a first full
  run); offline 253 passed, 79 skipped, 18 deselected.

- **MLOOP19 (2026-12-18 ~13:05–13:07 EST):** launch waits trimmed again (Calculator launch 509–565 ms,
  TextEdit 325–337 ms); desktop first-action 6/6, median 1292 ms, p90 1335 ms (was 1488/1812).
  Tests 94 mac+conformance, 253 offline.

- **MLOOP20 (2026-12-18 ~13:07–13:11 EST):** merged main e637c6c; recorded real AX trees
  (`tests/samples/mac/real_*.json`, `scripts/mac/record_samples.py`); fixed a real bug the sample
  exposed (expanded save panel's browser file cells could be picked as the Save As field —
  `_dialog_clean` now picks `saveAsNameTextField` and skips AXBrowser); tests 97 mac+conformance,
  256 offline.

- **MLOOP21 (2026-12-18 ~13:11–13:15 EST):** merged main 0babab2 (docs only); tuning 4/4 x3
  (12/12); held-out 1/2 x3 (h12 3/3, h11 0/3 with three planner failure modes, one being the
  ownership guard correctly refusing after the planner closed all owned windows).

## In progress

- Mac loop (MLOOPnn) until stop time 2026-12-19 08:00 EST. State at MLOOP18 (2026-12-18 ~13:00
  EST): all hub requests #1–#7 answered and merged; live mode works on Mac text tasks through the
  real runner (live frames stream alongside the text observation; `--observe image` for picture
  mode); desktop first-action median ~1.5 s (6/6 in the latest run, 1488 ms, p90 1812 ms; < 1 s
  target not met on desktop tasks); tuning 12/12 in the last three runs (t54 11–17 s); held-out
  h12 3/3, h11 0/3 (planner alternates open vendor note / cmd+n — a model limit, not tuned on).
  Remaining loop work: merge `origin/main` each cycle and read NOTES_FOR_MAC.md, rerun tuning and
  held-out (every third cycle), keep iPhone Mirroring ready behind `--allow-iphone-mirror`, keep
  `ready_to_merge` truthful (yes: 94 passed in tests/mac + conformance on the real Mac).

## Blockers

- None for the Mac agent itself. Held-out h11 does not pass yet: the guard allows opening the
  fixture (`open "TextEdit" "<abs path inside runs/>"`) and the new document window is owned and
  active after `cmd+n`, but the planner re-opens the vendor note instead of typing into the new
  document. Recorded honestly; not tuned on.

## Needs Franco

1. ~~Grant Accessibility~~ **done** (verified `AXIsProcessTrusted()` True on 2026-12-18 11:08 EST).
2. ~~TextEdit plain text~~ **done** (set by Franco; conformance test 1 saves plain text).
3. **Join the real fleet** (still open; `scripts/mac/mac_preflight.py` now exits 0 with Accessibility PASS). In `.env` set `FLEET_TOKEN=<same token as the laptop
   dispatcher>` (it is empty now) and `FLEET_URL=<https address of the laptop's Tailscale Serve>`
   (not set now). Then, in the repository on the Mac:
   ```
   .venv/bin/python -m mirx.agent_runner --agent mac --name mac-mini --url "$FLEET_URL"
   ```
   and for the browser side of the same Mac (separate terminal, same `.env`):
   ```
   .venv/bin/python -m mirx.agent_runner --agent browser --name mac-browser --url "$FLEET_URL"
   ```
   The dispatcher binds to `127.0.0.1` only; the Mac reaches it through Tailscale Serve that you
   turn on yourself (never Tailscale Funnel). iPhone Mirroring mode adds `--allow-iphone-mirror`
   (asks for the typed phrase at the keyboard).
4. **Cleanup of files my probes left in `~/Documents`** (from the save-panel bug fixed in MLOOP07;
   I could not delete them — the permission classifier denied touching files outside the repo).
   In `~/Documents` please delete:
   `:Users:dexterthetester:mirx:runs:conformance_injection_53314.txt`,
   `:Users:dexterthetester:mirx:runs:conformance_note_53314.txt`,
   `:Users:dexterthetester:mirx:runs:mac_note_1797610103.txt`,
   `:Users:dexterthetester:mirx:runs:mac_note_1797610172.txt`,
   `:Users:dexterthetester:mirx:runs:probe_note.txt`, `Untitled.txt`, `probe_note9.txt`
   (all created by this agent's test/probe runs on 2026-12-18 11:09–11:20 EST). The repo-root
   `probe_note11.txt` from the same probe was already removed.

## Resume note

A fresh session: read this file, `docs/fleet/MAC_PROMPT.md`, `AGENTS.md`, `docs/fleet/CONTRACT.md`,
`docs/fleet/MAC_PLAN.md`, `docs/fleet/LIVE_LOOP.md`, and `docs/fleet/status/hub/NOTES_FOR_MAC.md`
after merging `origin/main`. `ready_to_merge: yes`; `.venv/bin/python -m pytest -q tests/mac/
tests/conformance/` -> 94 passed on the real Mac (8 real desktop tests + 8 hub conformance
scenarios); `-m "not mac"` -> 253 passed, 79 skipped, 18 deselected. `scripts/mac/mac_preflight.py`
exits 0. Next loop cycles: merge `origin/main` and read NOTES_FOR_MAC.md; run
`.venv/bin/python -m mirx.evals.suite --set tuning --only t54,t55,t56,t57 --no-write` and
`--set heldout --only h11,h12 --no-write`; `scripts/mac/first_action_desktop_mac.py --runs 6`;
`scripts/mac/live_desktop_mac.py`; `scripts/mac/fleet_of_one.py`. Commit as `MLOOPnn` and push
`machine/mac`. Never touch `docs/figures/cockpit_fleet_390.png` (tests regenerate it; revert with
`git checkout -- docs/figures/cockpit_fleet_390.png` before committing). Never print `.env`.
