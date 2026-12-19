# Saturday 19 December: checkpoints with Franco

All times Eastern. The hub owns this file and keeps it exact; the Mac and the Spark send corrections through their `REQUESTS.md`. Each checkpoint lists what Franco does, what "pass" means, and what happens if it fails.

Expect the first try of each checkpoint to fail on something small. Each one is planned as two or three rounds: Franco says what he sees, the builder fixes it, he tries again.

| When | Checkpoint | Machine | Needs from Franco |
| --- | --- | --- | --- |
| 8:00 AM | Builders stop. Morning report | all | Read it |
| about 8:30 AM | **1. Dota against bots (the first test)** | Spark | Steam, the launch option, the install command, a local lobby |
| about 11:00 AM | **2. The phone** | Mac | His iPhone, the Apple Account choice, the typed phrase |
| about 1:30 PM | **3. Real apps, the fleet, the real microphone** | laptop, then all | Tailscale Serve, tokens by hand, his voice |
| about 4:00 PM | **4. First full run-through from the phone** | all | His voice and his eyes |
| 8:00 PM | **Feature freeze** | all | Nothing new after this |

## Checkpoint 1. Dota against bots (Spark)

Franco does, from `docs/SETUP_DOTA.md`:

1. Stops the night launcher (Ctrl+C in its terminal).
2. Adds `-gamestateintegration` to Dota's launch options in Steam.
3. Runs `.venv/bin/python scripts/linux/dota_install.py --apply`, then `.venv/bin/python scripts/linux/dota_start.py`, and opens the coach page.
4. In Dota: Play, Custom Lobby, Create, Edit: Server Location "Local Host", "Fill empty slots with bots", both teams "Local Dev Script". Starts the game.
5. Runs `.venv/bin/python scripts/linux/dota_first_contact.py`.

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

1. Franco turns on Tailscale Serve for the dispatcher and puts `FLEET_URL` and `FLEET_TOKEN` on the Mac and the Spark by hand. Each machine runs its join check.
2. Real-microphone clock: ten commands spoken into the phone cockpit. The number that matters is the median from the end of his speech to the first action.
3. Real apps on the laptop with `--real` and the typed phrase, on the sample workbook first.
4. The takeover test: he moves the mouse during a task on each machine.

Pass: three machines listed in the cockpit over Tailscale; one sentence runs a task on each; the real-microphone median is written down, whatever it is; the workbook chain finishes with the mail held for approval; each machine pauses when he touches it.

## Checkpoint 4. First full run-through

The demo script from start to finish, from the phone, with all three machines. Write down every rough edge. Fix until the freeze.

## After the freeze

Saturday night: fixes, measurements, README and the demo script only. Sunday: rehearse and record in Franco's own voice in the morning; office hours at 1:00 PM; strip the player names, make the repository public and submit in the afternoon. The deadline is 11:59 PM Eastern; the plan is to submit by 6:00 PM.
