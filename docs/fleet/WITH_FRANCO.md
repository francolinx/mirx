# With Franco: everything that needs you (final form, Fri 18 Dec)

In the order to do it. Each item has the exact command or click path. Nothing here was done by the hub.

## 1. Right now (2 minutes)

1. Check the repository: `https://github.com/francolinx/mirx` (private) shows the files on `main`. The Mac and
   Spark builders clone it (`docs/fleet/START_HERE.md`).
2. Confirm the licence: `LICENSE` is MIT, copyright 2026 Franco Plathottathil. Tell the hub if you want another.
3. Delete a stray one-line file the hub accidentally created next to the project folder:
   `Documents\hackathon\fireworks\brailledive_fireworks_laptop_placeholder2` (safe to delete; auto mode blocked it).

## 2. Before you record the demo

4. Start the fleet on the laptop and share it privately with your own devices:
   ```
   powershell -ExecutionPolicy Bypass -File scripts\demo.ps1 -NoBrowser
   tailscale serve --bg 8765
   ```
   Tailscale prints `https://<laptop>.<tailnet>.ts.net`; that is `FLEET_URL`. Never use `tailscale funnel`.
   To stop sharing: `tailscale serve reset` (Tailscale 1.106.6 has no `serve off`).
5. On the phone: open `FLEET_URL`, enter the token once (the `FLEET_TOKEN` line in the laptop's `.env`, moved
   by hand — never through chat or git). The cockpit removes it from the address bar afterwards.
6. Optional on the laptop: `.venv\Scripts\python.exe scripts\fleet_check.py` (with `FLEET_URL=` set in `.env`)
   prints PASS/FAIL lines. Rehearse the multi-machine shot with
   `scripts\fleet_demo_check.py --expect laptop-a,laptop-b,laptop-win,mac-mini,spark`.
7. Try the cockpit mic button with a real microphone (only tested with a scripted recognizer; in Chrome the
   audio may go to the browser vendor's recognizer). The **Live voice** switch is off by default.
8. Record the demo in your own voice from `docs/DEMO_SCRIPT.md`: version A (fleet) or version B (one-laptop
   fallback, port 8865: `scripts\demo.ps1 -NoBrowser -Port 8865`, check with `scripts\demo_check.py --port 8865`).

## 3. On the other machines (only you can run these)

9. Mac Mini: Accessibility is granted and the Mac agent passes conformance 8/8 (status: `docs/fleet/status/mac/STATUS.md`).
   To join the real fleet: put `FLEET_TOKEN=<laptop's token>` and `FLEET_URL=<https Tailscale Serve address>` in the Mac's
   `.env`, then `.venv/bin/python -m mirx.agent_runner --agent mac --name mac-mini --url "$FLEET_URL"` (and a browser runner
   `--agent browser --name mac-browser`). iPhone Mirroring run as in `docs/IPHONE_MIRRORING.md` (`--allow-iphone-mirror`).
   The mac builder's probes left seven small test files in the Mac's `~/Documents` (listed in its STATUS.md) — delete them.
   Optional: `.venv/bin/python -m mirx.agent_runner --agent mac --name mac-mini --url "$FLEET_URL" --real` for real apps.
10. Spark: `docs/SETUP_SPARK.md` and `docs/SETUP_DOTA.md` (Dota 2 local/private lobby started by you only).
11. Desktop PC: run `powershell -ExecutionPolicy Bypass -File scripts\install_check.ps1` in a fresh clone
    (it creates the environment, installs, tests, starts a demo on a spare port, checks and stops it, PASS/FAIL
    per step). Put `FLEET_TOKEN` and `FIREWORKS_API_KEY` in `.env` first.

## 4. Optional: real apps, at your keyboard

12. `docs/REAL_APPS.md` lists ten candidate tasks and how to start a runner with `--real` (it asks you to type
    `I AM AT THE KEYBOARD`). Start with the two blocked ones (Terminal, 1Password) and Calculator.

## 5. Before the repository is made public (private now; nothing blocks today)

13. `samples/match_9149377385.json` is public OpenDota match JSON and still holds the 10 players' `personaname`
    and `account_id` fields (`docs/THIRD_PARTY.md`). Strip them or accept them.
14. `docs/figures/` — the hub confirmed every PNG and the match review were made by the project's own scripts
    capturing 127.0.0.1 pages (not your desktop). Glance once before publishing.
15. `LICENSE` (item 2 above) — confirm MIT.

## 6. Submission (Sunday 20 December, 11:59 PM Eastern; Monday 04:59 UTC)

16. Fill the entry form from `docs/SUBMISSION.md` (rewrite "My favorite feature about Fireworks Nexus Auto" in
    your own words). Upload the video. Give the repository link (make it public first if the form requires it).
