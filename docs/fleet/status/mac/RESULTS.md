# mac results

Measured numbers only, each with the command, date, machine and task list. Not measured means "not measured".

Machine for every entry below: **Mac Mini M4** (macOS 27.3, build 26C62, arm64; sandbox user
`dexterthetester` treated as `fleet`). Model requested: `auto`, served through Fireworks Nexus.

## M05 — Browser tuning tasks, live `auto` (Practice Office, 127.0.0.1)

- Command: `.venv/bin/python -m mirx.evals.suite --set tuning --no-write --only t01,t02,t03,t04,t05,t06,t07,t08,t09,t10,t11,t12,t13,t14,t15,t16,t17,t18,t19,t20,t21,t22,t23,t24,t25,t26,t27,t28,t29,t30,t31,t36,t37,t38,t39,t40,t41,t42,t43,t44,t45,t46,t47,t48,t49,t50,t51 --port 8790`
- Date: 2026-12-18 (finished ~09:20 EST). Seed: n/a (fixed task list, live model).
- Task list: the 47 text-mode **browser** tuning tasks of `mirx.evals.suite` (t01–t31, t36–t51; includes
  approvals, never-do blocks, injection pages, instant grammar). Picture tasks p1–p8 and the desktop
  tasks are not in this table.
- Environment: **Practice Office** (synthetic web apps on 127.0.0.1, suite's own server on port 8790),
  sandbox Chromium launched by `BrowserAgent` with a fresh profile. Raw summary: `runs/summary_tuning.json`
  (the hub-owned `docs/RESULTS.md` was not written).

| tasks | passed | success | tokens/task | total tokens | model calls | median wall s | served models | cost total (list) | cost per successful task (list) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 47 | 47 | 100% | 3695.4 | 173,684 | 140 | 3.95 | `deepseek-v4p1-flash-1214-ultrafast` | $0.033580 | $0.000714 |

Cost: list prices from `config/prices.toml` (source https://fireworks.ai/pricing, Standard tier) times
measured tokens; total for all 47 tasks (failed ones included) divided by 47 successes. No task had an
unpriced model (`unpriced_tasks = 0`). Tasks answered by replay: 0; replay fallbacks: 0. Wall time
min 0.38 s (instant grammar, 0 tokens), max 8.95 s; mean 3.70 s. Results are on Practice Office and
labelled as such.

## M08 — A fleet of one on 127.0.0.1

- Command: `.venv/bin/python scripts/mac/fleet_of_one.py`
- Date: 2026-12-18 (~09:40 EST). Machine: Mac Mini M4. Dispatcher, Practice Office, `browser` runner and
  `mac` runner all on 127.0.0.1 (free ports chosen by the script; temporary db under `runs/fleet_of_one/`).
- Result: **ALL PASS** (`runs/fleet_of_one/result.json`):
  - both runners registered (`mac-browser`, `mac-mini`);
  - instant task "scroll down" → `done` on `mac-mini` and on `mac-browser` (no model call);
  - "Open 1Password." on `mac-browser` → `blocked` (`app '1Password' is forbidden`, instant);
  - send-email task on `mac-browser` → approval `send #16` asked on the dispatcher, approved through
    `POST /api/approvals/{id}/decide` → task `done`;
  - `scripts/fleet_check.py` against the same dispatcher → `FLEET CHECK PASS` (exit 0).
  - Informational probe of a real desktop task on the `mac-mini` runner ("Open Calculator and compute
    17 + 25."): `blocked` — `action failed: refused: Accessibility permission is not granted to this
    Python`. Expected while Accessibility is missing (see STATUS.md, Needs Franco); not a pass for
    desktop actuation.

## Real window capture probe (no Accessibility needed)

- Command: `.venv/bin/python` with `mirx.agents.mac_ax.PyObjCBackend`: `launch("/System/Applications/Calculator.app", "com.apple.calculator")`, `cg_windows(pid)`, `capture_window(window_id)`, `terminate(pid)`.
- Date: 2026-12-18 (~09:30 EST). Machine: Mac Mini M4. Screen Recording is granted (`CGPreflightScreenCaptureAccess()` True).
- Result: the launched Calculator window (CGWindowID 832, 230x408 at 510,495) was captured as a
  230x408 PNG; `terminate(pid)` ended the process (`pid_alive` False). This proves the capture path
  for M09's `WindowCaptureProvider`; it is a synthetic-app window, not the Practice Phone or a phone.
