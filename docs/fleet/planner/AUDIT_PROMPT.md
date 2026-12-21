# Open-source readiness audit (written 10:14 PM, Sunday 20 December; runs until 11:40 PM)

Franco's orders tonight (9:51 PM and 10:11 PM): what we publish must be the best open-source Skydive, and a stranger
who brings only a Fireworks key must be able to use it. This audit is that cross-check, on your system. It is for every
Claude Code session of the fleet EXCEPT the first Mac session (it keeps playing Subway Surfers).

Work in parallel: one subagent per area below (at least six at a time), because the areas do not depend on each other and
the time is short. When an area is finished, its subagent takes the next round (points 5 and 6).

1. `git fetch origin` and merge `origin/planner` into your own branch (it contains `main`). Read `docs/ECHO_REVIEW.md`,
   `scripts/first_run.py` and the README section "Three commands" first.
2. **Fresh clone.** Clone your own branch into a new scratch folder outside your working clone. Follow the README for
   this system exactly, then run `python scripts/first_run.py --check`. Write down every step that fails or that a
   stranger could not follow. On a machine whose screen is in use (the Spark's first terminal, both second terminals)
   run the tests with the desktop ones left out (`-m "not windows and not mac and not linux"`).
3. **Areas, one subagent each:** `src/mirx` (the files at the top level); `src/mirx/agents`; `src/mirx/dota`;
   `src/mirx/server` and `src/mirx/cockpit`; `src/mirx/evals`; `scripts`; `tests`; `docs` and the README; `config`.
   Each reads EVERY file in its area and reports with file and line:
   - anything that only works on Franco's machines (names, paths, hosts, accounts, ports, folder layouts);
   - an error a stranger would hit, and whether its message says what to do next;
   - a document or docstring that does not match the code;
   - a public entry point (script, `python -m`, command verb, environment switch) with no test;
   - a number in a document with no source.
4. **Fix what is small and certain**, each fix with a test, on your own branch; run the tests you touched; push every
   10 minutes. Everything else goes into `docs/fleet/status/<your machine>/OPEN_SOURCE_AUDIT.md`, most serious first,
   one line each: file and line, what is wrong, the fix you propose.
5. **Second round** (fresh subagents): try to break the first round's fixes, and re-read each area for what the first
   reader missed. **Third round:** write the missing tests the first round listed.
6. Every 10 minutes one line in your NOW.md: areas done, findings, fixes pushed.

Rules, as before: no key or token in any file, commit or output; nothing outside your clone and the scratch folder;
second terminals never touch the display, the mouse or the keyboard; the Spark's first terminal does not use the
screen; do not stop any running program; push only your own branch; never force-push; `main` is the hub's.
The hub merges your fixes only when Franco says "final" there.
