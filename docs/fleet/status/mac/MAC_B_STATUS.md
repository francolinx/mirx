# Mac B session status

- machine: second Mac session, working clone `/Users/x2yx/mirx_b`
- user: `x2yx` (offline work only; no real actuation)
- branch: `machine/mac-b` (push only this branch)
- last_commit: `7c0d118` (pushed 2026-12-20 18:18 EST)
- stop_time: 2026-12-20 23:30 EST
- nexus: Claude Code connected through Fireworks, main model `auto`
- source access: read only under `/Users/x2yx/mirx/runs/subway`; no screen capture, keys, clicks, or iPhone Mirroring interaction

## Current work

- `scripts/mac/subway_death_labeler.py` labels each completed run from its last 12 saved frames,
  records the Nexus served model, and rewrites `DEATH_LABELS.md` newest-first.
- Text checkpoints are in ignored `runs/subway_death_labels/`; phone pictures are never committed.
- `docs/MAC_CODE_MAP.md` documents the phone-loop files and commands.
- 2026-12-20 18:19 EST: initial backlog cleared at 277 labeled runs; watching for new completions.

## Verification

- 2026-12-20 17:40 EST: `tests/mac tests/conformance -m 'not mac'` -> 163 passed, 22 deselected.
- 2026-12-20 17:44 EST: `tests/mac/test_subway_death_labeler.py` -> 5 passed.
- 2026-12-20 17:45 EST, after the first 30-run batch: `tests/mac tests/conformance -m 'not mac'`
  -> 165 passed, 22 deselected.
- 2026-12-20 17:49 EST, after the 60-run batch: the same Mac offline command -> 165 passed,
  22 deselected in 66.61 s.
- The two no-URL fleet tests initially failed because a fresh clone had no `.env`; with an empty,
  credential-free, Git-ignored `.env` present, both pass.
- 2026-12-20 17:48 EST: full `-m 'not mac and not browser'` -> **524 passed, 224 skipped,
  52 deselected** in 98.75 s.
- 2026-12-20 17:52 EST: the same full offline command after the 60-run package -> 524 passed,
  224 skipped, 52 deselected in 98.99 s.
- 2026-12-20 17:53 EST, after the 90-run batch: Mac offline -> 165 passed, 22 deselected in 66.50 s.
- 2026-12-20 17:56 EST, before the 120-run package: full offline -> 524 passed, 224 skipped,
  52 deselected in 99.09 s; Mac offline -> 165 passed, 22 deselected in 66.33 s.
- 2026-12-20 18:00 EST, around the 150-run batch: full offline -> 524 passed, 224 skipped,
  52 deselected in 98.74 s; Mac offline -> 165 passed, 22 deselected in 66.50 s.
- 2026-12-20 18:03 EST, around the 180-run batch: full offline -> 524 passed, 224 skipped,
  52 deselected in 98.64 s; Mac offline -> 165 passed, 22 deselected in 66.33 s.
- 2026-12-20 18:07 EST, around the 210-run batch: full offline -> 524 passed, 224 skipped,
  52 deselected in 98.89 s; Mac offline -> 165 passed, 22 deselected in 66.69 s.
- 2026-12-20 18:11 EST, around the 240-run batch: full offline -> 524 passed, 224 skipped,
  52 deselected in 98.55 s; Mac offline -> 165 passed, 22 deselected in 66.65 s.
- 2026-12-20 18:15 EST: fixed queueing to hold at most four jobs so new runs stay newest-first and
  the stop time is honored; fixed `--once` to drain the available snapshot. Six labeler tests pass;
  Mac offline -> 166 passed, 22 deselected in 66.78 s.
- 2026-12-20 18:18 EST, at the 270-run batch: full offline -> 525 passed, 224 skipped, 52 deselected
  in 98.09 s; Mac offline -> 166 passed, 22 deselected in 66.60 s.
- 2026-12-20 18:19–18:45 EST, waiting for the 300-run batch: three Mac soak runs passed 166 each;
  eight full offline runs passed 525 each; the final Mac run passed 166 in 66.91 s and the final full
  run passed 525 in 98.84 s. All runs excluded real Mac and browser actuation.
- The first full `-m 'not mac'` attempt also selected browser tests and failed because Playwright
  Chromium is not installed (520 passed, 23 failed, 7 errors, 226 skipped, 22 deselected). Browser
  actuation is intentionally not installed or run in this session; the offline command excludes both
  `mac` and `browser` markers.

## Resume

```bash
cd /Users/x2yx/mirx_b
.venv/bin/python scripts/mac/subway_death_labeler.py --until 23:30 --workers 4
.venv/bin/python -m pytest -q tests/mac tests/conformance -m 'not mac'
.venv/bin/python -m pytest -q -m 'not mac and not browser'
```

The labeler skips existing checkpoints, waits for new completion markers, prints a heartbeat every
15 minutes, and stops at 23:30. Do not run any real-phone command from this session.
