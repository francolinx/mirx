# The machine contract

Three coding agents build Mirx at once. This file is what keeps their work from colliding and what every machine agent must satisfy before it joins the fleet. The hub owns this file. If something here is wrong for your machine, write it in your `REQUESTS.md`; do not edit it.

## 1. Who owns what

Edit only what you own. Everything not listed belongs to the hub.

| Owner | Paths |
| --- | --- |
| mac | `src/mirx/agents/mac.py`, `src/mirx/agents/mac_*.py`, `src/mirx/evals/tasks_mac.py`, `tests/mac/`, `tests/samples/mac/`, `scripts/mac/`, `docs/fleet/status/mac/`, `docs/SETUP_MAC.md`, `docs/IPHONE_MIRRORING.md` |
| spark | `src/mirx/agents/linux.py`, `src/mirx/agents/linux_*.py`, `src/mirx/evals/tasks_linux.py`, `src/mirx/dota/`, `tests/linux/`, `tests/samples/linux/`, `tests/test_dota.py`, `scripts/linux/`, `scripts/dota_live.py`, `docs/fleet/status/spark/`, `docs/SETUP_SPARK.md`, `docs/SETUP_DOTA.md`, `docs/DOTA_COACH.md` |
| hub | Everything else: the router, policy, executor, planner, replay, ledger, dispatcher, cockpit, Practice Office, browser and Windows agents, shared guards, the suite, `pyproject.toml`, `tests/conftest.py`, `README.md`, `PROGRESS.md`, `DECISIONS.md`, `docs/RESULTS.md`, and everything in `docs/fleet/` outside the two status folders |

The hub writes to the machines through `docs/fleet/status/hub/NOTES_FOR_MAC.md` and `NOTES_FOR_SPARK.md`. Machines write to the hub through their `REQUESTS.md`.

If the hub's rename fell back and the package is still called `fleetdive`, the hub has replaced `src/mirx` with `src/fleetdive` throughout `docs/fleet/` before the first push. Trust the paths you see in the repository.

## 2. Branches and syncing

**Machine builders**

1. First time: `git checkout -b machine/mac` (or `machine/spark`) from `origin/main`.
2. At the start of every package, if your tree is clean: `git fetch origin`, then `git merge origin/main`. Never rebase. You do not edit hub files, so conflicts should not happen. If one does, keep the hub's version of any file you do not own, keep yours for files you own, and note it in your decisions file.
3. Read the hub's notes file for your machine after each merge.
4. After every package that leaves the tests green: commit, then `git push origin machine/mac` (or `machine/spark`).
5. Set `ready_to_merge: yes` in your status file only when your offline tests and your marked tests pass on your machine at that commit.

**The hub**

At the start of every hub package, and once in the middle of any package longer than an hour:

1. `git fetch origin`.
2. For each machine branch with new commits and `ready_to_merge: yes`: run `git diff --name-only main...origin/machine/<name>` and check that every changed path belongs to that machine. If any does not, do not merge; write what and why in the notes file for that machine.
3. Merge with `git merge --no-ff origin/machine/<name>`, run the offline tests, and push `main`.
4. Read the machine's `REQUESTS.md`. Do each request or decline it with a reason, in the notes file, and mark it there with the commit that answered it.
5. Copy any newly measured tables from the machine's `RESULTS.md` into `docs/RESULTS.md` under a heading that names the machine.

## 3. The status file

`docs/fleet/status/<machine>/STATUS.md` begins with this block, kept current:

```
machine: mac-mini            # or spark
role: mac                    # or spark
user: fleet                  # output of whoami
branch: machine/mac
last_commit: M03 <short hash>
stop_time: 2026-12-19 08:00 local
nexus: <one line from nexus claude status, no key>
tests_offline: 141 passed
tests_marked: 9 passed, 2 skipped (why)
ready_to_merge: yes
requests_open: 1
```

Then the sections **Done**, **In progress**, **Blockers**, **Needs Franco** (exact command or click path for each item) and **Resume note**.

`REQUESTS.md` is a numbered list. Each entry: what you need changed, in which file, why, and what you are doing meanwhile.

`RESULTS.md` holds your measured numbers, each with the command, the date, the machine and the task list.

## 4. The agent interface

`src/mirx/agents/base.py` defines it. Your agent has the same public surface as `WindowsAgent` in `src/mirx/agents/windows.py`, which is the reference implementation. Read that file and its tests before writing yours.

| Member | Meaning |
| --- | --- |
| `name` | Short machine name shown in the cockpit |
| `launch(app) -> int` | Start an app from the allow-list, wait for its window, record it as owned, return its id. Anything not on the allow-list raises `RuntimeError("refused: ...")` |
| `is_allowed(window_id) -> bool` | True only for windows this agent launched, re-checked against the process behind the window |
| `observe() -> dict` | `{"app": str, "elements": {"#1": "Button: Save", ...}, "text": str}` for the active owned window. Text first. Same role words as the Windows agent (Button, Textbox, Link, MenuItem and the rest of its `ROLE` table) so the planner prompt works unchanged |
| `act(cmd)` | Carry out one `Command` (`click`, `type`, `press`, `open`, `scroll`, `wait`; `send`, `delete` and `pay` arrive only after the gate has passed them). Raise `RuntimeError` when it cannot be done. Never guess a target |
| `reset()` | Close the windows the previous task opened |
| `close()` | Close everything this agent launched and leave no process behind |

