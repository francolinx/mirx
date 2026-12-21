# Submission text (for the entry form)

Project: **Mirx** (working name; called Fleetdive until 18 December 2026). The public repository is a clean one-commit copy of the private working repository; its address goes in the form.

## Short version for the form (draft of Sunday 6:14 PM; Franco rewrites it in his own words)

Mirx is a control tower for several computers at once, by phone and by voice. A small agent on each machine (a Windows laptop, a Mac with a mirrored iPhone, Linux on a DGX Spark) reads the screen, plans one step at a time and acts behind a policy gate. Every model decision goes through Fireworks Nexus Auto, and the served model, tokens and cost are logged per step.

What it does tonight, measured (sources in the README table):
- Office tasks on the laptop through `auto`: 65 to 69 of 69 tuning tasks a pass over 22 live passes (1,481 of 1,518 task runs), held-out 12 of 12 in 20 of the 22, first action in about 0.9 s.
- A voice strip on the desktop: mute and unmute registered 200 of 200 times; "a monkey" drawn in Paint in about 11 s from one streamed plan.
- A review of my own Dota replays on the Spark: it finds my deaths in the replay from my hero's portrait going grey, cuts a clip of each, and puts a card in front of it saying what happened and what would have kept me alive. 9 deaths, each checked on a proof sheet; a second cut shows the reasoning under every clip (11 min 39 s). The words on the cards were written by the planner chat from frames of the replays, not by Nexus (see the AI disclosure).
- Subway Surfers on my phone through iPhone Mirroring, by keys: best run 2,037 points (31.6 s alive); the longest run lasted 37 s; a usual run lasts 8 to 25 s. Not solved.
- Built by three coding agents on three machines, coordinated by notes in Git.

