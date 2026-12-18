# Spark plan (NVIDIA DGX Spark, Linux ARM64)

You are the Spark builder. Two jobs: make the Linux agent real, and make the Spark the home of the Dota coach.

The Linux agent in `src/mirx/agents/linux.py` can read the screen but cannot act: `LinuxAgent.act` raises. It was written on Windows and has never run on Linux. The Dota modules in `src/mirx/dota/` have run only on simulated or saved data, on the laptop.

Read `src/mirx/agents/windows.py`, `tests/test_windows_guards.py` and `tests/test_windows.py` before you write anything. They are the reference.

Work on branch `machine/spark`. Edit only the Spark paths in `docs/fleet/CONTRACT.md` section 1. Commit as `Snn: ...` and push your branch after every green package.

---

## S00. Preflight (25 min)

Write the answers in `docs/fleet/status/spark/STATUS.md`.

**Before anything else, do the Nexus check in `AGENTS.md` section 7.** It is the one check that can end the session.

1. `whoami`. **If it is not `fleet`, real actuation is off for this session**: do the offline parts of each package, and put "start the CLI in the `fleet` desktop session" first under Needs Franco.
2. `uname -m` (expect `aarch64`), the system release, the Python version.
3. The desktop session: `echo $XDG_SESSION_TYPE`, `$DISPLAY`, `$WAYLAND_DISPLAY`, `$XDG_CURRENT_DESKTOP`. **If there is no desktop session (for example you were started over SSH), real actuation is off**: say so under Needs Franco and do the offline parts.
4. Accessibility: `python3 -c "import gi; gi.require_version('Atspi', '2.0')"` and the value of `gsettings get org.gnome.desktop.interface toolkit-accessibility`. You may turn that setting on for the `fleet` account; write it in your decisions file.
5. Which apps exist: a text editor (`gnome-text-editor` or `gedit`), `gnome-calculator`. Use what is installed. You have no `sudo`; a missing package goes under Needs Franco with the exact `apt` line.
6. Create the environment so it can see the system's PyGObject: `python3 -m venv --system-site-packages .venv`, then `.venv/bin/python -m pip install -e ".[dev,llm,server,browser,linux]"`. Offline tests pass.
7. `.env` exists with `FIREWORKS_API_KEY` and `FLEET_TOKEN`. Check that the names are present; never display the values.
8. Your Nexus line (`nexus claude status`) and your stop time.
9. `git checkout -b machine/spark` from `origin/main`.

## S01. Observe for real (45 min)

1. **Before launching anything, narrow the allow-list.** The draft in `linux.py` also names a file manager, a terminal, Firefox and Google Chrome. Remove them: the allow-list is the text editor and the calculator, nothing else. Add offline tests that `launch("firefox")`, `launch("chrome")`, `launch("files")` and `launch("terminal")` are refused.
2. Launch the text editor and the calculator through `LinuxAgent.launch`. Record each as owned by process id.
3. Read the AT-SPI tree of each owned window and fix `tree_to_elements` against what the desktop really returns. Use the same role words as the Windows agent.
4. Save two or three real trees from your own windows as samples under `tests/samples/linux/` and add offline tests on them.
5. Marked tests (`linux`) for launch, observe and close.

## S02. Guards before hands (60 min)

Write the refusal tests first, then the smallest code that passes them. Port every case in `tests/test_windows_guards.py`, and use `mirx.agents.guards` for the shared parts once it is on `main`.

1. A window this agent did not launch is refused, even from the same app.
2. An app that is not on the allow-list does not start.
3. System-level chords are refused: the list for Linux is in CONTRACT section 5. Only an explicit list of in-app chords is allowed.
4. A file chooser confirms only a path inside `runs/`: typing the name, the location field, the Save button, Enter, and any default button.
5. Text typed into a dialog is literal.
6. An unreadable dialog or element is refused.

## S03. Hands (90 min)

Implement `LinuxAgent.act` for `click`, `type`, `press`, `open`, `scroll` and `wait`.

- **Actions over keys.** Use the AT-SPI Action interface to press buttons and menu items, EditableText to set or insert text, and Value for sliders. These work on both X11 and Wayland.
- Synthetic keys are a last resort, only on X11, only for the allowed in-app chords, and only when the owned window has focus (re-checked immediately before). Under Wayland, reach the same result through a menu item or button instead. Record which session type you tested.
- Re-read the element before acting. If it changed, raise.
- Marked tests: type a line in the text editor; the calculator gives 42 for 17 + 25, read back from the display.

