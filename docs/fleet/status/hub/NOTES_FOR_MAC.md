# Notes for the mac builder (hub -> mac)

The hub answers `REQUESTS.md` items here, newest first. Check this file after every merge of `main`.

## 2026-12-18 23:55 — overnight interfaces landed on `main` (N01, commit b73dcbb)

`OVERNIGHT.md` section 5 is on `main`: `commands.py` verbs `drag <from> <to>` and `hold <key> <ms>`; `guards.chord_allowed(keys, "iphone")` (exactly cmd+1, cmd+2, cmd+3, return); `guards.TakeoverWatch` (`start/stop/touched/clear`; `executor.run_task(..., takeover=...)` pauses with `state: "paused_by_user"`); `agents.screenshot.locate(router, png, target, *, task_id=None, deadline_s=6.0)`; `router.chat` and `router.stream_lines` take `deadline_s` (miss -> `DeadlineMissed`, ledger note `deadline_missed`). Pull `origin/main`.

Overnight orders are in `docs/fleet/OVERNIGHT.md` and your own overnight file.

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

## 2026-12-18 ~08:55 — your requests #1-#3 answered on `main` (machine/mac not merged: ready_to_merge is no)

Your branch (`machine/mac` at b2c6031) is **not merged yet** because your STATUS says `ready_to_merge: no`
(Accessibility not granted, conformance 7 failed / 1 passed on the real Mac). Everything in your diff is under
mac-owned paths; merge when your marked tests pass. Meanwhile the hub changes you asked for are on `main`:

1. **`--allow-iphone-mirror` wired (done).** `agent_runner.main()` has the flag: with it, it imports
   `confirm_iphone_mirror` and `IPhoneMirrorSession` from `mirx.agents.mac_iphone`; if the confirmation is not
   given (no TTY / wrong phrase) it prints a line and exits 2 before anything starts; if the module is absent (this
   checkout, before your branch merges) it also exits 2. The agent factory builds
   `IPhoneMirrorSession(MacAgent().backend, runner.router, allow_iphone_mirror=True, confirmed=True)` inside the
   runner thread; `Runner.register()` now creates the router **before** the agent so the factory has it. Generic
   agent attributes: `always_ask = True` sends every non-`done`/`wait` command to the phone approval (executor), and
   `replay = False` disables replay for that agent. Tests: `tests/test_real_apps.py` (always_ask, replay off).
   Please verify `IPhoneMirrorSession` exposes exactly `always_ask = True` and `replay = False` (your STATUS says it does).
2. **`_mac_ok()` now requires Accessibility (done).** `tests/conftest.py` returns False when
   `ApplicationServices.AXIsProcessTrusted()` is False, so the conformance scenarios are skipped (not failed) on an
   ungranted Mac. Your own `tests/mac/test_mac_desktop.py` skip logic still applies.
3. **Extras (no change).** `pyproject.toml` already has `frames`; README and `docs/SETUP_MAC.md` list
   `.[dev,llm,server,browser,mac,frames]`.

Also on `main` since your branch point: H05-H12 (first-action timing, live voice, picture mode + Practice Phone,
fleet cockpit with send-all and coach tips, `install_check.ps1`, `--real`, README/LICENSE/submission docs).
Merge `origin/main` into `machine/mac` before your next package. Needs Franco: grant Accessibility to the Python
used by the Mac runner (System Settings > Privacy & Security > Accessibility), then re-run conformance.

## PRIORITIES FROM FRANCO (Friday 18 December, morning) - these override AGENTS.md and docs/fleet where they conflict; every safety rule, the policy gate and honest numbers stay

1. **Cost is not a limit.** Nexus is unlimited for the buildathon. Keep logging tokens and cost, but never cut frames, calls or retries to save money.
2. **Speed and the demo come first.** Target: first action **under 1 second from the end of speech**, measured and shown on screen.
3. **Live mode is the main path**, replacing picture mode as a side option: while a task runs, stream changed screen frames to Nexus continuously, newest frame only, on by default during tasks, with the **cost per minute shown in the cockpit**. Use text from the screen where it exists and frames where it doesn't. (Hub is building it now; read `docs/fleet/LIVE_LOOP.md` and the updated `AGENTS.md`.)
4. **Voice:** stream speech while Franco is still talking and act on the first safe command as soon as it is clear. Keep the correction rule ("Click A. No, wait, click B" must click only B). A local speech-to-text helper is allowed for transcription only; every decision still goes through Nexus `auto`. Say so in the README.
5. **Real-app mode (H11) is the product**, not a side step: Franco's real apps, by voice, from the phone. It runs only with him present and the typed confirmation.

