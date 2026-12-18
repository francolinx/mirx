# With Franco: everything that needs you

Started at H03 (Fri 18 Dec, 06:44). Kept current on every merge cycle. Order = the order to do it in.
Each item has the exact command or click path. Items the hub cannot do itself.

## Now

1. **Nothing urgent.** The project is published to `https://github.com/francolinx/mirx` (private) on `main`.
   Check it shows the files; then the Mac and Spark builders can clone and start (`docs/fleet/START_HERE.md` steps 2-3).

## Before the repository is made public (private now, does not block anything)

2. `samples/match_9149377385.json` is public OpenDota match JSON and still holds the 10 players' `personaname`
   and `account_id` fields. Strip them or accept them (`docs/THIRD_PARTY.md`).
3. `docs/figures/` — the hub confirmed all five PNGs and the match review were made by the project's own scripts
   capturing 127.0.0.1 pages (not your desktop). Glance at `docs/figures/` once before publishing.
4. `LICENSE` (MIT) was added in H12 — confirm MIT is what you want.

## Before the demo video

5. Start the fleet and share it with your own devices only (never `tailscale funnel`):
   ```
   powershell -ExecutionPolicy Bypass -File scripts\demo.ps1 -NoBrowser
   tailscale serve --bg 8765
   ```
   `FLEET_URL` is the `https://...ts.net` address Tailscale prints. On the phone, open `FLEET_URL` and enter the
   token once (the `FLEET_TOKEN` line in the laptop's `.env`, moved by hand).
6. Try the cockpit mic button with a real microphone (only tested with a simulated recognizer; in Chrome the audio
   may go to the browser vendor's recognizer).
7. Record the demo in your own voice from `docs/DEMO_SCRIPT.md` (fleet version, or the one-laptop fallback).
   No generated voice or video is produced by the project.
8. Optional clean-up: the stray file `Documents/hackathon/nvidia/runway incrusion/Hello from Mirx 17.txt` can be
   deleted (the save-path guard now refuses that class of mistake).

## On the other machines (only you can run these)

9. Mac Mini: follow `docs/SETUP_MAC.md` and `docs/fleet/START_HERE.md` step 3 (separate `fleet` user, Tailscale,
   Nexus CLI, clone, run the mac builder). iPhone Mirroring run as described in `docs/IPHONE_MIRRORING.md`.
10. Spark: `docs/SETUP_SPARK.md` and `docs/SETUP_DOTA.md`; Dota 2 lobby started by you only.
11. Desktop PC: clean-install check of the README (`scripts\install_check.ps1` does it in one command; `docs/fleet/START_HERE.md` step on the desktop).
12. Real apps (optional, at your keyboard): `docs/REAL_APPS.md` lists ten candidate tasks and how to start a runner with `--real` (type `I AM AT THE KEYBOARD`). Start with the two blocked tasks (Terminal, 1Password).

## Submission (Sunday 20 Dec, 11:59 PM Pacific)

12. Fill the entry form from `docs/SUBMISSION.md`; upload the video; give the repository link.
