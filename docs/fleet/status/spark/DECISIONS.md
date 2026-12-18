# spark decisions

One line per choice made without asking: date and time, what, why.

- 2026-12-18 07:40 — Franco's starting line explicitly allows real actuation as user `darkstar` on this Spark in this desktop session (X11, DISPLAY=:1); every other sandbox rule (only windows we launch, no Steam/Dota, no browser/files/accounts of Franco's, no sudo, no network changes) still applies. Recorded here as instructed.
- 2026-12-18 07:42 — Enabled `org.gnome.desktop.interface toolkit-accessibility` for darkstar (allowed by SPARK_PLAN S00.4) so apps expose AT-SPI trees.
- 2026-12-18 07:45 — `pyatspi` module absent from system; copied the pure-python `pyatspi` from the Ubuntu noble `python3-pyatspi` deb (fetched with `apt-get download`, no sudo) into `.venv/lib/python3.12/site-packages/`; alternative is `sudo apt install python3-pyatspi` (noted in STATUS Needs Franco).
- 2026-12-18 07:46 — Did not edit hub-owned `tests/test_windows*.py` that fail collection on Linux; reported in REQUESTS.md #1 and run pytest with `--ignore` for them.
- 2026-12-18 07:48 — Linux allow-list is gedit (text editor) and gnome-calculator only; firefox/chrome/files/terminal/nautilus refused (S01).
- 2026-12-18 07:50 — Dialog guard fails closed on a file chooser whose file-name field is not visible; only Cancel/No and navigation keys are allowed there (gedit's Open dialog).
- 2026-12-18 07:52 — Calculator observe text includes `Display is <value>` (same wording as the Windows agent) so the shared suite's expect_display check works on Linux; display Textbox label uses `[value]` instead of `= value` so `ref="="` finds the equals button.
- 2026-12-18 07:54 — Added X11 synthetic-key entry for calculator expressions (`type #N "17+25="`), digits and operators only, focus re-checked; text fields still use AT-SPI EditableText directly.
- 2026-12-18 07:55 — Added `scripts/linux/run_linux_tasks.py` because `suite._machine_tasks` cannot import `tasks_linux` on Python 3.12 (REQUESTS.md #2); it calls the same `run_task_live`.
- 2026-12-18 07:58 — Ran live `auto` tuning suite with `--no-write` so hub-owned `docs/RESULTS.md` is not touched; numbers copied to spark RESULTS.md.
- 2026-12-18 08:10 — `.env` has FLEET_TOKEN empty; fleet_of_one.py generates a random token in memory for its local dispatcher/runners instead of writing secrets to files; real-fleet join steps left under Needs Franco.
- 2026-12-18 08:12 — Local fleet uses ports 18765/18770 because 8765 is already bound on this Spark by a process this session did not start (left alone).
- 2026-12-18 08:20 — Dota review prompt now requires lowercase ordinary words so the strict fact validator only sees proper nouns that must come from the facts; validator itself unchanged.
- 2026-12-18 08:25 — Coach page is one local process hosting GSI receiver, strategist bridge and page; bridge URL in Franco's Lua stub copy should be 8780 (SETUP_DOTA.md); tips-to-phone cards requested from hub (REQUESTS #5).
- 2026-12-18 08:15 — S11 desktop measurement written as scripts/linux/first_action_desktop.py (own dispatcher + linux runner) because scripts/first_action.py only drives the browser runner; browser numbers from the hub script with --no-write.
- 2026-12-18 11:13 — Franco's priority change (LIVE_LOOP.md / AGENTS.md / NOTES_FOR_SPARK): Dota bridge first (Nexus auto picks the strategy every few seconds; bots play it through Valve's bot interface in a local lobby Franco starts; simulator first), then live mode on Linux. Strategy interval default in the coach page service set to 5 s (was 10 s); `bridge.Strategist` class default stays 10 s for existing callers/tests.
- 2026-12-18 11:20 — `/intent` is a plain `def` route (FastAPI thread pool) so a ~1 s Nexus call never blocks GSI posts or `/status`; decisions history with per-decision latency is kept in `Strategist` and exposed in `/stats` and the page's `/status` (no new endpoints).
- 2026-12-18 11:25 — Simulator bot loop lives in `scripts/linux/dota_sim_e2e.py` and applies each returned intent deterministically to gold/towers/heroes so the next state depends on the model's choice; the real coach page process is started as a subprocess with random in-memory tokens (never written to files).