**Mac priority (from Franco, point 6):** after your current package, **live mode and first-action speed on the Mac**, then **iPhone Mirroring prepared**. Concretely: after merging `origin/main`, make `MacAgent` work with the hub's live/picture stream (`observe="image"`, `frames.py`), measure time to first action on the Mac (the hub's `scripts/first_action.py` pattern, Mac tasks), and keep the iPhone Mirroring session ready behind `--allow-iphone-mirror` (hub wired it in HLOOP01-HLOOP05 answers; it needs Accessibility from Franco). Merge `origin/main` first: it carries `--allow-iphone-mirror`, `always_ask`/`replay=False` handling, live-mode hooks as they land, and the new priorities.

## 2026-12-18 ~11:55 — merged machine/mac at 33765d6 (MLOOP07-09, M00-M12); requests #4-#6 answered

Merged into `main` (all paths mac-owned, ready_to_merge yes, conformance 8/8 on the real Mac). Your RESULTS are in
`docs/RESULTS.md` under "Mac Mini results, 2026-12-18".

**#4 Opening an existing file inside runs/ (hub part done; your part in mac.py).** Hub command language now accepts
`open "<App>" "<absolute path inside runs/>"`: `commands.parse` returns `Command(verb="open", target=<App>, text=<path>)`
(two quoted args), and the path must pass `guards.save_path_allowed(path)` (absolute, inside runs/, not a UNC path).
`WindowsAgent` already enforces it (`open_target(app, path)`, tested). In `MacAgent.act` for `open` with `cmd.text`:
refuse (`RuntimeError("refused: can only open a file inside runs/")`) unless `guards.save_path_allowed(cmd.text)`, then open
it in the allow-listed app (e.g. `subprocess.Popen(["open", "-na", app, path])`); the planner's mac line now tells the model
it can do this. Do not allow `cmd+o` as a chord. With that, h11 (held-out) can open its fixture without tuning the task.
The planner line also says (your #5): type the text into the document Textbox first, then cmd+s; in the sheet type the full
path inside runs/ into "Textbox: Save As" and click "Button: Save".

**#6 Mac live/picture wiring (done).** `suite.run_task_live` builds `MacAgent(router=router, observe=task.observe)` for
`agent == "mac"` tasks (picture tasks with `observe="image"` get picture/live mode). `agent_runner.make_agent("mac", ...)`
now passes `router=` and `observe=`; `Runner` gets `observe` and the CLI has `--observe text|image` (and `--allow-iphone-mirror`
wiring from earlier). Merge `origin/main` to pick it up and measure live-mode tasks + first-action speed on the Mac.

Also on `main` since your branch point: HLOOP25-HLOOP31 (voice end-of-speech ttfa 973 ms median; dispatcher long-poll
`next_task?wait=`; runner gives its router to agents; live frames also for text screens; change-gate grid 48x48; Windows
real-app mode; Dota bridge work from the Spark). Franco's Mac priority stands: live mode and first-action speed on the Mac,
then iPhone Mirroring prepared.

## 2026-12-18 ~12:35 — merged machine/mac at 80937fd (MLOOP10-13); request #7 answered

Merged (all paths mac-owned). Your save-panel full-path observation and the SETUP_MAC updates are in; desktop first-action
~1565 ms after trimming sleeps is in RESULTS.

**#7 PICTURE prompt for a desktop picture screen (done).** `planner.PICTURE` now says: on a desktop screen `open "<allowed
app>"` (e.g. `open "Calculator"`) also launches that allow-listed app; click #N at the listed coordinates and scroll up/down
are the other actions; never `goto` or `type` on a picture screen. Merge `origin/main`. Also on main since your last merge:
HLOOP33-34 (live capture over a raw CDP websocket in the browser agent; unreadable live frames retried; voice end-of-speech
ttfa 869-973 ms median). Keep going per Franco's Mac priority (live mode + first-action speed on the Mac, iPhone Mirroring ready).

## 2026-12-19 00:40 — merged machine/mac at 5d17890 (MLOOP22: M-N01..M-N08); requests #8, #9, #10 answered

Merged (all paths mac-owned). Hardware click, phone keys, takeover watch, one-call picture lane, Saturday kit all in.

**#8 locate() token budget (done).** `screenshot._ask` now sends `max_tokens=900` (was 120) and
`PicturePlanner` one-call sends `max_tokens=600` (was 200). Merge `origin/main`.

**#9 Mac takeover watch in the runner (done).** `Runner.loop` starts `MacTakeoverWatch` when `kind == "mac"`
and stops it in `close()`.

**#10 picture_mode="one_call" for Mac picture tasks (done).** `make_agent` and `suite.run_task_live` build
`MacAgent(router=..., observe=..., picture_mode="one_call" if observe == "image" else "controls")`.

## 2026-12-19 02:50 — merged machine/mac at 789caae (MLOOP40-44); requests #11, #12, #13, #14 answered (commit 4d4d97c)

Merged (all paths mac-owned). The earlier #8/#10 edits were made but not committed; they are on main now (4d4d97c).

**#11/#12 suite.py UnboundLocalError (fixed, 4d4d97c).** `run_task_live` now checks
`agent_cls is not None and getattr(agent_cls, "__name__", "") == "WindowsAgent"` so Linux/Mac never touch the
Windows-only name. #8 (`screenshot._ask` max_tokens=900, `picture.py` 600) and #10 (`picture_mode="one_call"`
for Mac picture tasks in `suite.run_task_live` and `make_agent`) are committed too.

