# NOW — mac-b (open-source readiness audit)

Started 22:16 EST, Sunday 20 December 2026. Runs until 23:40 EST.

- 22:16 merged `origin/planner` into `machine/mac-b` (d779ea2) and pushed.
- 22:17 fresh clone into scratch, Mac install per `docs/SETUP_MAC.md`; `first_run.py` PASS lines, NOT READY (no key on this machine).
- 22:20 fresh-clone offline suite (`-m "not windows and not mac and not linux"`): 642 passed, 209 skipped, 42 deselected, 0 failed.
- 22:21 checkpoint pushed (9d882d9): evals fixes + tests/test_evals_audit.py + OPEN_SOURCE_AUDIT.md.
- 22:31 round-2 fixes pushed (30da491): 9 areas fixed; full offline suite 779 passed, 214 skipped, 42 deselected, 0 failed; secret scan 0 hits.
- 22:34 second fresh clone of 30da491: install OK, `first_run.py` NOT READY exits 1 without a key, offline suite 779 passed, 214 skipped, 42 deselected, 0 failed.
- 22:49 round-3 fixes pushed (0113148): 5 fresh adversarial reviewers over the diff + test writer (tests/test_audit_round3.py);
  full offline suite 837 passed, 215 skipped, 42 deselected, 0 failed.
- 22:51 redactions pushed (c0fdb3f): Dota account id removed from docs, renamed review-doc links fixed, dummy test fixture id.
- 22:54 third fresh clone of 0113148: install OK, `first_run.py` NOT READY exits 1 without a key, offline suite 837 passed, 215 skipped,
  42 deselected, 0 failed. README updated to these counts; OPEN_SOURCE_AUDIT.md holds fixed + still-open lists.
- 23:10 round-4 fixes pushed (8cd20b1): 4 fresh reviewers over the round-3 diff found overflow-safe validation, _PLUS_FIXED chord rules,
  iphone system mapping, dead alias, test gaps — all fixed; full offline suite 840 passed, 216 skipped, 42 deselected, 0 failed.
- 23:14 fourth fresh clone of 8cd20b1: install OK, `first_run.py` NOT READY exits 1 without a key, offline suite 840 passed, 216 skipped,
  42 deselected, 0 failed. README updated to 840/216. pyproject license changed from deprecated TOML table to SPDX `license = "MIT"`.
- Areas done: all 9 read in full, fixed, and re-read by fresh adversarial reviewers in two rounds. 7 commits pushed to `machine/mac-b`
  (d779ea2 merge, 9d882d9, 30da491, 0113148, c0fdb3f, 55eb347, 8cd20b1).
