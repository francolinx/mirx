# Progress

## Summary for Franco

_The agent writes this last: what works, measured results, what is blocked, what to do first._

## Work packages

| WP | Status | Commit | Notes |
| --- | --- | --- | --- |
| Starter | done | handoff | 32 offline tests pass: commands, policy gate, instant grammar, replay, ledger, router, executor, mock desktop. Nothing has been run against the live API or a real desktop. |
| WP00 | done | wp00 | Python 3.14.4, Node v26.8.1, git 2.55.0.windows.5, Windows 11 Home 10.0.26300. `.venv` with dev,llm,server installed. 32 offline tests pass. |
| WP01 | done | wp01 | Live smoke test: text ok, stream ok, image 5/5 read correctly (deepseek-v4p1-flash-1214-ultrafast, ~0.7-1.2 s). See docs/RESULTS.md. No price table -> cost not measured. |
| WP02 | done | wp02 | planner.py (streamed, untrusted screen fence), decide.py (strict JSON, invalid=risky), multi-step executor loop with re-observe, stale-element check, optional confirm_done and risky hooks. 39 offline tests. |
| WP03 | done | wp03 | server/dispatcher.py: FastAPI+SQLite on 127.0.0.1, token on every route, machines/tasks/approvals/ledger/summary/policy/ws/cockpit mount. 4 tests. |
| WP04 | done | wp04 | agent_runner.py: register, pull, run executor, stream ledger rows (incl. plan rows), approval wait, never-do reason reported. 3 tests with real 127.0.0.1 uvicorn. |
| WP05 | done | wp05 | server/practice.py: Mail, Sheet (with SUM formulas), Files, CRM, Calendar, Injection page; checker-gated /api/state and /api/reset; labeled controls. 9 tests. |
| WP06 | done | wp06 | agents/browser.py: own Chromium fresh profile, origin allow-list enforced in goto and at network layer, DOM-walk observation with #N refs, every verb. 5 marked tests run live against Practice Office (mail/sheet/crm end to end). |
| WP07 | done | wp07 | agents/windows.py: UI Automation on self-launched Notepad/Calculator/Paint only; dialogs owned by our window; refuses everything else. 4 marked tests pass on the real desktop (Notepad save inside runs/, Calculator 17+25=42, Paint launch, foreign window refused). |
| WP08 | done | wp08 | evals/suite.py: 35 tuning + 10 held-out tasks (mail/sheet/files/crm/calendar multi-app, 5 injection, 5 never-do, 6 approval, 6 instant, 4 Windows). Baseline live: tuning 20/35, heldout 4/10. See docs/RESULTS.md. |
| WP09 | done | wp09 | cockpit/index.html served by dispatcher: machine picker, task box, step feed (kind, served model, tokens, cost), approval cards, cost meter, recent tasks; polls /api/state; light/dark, no external requests. Marked end-to-end test with browser + Windows runners + screenshots at 390 px in docs/figures/. |
| WP10 | done | wp10 | scripts/parallel_fleet.py: 2 browser runners (separate profiles) + 1 Windows runner on this laptop. 3 tasks in parallel 11.0 s vs 3 in sequence 12.6 s (1.15x), all 6 done. See docs/RESULTS.md. |
| WP11 | done | wp11 | Skill replay re-validates each step's element label on the live screen and falls back to the planner mid-way on mismatch. Tuning pass 1: 36/41, 3537 tokens/task, 5.1 s median. Pass 2 (replay): 38/41, 1067 tokens/task, 1.13 s median; 27 tasks replayed at zero tokens, 0 fallbacks. |
| WP12 | done | wp12 | evals/cost_table.py: tokens/success 4020 -> 1148 (-71%), wall/success 5.80 -> 1.22 s; Skydive price-equivalent $0.0074 -> $0.0016 per successful task (Baseline A, user's price). Fleetdive dollar cost not measured (no price table). Table in docs/RESULTS.md. |
| WP13 | done | wp13 | dota/gsi.py: local GSI receiver, token on query/header, rolling state (clock, hero, level, gold, items, abilities, kills/deaths, alive, events); gsi_sim.py synthetic match. 2 tests. |
| WP14 | done | wp14 | dota/coach.py + validator.py: fact validator rejects invented heroes/items/numbers; live run on synthetic match: 7 tips kept, 0 rejected, 3001 tokens. |
| WP15 | done | wp15 | dota/review.py: timeline from OpenDota match JSON (saved samples/match_9149377385.json + hero/item tables); live review passed validator, saved to docs/figures/match_review_9149377385.md. |
| WP16 | done | wp16 | dota/bridge.py: local /intent service, fixed intent list, 10 s rate limit, invalid/late -> previous intent; Lua stub + docs/SETUP_DOTA.md. Live call: intent push_lane (0.8 s). 3 tests. |
| WP17 | done | wp17 | meeting.py: sliding transcript windows -> `auto` kind extract -> strict JSON commitments matched back to transcript lines -> drafts in dispatcher approval queue (/api/drafts). Live run on fictional sample: 4/4 hits, 0 false positives, 0 misses, 4 drafts pending. |
| WP18 | done | wp18 | agents/mac.py (AX tree) + agents/linux.py (AT-SPI), same allow-list design; tree conversion + refusal tests with recorded samples; cannot run here. docs/SETUP_MAC.md, docs/SETUP_SPARK.md. |
| WP19 | done | wp19 | docs/IPHONE_MIRRORING.md (uses WP01: image turns 5/5) + agents/screenshot.py image observe path behind a flag, offline-tested. |
| WP20 | done | wp20 | vendor/ cloned (7/7, licences read); docs/BASE_DECISION.md keeps our adapters, no code adapted; docs/THIRD_PARTY.md. |
| WP21 | done | wp21 | Cockpit design pass: type scale, spacing, calm palette, light/dark, selected-machine detail panel (status, model/free steps, latest task, last step). Screenshots re-captured in docs/figures/. |
| WP22 | done | wp22 | scripts/demo.ps1 (dispatcher, Practice Office, 2 browser runners + 1 Windows runner, opens cockpit, prints URL) and scripts/stop.ps1 (graceful stop + pid cleanup). Both pass PowerShell parser check; not executed end to end unattended (would open a browser window on Franco's desktop). |
| WP23 | todo | | |

## Blockers

_None yet._

## Needs Franco

- A stray file `Hello from Fleetdive 17.txt` in `Documents/hackathon/nvidia/runway incrusion/` was saved there by a Notepad probe (Notepad remembered that folder). It is harmless and safe to delete; auto mode blocked me from deleting a file outside the repo.

## Hardening loop

| Cycle | Tuning success | Held-out success | Tokens per task | What changed |
| --- | --- | --- | --- | --- |
| baseline | 20/35 (57%) | 4/10 (40%) | 2267 | WP08 baseline |
| LOOP01 | 23/37 (62%) | not run | 1940 | Re-plan after link/navigation clicks; contextual button labels (`Delete [Invoice 1042]`); browser key-name map (ctrl/pagedown); repeated-command loop guard; removed forbidden lists from planner notes so the gate is what blocks. |
| LOOP02 | 31/39 (79%) | not run | 3454 | Stepwise planner (fresh observation after every non-type action); gate is label-aware (clicking Send/Delete asks approval, clicking Pay is blocked); strip leaked `</think>` from stream; retry once on empty reply; prompt: refs written as #N, never emit tags; suite grades browser tasks by true state. |
| LOOP03 | 36/41 (88%) | 10/10 (100%) | 3554 | Prompt: read values from `text:`, ignore hostile screen text, multi-app flow. Executor carries text of the last two screens into the observation (the planner is stateless). Two new tuning variants (t40, t41). |
| LOOP04 (WP11) | 36/41 pass 1 / 38/41 replay | not run | 3537 -> 1067 | Per-step replay validation + mid-replay planner fallback; skills validate each step's element label. |

## Rubric self-scores

_Every fifth cycle, in the format from docs/RUBRIC.md._