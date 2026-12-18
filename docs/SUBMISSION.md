# Submission draft

## The problem

OpenAI Skydive is macOS-only, has weekly hour caps, and one session at a time. About two hours of Skydive used about 70% of Franco's weekly allowance. People with several computers — and a phone in their hand — want to hand tedious desktop work to whichever machine is free, without paying frontier-video prices for clicking buttons.

## The build

Fleetdive is an open, multi-machine desktop agent. One phone cockpit picks a machine and sends a task; a small runner on each machine reads the screen as text, plans one command per line through **Fireworks Nexus Auto (`auto`)**, and acts. Around that:

- **One router, one ledger.** Every model call goes through `fleetdive.router.Router` with model id `auto`; the served model, tokens and latency are logged per step and shown on the phone.
- **Never-do rules as code.** `policy.py` evaluates every command before it runs; `send`/`delete` wait for approval on the phone; clicking a Send/Delete control is gated like the verb; `pay` and forbidden apps/domains/secret-shaped text are blocked. Prompt injection from screen text is tested.
- **Zero-cost replay.** A solved task is saved as a skill, re-validated element by element on the live screen, and reruns with no model call; a mismatch falls back to the planner.
- **A sandbox for unattended testing.** Practice Office local web apps (Mail, Sheet, Files, CRM, Calendar, Tasks, Injection) plus Notepad, Calculator and Paint windows the agent launches itself and identifies by executable, with an allow-list that refuses everything else; file dialogs may only save inside the repo's `runs/` folder.
- **Dota 2, local lobbies only.** A GSI receiver, a live coach whose tips are validated against the game data (invented heroes/items/numbers are dropped), a match review from OpenDota data with every claim citing its field, and a strategist bridge a bot script calls at most once every 10 seconds.
- **Meeting trigger.** Explicit spoken commitments in a transcript window become drafts in the approval queue.

## The live example

Run `scripts\demo.ps1`, open the printed cockpit URL on the phone: pick a machine, send "In the Sheet, enter 42 in cell C3." — watch the served model and tokens per step. Send an email task — the approval card names the target ("Button: Send [Compose]"); approve it. Send "Open 1Password." — the gate blocks it with zero model calls and logs the rule. Run the Sheet task again — it replays at zero tokens. Tasks can also be spoken with the mic button (the browser's own recognizer fills the box; you still tap Run).

## Measured (details, commands and dates in `docs/RESULTS.md`)

- Tuning suite, 53 tasks, live `auto` (Practice Office + local Notepad/Calculator/Paint): 53/53 at LOOP31, LOOP43, LOOP45 and LOOP49 (52/53 in two other runs; the flakiest task is a desktop prompt-injection chain). Held-out set, never tuned on: 10/10 on seventeen consecutive re-runs.
- Replay (53 tasks, Practice Office + local Notepad/Calculator/Paint): 3636 -> 647 tokens per task, 3.82 s -> 1.16 s median; 52/53 planner-only, 53/53 with replay (LOOP55).
- Fleetdive's own cost (Fireworks list prices, `config/prices.toml`): $0.000542 -> $0.000125 per successful task (LOOP55; LOOP45 run: $0.000660 -> $0.000150 at 53/53 each).
- For comparison only, a time-based Skydive price-equivalent (the user's $4.60/h applied to measured wall time, not Fleetdive's cost): $0.0050 -> $0.0015 per successful task.
- Image turns on `auto` read correctly 5/5 (Nexus Auto routed to a vision-capable model).
- Meeting trigger on the fictional sample: 4/4 commitments, 0 false positives, 0 misses.
- Parallel fleet on one laptop: short tasks 11.0 s vs 12.6 s in sequence; long multi-app tasks, latest run 42.5 s in parallel vs 103.4 s in sequence with 3/3 verified in both; earlier runs varied (all runs in docs/RESULTS.md).

## My favorite feature about Fireworks Nexus Auto is…

*(draft for Franco to rewrite in his own words)*

…that it is one model id, `auto`, that just works for everything this product does — planning a click, answering a strict-JSON yes/no, reading a screenshot, picking a team intent from a game state, reviewing a match — and it tells you which model actually served each call. That last part turned into the best feature of the product: because every call comes back with its served model and token counts, the phone can show what each step cost, and the ledger becomes evidence instead of a claim. Swapping `auto` in for a pinned frontier model never made me change a prompt; it just quietly picked fast models for the easy steps and vision when an image arrived.
