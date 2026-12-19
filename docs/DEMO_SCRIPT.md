# Demo script (Franco's voice, product voice off)

Two versions: **A. the fleet** (phone, laptop, Mac, Spark, desktop — the full shot, as the machines are ready)
and **B. the one-laptop fallback** (only this laptop; always works). Every claim shown on screen has a
measured number in `docs/RESULTS.md`.

**Franco's priorities (18 Dec, morning):** speed and the demo first — **first action under 1 second from the end of
speech, shown on screen** (median 869-973 ms across samples — latest 10-run: 869 ms, p90 924; earlier 20-run: 973 ms, p90 1241 — 100% success with a scripted recognizer; the cockpit prints the measured first-action time on each task); **live mode** on by default during tasks (changed frames stream to Nexus, newest frame
only, with the **Live $/min** tile in the cost meter); **voice** acts on the first safe command while Franco is still
talking and keeps the correction rule; **real-app mode is the product** — his real apps, by voice, from the phone, with
him present and the typed confirmation `I AM AT THE KEYBOARD`; the Spark's Dota bridge makes Nexus pick the strategy
and the bots play through Valve's bot interface in a local lobby Franco starts. No synthetic voice; replies are on-screen text. On-screen label
during the Dota cameo: **"Local lobby, Valve bot interface"**. Rehearse with `scripts\fleet_demo_check.py`
and `scripts\fleet_check.py` before recording; reset the Practice Office if needed with
`POST http://127.0.0.1:8770/api/reset` and header `X-Checker-Token`.

---

## Tonight's running order (Franco's 3 AM orders, P4; still yours to edit)

| # | Shot | What is on screen | Honest label |
| --- | --- | --- | --- |
| 1 | **Paint time-lapse, silent** | `docs/figures/intro/<picture>.webp`: Mirx painting the picture chosen from the gallery, in Paint, silent. The film is a **time-lapse at 8x and says so on every frame** (with the real drawing time, strokes and served model); every other shot in the video is real speed | "Time-lapse 8x - drawn by Mirx in N s - N strokes - <model>" is drawn into every frame; the voice-over says it is a time-lapse |
| 2 | **Voice to first action** | Live voice on; say a task; the task row shows **first action ~0.9 s** (voice, end of speech to first action: 337 ms median with eager start, scripted recognizer; planned task 909 ms median from the dispatcher accepting the task) | Scripted recognizer in tests; the real microphone is yours |
| 3 | **Real apps on Windows** | Runner with `--real`, typed `I AM AT THE KEYBOARD`; a task in Word/Excel/Outlook with the REAL APPS badge; approvals always asked | Runs only with you at the keyboard |
| 4 | **Phone chores** | Practice Phone: three chores you pick (the `phone-chore` tasks, picture lane) | The Practice Phone is a synthetic canvas screen, not a real phone |
| 5 | **Dota: Morphling mid, the first 15 minutes** | Local lobby, Valve bot interface, Local Dev Script on both teams; coach tips with the fact validator and the watcher (`docs/DOTA_DEMO_PLAN.md`) | "Local lobby, Valve bot interface"; local/private lobbies only, started by you |
| 6 | **Death review and the reel** | The death card and `/deaths`; clips come from our own recording until you decide about replay key-sending | Simulated/saved data where marked in RESULTS |
| 7 | **What it cost, and that Nexus chose every model** | The cost meter and `docs/RESULTS.md`: tokens, list price from `config/prices.toml`, served model on every step | List price x measured tokens; one model id `auto` chose every served model |

`config/story_cards.toml` follows this order (DRAFT). The longer shot lists below (A. the fleet, B. the one-laptop fallback) remain as the detailed scripts for shots 2, 3 and 7.

---

## A. The fleet version (about 3 minutes)

### Before recording

