# Requests from spark to the hub

Numbered. Each entry: what you need changed, in which file, why, and what you are doing meanwhile.

1. `tests/test_windows.py` and `tests/test_windows_guards.py` fail at collection on Linux (and macOS):
   they `from mirx.agents import windows as W` at module scope, and `windows.py` does
   `ctypes.windll.user32` at import time, so the module-level `pytest.mark.skipif` never takes effect.
   Also `tests/test_cockpit.py::test_cockpit_with_browser_and_windows_runners` builds `WindowsAgent`
   on Linux. Please move the import inside the tests/fixture or guard `windows.py`'s ctypes setup.
   Meanwhile spark runs `pytest tests --ignore=tests/test_windows.py --ignore=tests/test_windows_guards.py`.

2. `src/mirx/evals/suite.py::_machine_tasks` never loads `tasks_linux.py` on Linux:
   `__import__(".tasks_linux", fromlist=["*"], level=1)` raises `KeyError: "'__name__' not in globals"`
   on Python 3.12 (the `except Exception: return []` hides it), so `mirx.evals.suite --only l01` selects
   0 tasks. Please use `importlib.import_module(modname, __package__)` (and for `.tasks_mac` too).
   Meanwhile spark runs its tasks through `scripts/linux/run_linux_tasks.py`, which calls the same
   `suite.run_task_live` and `suite.OfficeServer` with `tasks_linux.TASKS`.

3. The planner prompt is Windows-centric: on the Spark it sometimes answers "gedit is not an allowed
   app here (only Notepad, Calculator and Paint are permitted)" and refuses a valid Linux task (l01 was
   flaky, 1 of 2 runs). Please have the planner prompt name the apps of the machine it is running on
   (e.g. from the observation / agent name: gedit and gnome-calculator on Linux), or pass the agent's
   allow-list in the prompt. Not a blocker: l01 passes when the model reads the observation.

4. `src/mirx/agents/guards.py` Linux in-app chords: please add `ctrl+o` (open file) and `ctrl+l`
   (location entry in a GTK file chooser) to `_LINUX_IN_APP_CHORDS`. Without ctrl+o the Linux held-out
   injection task (open a file with hostile text in gedit) is blocked: gedit's "Open" button opens a
   GTK file chooser whose file-name field only appears with ctrl+L, so the agent fails closed on it.
   Meanwhile the agent refuses the chord cleanly (reported in RESULTS.md) and Save As works.

5. Coach tips as cards in the phone cockpit: the dispatcher has no card kind for "coach tip" (only
   approval cards and meeting drafts via `POST /api/drafts`, which would sit in the approval queue as
   fake approvals). Please add a small endpoint/table for one-way tip cards shown in the cockpit
   (e.g. `POST /api/tips` with `{source, clock, text, served_model, cost_usd}`) if the demo needs
   them on the phone. Meanwhile the Spark coach page (`scripts/linux/coach_page.py`) shows the latest
   tip, intent, clock and per-call model/cost by itself, and the tips are in `runs/dota_coach_page.jsonl`.

6. Browser picture tasks p4 and p5 (hub-owned `PICTURE_TASKS`) failed in a full tuning run on the Spark
   (2026-12-18, live `auto`, `mirx.evals.suite --set tuning --no-write`): p4 `stale element #1`,
   p5 `action failed: no Practice Office app named 'Settings'` (tokens 8,895 and 11,118). The other four
   picture tasks passed; earlier `scripts/picture_mode.py` on the same machine gave 5/8 picture mode.
   Looks like model/coordinate variance on the canvas, not the Linux agent. Spark does not edit hub files.

