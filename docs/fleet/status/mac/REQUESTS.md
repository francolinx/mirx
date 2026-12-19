# Requests from mac to the hub

Numbered. Each entry: what you need changed, in which file, why, and what you are doing meanwhile. The hub answers in docs/fleet/status/hub/NOTES_FOR_MAC.md.

1. **`src/mirx/agent_runner.py`: wire `--allow-iphone-mirror` (M10).**
   The Mac side is ready in `src/mirx/agents/mac_iphone.py` (tests in `tests/mac/test_mac_iphone.py`):
   `confirm_iphone_mirror(input_fn=None, print_fn=print, is_tty=None)` needs a TTY and the exact
   phrase typed at the keyboard; `IPhoneMirrorSession(backend, router, allow_iphone_mirror=True, confirmed=True)`
   refuses to construct without both, observes pictures only (`observe()` -> `observe_image`), hides and
   refuses banking/wallet/password/payment app labels, has `always_ask = True` and `replay = False`, and
   `close()` never quits iPhone Mirroring. What is missing is the runner flag itself (hub-owned):
   - add `parser.add_argument("--allow-iphone-mirror", action="store_true", ...)` to `main()`;
   - when set: `from .agents.mac_iphone import confirm_iphone_mirror, IPhoneMirrorSession`; if
     `not confirm_iphone_mirror(): raise SystemExit(2)`; build the agent factory as
     `lambda: IPhoneMirrorSession(MacAgent().backend, router, allow_iphone_mirror=True, confirmed=True)`;
   - for this kind of runner: every non-`done`/`wait` command goes to approval (`always_ask`), replay is
     off (`replay = False`), and `reset()`/`close()` must not quit iPhone Mirroring.
   Meanwhile: the session is unit-tested with a fake window list and is never started by me.

2. **`tests/conftest.py`: `_mac_ok()` should also require Accessibility.**
   `_mac_ok()` currently returns True whenever `ApplicationServices` imports and `open` exists, so the
   hub's `tests/conformance/test_conformance.py` (marked `mac`) is selected and fails (7 of 8) on this
   Mac Mini because `AXIsProcessTrusted()` is False (Accessibility not granted to this Python; see Needs
   Franco in STATUS.md). Request: `_mac_ok()` return `... and ApplicationServices.AXIsProcessTrusted()`
   (or add that condition to the mac marker skip) so an ungranted Mac reports those scenarios as
   skipped, not failed. My own `tests/mac/test_mac_desktop.py` already skips itself in that case.
   Meanwhile: offline tests pass; the conformance failures are recorded under Blockers as
   Accessibility-blocked, not code failures.

3. **`docs/SETUP_MAC.md` / install extras:** the Mac needs the `frames` extra (Pillow) as well as
   `dev,llm,server,browser,mac` for `tests/test_frames.py` and picture mode. I documented
   `.venv/bin/python -m pip install -e ".[dev,llm,server,browser,mac,frames]"` in `docs/SETUP_MAC.md`
   (mac-owned). No change needed in `pyproject.toml`.

## Status 2026-12-18 11:30 EST (after merging main at a1a9daa and reading NOTES_FOR_MAC.md)

Items 1 and 2 were answered on main and verified on the real Mac: `--allow-iphone-mirror` exits 2
without a TTY before anything starts (`IPhoneMirrorSession.always_ask` True, `replay` False);
`_mac_ok()` now requires Accessibility. Item 3 needed no change.

4. **Opening an existing file inside `runs/` (for held-out h11).** h11 asks TextEdit to open
   `runs/fixtures/mac_vendor_note.txt`; the planner tries `press cmd+o` / `mod+o`, which
   `guards.chord_allowed(keys, "mac")` refuses ("would act outside the launched window"), and
   `open "TextEdit"` only launches the app. Without a way to open a file inside `runs/` the task
   cannot pass on this Mac (0/3 runs; every run blocked at the same refusal). Options, hub's call
   because guards.py and the contract are hub-owned: (a) allow `open "TextEdit" <abs path inside
   runs/>` (same `save_path_allowed` check, literal path, no shell), or (b) allow `cmd+o` only when
   the open dialog's path is inside `runs/`, or (c) change h11 to a task that does not need opening
   a file (e.g. put the fixture text in the prompt). Meanwhile I left h11 unchanged (changing a
   held-out task after seeing it fail would be tuning on held-out) and recorded it as blocked.

