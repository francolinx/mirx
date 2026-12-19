# Saturday 19 December: checkpoints with Franco

All times Eastern. The hub owns this file and keeps it exact; the Mac and the Spark send corrections through their `REQUESTS.md`. Each checkpoint lists what Franco does, what "pass" means, and what happens if it fails.

Expect the first try of each checkpoint to fail on something small. Each one is planned as two or three rounds: Franco says what he sees, the builder fixes it, he tries again.

| When | Checkpoint | Machine | Needs from Franco |
| --- | --- | --- | --- |
| 8:00 AM | Builders stop. Morning report | all | Read it; **choose the intro picture** from `docs/figures/intro/` (picture and film, two runs each); **choose three phone chores** from the ten `phone-chore` tasks |
| about 8:30 AM | **1. Dota against bots (the first test)** | Spark | Steam, the launch option, the install command, a local lobby |
| about 11:00 AM | **2. The phone** | Mac | His iPhone, the Apple Account choice, the typed phrase |
| about 1:30 PM | **3. Real apps, the fleet, the real microphone** | laptop, then all | Tailscale Serve, tokens by hand, his voice |
| about 4:00 PM | **4. First full run-through from the phone** | all | His voice and his eyes |
| 8:00 PM | **Feature freeze** | all | Nothing new after this |

## Checkpoint 1. Dota against bots (Spark)

Franco does, from `docs/DOTA_DEMO_PLAN.md` section 6 (in order):

1. Stop the Spark's night launcher with Ctrl+C. Read the Needs Franco list at the top of the Spark's status file.
2. In Steam, Dota's launch options: add `-gamestateintegration`. Then `.venv/bin/python scripts/linux/dota_install.py --apply` (from `docs/SETUP_DOTA.md`).
3. In the Spark's `.env`: `DOTA_ACCOUNT_ID=` followed by the number on your Dota profile. In Dota's settings, turn on "Expose Public Match Data".
4. Run `.venv/bin/python scripts/linux/dota_start.py` and open the coach page; start the screen recorder.
5. In Dota: Play, Custom Lobby, Create, Edit: Server Location "Local Host", "Fill empty slots with bots", both teams "Local Dev Script". Pick Morphling and go mid. Start the game.
6. Run `.venv/bin/python scripts/linux/dota_first_contact.py` — each line says PASS or FAIL; the team feed lines tell us whether the bots can see for us.
7. Two-minute death test: walk under their tower once; the death card must appear.
8. Play to 15 minutes. Stop the recorder. Open `/deaths`.
9. Decide whether Mirx may send keys to Dota while a replay plays, for clips of public matches. Until then, clips come from our own recording.

Pass:

- The coach page shows game state arriving and "bots connected".
- Team chat shows "Mirx: <intent>" changing at least twice in five minutes.
- A spoken or typed captain call ("group up") shows on the page and in team chat within a few seconds.
- The coach gives at least one tip that is true of the game on screen.

If it fails: the first-contact script names the failing line. Franco pastes that line and any console line starting with `[Mirx]` to the Spark builder.

After the pass: whether the bots visibly behave differently for each intent, and whether voice-to-keys may be pointed at a local bot match, are Franco's calls to make at the screen.

## Checkpoint 2. The phone (Mac)

Franco does, from `docs/IPHONE_MIRRORING.md`:

1. Chooses how the Mac reaches the phone (the sandbox user signed in to his Apple Account with iCloud syncing off, or his own user).
2. Opens iPhone Mirroring himself and connects the phone.
3. Starts the runner with `--allow-iphone-mirror` and types the phrase.
4. Runs `scripts/mac/iphone_first_contact.py` and approves each action on the phone cockpit.

Pass: a tap lands on a harmless target five times of five; `press home` works; `open "Weather"` works three times of three; `open "Wallet"` is refused; moving the mouse pauses the task.

If taps do not land: the builder has the hold time and the activation step to adjust; the fallback is listed in `docs/ECOSYSTEM.md` (Cua Driver), and using it is Franco's decision.

## Checkpoint 3. Real apps, the fleet and the real microphone (laptop, then all three)

1. **Join the fleet.** On the laptop: `scripts\demo.ps1` (dispatcher on 127.0.0.1:8765), then `tailscale serve --bg 8765`. Put `FLEET_URL=https://<laptop>.<tailnet>.ts.net` (no port) and the same `FLEET_TOKEN` into the Mac's and the Spark's `.env` by hand. On each of the Mac and the Spark run
   `.venv/bin/python scripts/join_fleet_check.py` -> the last line must be `PASS` (it checks dispatcher reachable, token accepted, runner registered, one dry-run task round trip). On the laptop the same command with `FLEET_URL=http://127.0.0.1:8765` in `.env` works too.
2. **Real-microphone clock.** In Chrome on the laptop open `http://127.0.0.1:8765/mic-clock?token=<FLEET_TOKEN>` (or on the phone through the same Tailscale host), pick a machine and speak the ten fixed commands. The page shows, per command, the last interim change to final result and final result to first action; at the end it writes `runs/mic_clock.json` and prints the median. The number that matters is the median from the end of his speech to the first action.
3. **Real apps on the laptop** with `--real` and the typed phrase, on the sample workbook first. Prove the chain against fakes first: `.venv\Scripts\python.exe scripts\real_demo_rehearsal.py` -> `REAL-DEMO REHEARSAL PASS (fakes only; no real app was launched)` (messy workbook in `runs\real_demo\messy_sales.csv`, clean/total/chart, mail send held for approval, report, "Open 1Password." refused). Then start the runner as in `docs/REAL_APPS.md` step 2, type `I AM AT THE KEYBOARD`, and ask: "In the workbook `runs\real_demo\messy_sales.csv`, clean the rows, total by category and chart it, then draft a mail with the totals and send it, then write a short report." The send must stop at the approval card on the phone.
4. **The takeover test:** he moves the mouse during a task on each machine; the cockpit shows "You took control" with Continue and Stop within 200 ms and nothing else is acted.

Pass: `join_fleet_check.py` prints `PASS` on all three machines and the cockpit lists three machines over Tailscale; one sentence runs a task on each; the real-microphone median is written down in `runs/mic_clock.json`, whatever it is; `real_demo_rehearsal.py` passes and the real workbook chain finishes with the mail held for approval; each machine pauses when he touches it.

## Checkpoint 4. First full run-through

The demo script from start to finish, from the phone, with all three machines. Write down every rough edge. Fix until the freeze.

## After the freeze

Saturday night: fixes, measurements, README and the demo script only. Sunday: rehearse and record in Franco's own voice in the morning; office hours at 1:00 PM; strip the player names, make the repository public and submit in the afternoon. The deadline is 11:59 PM Eastern; the plan is to submit by 6:00 PM.
