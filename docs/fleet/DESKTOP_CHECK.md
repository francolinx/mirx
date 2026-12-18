# Desktop PC: clean-install check and fourth screen

No coding agent runs here. The Windows agent is already finished, so the desktop does two things: it proves that someone who has never seen the project can install it from the README, and it is a fourth machine in the demo.

Franco does this himself, once the hub has pushed H10 (the install script). About 15 minutes.

## 1. Install

In PowerShell, one line at a time:

```
cd $HOME\Documents
git clone https://github.com/francolinx/mirx.git
cd mirx
powershell -ExecutionPolicy Bypass -File scripts\install_check.ps1
```

The repository is private until submission, so `git clone` asks you to sign in to GitHub. That is yours to do.

The script creates the environment, installs, runs the offline tests, starts a demo fleet on a spare port, checks it and stops it. It prints PASS or FAIL for each step.

**If any step fails, that is the finding.** Copy the failing lines into a note for the hub: add them to `docs/fleet/WITH_FRANCO.md` on the laptop, or tell the hub in its terminal. A judge would hit the same failure.

## 2. Join the fleet

1. Create `.env` from `.env.example`. Fill in `FIREWORKS_API_KEY`, the same `FLEET_TOKEN` as the laptop, and `FLEET_URL` (the laptop's Tailscale address from `docs/fleet/START_HERE.md`). Move the token by hand or with your password manager, never through chat or git.
2. Check the link:

```
.venv\Scripts\python.exe scripts\fleet_check.py
```

3. Start the runner:

```
.venv\Scripts\python.exe -m mirx.agent_runner --agent windows --name desktop
```

The desktop now appears in the phone cockpit beside the laptop, the Mac and the Spark. It runs only Notepad, Calculator and Paint windows it launches itself.

## 3. Stop

Close the runner with Ctrl+C. Nothing else is left running.