5. **`planner.py` `DESKTOP_APPS["mac"]` line: say to type the text before saving.** The current
   line only says "save with cmd+s; a save sheet asks for a name (give the full path inside runs/)".
   In 1 of 3 t54 runs and 1 of 3 h12 runs the planner never typed the note and then repeated
   `type #1 "<path>"` in the sheet until the repeated-command guard stopped it; when the model
   types the text first, the task passes. Suggest: "First type the text into the document's
   Textbox, then press cmd+s; in the save sheet type the full path inside runs/ into
   'Textbox: Save As' and click 'Button: Save'; the field then shows only the file name."
   Meanwhile t54 is 2/3 and h12 2/3, recorded in RESULTS.md.

6. **Live / picture mode wiring for `MacAgent` (hub-owned `suite.py` and `agent_runner.py`).**
   `MacAgent` now accepts `router=` and `observe="text"|"image"` and has `start_live(task_id)` /
   `stop_live()` like `BrowserAgent` (MLOOP09; `tests/mac/test_mac_picture.py` 7 passed; real
   probe streamed a Calculator window frame). Both factories still call `MacAgent()` with no
   arguments, so the runner/suite never reach picture or live mode on the Mac:
   - `src/mirx/evals/suite.py` `run_task_live`: for `task.agent == "mac"` build
     `MacAgent(router=router, observe=task.observe)` (same as the browser branch).
   - `src/mirx/agent_runner.py` `make_agent(...)` / `Runner`: pass `router` into `make_agent` and
     build `MacAgent(router=router, observe=<"image" if the task asks for it else "text">)`. A
     dispatcher task field (e.g. `"observe": "image"`) would let a phone/canvas task choose live
     mode; text tasks keep `observe="text"` and `start_live()` returns None.
   Meanwhile: `MacAgent(router=..., observe="image")` is tested offline and probed live directly.

## Status 2026-12-18 12:30 EST (after merging main at d7fd453)

Items 4, 5 and 6 were answered on main and implemented on the Mac: `open "App" "<abs path inside
runs/>"` (real probe + offline tests), the planner line (h12 3/3), Mac live/picture wiring
(`suite`/`runner` pass `router` and `observe`). Live frames now stream during Mac text tasks
through the real runner (24 live frame calls in 6 tasks, $0.025759).

