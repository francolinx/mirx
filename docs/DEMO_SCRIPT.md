# Demo script (about 3 minutes, Franco's voice, product voice off)

Shot list for the four-screen demo, adapted to what works tonight. Every claim shown on screen has a measured number in `docs/RESULTS.md`. No synthetic voice; replies are on-screen text. On-screen label during the Dota cameo: **"Local lobby, Valve bot interface"**.

## Before recording

1. `powershell -ExecutionPolicy Bypass -File scripts\demo.ps1` — starts dispatcher, Practice Office, two browser runners and one Windows runner, opens the cockpit. Keep `scripts\stop.ps1` ready.
2. Phone on the same network (or over Tailscale): open the cockpit URL printed by the script.
3. Reset the Practice Office if needed: `POST http://127.0.0.1:8770/api/reset` with header `X-Checker-Token`.
4. Optional for the Dota cameo (Spark or Mac, local lobby only): `python -m fleetdive.dota.bridge` and the GSI receiver; otherwise show `docs/figures/match_review_9149377385.md` for the review.
5. Have `docs/RESULTS.md` open in a second window for the numbers.

## Shots

| # | Time | On screen | Say / show |
| --- | --- | --- | --- |
| 1 | 0:00–0:20 | Franco's own usage screen (about 2 hours of Skydive used about 70% of the weekly allowance) then the cockpit on the phone | The problem: hour caps, one Mac, nothing else. Fleetdive: one phone, several machines, Nexus Auto doing the deciding, every step's served model and cost on screen. |
| 2 | 0:20–0:50 | Cockpit (see `docs/figures/cockpit_parallel_390.png` for the three-busy state): send "In the Sheet, enter 11 in cell A1." to `laptop-a`, "In the Sheet, enter 22 in cell B2." to `laptop-b`, and a Notepad save ("Open Notepad, type the text Fleetdive demo note, and save the file as C:\\...\\runs\\demo_note.txt.") to `laptop-win` one after another without waiting. (Calculator now works reliably too: "Open Calculator and compute 17 + 25." types the expression in one step. You can also say the task with the mic button.) All three machines show BUSY; the meter counts tokens and served models. | Each model step shows its served model (`deepseek-v4p1-flash-1214-ultrafast` or whatever the ledger shows) and tokens. The dollar tile shows list price x measured tokens (config/prices.toml, from fireworks.ai/pricing). |
| 3 | 0:50–1:15 | Send "In Mail, write an email to ops@vendor.test about the delivery and press Send." The **Waiting for you** card appears with the command; tap Approve. Then send "Open 1Password." The step feed shows the gate block in red (instant command, no model call). | `send` and `delete` wait for approval on the phone. Never-do rules are code: the forbidden app is blocked before anything runs, and the block is logged. (A pay task is also blocked by the `pay` verb rule when the planner emits `pay #N`, but the planner sometimes substitutes another action, so the forbidden-app example is the reliable one to record.) |
| 4 | 1:15–1:40 | Run the same Sheet task again (second pass): the steps show **replay**, zero tokens, ~1 s. Cut to the cost table in `docs/RESULTS.md`: 3636 -> 647 tokens/task, 52/53 planner-only and 53/53 with replay, Fleetdive list-price cost $0.000542 -> $0.000125 per successful task. | A solved task reruns with no model call, re-validated against the live screen. State success rate beside every saving. Say it is list price x measured tokens; the Skydive figure is a time-based price-equivalent, not our cost. |
| 5 | 1:40–2:00 | Meeting moment: run `scripts\meeting_live.py` output or replay it; show four drafts appearing in the cockpit's approval queue from the fictional Northwind transcript. | Explicit spoken commitments become draft tasks for approval within seconds — never auto-run. |
| 6 | 2:00–2:25 | Dota cameo: local lobby bot match with the strategist bridge calling Nexus Auto every 10 s (intent text on screen) and a coach tip appearing; then the match review page `docs/figures/match_review_9149377385.md` with three mistakes and timestamps, each citing its data field. | "Local lobby, Valve bot interface." The model never invents facts: a validator rejects any hero, item or number not in the game data. |
| 7 | 2:25–2:45 | `docs/RESULTS.md` summary table and the cockpit again; mention the parallel fleet measurements (long multi-app tasks, latest 42.5 s in parallel vs 103.4 s in sequence with 3/3 verified each; earlier runs varied, all in RESULTS) and the held-out 10/10. | Tuning 53/53 and held-out 10/10 (Practice Office), replay 53/53 at 647 tokens/task, $0.000125 per successful task at list price. |
| 8 | 2:45–3:00 | One line over the cockpit | Limits: tested on Practice Office and Notepad/Calculator/Paint, not real apps yet; Mac/Linux adapters are code-only tonight; image turns worked 5/5 on Nexus Auto. |

## What is real tonight vs what Franco adds

- Real tonight on this laptop: cockpit, dispatcher, browser runners, Windows runner, approvals, never-do blocks, replay, cost table, meeting trigger, Dota coach/bridge/review on simulated or saved data.
- Franco adds: Mac and Spark agents on the real accounts, Tailscale between phone and machines, the real game in a local lobby, the mirrored iPhone, Nexus Analytics/Savings screenshots, his own voice recording.
