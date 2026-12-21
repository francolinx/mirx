# NOW — mac-b (open-source readiness audit)

Started 22:16 EST, Sunday 20 December 2026. Runs until 23:40 EST.

- 22:16 merged `origin/planner` into `machine/mac-b` (d779ea2) and pushed.
- 22:17 fresh clone into scratch, Mac install per `docs/SETUP_MAC.md`; `first_run.py` PASS lines, NOT READY (no key on this machine).
- 22:20 fresh-clone offline suite (`-m "not windows and not mac and not linux"`): 642 passed, 209 skipped, 42 deselected, 0 failed.
- 22:21 checkpoint pushed (9d882d9): evals fixes + tests/test_evals_audit.py + OPEN_SOURCE_AUDIT.md.
- 22:22 round-1 area reports: 8 of 9 in (evals, config, server+cockpit, top-level src/mirx, dota, agents, tests, docs+README); scripts
  reader still running. Round-2 fixes: evals done, server+cockpit done; config, top-level, dota, agents, tests, docs in progress.