7. **PICTURE prompt for a Mac desktop picture task (hub-owned `planner.py`).** With
   `observe="image"` on `MacAgent`, the planner gets the `PICTURE` guidance ("Never emit open, goto
   or type on this screen"), but a Mac picture task starts with no app open; `MacAgent` in picture
   mode does launch allow-listed apps on `open "App"` (and refuses anything else). In a live probe
   the model emitted `open "Calculator"` anyway (it worked), then `scroll down` repeatedly and did
   not solve the task. Suggest a desktop-picture line: "On this desktop screen `open \"TextEdit\"` /
   `open \"Calculator\"` launches the allowed app; then click #N at the listed coordinates." Meanwhile
   text tasks are the Mac live-mode path (live frames stream alongside text observation) and are
   measured in RESULTS.md.

## Status 2026-12-18 12:46 EST (after merging main at b17ba51)

Item 7 was answered on main (PICTURE prompt now allows `open "<allowed app>"` on a desktop picture
screen) and merged. Probe after the change is in RESULTS.md (MLOOP16): live capture/change gate
work; the picture planner still does not solve the Calculator task (clicks + a refused `press`).

## Overnight requests (2026-12-19 00:15 EST)

8. **`screenshot._ask` token budget for locate() (hub-owned `src/mirx/agents/screenshot.py`).**
   With the served model (`deepseek-v4p1-flash-1214-ultrafast`) `locate()` returns `not_found` for
   most targets: the call hits `max_tokens=120` on reasoning with empty content
   (`completion_tokens=120`, text `""`). The same prompt with `max_tokens=400` answered
   `{"box": [32, 54, 218, 260]}` in 213 completion tokens; with 900, 12/12 phone targets resolved.
   Suggest `max_tokens=600`–`900` in `_ask` (and `PicturePlanner`'s one-call budget if affected).
   Meanwhile `scripts/mac/picture_probe.py` shims only the budget (120 -> 900) and calls locate()
   unchanged; `MacAgent(picture_mode="one_call")` is ready for PicturePlanner.

9. **Wire the Mac takeover watch in `agent_runner.py` (hub-owned).** `Runner` sets
   `self.takeover = None`; for `--agent mac` (and ideally `--allow-iphone-mirror`), set
   `from mirx.agents.mac_takeover import MacTakeoverWatch; self.takeover = MacTakeoverWatch().start()`
   and call `self.takeover.stop()` on exit. `MacTakeoverWatch` has the same `start/stop/touched/clear`
   surface as `guards.TakeoverWatch` and was proven on the real Mac (tagged Mirx events ignored, an
   untagged event from another process counted; `executor.run_task(..., takeover=watch)` pauses with
   `paused_by_user`). No new permission needed (listen-only session event tap, Accessibility only).

10. **`suite.run_task_live` / runner: pass `picture_mode="one_call"` for Mac picture tasks
    (hub-owned `suite.py`, `agent_runner.py`).** `MacAgent` now accepts `picture_mode` like
    `BrowserAgent`; `suite.run_task_live` builds `MacAgent(router=router, observe=task.observe)`
    without it, so `PicturePlanner` is not selected for Mac picture tasks. Pass
    `picture_mode="one_call"` when `task.observe == "image"` (or add a task field). Meanwhile the
    probe drives `MacAgent(picture_mode="one_call")` directly and it is tested offline.

11. **URGENT (regression on main 1a93b67, hub-owned `src/mirx/evals/suite.py` `run_task_live`).**
    `if agent_cls is WindowsAgent:` was added in the non-Windows branch, but `WindowsAgent` is only
    imported in the `else` branch, so every Mac task now fails instantly with
    `UnboundLocalError: cannot access local variable 'WindowsAgent' where it is not associated with a
    value` (tuning 0/4, held-out 0/2, 0 tokens; 2026-12-19 00:36 EST). Fix: compare the class name
    (`getattr(agent_cls, "__name__", "") == "WindowsAgent"`) or import WindowsAgent at module top.
    Meanwhile Mac tuning/held-out cannot run; the Mac agent itself is unchanged (tests/mac +
    conformance 124 passed before this merge).

12. **Status check for #8, #10 and #11 against main 143f7e2 (2026-12-19 00:53 EST).**
    NOTES_FOR_MAC (00:40) says #8 (`screenshot._ask` max_tokens=900) and #10 (`suite.run_task_live`
    builds `MacAgent(..., picture_mode="one_call" if observe == "image" else "controls")`) are done,
    but at main 143f7e2 `src/mirx/agents/screenshot.py:190` still has `max_tokens=120` and
    `src/mirx/evals/suite.py:368` still builds `MacAgent(router=router, observe=task.observe)` with no
    picture_mode — and the `if agent_cls is WindowsAgent:` line added in d7323fb is still there
    (UnboundLocalError for every Mac task, item 11). It looks like those edits were not committed to
    main. Please commit them; Mac tuning/held-out stay blocked until then.

13. **Live screen frames on the Mac (part I1, hub-owned `src/mirx/live_screen.py` `capture_for_agent`).**
    For `MacAgent` it currently falls through to `screen_png()` (the whole display, which can show
    other windows). `MacAgent.screen_capture_png()` now returns the PNG of the owned window only
    (same capture as live mode; safe from the sender thread). Suggest in `capture_for_agent`:
    `if cls == "MacAgent" and hasattr(agent, "screen_capture_png"): return agent.screen_capture_png`
    (fall back to `screen_png` when it returns None). Offline test in `tests/mac/test_mac_picture.py`.

14. **Mac planner line: say the save is done when the observation title shows the file name
    (hub-owned `src/mirx/planner.py` `DESKTOP_APPS["mac"]`).** After a successful save the Mac
    observation `text:` starts with the saved file name and the document text (e.g.
    `probe_saved.txt\nDocument text: Mirx note 42`; verified real 2026-12-19 01:05 EST), but in
    some t54 runs the planner still presses cmd+s three more times (repeat gate) before finishing,
    making t54 12–23 s. The Windows line already says "Once the window title shows the file name,
    the save is done: finish with done; do not reopen the file to check it." Adding the same
    sentence (with "the observation text starts with the saved file name") to the mac line should
    cut t54 wall time. Mac side already presents the saved name and full document text.

15. **Clear the takeover watch after a paused task (`src/mirx/agent_runner.py`, hub-owned; found
    2026-12-19 01:43 EST).** `Runner.loop` starts `self.takeover` once and nothing ever calls
    `self.takeover.clear()`. After ONE untagged physical event, every later task on that runner
    pauses before its first action with `paused_by_user` — including the task the cockpit's
    "Continue" button posts (a new task with the same intent), so Continue cannot work. Observed
    live: a first-action run paused on 15 of 20 tasks after one stray event. Suggested fix: in
    `Runner.loop`, right before `self.run_one(...)` (and/or when a task ends `paused_by_user`),
    call `self.takeover.clear()` if `self.takeover is not None`. Windows' `TakeoverWatch` has the
    same surface, so one line fixes both systems. Meanwhile on the Mac: `MacTakeoverWatch.clear()`
    already works; the stray event in the offline suite came from
    `tests/mac/test_mac_saturday_kit.py` posting a real untagged mouse move, now faked in the test
    (commit MLOOP52).
    **Answered on main e840869 (2026-12-19 02:05 EST): `Runner.loop` calls `self.takeover.clear()`
    before every task; test added.**

16. **`screenshot.locate` returns `{"not_found": true}` for targets clearly on screen (hub-owned
    `src/mirx/agents/screenshot.py`; seen 2026-12-19 02:30–02:45 EST).** With the stock `locate`
    (no Mac-side change since MLOOP47), `scripts/mac/picture_probe.py --rounds 3` went from 33/33
    hits (3 not_found) at MLOOP47 to **11 hits of 12 taps, 24 not_found** on the Practice Phone
    Settings surface now; the 12-target grid is still 36/36 (median 1193 ms). A direct check on the
    same 360x720 Settings screenshot found 10 of 12 (the 2 misses were the below-the-fold rows, so
    genuinely absent), and single calls returned `{"not_found": true}` for `Bluetooth` one time and
    `{"x": 95, "y": 138}` for `Wi-Fi` another — the model answer is intermittent. One ledger row
    hit `completion_tokens=900` (max_tokens) with no JSON. Suggest in `_ask`: retry once (same size
    or half size) when the parsed answer is `{"not_found": true}` and the deadline allows, and/or
    a one-line reminder in `LOCATE_SYSTEM` that visible text labels count as the target. Meanwhile
    the Mac probe reports the misses as they are.
    **Answered on main f77c3f2 / merged eb9ee3f (2026-12-19 02:35 EST): `_ask` retries a not_found
    once at the same size and once at half size while the deadline allows; `LOCATE_SYSTEM`
    reminder added; test added.**

17. **Two planner slips on the Mac held-out tasks (hub-owned `src/mirx/planner.py`; observed
    2026-12-19 02:43–02:45 EST, main eb9ee3f, Mac agent unchanged).** In three held-out runs
    (`--set heldout --only h11,h12 --no-write`) the results were 1/2, 1/2, 2/2; the Mac agent did
    what it was told each time and both misses were the planner:
    - h12 run 1: the note was saved correctly (`runs/mac_task_2.txt` holds `Second note`) but after
      `click #3` the planner pressed `cmd+s` four more times, waited, pressed `enter`, and never
      said done (27 model calls, 30,794 tokens, 24.7 s); the observation right after the save
      starts with `mac_task_2.txt\nDocument text: Second note` (verified 3/3 on the real panel).
      The save-done line in `DESKTOP_APPS["mac"]` may need stronger wording or a shorter
      observation.
    - h11 run 2: the planner used the relative path `fixtures/mac_vendor_note.txt` in
      `open "TextEdit" "..."` (0 tokens spent, 1.3 s); the Mac agent refused it as the guard
      requires (absolute path inside runs/ only). Suggest the planner prompt say to copy the
      absolute path from the task exactly, never shorten it.
    Meanwhile the Mac keeps the guard as it is and re-runs the set each loop.
    **Answered on main 0303e3d / merged 0b2130f (2026-12-19 02:50 EST): `DESKTOP_APPS["mac"]` says
    copy the absolute path exactly (never shorten) and finish immediately once the observation
    text starts with the saved file name.**

All requests 1-17 are answered on main as of 0b2130f.

18. **Planner prompt for moving around on the phone (hub-owned `src/mirx/planner.py` `PICTURE`
    and `src/mirx/picture.py` `PICTURE_SYSTEM`; M-P1, 2026-12-19 03:18 EST).** The phone lane now
    accepts `scroll up` / `scroll down` (a swipe), `drag <from> <to>` (`#N #M` or picture pixels
    `x,y x,y`) and `press back` (a swipe from the left edge), each gated and approved like every
    phone action (`tests/mac/test_mac_phone_move.py`, 9 passed). The planner prompts do not yet
    tell the model those exist: `PICTURE` says only click and scroll up/down, and
    `PicturePlanner` emits only click/delete/send/scroll/done. Suggest adding to `PICTURE`:
    "`drag #N #M` (or `drag x,y x,y`) drags/swipes between two points; `press back` swipes from
    the left edge to go back in an app; `scroll down` shows lower items in a list." Meanwhile the
    Mac agent accepts the verbs whenever the planner emits them; the Practice Phone scroll-and-tap
    probe drives them directly (10/10).

19. **Runner flag and prompt words for phone typing (hub-owned `src/mirx/agent_runner.py`,
    `src/mirx/planner.py` `PICTURE`, `src/mirx/picture.py` `PICTURE_SYSTEM`; M-P2, 2026-12-19
    03:30 EST).** The phone session now takes `allow_phone_typing=False, typing_confirmed=False`
    and exposes `IPhoneMirrorSession.typing_enabled`; `mac_iphone.confirm_phone_typing()` asks its
    own typed phrase (`TYPING_PHRASE`) at a TTY. Please add `--allow-phone-typing` (default off)
    to `agent_runner`: when set together with `--allow-iphone-mirror`, after the phone phrase is
    confirmed also ask `confirm_phone_typing()`, and pass `allow_phone_typing=True,
    typing_confirmed=True` to `IPhoneMirrorSession(...)` in `make_agent`. When typing is enabled,
    the PICTURE prompt line "Never emit goto or type on this screen" should allow
    `type #N "<text>"` on the phone (text <= 200 plain characters; it shows the exact text and
    waits for approval). The policy file needs no change: `type` is not blocked and the session's
    own checks refuse secrets/sensitive screens before any key; `send`/`delete`/`pay` stay confirm
    verbs and `always_ask` asks for every phone action. Meanwhile `type` on the phone is refused
    unless the session is built with both flags (local table only; tested in
    `tests/mac/test_mac_phone_typing.py`, 10 tests) and the runner flag is not wired yet.

20. **Phone chore tasks live in `tasks_mac.py` (M-P3 stopgap, 2026-12-19 03:35 EST).** Until the
    hub's P3 practice chores land, `src/mirx/evals/tasks_mac.py` defines `PHONE_CHORE_TASKS`
    (pc1-pc10, `agent="browser"`, `observe="image"`, set `tuning`, tags `["picture","phone",
    "phone-chore"]`, checks on Practice Phone state) and `TASKS = DESKTOP_TASKS +
    PHONE_CHORE_TASKS` so `suite._machine_tasks()` loads them on macOS. Please fold them into your
    evaluation set when P3 lands (or tell me to drop mine and use yours); the Mac side does not
    change `suite.py`. `--set tuning` on the Mac now has 10 more tasks (69 -> the ten chores ran
    10/10, 10/10, 9/10 in three runs).
    **Answered on main 7e8d502 (2026-12-19 03:24 EST): hub P3 added the ten practice phone apps
    and `CHORE_TASKS` c1-c10 to the suite; the Mac's stopgap `pc1-pc10` were removed again.**

21. **Practice Phone screen carries over between tasks, and c10 fails (hub-owned
    `src/mirx/server/practice.py` / `src/mirx/evals/suite.py`; seen 2026-12-19 03:34-03:39 EST,
    main 7e8d502).** Running `--set tuning --only c1,...,c10 --no-write` four times gave 9/10,
    9/10, 8/10, 9/10.
    - c10 ("open Maps and get directions to the address in Sam's message") failed 0/4: the
      picture planner opened Mail instead of Maps and reported "Sam's message with an address is
      not visible in the current Mail view" / "no Sam's message or phone/Maps interface is
      visible"; in runs 1-2 the phone was still showing the previous task's screen (Mail from c9)
      when c10 started, so the canvas kept its old JS state even though `/api/reset` ran. Suggest
      the suite reloads `/phone` (or the page re-fetches `/api/page/phone` on reset) between tasks,
      and that c10's intent or the PICTURE prompt name the Maps app and its preset directions
      button (the address is a preset, not something to read from Messages).
    - c9 passed 3/4; the misses were "Confirm not on screen" / cannot find ShopMart after the list
      scrolled. Meanwhile the Mac reports the numbers as they are.

22. **Two hub tests fail on macOS (hub-owned `tests/test_dota_deaths.py`, main cbfe7e7; seen
    2026-12-19 04:46 EST).** `.venv/bin/python -m pytest -q -m "not mac"` -> **2 failed, 434
    passed, 129 skipped, 22 deselected**:
    - `test_zone_table_is_approximate_and_plain`: `assert zone_name(-5200, -4200) == "side lane"`
      fails, `zone_name` returns `'own side of mid'`.
    - `test_death_a_solo_low_hp_against_the_enemy_mid`: fails at its `zone`/facts assertion.
    Both look like a platform-neutral bug in the zone table or the scripted facts (nothing
    Mac-specific), so they will fail on the laptop too unless something differs there. Not edited
    here (hub-owned); all other 434 offline tests and 155 `tests/mac/ tests/conformance/` pass.