Not proven: one phone driving the three physical machines at once. It was not tested tonight (the laptop's Tailscale was off), so the entry does not claim it.

## One-line pitch

One phone, several computers, each doing desktop work at once — every model decision made by Fireworks Nexus Auto (`auto`), with a ledger showing which model served each step and what it cost.

## The problem

OpenAI Skydive is macOS-only, has weekly hour caps, and runs one session at a time. About two hours of it used about 70% of Franco's weekly allowance. People with several computers — and a phone in their hand — want to hand tedious desktop work to whichever machine is free, without paying frontier-video prices for clicking buttons.

## The build

Mirx is an open, multi-machine desktop agent. A phone cockpit picks a machine (or sends one instruction to several machines at once) and sends a task; a small runner on each machine reads the screen as text — or as changed pictures when a screen has no text — plans one command per line through **Fireworks Nexus Auto (`auto`)**, and acts. Around that:

- **One router, one ledger.** Every model call goes through `mirx.router.Router` with model id `auto`; the served model, tokens, cached tokens and latency are logged per step and shown on the phone, with a fleet timeline and fleet total across all machines.
- **Never-do rules as code.** `policy.py` evaluates every command before it runs; `send`/`delete` wait for approval on the phone; clicking a Send/Delete control is gated like the verb; `pay` and forbidden apps/domains/secret-shaped text are blocked. Prompt injection from screen text is tested.
- **Zero-cost replay.** A solved task is saved as a skill, re-validated element by element on the live screen, and reruns with no model call; a mismatch falls back to the planner.
- **Time to first action, measured.** Five timestamps per task in the ledger; warm connection, observing while idle, and a short first planner call cut the median from 1497 ms to 1035 ms on Practice Office tasks with live `auto`.
- **Picture mode for screens with no text.** A canvas-drawn Practice Phone (no readable DOM text), a change gate on a small greyscale grid, a quiet-period settle, newest-frame-only, and one image model call per changed frame — measured beside text mode on the same eight tasks.
- **Live mode, on by default during tasks.** While a task runs, changed screen frames stream to Nexus continuously (newest frame only, unchanged frames dropped), with the live cost per minute on the phone; text is used where the screen has text, frames where it does not.
- **Voice by rule.** Speech streams while Franco is still talking; an optional live-voice switch (off by default) only lets four early-safe instant phrases run from an interim transcript, a correction word discards what came before it, and "Click A. No, wait, click B." produces exactly one click, on B. A local speech-to-text helper is allowed for transcription only; every decision goes through Nexus `auto`.
- **Real-app mode is the product:** Franco's real apps, by voice, from the phone; the runner's `--real` switch needs him at the keyboard to type `I AM AT THE KEYBOARD`, approvals are always asked, replay is off for send/delete/pay, and the never-do list is printed first.
- **A sandbox for unattended testing.** Practice Office local web apps (Mail, Sheet, Files, CRM, Calendar, Tasks, Injection) plus Notepad, Calculator and Paint windows the agent launches itself and identifies by executable; an allow-list refuses everything else; file dialogs may only save inside the repo's `runs/` folder. A machine contract and eight-scenario conformance suite let three coding agents on three machines build at once; the Linux agent on the DGX Spark passes conformance 8/8.
- **Dota 2, local lobbies only.** A GSI receiver, a live coach whose tips are validated against the game data, a match review from OpenDota data with every claim citing its field, and a strategist bridge a bot script calls at most once every 10 seconds.
- **Meeting trigger.** Explicit spoken commitments in a transcript window become drafts in the approval queue.

## The live example

Start the fleet with `scripts\demo.ps1` (or `-NoBrowser -Port 8870`), open the cockpit on the phone: pick a machine and send "In the Sheet, enter 42 in cell C3." — watch the served model and tokens per step. Send an email task — the approval card names the target ("Button: Send [Compose]"); approve it. Send "Open 1Password." — the gate blocks it with zero model calls and logs the rule. Run the Sheet task again — it replays at zero tokens. Tick "All machines" to send one instruction to every online machine at once. Speak a task with the mic button (and, if you like, switch on Live voice).

## Measured (details, commands, dates and machines in `docs/RESULTS.md`)

- Tuning suite, live `auto`: 69 tasks (53 text + 6 picture + 10 phone chores): eight runs on 19 Dec after the chores were added: **69/69 at 05:34** (7,201 tokens/task, median 4.31 s) and **69/69 at 06:18** (7,818 tokens/task, median 4.31 s), 68/69 at 06:33, 06:49 and 07:42 (p6 picture delete), 67/69 at 06:03 (t06, t53), 66/69 at 05:49 and 05:11; before the chores (59 tasks) six runs with **59/59 three times** (01:57: 8,405 tokens/task, median 4.58 s, $0.003939 per success; 02:53; 03:04), 58/59 at 01:25, 57/59 twice. Held-out set, never tuned on: **12/12** eight times on 19 Dec (latest 06:38: 8,823 tokens/task, median 5.15 s) and 11/12 twice at 06:06 and 06:21 (p8 delete on the scrolled list; text 10/10 throughout); 10/10 on nineteen consecutive runs before the two picture tasks were added.
- Overnight (19 Dec): **time to first action from the end of speech with eager start median 337 ms** (p90 503) on the 02:14 re-run and 319 ms (p90 527) earlier, 20/20 each, 20/20 prepares used, 0 wasted calls, vs 880 ms without eager start (scripted recognizer with stated partials); kept-default planned task **909 ms median** (p90 1143) vs 1129 ms as before, 20/20 each; **picture steps one call per look 8/8 twice** at 4,101-4,428 tokens/task, median 5.62-5.83 s, $0.001529-$0.001805 list-price per success (before 6-7/8, 11.75-15.10 s, $0.008484-$0.010103); **draw in Paint, fast: 7/9 pictures finished on the 02:26 re-run (8/9 earlier)**, one streamed plan each, 64-194 strokes at 11-16 strokes a second, first stroke 3.4-6.1 s, last stroke 5.7-13.1 s; **story cards: 29/31 finished**, median first mark 3.51 s, median stamp 5.14 s, replay 0 tokens stamping `replay, 36 strokes, 2.2 s`; live screens in the cockpit (720x523 frames end to end), real-microphone clock page, join check on every machine.
- Replay (53 tasks): 3,636 -> 647 tokens per task (-83%), 3.82 s -> 1.16 s median; 52/53 planner-only, 53/53 with replay (LOOP55).
- Mirx's own cost (Fireworks list prices, `config/prices.toml`, every call priced): $0.000542 -> $0.000125 per successful task (LOOP55); held-out $0.001001 per successful task at 10/10 (LOOP45).
- Time to first action from the end of speech (scripted recognizer, Live voice on, cockpit -> dispatcher -> runner, 20 runs, live `auto`): **median 869-973 ms** across samples (latest 10-run: 869 ms median, p90 924; 20-run: 973 ms median, p90 1241), 100% success; shown on screen per task. Planned-task time to first action from the dispatcher accepting the task, 20 runs per condition, live `auto`: as before 1497 ms median (p90 1812) -> kept default 1035 ms median (p90 1675), and 950 ms (p90 1169) after the runner poll was cut to 0.1 s; 20/20 success each; the cache-friendly prompt was measured and dropped because it made tuning worse. Instant commands 171 ms and replay 194 ms median (no model call).
- Picture mode vs text mode on the synthetic Practice Phone (8 tasks): text mode 0/8 (no readable text on the page); picture mode 4/8 on the first measured run, 5/8 after the picture fixes, and **8/8 with one call per picture step** (median 5.62 s, 4,101 tokens/task, $0.001529 list price per success); the two independent locates before a risky click are what makes picture delete the least stable step (p3 failed once in tuning).
- Linux agent on the DGX Spark: conformance 8/8; browser tuning set 47/47; Linux desktop tasks 2/3 tuning, 1/2 held-out before the hub's fixes.
- For comparison only, a time-based Skydive price-equivalent (the user's $4.60/h applied to measured wall time, not Mirx's cost): $0.0050 -> $0.0015 per successful task.
- Image turns on `auto` read correctly 5/5. Meeting trigger on the fictional sample: 4/4 commitments, 0 false positives, 0 misses. Parallel fleet on one laptop: short tasks 11.0 s vs 12.6 s; long multi-app tasks 42.5 s parallel vs 103.4 s sequence with 3/3 verified in both (LOOP43; earlier runs varied).

## My favorite feature about Fireworks Nexus Auto is…

*(draft for Franco to rewrite in his own words)*

…that it is one model id, `auto`, that just works for everything this product does — planning a click, answering a strict-JSON yes/no, reading a screenshot, picking a team intent from a game state, reviewing a match — and it tells you which model actually served each call. That last part turned into the best feature of the product: because every call comes back with its served model and token counts, the phone can show what each step cost, and the ledger becomes evidence instead of a claim. Swapping `auto` in for a pinned frontier model never made me change a prompt; it just quietly picked fast models for the easy steps and vision when an image arrived.

## AI disclosure

Built during the buildathon by AI coding agents (Claude Code, connected to Fireworks Nexus Auto) working from Franco's written operating rules: a hub agent on the laptop built the core product, contract, tests and documents; a spark agent on the DGX Spark built the Linux agent and Dota work; a mac agent works on the Mac Mini from the same contract. Franco wrote the requirements, set the rules, and records the demo in his own voice. No synthetic voice or AI-generated video is produced by the project.

**Added 20 December, for an accurate disclosure:** besides the three coding agents on Nexus, a separate Claude chat session (Anthropic's app, not routed through Nexus) acted as planner. It wrote the notes that directed the agents, checked their results from pictures they committed, and wrote some of the code itself: the on-screen strip and sketch mode on the laptop, the picture-book script, the wider instant commands and early transcription, the first-run and audit scripts, the lane-reading module for Subway Surfers, and the script that finds deaths in a replay recording. It also wrote the words on the nine Dota death cards and under the clips (what happened, the moment it was lost, what would have kept him alive) from frames of the replays; those words did not come from Nexus. Franco set the goals and the rules, played the Dota matches, and recorded the video in his own voice.
