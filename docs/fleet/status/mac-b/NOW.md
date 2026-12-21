# NOW — mac-b (open-source readiness audit)

Started 22:16 EST, Sunday 20 December 2026. Runs until 23:40 EST.

- 22:16 merged `origin/planner` into `machine/mac-b` (d779ea2) and pushed.
- 22:17 fresh clone into scratch, Mac install per `docs/SETUP_MAC.md`; `first_run.py` PASS lines, NOT READY (no key on this machine).
- 22:20 fresh-clone offline suite (`-m "not windows and not mac and not linux"`): 642 passed, 209 skipped, 42 deselected, 0 failed.
- 22:21 checkpoint pushed (9d882d9): evals fixes + tests/test_evals_audit.py + OPEN_SOURCE_AUDIT.md.
- 22:31 round-2 fixes pushed (30da491): 9 areas fixed; full offline suite 779 passed, 214 skipped, 42 deselected, 0 failed; secret scan 0 hits.
- 22:34 second fresh clone of 30da491: install OK, `first_run.py` NOT READY exits 1 without a key, offline suite 779 passed, 214 skipped, 42 deselected, 0 failed.
- 22:47 round-3 fixes done (fresh adversarial reviewers over the diff + test writer tests/test_audit_round3.py): policy/mic_clock/cost_usd
  validation, dota camera-lock/rescue/player-slot, agents scroll/cmd keys/dialog guard, evals --only empty, live_screen mac fallback,
  blackbox finish lock, make_public_copy account-id gate, README/SETUP_SPARK fixes. Full offline suite running; commit + push next.