1. Laptop: `powershell -ExecutionPolicy Bypass -File scripts\demo.ps1 -NoBrowser` (port 8765). Then share it privately:
   `tailscale serve --bg 8765` and note the `https://...ts.net` address (`FLEET_URL`). **Never `tailscale funnel`.**
2. Each other machine: `FLEET_URL=https://... FLEET_TOKEN=<from laptop .env>` in its `.env`, then
   `.venv/bin/python -m mirx.agent_runner --agent mac --name mac-mini --url "$FLEET_URL"` (Mac) and
   `--agent linux --name spark` (Spark). Desktop PC: a browser runner `--agent browser --name desktop --url "$FLEET_URL" --office-url http://127.0.0.1:8770`
   (or a Windows runner if its Practice Office is reachable; see `docs/fleet/START_HERE.md`).
3. Phone: open `FLEET_URL` once and enter the token (it is kept in the browser and removed from the address bar).
4. Rehearsal: `scripts\fleet_demo_check.py --expect laptop-a,laptop-b,laptop-win,mac-mini,spark --url "$FLEET_URL"`
   — every expected machine must be online and finish one task of its own kind (table printed). On the laptop alone,
   `scripts\fleet_rehearsal.py` runs the same check with five local runners (live `auto`) and saves
   `docs/figures/cockpit_fleet_live_390.png`; the cockpit in that figure is what shot 1 should show.
5. Have `docs/RESULTS.md` open in a second window.

### Shots

| # | Time | On screen | Say / show |
| --- | --- | --- | --- |
| 1 | 0:00–0:20 | Franco's usage screen (about 2 hours of Skydive used about 70% of the weekly allowance), then the cockpit on the phone showing five machine cards, the Live $/min tile in the meter and a task row reading **first action 0.9x s** | The problem: hour caps, one Mac, nothing else. Mirx: one phone, several machines, Nexus Auto deciding, every step's served model and cost on screen, and first action in under a second from the end of speech. |
| 2 | 0:20–0:50 | Tick **All machines**, send "In the Sheet, enter 11 in cell A1." — the browser runners and the desktop work at once; then send a Notepad save to `laptop-win` and a gedit note to `spark` | One instruction, several computers. The fleet timeline shows steps from all machines in one feed with served model, tokens and cost, and the fleet total on top. |
| 3 | 0:50–1:15 | Send "In Mail, write an email to ops@vendor.test about the delivery and press Send." The **Waiting for you** card names the machine and the target; tap Approve. Send "Open 1Password." — the gate block appears in red, zero model calls. | `send` and `delete` wait for approval on the phone. Never-do rules are code: the forbidden app is blocked before anything runs, and the block is logged. |
| 4 | 1:15–1:40 | Run the same Sheet task again: the steps show **replay**, zero tokens, ~1 s. Cut to the cost table: 3,636 -> 647 tokens/task, 52/53 planner-only and 53/53 with replay, $0.000542 -> $0.000125 list-price per successful task. | A solved task reruns with no model call, re-validated against the live screen. State the success rate beside every saving; say it is list price x measured tokens. |
| 5 | 1:40–2:00 | Optional, if the Mac is ready: send a TextEdit note to `mac-mini`; then the Practice Phone shot (one-laptop screen or the Mac) in picture mode: "On the phone, open Settings and turn on Bluetooth." | Screens with no text are read as changed pictures: a small greyscale grid decides what changed, and only a changed frame goes to the model. It costs more — 9,328 tokens/task — and text mode scores 0/8 on the same screen. |
| 6 | 2:00–2:20 | Meeting moment (`scripts\meeting_live.py` output) — four drafts in the approval queue. Then the Dota cameo: local lobby bot match, strategist bridge every 10 s, a coach tip; the match review page with timestamps, each citing its data field. | "Local lobby, Valve bot interface." Explicit commitments become drafts for approval; the model never invents facts — a validator rejects any hero, item or number not in the game data. |
| 7 | 2:20–2:40 | Live voice: switch **Live voice** on, say "Scroll down. No, wait, page up." — only `page up` runs while you are still talking. Then say a task ("In the Sheet, enter 42 in cell C3.") and point at the task row: **first action 0.9x s**. Watch the **Live $/min** tile move while a task runs (live mode streams changed frames to Nexus). | Voice streams while you talk and acts on the first safe command as soon as it is clear; a correction discards what came before it; everything else waits for the final sentence. A local speech-to-text helper is allowed for transcription only; every decision goes through Nexus `auto`. |
| 8 | 2:40–3:00 | Real-app mode (if you want the moment, with the real apps open): on the laptop or Mac start the runner with `--real`, type `I AM AT THE KEYBOARD`, then from the phone say "In Word, type Mirx real test" (card shows **REAL APPS**); the action waits for your Approve. Then `docs/RESULTS.md` summary table and the cockpit again | Real apps by voice from the phone, only with you present; approvals always asked; replay off for anything that sends, deletes or pays; the never-do list is printed first. | Tuning 53/53, held-out 10/10 (nineteen runs), time to first action 1497 -> 1035 ms median (20/20 each), list price $0.000125 per successful task with replay. Limits: tested on Practice Office, a synthetic Practice Phone and sandbox desktop windows, not real apps yet; the real-app suite is ready for you to run. |

