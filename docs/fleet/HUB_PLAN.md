# Hub plan (Windows laptop)

You are the hub. The laptop build is finished and hardened; do not go back to the open-ended hardening loop. Your job now is to turn one finished laptop into a fleet: rename the project, publish it, give the other two builders a contract they can build against, merge their work, and prepare everything Franco needs for the demo and the submission.

Work the packages in order. Time boxes are limits, not targets. After each one: tests, `PROGRESS.md`, commit as `Hnn: ...`, and from H02 on, push `main`.

From H02 on, run the **merge cycle** in `docs/fleet/CONTRACT.md` section 2 at the start of every package, and once in the middle of any package longer than an hour. Merging the others' work and answering their requests comes before your own next step.

---

## H00. Resume and tidy (15 min)

**Before anything else, do the Nexus check in `AGENTS.md` section 7.**

1. Read the resume note in `PROGRESS.md`.
2. Commit this pack (`AGENTS.md`, `CLAUDE.md` and `docs/fleet/`) as `H00`.
3. If the fleet Franco started on Thursday is still up on port 8765, stop it with `scripts\stop.ps1`. Stop only what the project's own pid files list. Close leftover Notepad or Calculator processes only if this project started them. **After this step, port 8765 belongs to Franco's own fleet: never stop, restart or reset anything on it, and run every test fleet on another port.**
4. Run the offline tests and record the count. Thursday ended at 133.
5. Write your Nexus line and your stop time at the top of `PROGRESS.md`.
6. Update `scripts\run_overnight.ps1` so its resume prompt is "Read docs/fleet/HUB_PROMPT.md and follow it." and its default stop time is today's. Replace the body of `MASTER_PROMPT.md` with a pointer to `docs/fleet/HUB_PROMPT.md`, so a restart cannot pick up Wednesday's instructions.

## H01. Rename to Mirx (60 min)

Franco owns mirx.io and the project is now **Mirx**; the package is `mirx`.

1. Work on a temporary branch `rename/mirx`.
2. `git mv src/fleetdive src/mirx`. Replace `fleetdive` with `mirx` and `Fleetdive` with `Mirx` in every tracked text file: imports, `python -m` lines, `pyproject.toml`, scripts, tests, the cockpit, the Lua stub, documents.
3. Keep `FLEET_TOKEN`, `FLEET_URL` and the word "fleet" for the set of machines. Do not rename the folder the repository lives in. **Leave `AGENTS.md`, `CLAUDE.md` and `docs/fleet/` out of the replacement**: they already use the new name and mention the old one on purpose.
4. In `pyproject.toml` set the name and description, and add the extras the other machines need so they never have to edit this file: `mac` (PyObjC ApplicationServices, Quartz and Cocoa frameworks), `linux` (empty; PyGObject comes from system packages) and `frames` (Pillow).
5. Reinstall in editable mode. Run the offline tests, one batch of the browser and Windows marked tests, then `scripts\demo.ps1 -NoBrowser -Port 8865`, `scripts\demo_check.py --port 8865`, `scripts\stop.ps1 -Port 8865`.
6. Add one line at the top of `README.md` and `docs/RESULTS.md`: Mirx was called Fleetdive until 18 December 2026, and older commit messages use that name.
7. When everything is green, fast-forward the trunk to `rename/mirx` and delete the temporary branch locally.

**Fallback.** If it is not green inside the time box, abandon the temporary branch, change only the names a user sees (cockpit, README, documents, `pyproject` description), write the decision down, and replace `src/mirx` with `src/fleetdive` throughout `docs/fleet/` and `AGENTS.md` so the other builders see true paths.

Renamed task texts invalidate saved replay skills. That is expected; the first run of each task plans again.

## H02. Publish to GitHub (30 min)

The remote is `https://github.com/francolinx/mirx.git`. It is private and empty.

**Hard stops.** If any of the three fails, **do not push**: write the commit and path under **Needs Franco** with the remedy "replace that key or token; a secret that no longer works is harmless in the history", and continue with H03 locally. Run this package again at the start of every later package until it publishes. A hit under 2 clears by itself once Franco replaces the value in `.env`. A hit under 3 clears only when Franco tells you he has dealt with that key.

1. `.env` was never committed: `git log --all --full-history --name-only -- .env` prints nothing.
2. **The real secrets are not in the history.** Write `scripts/secret_scan.py`. It loads the value of every `.env` entry whose name contains `KEY`, `TOKEN`, `SECRET` or `PASSWORD` and whose value is 12 characters or longer (so not the base URL), reads `git log -p --all` as a byte stream, and reports each commit and path where one of those exact values appears. It prints commit and path only, never a value. Exit code 1 on a hit.
3. **No other real-looking key is in the history.** With `--patterns`, the same script looks for key-shaped strings: provider key prefixes, long bearer tokens, `FLEET_TOKEN=` or `FIREWORKS_API_KEY=` followed by a value, `token=` in a URL, an `X-Fleet-Token` or `X-Fireworks-Api-Key` header with a value. For each hit it prints commit, path, the length of the value, and whether it looks random (20 characters or more, mixed letters and digits) or like a placeholder. It never prints the value. Placeholders and short test values (`test-token`, `changeme`, `<token>`) are expected in the tests and documents: record the count in `DECISIONS.md` and go on. A random-looking value is a hard stop even when it is not the current key, because it may be an older key that still works.