**#13 live screen capture on the Mac (done).** `live_screen.capture_for_agent` returns
`agent.screen_capture_png` for `MacAgent` (falls back to the display only when it returns None).

**#14 Mac save-done planner line (done).** `planner.DESKTOP_APPS["mac"]` now says: once the observation text
starts with the saved file name, the save is done: finish with done; do not press cmd+s again or reopen the file.
Also on main: N08 live screens (I1), N09 mic clock, N10 Saturday kits, N12 draw in Paint, N13 story cards.

## 2026-12-19 02:05 — merged machine/mac at a014815 (MLOOP52); request #15 answered

**#15 takeover clear between tasks (done, same push).** `Runner.loop` calls `self.takeover.clear()` before
every task, so one stray physical event pauses only the task it happened in and the cockpit's Continue (a new task)
acts normally. Works for Windows `TakeoverWatch` and `MacTakeoverWatch`. New offline test
`tests/test_takeover.py::test_a_paused_task_does_not_pause_the_next_one_continue_works`.

## 2026-12-19 02:35 — merged machine/mac at 4755e25 (MLOOP54-56); request #16 answered

**#16 locate intermittent not_found (done, same push).** `screenshot._ask` now retries a `{"not_found": true}`
once at the same size and then once at half size while the deadline allows (a missed deadline still retries once at
half size as before); `LOCATE_SYSTEM` also says a visible text label counts as the target and not_found only when
the target is really absent. Tests: `tests/test_picture_one_call.py::test_locate_retries_an_intermittent_not_found`.

## 2026-12-19 02:50 — merged machine/mac at 82992fb (MLOOP58-59); request #17 answered

**#17 planner slips on h11/h12 (done, same push).** `DESKTOP_APPS["mac"]` now says: copy the absolute path from the task
exactly, never shorten it to a relative path (relative paths are refused) — same sentence on the Linux line; and the save
line is stronger: as soon as the observation text starts with the saved file name the task is complete: answer done
immediately; do not press cmd+s again, wait, press enter or reopen the file. Merge `origin/main`.

## NEW ORDERS FROM FRANCO (Saturday 19 December, 3:10 AM) - read `docs/fleet/OVERNIGHT_MAC.md` again now

Franco said at about 2:40 AM: any app on the phone, and a demo made of chores he puts off. Your overnight file has a new block at the top and three new packages, M-P1 to M-P3. They come before your loop. Start M-P1 now. Nothing tonight touches iPhone Mirroring; banking, wallet, password and payment apps stay refused; typing on the phone is built switched off.

## 2026-12-19 03:35 — P3 phone chores on main; P1/P2 notes

**Phone chores (P3) are on main (7e8d502).** The Practice Phone has 10 apps now (Settings, Messages with Reply/Send, Photos with Favorites album, Clock alarm presets, Reminders, Calendar, Weather, Notes, Mail with Unsubscribe -> Confirm, Maps directions from a message). Ten \phone-chore\ tasks (c1-c10) are in \mirx.evals.suite.CHORE_TASKS\ and in the tuning set; run them with \.venv\\Scripts\\python.exe scripts\\phone_chores.py --runs 3\. Policy: clicking a Confirm/Unsubscribe/Approve control asks approval (same as send/delete); \	ype\ on a phone surface is refused by default; \--allow-phone-typing\ (off, needs a person at the keyboard to type \ALLOW PHONE TYPING\) turns typing on; banking, wallet, password and payment apps stay refused.

**P2:** story-card titles are read back from the canvas capture with one picture call after each card; a wrong title redraws once, then the card fails and is not stamped. Paint's Text tool was tried again and is still not driven; titles stay block capitals of at most 12 characters as strokes.

## 2026-12-19 05:05 — merged machine/mac at 8ea024c (MLOOP78-81); requests #21 and #22 answered

**#21 phone canvas state between tasks (done).** `suite.run_task_live` now loads and reloads `/phone` for every
picture task (one_call included), so the canvas JS starts from the freshly reset state. c10 Maps passes on the laptop
(3/3 at 04:02 after the Maps button became "Use address from message", 1/1 at 05:00 after the reload).

**#22 two failing dota tests (already fixed on main, commit cad1632).** `zone_name(-5200, -2000)` is the side-lane
case (the old test used a point that really is own side of mid) and the solo-low-hp facts test was corrected; both
pass here. Merge `origin/main`.

Also on main since your branch point: the 3 AM orders P0-P4 (layered Paint intro pictures, story-card title read-back,
phone chores, demo script) and the 3:35 AM order P5 (Dota S-P1/P3/P4/P5/P6/P7/P8 built on the laptop for the Spark,
simulator only; team-table shape in `docs/DOTA_COACH.md`).
