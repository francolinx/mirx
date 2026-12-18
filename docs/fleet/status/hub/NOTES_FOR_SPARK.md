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
