# Setup on the NVIDIA DGX Spark (Linux ARM64)

Steps that were actually run and tested on this machine on 2026-12-18 (EST):

- Machine: DGX Spark, hostname `spark-23a1`, `aarch64`, Ubuntu 24.04.5, kernel `7.0.0-1025-nvidia`,
  Python 3.12.3.
- Session: **X11**, `XDG_SESSION_TYPE=x11`, `DISPLAY=:1`, `XDG_CURRENT_DESKTOP=ubuntu:GNOME`.
  Wayland was not tested; the agent uses AT-SPI actions first and X11 synthetic keys only as a last
  resort (refused under Wayland).
- User: `darkstar` (the owner explicitly allowed real actuation as `darkstar` in this desktop session;
  see `docs/fleet/status/spark/DECISIONS.md`). Nothing here needs `sudo`.

## 1. System packages already present

`python3.12`, `python3.12-venv`, `git`, `curl`, `gnome-text-editor`, `gedit`, `gnome-calculator`,
`gir1.2-atspi-2.0`, `libatspi2.0-0t64`, `libgirepository`/PyGObject (`python3 -c "import gi"` works).

AT-SPI for Python is exposed as `gi.repository.Atspi`, but the `pyatspi` module that the agent and
the test conftest expect is not installed system-wide. On the Spark it was added without `sudo`:

```bash
apt-get download python3-pyatspi
dpkg-deb -x python3-pyatspi_*.deb /tmp/pyatspi_deb      # the version in the .deb name may differ
cp -r /tmp/pyatspi_deb/usr/lib/python3/dist-packages/pyatspi .venv/lib/python3.12/site-packages/
```

