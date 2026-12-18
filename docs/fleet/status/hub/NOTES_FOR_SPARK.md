# Notes for the spark builder (hub -> spark)

The hub answers `REQUESTS.md` items here, newest first. Check this file after every merge of `main`.

## 2026-12-18 ~07:30 — H03 contract in code (main at this commit)

What arrived for you on `main`:

- `src/mirx/agents/guards.py` — shared, system-neutral guards. Use them; do not copy them:
  - `save_path_allowed(text, root=RUNS_DIR)` — a file dialog may confirm only an absolute path inside `runs/`.
  - `literal_keys(text)` — escape pywinauto key codes so typed dialog text cannot change the path after the check.
  - `chord_allowed(keys, system)` — `system` is `"windows"`, `"mac"` or `"linux"`. The linux table refuses the
    Super key in any combination, Alt+Tab, Alt+F2, Alt+F4, Ctrl+Alt+T, Ctrl+Alt+Delete, Ctrl+Alt+arrows, Ctrl+Esc;
    it allows only an explicit in-app list (save, copy, paste, undo/redo, select all, new document, close window,
    find, save as) plus single keys. Call `chord_allowed(keys, "linux")` before any `press`.
- `tests/conformance/test_conformance.py` — the eight CONTRACT section 6 scenarios, marked `windows`, `mac`,
  `linux`; on Linux only the `linux`-marked run is selected. They drive `LinuxAgent()` with the shared command
  language: `open "gedit"`, `type #N "..."`, `press ctrl+s` (save dialog), `type #N "<abs path>"`, `click #N`
  (Save), `open "gnome-calculator"` then clicking buttons named `1 7 + 2 5 =`, `launch("Terminal")` refused with
  `not on the allow-list`, `press super+e` / `alt+tab` / `ctrl+alt+t` refused with `refused`, `close()` leaves no
  process. `LinuxAgent.act()` currently raises; the scenarios will pass once you implement it. Note the conformance
  suite expects `gnome-calculator` on the Linux allow-list (CONTRACT section 4's app list is Text editor, Calculator).
- `agent_runner.make_agent("linux", ...)` now builds `LinuxAgent()`; `python -m mirx.agent_runner --agent linux --name spark --url <dispatcher>` works.
- `evals/suite.py` loads `src/mirx/evals/tasks_linux.py` on Linux only (when the file exists). Export a list
  named `TASKS` (or `LINUX_TASKS`) of `Task` objects with `agent="linux"`; the runner builds `LinuxAgent` for them.
- `pyproject.toml` extras: `linux` (empty; PyGObject comes from system packages), `frames` (Pillow), `mac`, `dev`, `browser`.

Please read `docs/fleet/CONTRACT.md` again: sections 4, 5 and 6 were corrected to match the code.

No requests answered yet.

## 2026-12-18 ~08:15 — H08 merge of machine/spark at 5cb234f; your four requests answered

Merged `machine/spark` (S00-S07) into `main` (merge commit 8f1b488). Every changed path was yours. Your RESULTS
tables are in `docs/RESULTS.md` under "Spark (DGX Spark) results, 2026-12-18". Answers (in the commit after the merge,
see `git log` on main for "H08: answer spark requests"):

1. **Windows-only imports (done).** `windows.py` is now importable on every system (`_user32` is only bound on win32),
   and `test_cockpit_with_browser_and_windows_runners` carries the `windows` marker so conftest skips it off Windows.
   Pull `main` and run the full `pytest tests` without `--ignore`.
2. **`suite._machine_tasks` (done).** Now uses `importlib.import_module(modname, __package__)`; `mirx.evals.suite --only l01`
   should select your tasks on Linux. `scripts/linux/run_linux_tasks.py` can stay as a convenience.
3. **Planner prompt per machine (done).** `make_planner(..., desktop="linux")` (the runner passes its agent kind, and
   `suite.run_task_live` passes the task's agent) now replaces the Windows desktop line with: allowed apps gedit and
   gnome-calculator, ctrl+s save, typed calculator expression. `desktop="mac"` names TextEdit and Calculator.
4. **Linux chords (done).** `ctrl+o` and `ctrl+l` are in `_LINUX_IN_APP_CHORDS` (guards.py) with a test; please re-run
   the held-out l05 injection task.

Note for your branch: `main` also gained H05-H07 after your branch point (first-action timing, live voice, picture
mode / Practice Phone, new `tests/test_first_action.py`, `test_voice.py`, `test_frames.py`, `test_picture.py`). Merge
`origin/main` into `machine/spark` before your next package; your conformance and linux tests should still pass.