---

## B. The one-laptop fallback (about 2.5 minutes)

Everything on this laptop; no other machines needed.

### Before recording

1. `powershell -ExecutionPolicy Bypass -File scripts\demo.ps1 -NoBrowser -Port 8865`
2. Check: `.venv\Scripts\python.exe scripts\demo_check.py --port 8865` (must print DEMO CHECK PASS).
3. Open `http://127.0.0.1:8865/?token=<FLEET_TOKEN>` on the phone or in a browser window. Keep `scripts\stop.ps1 -Port 8865` ready.

### Shots

| # | Time | On screen | Say / show |
| --- | --- | --- | --- |
| 1 | 0:00–0:20 | Cockpit at 390 px with three machines (`laptop-a`, `laptop-b`, `laptop-win`) | One phone, three machines, Nexus Auto deciding; every card shows system, state and current step. |
| 2 | 0:20–0:50 | Send "In the Sheet, enter 11 in cell A1." to `laptop-a`, "In the Sheet, enter 22 in cell B2." to `laptop-b`, and "Open Notepad, type the text Mirx demo note, and save the file as C:\...\runs\demo_note.txt." to `laptop-win` without waiting (or tick **All machines** for one instruction). All three show busy; the timeline shows served model, tokens and cost with the fleet total. | Each model step shows its served model and tokens; the dollar tile is list price x measured tokens. |
| 3 | 0:50–1:15 | "In Mail, write an email to ops@vendor.test about the delivery and press Send." — approval card names the target; Approve. Then "Open 1Password." — blocked in red, zero tokens. | Approvals on the phone; never-do rules are code. |
| 4 | 1:15–1:40 | Same Sheet task again: replay, zero tokens, ~1 s. Cut to the cost table (3,636 -> 647 tokens/task; $0.000542 -> $0.000125 list price per successful task). | Replay re-validates the screen; success rate beside every saving. |
| 5 | 1:40–2:00 | Picture mode on the Practice Phone: `scripts\picture_mode.py --only p1` output or the live task "On the phone, open Settings and turn on Bluetooth." | Changed frames only; it costs more and is flaky (4/8) — used only where there is no text. |
| 6 | 2:00–2:20 | Meeting drafts in the approval queue, then the Dota match review page (saved public match) | Commitments become drafts; the validator rejects invented facts. |
| 7 | 2:20–2:40 | Results table: tuning 53/53, held-out 10/10, time to first action 1035 ms median, parallel long tasks 42.5 s vs 103.4 s (3/3 each). | Honest limits: sandbox results, synthetic phone, real apps left for you. |

---

## Drawing in Paint and story cards (N12 / N13): honest labels