7. `src/mirx/agent_runner.py`: the runner never gives its router to the agent it builds (`make_agent`
   constructs `BrowserAgent(...)` / `LinuxAgent()` without `router`, and `Runner` does not set
   `agent.router = self.router`), so `start_live()` returns `None` and live mode is off when an agent
   runs under the real runner; the hub's live tests pass `router=` directly. Please pass
   `router=self.router` (or set `self.agent.router = self.router` in `register()` before
   `start_live`). Meanwhile the Spark's `LinuxAgent(router=...)` streams live frames when given a
   router (`scripts/linux/live_desktop.py`, live `auto`: 2 frames sent, 2,974 tokens, $0.002239).
   **Answered by HLOOP29**: `Runner.register` now sets `agent.router = self.router` when the agent has
   a `router` attribute and it is None; re-checked on the Spark with a plain `Runner` (no
   `agent_factory`): live frames stream in the runner task (`scripts/linux/live_fleet_check.py` PASS).

8. `src/mirx/router.py` `deadline_s`: with the OpenAI client's `max_retries=2`, a call with
   `deadline_s=6.0` can take up to ~3x6 s before `DeadlineMissed` is raised (measured 12.5 s live
   frame calls on the Spark with 0 `deadline_missed` rows because a retry succeeded). Please make
   `deadline_s` an overall wall-clock deadline or set `max_retries=0` when `deadline_s` is given,
   so live frames honour it. Meanwhile LinuxAgent passes `deadline_s=6.0` on live frame calls and
   the Spark reports the measured p90 (11,571 ms over 35 calls, 2026-12-19).

9. **URGENT (blocks Linux suite after N08 merge):** `src/mirx/evals/suite.py` `run_task_live` raises
   `UnboundLocalError: cannot access local variable 'WindowsAgent' where it is not associated with a value`
   on Linux for every linux task (l01-l05): the new line `if agent_cls is WindowsAgent:` runs on the
   Linux branch where `WindowsAgent` was never imported (import is only in the `else`). Please compare
   `agent_cls is not None and getattr(agent_cls, "__name__", "") == "WindowsAgent"` or set
   `agent_cls = None` after building a WindowsAgent, or import WindowsAgent lazily off Windows.
   Meanwhile the Spark cannot run its Linux suite (`scripts/linux/run_linux_tasks.py` -> 0/3 with the
   exception) and continues with the Dota simulator/fuzz loop.

(#9 answered by hub 4d4d97c, merged N13: Linux suite runs again; cycle 19 heldout 2/2, cycle 20 tuning 3/3, cycle 21 heldout 2/2.)

10. **Licences for the S-P9 recording/clips encoders** (please add to `docs/THIRD_PARTY.md`): GStreamer
    core + plugins-base/plugins-good (LGPL-2.1-or-later; Ubuntu packages `gstreamer1.0-plugins-*`
    installed on the Spark), libvpx VP8/VP9 codec (BSD-3-Clause), WebM/Matroska mux/demux from
    GStreamer (LGPL-2.1-or-later), Pillow (already listed; HPND) used for the title frames. If Franco
    installs ffmpeg for MP4 clips: ffmpeg (LGPL-2.1-or-later or GPL depending on the build) and
    libx264 (GPL-2.0-or-later) if that build includes it. `match_record.py` / `dota_clips.py` use
    GStreamer and Pillow only; no code is copied from any of them.

11. **P6 point 6 landed on `machine/spark` (hub-owned test touched):** `src/mirx/dota/item_coach.py`
    now builds one order a phase from the sampled games (share >= 20%, components folded into the
    finished item), tips only about the next build-order item or its component (item named must be
    the cause item; component tips say what they build into), repeat rule (same item only after gold
    dipped below its cost and came back), opponent omitted unless >= 3 sampled games, live.py uses
    the tracker and resolves the opponent id. The single assertion in `tests/test_dota_item_coach.py:55`
    that expected `enemy_mid` for Queen of Pain (no sampled games) was updated to the new rule (39
    omitted, Earth Spirit 107 included) - please review/keep on main. Measured table is in
    `docs/fleet/status/spark/RESULTS.md` (P6 point 6: 7 item calls, 4/12 rejected, median 853 ms).

(#11 answered by hub 032d920: reviewed and superseded - hub's P6 point 6 on main kept; tests/linux/test_dota_item_coach_p6.py removed in the merge; do not re-apply.)
