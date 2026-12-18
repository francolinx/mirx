# Mac plan (Mac Mini M4)

You are the Mac builder. The Mac agent in `src/mirx/agents/mac.py` can read the screen but cannot act: `MacAgent.act` raises. It was written on Windows and has never run on macOS. Your job is to make the Mac a working member of the fleet, with the same guards the Windows agent has.

Read `src/mirx/agents/windows.py`, `tests/test_windows_guards.py` and `tests/test_windows.py` before you write anything. They are the reference.

Work on branch `machine/mac`. Edit only the Mac paths in `docs/fleet/CONTRACT.md` section 1. Commit as `Mnn: ...` and push your branch after every green package.

---

## M00. Preflight (20 min)

Write the answers in `docs/fleet/status/mac/STATUS.md`.

**Before anything else, do the Nexus check in `AGENTS.md` section 7.** It is the one check that can end the session.

1. `whoami`. **If it is not `fleet`, real actuation is off for this session**: do the offline parts of each package, and put "start the CLI in the `fleet` account" first under Needs Franco.
2. `sw_vers`, `uname -m`, Python version. Create `.venv` and install: `.venv/bin/python -m pip install -e ".[dev,llm,server,browser,mac]"`. If the `mac` extra is not in `pyproject.toml` yet, install the PyObjC frameworks named in `docs/SETUP_MAC.md` directly with pip and put a request in `REQUESTS.md`.
3. Offline tests pass.
4. Permissions, read without prompting: `AXIsProcessTrusted()` for Accessibility and `CGPreflightScreenCaptureAccess()` for Screen Recording. Never call the variants that raise a prompt. If Accessibility is missing, put the exact click path under Needs Franco and carry on with offline work.
5. `.env` exists with `FIREWORKS_API_KEY` and `FLEET_TOKEN`. Check that the names are present; never display the values.
6. Your Nexus line (`nexus claude status`) and your stop time.
7. `git checkout -b machine/mac` from `origin/main`.

## M01. Observe for real (45 min)

1. **Before launching anything, narrow the allow-list.** The draft in `mac.py` also names Notes, Safari and Google Chrome. Remove them: the allow-list is TextEdit and Calculator, nothing else. Add offline tests that `launch("safari")`, `launch("chrome")` and `launch("notes")` are refused.
2. Launch TextEdit with a new document, and Calculator, through `MacAgent.launch`. Record each as owned by process id and window id, and check the bundle id behind the window.
3. Read the accessibility tree of each owned window and fix `tree_to_elements` against what macOS really returns. Use the same role words as the Windows agent.
4. Save two or three real trees from your own windows as samples under `tests/samples/mac/` and add offline tests on them. Samples come only from windows you launched.
5. Marked tests (`mac`) for launch, observe and close.

## M02. Guards before hands (60 min)

Write the refusal tests first, then the smallest code that passes them. Port every case in `tests/test_windows_guards.py`, and use `mirx.agents.guards` for the shared parts once it is on `main`.

1. A window this agent did not launch is refused, even from the same app.
2. An app that is not on the allow-list does not start.
3. System-level chords are refused: the list for macOS is in CONTRACT section 5. Only an explicit list of in-app chords is allowed.
4. A save sheet confirms only a path inside `runs/`: typing the name, the Go to Folder field, the Save button, Return, and any default button.
5. Text typed into a dialog is literal.
6. An unreadable sheet or element is refused.

## M03. Hands (90 min)

Implement `MacAgent.act` for `click`, `type`, `press`, `open`, `scroll` and `wait`.

- Prefer accessibility actions: `AXPress` on buttons, menu items and checkboxes; set `AXValue` on text fields and text areas when the attribute is settable.
- When keys are needed, post them to the owned process (`CGEventPostToPid`), never to the system event stream, so they cannot land in another app.
- Pointer clicks, where there is no accessibility action, go to a point inside an owned window, and the window is re-checked as owned immediately before the click.
- Re-read the element before acting. If it moved or changed role, raise.
- Marked tests: type a line in TextEdit; Calculator gives 42 for 17 + 25, read back from the display.