**Fix, then push.**

4. `git ls-files` should show nothing under `vendor/`, `runs/`, `.venv/` or `.claude/` (the coding CLI's local settings, which can record commands you ran), and no database, pid or log file. If it does and the file holds no secret, untrack it with `git rm --cached`, commit, and note it. Add `.claude/` to `.gitignore`.

**Notes for later.** The repository is private for now, so these do not block the push. List them under **Needs Franco** with the heading "Before the repository is made public".

5. Any image in `docs/figures/` that you cannot confirm is a page capture made by the project's own scripts, as opposed to a capture of Franco's desktop.
6. Whether `samples/` contains player names or account ids from the public match data. Note in `docs/THIRD_PARTY.md` where the data came from.

Then:

```
git branch -m build/nexus main
git remote add origin https://github.com/francolinx/mirx.git
git push -u origin main
```

Never force. Set `GIT_TERMINAL_PROMPT=0` and `GCM_INTERACTIVE=never` for the push so that it fails at once instead of waiting on a sign-in window. If it fails for credentials, write under **Needs Franco**: "run `git push -u origin main` once in this folder", and carry on.

When the push succeeds, write **Published** and the commit hash in the Summary for Franco. From this point the Mac and Spark builders may clone and start.

## H03. The contract in code (90 min)

The other two builders may already be working from the published tree. They need this to reach conformance and to join a fleet, so do it well and quickly.

1. `src/mirx/agents/guards.py`: move the system-neutral guards out of `windows.py` (`save_path_allowed`, `literal_keys`) and add `chord_allowed(keys, system)` with one table per system, following `docs/fleet/CONTRACT.md` section 5. `windows.py` keeps its current names by importing them, so `tests/test_windows_guards.py` passes unchanged.
2. `tests/conformance/`: the eight scenarios in CONTRACT section 6, written once and selected by marker. Add `mac` and `linux` markers with availability checks to `tests/conftest.py`. Make it pass on Windows in one batch.
3. `agent_runner.make_agent`: `mac` builds `MacAgent`, `linux` builds `LinuxAgent`.
4. The suite loads `evals/tasks_mac.py` or `evals/tasks_linux.py` when the file exists and the system matches.
5. Create `docs/fleet/status/hub/NOTES_FOR_MAC.md`, `NOTES_FOR_SPARK.md`, and the starter files for both machines in `docs/fleet/status/mac/` and `docs/fleet/status/spark/` (the status block from CONTRACT section 3, an empty `REQUESTS.md`, `RESULTS.md` and `DECISIONS.md`).
6. Start `docs/fleet/WITH_FRANCO.md`: one list of everything that needs Franco, each with exact steps, taken from `PROGRESS.md` and later from the machines' status files. Keep it current on every merge cycle.
7. Correct `docs/fleet/CONTRACT.md` wherever the real code differs from what it says.
8. Push. Write **Contract ready** and the commit hash in the Summary for Franco, and one line in each machine's notes file saying what arrived (`guards.py`, the conformance suite, the runner kinds).

## H04. Reaching the fleet (60 min)

You change nothing about the network. Franco turns on Tailscale Serve himself. Make the software ready for it.

1. The dispatcher stays on `127.0.0.1`. The cockpit must work when it is opened at another host name over HTTPS: no hard-coded origin, web socket and API addresses derived from the page's own location. Test with a different `Host` header.
2. The cockpit asks for the token once, keeps it in the browser's local storage, and removes it from the address bar. The API still requires the header on every route. This also keeps the token out of the demo video.
3. The machine registry records system, agent kind, commit and last-seen time. A machine not seen for 30 seconds is shown as away. The cockpit shows the system beside each machine.
4. Add a commented `FLEET_URL=` line to `.env.example`. `scripts/fleet_check.py`: run on any machine that has `.env`. It reads `FLEET_URL` and `FLEET_TOKEN`, reads the state, registers a mock runner named after the host, runs one dry-run instant task, removes itself, and prints PASS or FAIL lines without the token.
5. The runner, the dispatcher client and `fleet_check.py` accept an `https://` `FLEET_URL` with no port, which is what Tailscale Serve gives. Add a test for how the client builds its addresses.
6. Read `tailscale version` and `tailscale serve --help` if Tailscale is installed, and correct the commands in `docs/fleet/START_HERE.md` if this version differs. Do not run anything else from Tailscale.

## H05. Time to first action (90 min)

Follow **Work 1** in `docs/fleet/LIVE_LOOP.md` exactly: the five timestamps in the ledger, `scripts/first_action.py`, twenty runs per condition, median and 90th percentile, served models, success beside every figure. Keep a change only if the tuning set and the held-out set do not get worse. Put the table in `docs/RESULTS.md` under "Time to first action".

## H06. Live voice, by rule (60 min)

Follow **Work 3** in `docs/fleet/LIVE_LOOP.md`. Off by default. Early-safe list only. The scripted "Click A. No, wait, click B." test must produce exactly one click, on B. The real microphone is still Franco's to try.

## H07. Picture mode and the Practice Phone (120 min)

Follow **Work 2** in `docs/fleet/LIVE_LOOP.md`.

1. `src/mirx/agents/frames.py`: capture-provider interface, change gate, settle, newest-only. Offline tests with synthetic frames.
2. Browser agent: an `observe="image"` option that uses the page screenshot as its provider and `screenshot.observe_image` to read it. Clicks go to coordinates inside the page only.
3. Practice Phone in the Practice Office server: a canvas-drawn phone screen with a home grid, a settings list with switches, and a message list. No readable text in the page structure. State checker and reset like the other apps.
4. Eight picture-mode tasks: six tuning, two held-out. Taps, switches, scrolling, and one delete that needs approval.
5. Measure picture mode beside text mode: success, tokens, cost, time. Report it as a synthetic screen.

## H08. Merge cycle (recurring)

Not a one-off package. It is the cycle in `docs/fleet/CONTRACT.md` section 2, run from H02 on. Commit each merge as `H08: merge machine/<name> at <short hash>`.

## H09. A cockpit for a real fleet (90 min)

1. One card per machine with system, state and current step. It must read well at 390 px wide with five machines.
2. Send one instruction to several machines at once.
3. A fleet timeline: steps from all machines in one feed, each with served model, tokens and cost, and a fleet total.
4. Approvals from every machine in one queue, each naming its machine and target.
5. `scripts/fleet_demo_check.py`: given the machine names expected, check each is online and have each complete one sandbox task of its own kind. Print a table. This is the rehearsal for the multi-machine shot.
6. Refresh the figures.

## H10. Clean install (45 min)

1. `scripts/install_check.ps1`: from a fresh clone to a passing check. Create the environment, install, run the offline tests, start the demo on a spare port, run the demo check, stop, and print PASS or FAIL per step.
2. Prove it on this laptop with `git clone . runs\fresh_clone` and the script inside that copy. This catches files that are needed but not committed.
3. Make the "three commands" in the README the same three the script runs.

## H11. Real apps, prepared and not run (60 min)

1. `docs/REAL_APPS.md`: ten candidate tasks for Franco to choose from, each with the app, what could go wrong, and what approval it needs.
2. A `--real` switch on the runner that refuses to start unless a person types a confirmation phrase at the keyboard in that session. An unattended run cannot turn it on.
3. Under `--real`: approvals are always asked, replay is off for anything that sends, deletes or pays, and the never-do list is shown before the first task.
4. Tests for the switch with a fake console. Nothing real is launched.

## H12. Submission set (90 min)

1. `README.md` for Mirx: what it is, three commands, the architecture in one figure, results with their limits, what is measured on which machine, credits, and a plain statement of how AI coding agents built it.
2. `LICENSE`: MIT, and one line under **Needs Franco** to confirm.
3. `docs/SUBMISSION.md` with the text for each field of the entry form.
4. `docs/DEMO_SCRIPT.md` in two versions: the fleet (phone, laptop, Mac, Spark, desktop) and the one-laptop fallback. Franco speaks; no generated voice.
5. `docs/fleet/WITH_FRANCO.md` in its final form: what is left for Franco before he records and before he submits, in the order he should do it.
6. A short summary table at the top of `docs/RESULTS.md`.

## H13. Reliability, six cycles at most

In this order: re-measure t20, t21 and t46 after Thursday's reverted prompt line; t23 and t41; t53; the long office chain. Held-out every third cycle. Stop at six cycles even if something is still flaky, and say so.

---

## The hub loop, until your stop time

Each cycle, in this order:

1. Merge cycle (CONTRACT section 2).
2. Answer the machines' requests.
3. Bring `docs/fleet/WITH_FRANCO.md` and the Summary for Franco up to date.
4. One improvement, chosen from: a failing picture-mode task, time to first action, a flaky item from H13, a document that disagrees with the code.
5. Every third cycle, the held-out set. Every fifth, score the project against `docs/RUBRIC.md` and take the weakest area next.

After the feature freeze, only steps 1 to 3 and fixes.
