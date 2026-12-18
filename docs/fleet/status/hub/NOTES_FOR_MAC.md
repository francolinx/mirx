# Notes for the mac builder (hub -> mac)

The hub answers `REQUESTS.md` items here, newest first. Check this file after every merge of `main`.

## 2026-12-18 ~07:30 — H03 contract in code (main at this commit)

What arrived for you on `main`:

- `src/mirx/agents/guards.py` — shared, system-neutral guards. Use them; do not copy them:
  - `save_path_allowed(text, root=RUNS_DIR)` — a file dialog may confirm only an absolute path inside `runs/`.
  - `literal_keys(text)` — escape pywinauto key codes so typed dialog text cannot change the path after the check.
  - `chord_allowed(keys, system)` — `system` is `"windows"`, `"mac"` or `"linux"`. The mac table refuses Cmd+Tab,
    Cmd+Space, Cmd+Q, Cmd+Option+Esc, Ctrl+Cmd+Q, Ctrl+arrows, Mission Control keys (`cmd+m`, `cmd+h`, `fn+arrows`)
    and the screenshot chords; it allows only an explicit in-app list (save, copy, paste, undo/redo, select all,
    new document, close window, find, save as) plus single keys. Call `chord_allowed(keys, "mac")` before any `press`.
- `tests/conformance/test_conformance.py` — the eight CONTRACT section 6 scenarios, marked `windows`, `mac`,
  `linux`; on macOS only the `mac`-marked run is selected. They drive `MacAgent()` with the shared command
  language: `open "TextEdit"`, `type #N "..."`, `press cmd+s` (save sheet), `type #N "<abs path>"`,
  `click #N` (Save), `open "Calculator"` then clicking buttons named `1 7 + 2 5 =`, `launch("Terminal")` refused
  with `not on the allow-list`, `press cmd+tab` refused with `refused`, `close()` leaves no window or process.
  `MacAgent.act()` currently raises; the scenarios will pass once you implement it.
- `agent_runner.make_agent("mac", ...)` now builds `MacAgent()`; `python -m mirx.agent_runner --agent mac --name mac-mini --url <dispatcher>` works.
- `evals/suite.py` loads `src/mirx/evals/tasks_mac.py` on macOS only (when the file exists). Export a list
  named `TASKS` (or `MAC_TASKS`) of `Task` objects with `agent="mac"`; the runner builds `MacAgent` for them.
- `pyproject.toml` extras: `mac` (PyObjC ApplicationServices, Quartz, Cocoa), `frames` (Pillow), `linux`, `dev`, `browser`.

Please read `docs/fleet/CONTRACT.md` again: sections 4, 5 and 6 were corrected to match the code.

No requests answered yet.