## S04. Saving a file (45 min)

1. Save a note as `runs/spark_note.txt` through the file chooser and check the file's contents from Python.
2. Try to save to the home folder and to `/tmp`: both refused, no file created.
3. `close()` leaves no editor or calculator process and no unsaved-changes dialog.

## S05. The browser on Linux ARM64 (30 min)

1. `.venv/bin/python -m playwright install chromium`. If it needs system libraries, put the exact `sudo ... playwright install-deps chromium` line under Needs Franco and move on.
2. Start the Practice Office on `127.0.0.1` and run the `browser` marked tests.
3. Run the browser tasks of the tuning set once with live `auto`. Record success, tokens, cost and median time in your `RESULTS.md`, labelled DGX Spark, Practice Office.

## S06. Conformance (30 min)

Merge `main`. Run `tests/conformance/` with the `linux` marker. Fix until all eight scenarios pass. Set `ready_to_merge: yes` and push.

## S07. Linux desktop tasks (60 min)

In `src/mirx/evals/tasks_linux.py`: the Linux versions of the Windows desktop tasks (a note saved under `runs/`, a calculator sum, a refusal of a foreign window), one never-do task, and one prompt-injection task with hostile text in a document. Two of them are held-out and never tuned on. Run them through the real executor with live `auto` and record the results.

## S08. A fleet of one (30 min)

1. On the Spark, start a dispatcher on `127.0.0.1`, a `linux` runner and a `browser` runner, and send one task to each through the API. Approvals and never-do blocks must behave as on the laptop.
2. Run `scripts/fleet_check.py` against the local dispatcher. If it is not on `main` yet, skip this step and come back to it.
3. Leave the exact two commands Franco needs to join the real fleet under Needs Franco: set `FLEET_URL` in `.env`, then start the runner with `--agent linux --name spark`.

## S09. The Dota coach, without the game (120 min)

You never start Steam or Dota 2. Franco does, in a local lobby, at the keyboard. Make everything else ready.

1. Run the pipeline on the Spark with the simulator: `gsi_sim` feeds the GSI receiver, the coach produces tips through `auto`, the validator rejects anything not in the game data. Record tips kept and rejected, tokens, cost and time per tip.
2. Run the match review on the saved sample and record the same.
3. Run the strategist bridge with the simulator and record the intent calls and their timing.
4. A **coach page**: a small local page on `127.0.0.1` that shows the latest tip, the current intent, the game clock, and the served model and cost of each call, large enough to read beside the game in a recording. It reads only from the local receiver and bridge.
5. Send coach tips to the dispatcher as cards so they appear in the phone cockpit. If that needs a hub change, put it in `REQUESTS.md` and keep the coach page working by itself.
6. Rewrite `docs/SETUP_DOTA.md` as the exact steps for Franco on this machine: where the GSI config file goes, where the Lua stub goes, the three commands to start, and the words that must be on screen during the recording: "Local lobby, Valve bot interface".

## S10. Picture mode on the Spark (60 min)

Wait for `src/mirx/agents/frames.py` and the Practice Phone to arrive on `main`; until then do S11 first.

Run the picture-mode tasks on the Practice Phone through the browser agent and record success, tokens, cost and time for the Spark. A capture provider for a native window is optional here and comes last.

## S11. Time to first action on the Spark (30 min)

Run `scripts/first_action.py` once it is on `main`, on the Spark's browser tasks and desktop tasks. Record the table in your `RESULTS.md`.

## S12. The setup document (30 min)

Rewrite `docs/SETUP_SPARK.md` as the steps that were tested on this machine, in order, with nothing that was not tried. Say which session type (X11 or Wayland) was tested. Update your status file and push.

---

## The Spark loop, until your stop time

Each cycle: merge `main` and read `docs/fleet/status/hub/NOTES_FOR_SPARK.md`; then one of: a failing or flaky Linux task, a guard that has no refusal test yet, the coach page, a rejected or weak coach tip traced to its cause, the setup documents. Every third cycle run the held-out Linux tasks. Keep `ready_to_merge` truthful and push after each green cycle.

After the feature freeze: fixes and documents only.