- **The picture in Paint is one plan, streamed.** Nexus writes the whole stroke list in one call and the
  executor carries out each line as it arrives; a 120-stroke picture is one model decision, not 120.
  Say so on screen or in the voice-over: "one plan, streamed: 120 strokes in 9 seconds." Measured in
  `docs/RESULTS.md` ("Draw a picture in Paint, fast"): 8 of 9 pictures finished, 88-175 strokes at
  10-16 strokes a second, first stroke 3.8-5.7 s after the request, last stroke 8.0-13.9 s; pictures
  in `docs/figures/draw_*.png`. No logos, brand marks or real people in the prompts.
- **Story cards.** A card's title is drawn as block capitals by strokes planned by Nexus (at most 12
  characters; Paint's Text tool was not driven), then the diagram, then the stamp. Every finished card
  carries its own true numbers (`live, 42 strokes, 3.1 s, <served model>`, or `replay, ...` for a kept
  card) in a narrow Mirx window directly under Paint. Say: "the caption of this scene is the product
  working."

## Filming the cards

1. Start the fleet as usual (`scripts\demo.ps1 -NoBrowser`) and a Windows runner on the laptop
   (the one `demo.ps1` starts, named `laptop-win`).
2. Open the card window in the right third of the screen:
   `powershell -ExecutionPolicy Bypass -File scripts\story_window.ps1`
   (a Paint window on a blank 1000x720 canvas in `runs\story\canvas.png`; the script records that
   window in `runs\story\window.json` and the runner's agent adopts exactly that Paint window). Keep
   Paint in front. If you skip this step, the first card opens the agent's own Paint window on the
   same blank canvas instead. A card that is stopped, refused or draws nothing is **not** stamped.
3. Open the cockpit on the phone (or the laptop) and scroll to **Story cards**. Tap **Next card** to
   walk the cue sheet in order, a card's title to draw that card (`card <id>`), **Clear card** to wipe
   the canvas and the stamp. By voice: "next card", "card mirx", "clear card". The cards are the
   entries of `config/story_cards.toml` (a DRAFT made from this script; edit it freely — the words in
   the final video are Franco's). `scripts\story_plan.py <narration file>` can make a new draft with
   one `auto` call; shorten any title longer than 12 characters to BLOCK CAPITALS of at most 12 so it
   can be drawn as strokes.
4. A card is an ordinary task for the laptop's agent: it waits its turn in the queue and never runs
   beside another task on the same machine (both need the one pointer). Stop or moving the mouse
   during a card ends it within one stroke; a stopped card is not stamped.
5. **Real speed only.** Record at real speed. Nothing in the product speeds a card up or skips
   strokes. If a clip is shown faster than it happened, its speed (for example "2x") must be on screen
   for the whole length of the clip. Keep the stamp in frame: it is the card's own measured numbers.
6. `keep card <id>` saves the plan that was just drawn (off by default); `card <id>` then draws it
   again with no model call and the stamp says `replay` where it said `live`. The stamp cannot be
   switched off.
7. Measurements of every card on the draft sheet are in `docs/RESULTS.md` ("Story cards"); finished
   cards are saved in `docs/figures/story/`.

## What is real tonight vs what Franco adds

- Real on this laptop: cockpit, dispatcher, browser runners, Windows runner, approvals, never-do blocks, replay, cost table, fleet timeline and send-all, first-action timing, live voice (scripted recognizer test), picture mode on the synthetic Practice Phone, meeting trigger, Dota coach/bridge/review on simulated or saved data.
- Real on the Spark: the Linux agent (conformance 8/8, gedit and gnome-calculator tasks), Dota work.
- Franco adds: the Mac agent's real-account run (if the mac builder has not finished), Tailscale between phone and machines, the real game in a local lobby, the mirrored iPhone, his own voice recording, and the real-app tasks in `docs/REAL_APPS.md`.