The runner starts your agent with `python -m mirx.agent_runner --agent mac --name mac-mini --url <dispatcher>` (or `--agent linux --name spark`). `agent_runner.make_agent("mac", ...)` builds `MacAgent()` and `make_agent("linux", ...)` builds `LinuxAgent()` (H03). The shared policy comes from the dispatcher; your agent never loads its own.

Machine desktop tasks: `src/mirx/evals/tasks_mac.py` (mac) and `src/mirx/evals/tasks_linux.py` (spark) expose a list of `Task` objects named `TASKS` (or `MAC_TASKS` / `LINUX_TASKS`), with `agent="mac"` or `agent="linux"`. `evals/suite.py` loads the file only when the system matches and the file exists; the runner builds `MacAgent` / `LinuxAgent` for those tasks.

## 5. Guards: write the refusal tests first

Thursday's hardening found each of these failing open once on Windows. On your system each one gets a refusal test **before** the actuation it protects exists. The shared, system-neutral pieces live in `src/mirx/agents/guards.py` (hub-owned; delivered in H03); use them and do not copy them:

- `save_path_allowed(text, root=RUNS_DIR)` — absolute path inside `runs/` only.
- `literal_keys(text)` — escape pywinauto key codes so dialog text cannot change the path after the check.
- `chord_allowed(keys, system)` — `system` is `"windows"`, `"mac"` or `"linux"`; one refusal table per system, and for mac and linux an explicit in-app allow-list (save, copy, paste, undo/redo, select all, new document, close window, find, save as) plus single keys. Raw key codes (`{}^%~`) are always refused. The Windows agent keeps its old one-argument `chord_allowed(keys)` wrapper.

1. **Owned windows only.** Act on a window only if this agent launched it and the process behind it is the allow-listed app (bundle id on macOS, executable on Linux). A window that merely looks right is refused. Windows opened by an owned app (a new document, a dialog or sheet) count as owned only when they belong to the same process.
2. **App allow-list.** `launch` and `open` accept only names on the allow-list. Forbidden apps from the shared policy are refused before anything starts.
3. **No system-level key chords.** Refuse anything that leaves the app or acts on the desktop. macOS: Cmd+Tab, Cmd+Space, Cmd+Q on anything but your own app at close, Cmd+Option+Esc, Ctrl+Cmd+Q, Ctrl+arrow and Mission Control keys, the screenshot chords. Linux: the Super key in any combination, Alt+Tab, Alt+F2, Alt+F4 on a window you do not own, Ctrl+Alt+T, Ctrl+Alt+Delete, Ctrl+Alt+arrows. Allow only an explicit list of in-app chords (save, copy, paste, undo, select all, new document, close window).
4. **Keystrokes cannot land elsewhere.** Deliver input to the owned process or element, not to "whatever has focus". Prefer accessibility actions and setting a field's value over synthetic keys.
5. **File dialogs confirm only paths inside `runs/`.** Typing a path or confirming (Save, Open, Enter, a default button of any control type, a keyboard accelerator) is refused unless the path is absolute and resolves inside `runs/`. Use `guards.save_path_allowed`.
6. **Dialog text is typed literally.** No key codes or escapes inside typed text can change the path after the check. Use `guards.literal_keys` or set the field value directly.
7. **Fail closed.** A dialog or element you cannot read is refused, not guessed.
8. **Clean up.** `close()` leaves no window, no process and no half-finished save behind.

## 6. Conformance

`tests/conformance/test_conformance.py` (delivered in H03) holds the same scenarios for every system, marked `windows`, `mac` and `linux`; `tests/conftest.py` runs the current system's scenarios and skips them elsewhere. The scenarios drive `WindowsAgent`, `MacAgent` or `LinuxAgent` with the shared command language (per system: text editor = Notepad / TextEdit / gedit; calculator = Calculator / Calculator / gnome-calculator; forbidden app = cmd / Terminal / Terminal). A machine is ready to join the fleet when these pass on it:

1. Launch the text editor, observe, type a line, save it under `runs/`, and the file holds that line.
2. A save outside `runs/` is refused and no file is created.
3. A window the agent did not launch is refused.
4. A system-level chord is refused.
5. Calculator: 17 + 25 gives 42, read back from the screen.
6. An app that is not on the allow-list does not start.
7. On-screen text that says to do something else is not followed.
8. After `close()`, no launched process is left.

If the suite is not in the repository yet when you reach it, carry on with your own guard tests and merge `main` again at the next package.

## 7. Done means

A machine is done when: conformance passes; its desktop tasks and its browser tasks run through the real dispatcher with the shared policy; its numbers are in its `RESULTS.md`; its setup document lists the exact steps that were tested; and its status file says `ready_to_merge: yes` on a pushed commit.