(After a fresh `.venv` repeat the copy, or ask the machine's owner to run `sudo apt install python3-pyatspi`.)

Turn on the accessibility tree for the account and log in again if the apps expose nothing:

```bash
gsettings set org.gnome.desktop.interface toolkit-accessibility true
```

## 2. Environment

```bash
cd ~/mirx                                         # your clone of the repo
python3 -m venv --system-site-packages .venv      # --system-site-packages so gi/PyGObject is visible
.venv/bin/python -m pip install -e ".[dev,llm,server,browser,linux,frames]"
.venv/bin/python -m playwright install chromium   # ~128 MiB, installed to ~/.cache/ms-playwright
.venv/bin/python scripts/first_run.py             # makes .env/FLEET_TOKEN if missing, lists what is left
```

`.env` in the repo root needs `FIREWORKS_API_KEY` (present) and `NEXUS_BASE_URL` (present).
`FLEET_TOKEN` is **empty** in `.env` on this Spark; the local dispatcher and runners
need a value (the fleet-of-one script generates a random one in memory). To join the real fleet set
`FLEET_TOKEN` and `FLEET_URL` in `.env` yourself.

## 3. Tests

```bash
.venv/bin/python -m pytest -q tests
```

2026-12-18 (after merging hub H08): 204 passed, 18 skipped (Windows and macOS marked tests). Earlier
the `--ignore=tests/test_windows.py --ignore=tests/test_windows_guards.py` workaround was needed; H08
made `windows.py` importable off Windows so no ignores are needed now. The suite has grown since:
on 20 December it is 1168 passed, 12 skipped on Linux without a display (664 passed, 175
skipped, 37 deselected on a fresh Spark clone with the desktop tests left out); 0 failed is the bar.

Real-desktop tests (launch gedit and gnome-calculator windows, close them again):

```bash
.venv/bin/python -m pytest -q tests/linux -m linux                        # 6 passed
.venv/bin/python -m pytest -q tests/conformance/test_conformance.py -m linux   # 8 passed
```

## 4. The Linux agent

`src/mirx/agents/linux.py` (`LinuxAgent`) acts only on windows it launched itself from the allow-list
`gedit` (text editor) and `gnome-calculator`. Everything else is refused (`firefox`, `chrome`,
`files`, `terminal`, ...).

- **Owned windows**: tracked by process id; `is_allowed` re-checks `/proc/<pid>/exe`.
- **Observe**: AT-SPI tree of the owned app, same role words as the Windows agent. Non-showing
  widgets are skipped. In a file dialog only the file-name field and the Save/Cancel/Open buttons
  are exposed.
- **Act**: AT-SPI Action for buttons/menu items, `EditableText.setTextContents` for text fields and
  dialogs. `press` uses `guards.chord_allowed(keys, "linux")` and X11 synthetic key events only for
  the allowed in-app chords, only while the owned window is the active one (re-checked immediately
  before). Calculator accepts `type #N "17+25="` on X11.
- **File dialogs**: a save may confirm only an absolute path inside `runs/`; text is set literally,
  not typed as keys. A dialog whose name field cannot be read (gedit's *Open* dialog) fails closed:
  only Cancel/No and navigation keys are allowed.
- **Cleanup**: `close()` terminates the process group; no window or process is left.

What works today: type in gedit, save under `runs/`, open an existing file in gedit (`ctrl+o`, then
`ctrl+l` to reveal the location entry, type the path inside `runs/`, Open), calculator sum by clicks or
typed expression, refusals (foreign window, forbidden app, system chords, save or open outside `runs/`),
the eight conformance scenarios.

## 5. Running tasks

Browser tasks (Practice Office on 127.0.0.1):

```bash
.venv/bin/python -m mirx.evals.suite --set tuning --no-write
```

Linux desktop tasks (`src/mirx/evals/tasks_linux.py`):

```bash
.venv/bin/python scripts/linux/run_linux_tasks.py --set tuning
.venv/bin/python scripts/linux/run_linux_tasks.py --set heldout
```

`mirx.evals.suite` loads `tasks_linux.py` on Linux since hub H08 (`--set heldout --only l04,l05` for
the two held-out tasks); `scripts/linux/run_linux_tasks.py` still works and calls the same
`suite.run_task_live`.

Fleet of one (local dispatcher, linux runner, browser runner, never-do and approval checks):

```bash
.venv/bin/python scripts/linux/fleet_of_one.py
```

## 6. Joining the real fleet

Put the hub's dispatcher URL (Tailscale Serve, https, private to your devices) and the shared token
in `.env`:

```
FLEET_URL=https://<hub-tailscale-name>
FLEET_TOKEN=<the same token the hub uses>
```

Then start the runner (it binds nothing; it only connects out):

```bash
.venv/bin/python -m mirx.agent_runner --agent linux --name spark
```

(`agent_runner` reads `FLEET_URL` and `FLEET_TOKEN` from `.env` itself; do not write `--url "$FLEET_URL"` in the shell, which is not sourced from `.env` and would pass an empty string. `--url` overrides the `.env` value if given.)

and the browser runner (needs a local Practice Office on 127.0.0.1:8770):

```bash
.venv/bin/python -m mirx.server.practice --port 8770
.venv/bin/python -m mirx.agent_runner --agent browser --name spark-browser --office-url http://127.0.0.1:8770
```

Check reachability with `.venv/bin/python scripts/fleet_check.py` (tested against a local dispatcher:
`FLEET CHECK PASS`).

## 7. Dota 2 (local lobby only)

See `docs/SETUP_DOTA.md` for the Spark: one command starts the receiver, bridge and coach page on
port 8780 (`.venv/bin/python scripts/linux/dota_start.py`, `--check`, `--print-config`, `--sim`),
where the GSI cfg file and the bot scripts go (`.../game/dota/cfg/gamestate_integration/` and
`.../game/dota/scripts/vscripts/bots/` under snap Steam), the Lua files (`strategy_bridge.lua`,
`team_desires.lua`) and the local-lobby steps. Mirx never starts Steam or Dota 2.

## 8. Live mode on Linux

While a task runs, changed frames of the agent's own active window (checked by `_NET_WM_PID`, one
`xwd -id` capture, never the whole screen) stream to Nexus (`auto`, label `live frame`); text stays
the observation. On by default during tasks; `MIRX_LIVE=0` turns it off.

```bash
.venv/bin/python scripts/linux/live_desktop.py      # real gedit, prints frames/tokens/cost
.venv/bin/python scripts/linux/live_fleet_check.py  # through a local dispatcher + runner
```

Tested 2026-12-18: live desktop PASS (2 frames, 2,974 tokens, $0.002239); fleet check PASS (task
done, 2 live frames, $0.003652, summary live tile frames=2, $0.08864/min over a 2.5 s span). Under
the fleet runner the agent needs its router bound (`agent_factory` in the check script; hub
REQUESTS #7 asks the runner to pass it).