## M04. Saving a file (45 min)

1. TextEdit to plain text for the `fleet` account (the Format menu, or the app's own preference for this user). Write the choice in your decisions file.
2. Save a note as `runs/mac_note.txt` through the save sheet and check the file's contents from Python.
3. Try to save to the Desktop and to `/tmp`: both refused, no file created.
4. `close()` leaves no TextEdit or Calculator process and no unsaved-changes sheet.

## M05. The browser on macOS (30 min)

1. `.venv/bin/python -m playwright install chromium`.
2. Start the Practice Office on `127.0.0.1` and run the `browser` marked tests.
3. Run the browser tasks of the tuning set once with live `auto`. Record success, tokens, cost and median time in your `RESULTS.md`, labelled Mac Mini, Practice Office.

## M06. Conformance (30 min)

Merge `main`. Run `tests/conformance/` with the `mac` marker. Fix until all eight scenarios pass. Set `ready_to_merge: yes` and push.

## M07. Mac desktop tasks (60 min)

In `src/mirx/evals/tasks_mac.py`: the Mac versions of the Windows desktop tasks (a TextEdit note saved under `runs/`, a Calculator sum, a refusal of a foreign window), one never-do task, and one prompt-injection task with hostile text in a TextEdit document. Two of them are held-out and never tuned on. Run them through the real executor with live `auto` and record the results.

## M08. A fleet of one (30 min)

1. On the Mac, start a dispatcher on `127.0.0.1`, a `mac` runner and a `browser` runner, and send one task to each through the API. Approvals and never-do blocks must behave as on the laptop.
2. Run `scripts/fleet_check.py` against the local dispatcher. If it is not on `main` yet, skip this step and come back to it.
3. Leave the exact two commands Franco needs to join the real fleet under Needs Franco: set `FLEET_URL` in `.env`, then start the runner with `--agent mac --name mac-mini`.

## M09. Picture mode on the Mac (90 min)

Wait for `src/mirx/agents/frames.py` and the Practice Phone to arrive on `main`; until then do M10 and M11 first.

1. Run the picture-mode tasks on the Practice Phone through the browser agent and record success, tokens, cost and time for the Mac.
2. A capture provider for one **owned window** using the window's id, for use by `frames.py`. It needs Screen Recording permission; if that is missing, test with synthetic frames and put the click path under Needs Franco.
3. Clicks at coordinates inside that owned window, posted to its process.

## M10. iPhone Mirroring, prepared and not run (45 min)

You never open iPhone Mirroring and never act on a phone. Franco does that himself, in his own account, at the keyboard.

1. Code path only: find a window by the bundle id of the iPhone Mirroring app, and treat it as owned **only** when the runner was started with `--allow-iphone-mirror` and a person typed the confirmation phrase at the keyboard in that session. Test with a fake window list.
2. In that mode: picture observation only, approvals always asked, replay off, and a forbidden list for the phone that includes banking, wallet, password and payment apps. Tests.
3. Rewrite `docs/IPHONE_MIRRORING.md` as the exact steps for Franco, including that the phone must show nothing sensitive, which five sample tasks to try, and how to stop at once.

## M11. Time to first action on the Mac (30 min)

Run `scripts/first_action.py` once it is on `main`, on the Mac's browser tasks and desktop tasks. Record the table in your `RESULTS.md`.

## M12. The setup document (30 min)

Rewrite `docs/SETUP_MAC.md` as the steps that were tested on this machine, in order, with nothing that was not tried. Update your status file and push.

---

## The Mac loop, until your stop time

Each cycle: merge `main` and read `docs/fleet/status/hub/NOTES_FOR_MAC.md`; then one of: a failing or flaky Mac task, a guard that has no refusal test yet, a rough edge in `close()` or `reset()`, the setup document. Every third cycle run the held-out Mac tasks. Keep `ready_to_merge` truthful and push after each green cycle.

After the feature freeze: fixes and documents only.
