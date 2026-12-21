# Setup on the NVIDIA DGX Spark (Linux ARM64)

Steps that were run and tested on a DGX Spark on 2026-12-18 (EST):

- Machine: DGX Spark, hostname `spark-23a1`, `aarch64`, Ubuntu 24.04.5, kernel `7.0.0-1025-nvidia`,
  Python 3.12.3.
- Session: **X11**, `XDG_SESSION_TYPE=x11`, `DISPLAY=:1`, `XDG_CURRENT_DESKTOP=ubuntu:GNOME`.
  Wayland was not tested; the agent uses AT-SPI actions first and X11 synthetic keys only as a last
  resort (refused under Wayland).
- User: a dedicated desktop user (the tested machine used `darkstar`; real actuation was allowed for
  that desktop session). Nothing here needs `sudo`.

## 1. System packages already present

`python3.12`, `python3.12-venv`, `git`, `curl`, `gnome-text-editor`, `gedit`, `gnome-calculator`,
`gir1.2-atspi-2.0`, `libatspi2.0-0t64`, `libgirepository`/PyGObject (`python3 -c "import gi"` works).

AT-SPI for Python is exposed as `gi.repository.Atspi`, but the `pyatspi` module that the agent and
the test conftest expect is not installed system-wide. It is added without `sudo` in section 2,
after the virtual environment exists.

Turn on the accessibility tree for the account and log in again if the apps expose nothing:

```bash
gsettings set org.gnome.desktop.interface toolkit-accessibility true
```

## 2. Environment

```bash
cd ~/mirx                                         # or wherever your clone is
python3 -m venv --system-site-packages .venv      # --system-site-packages so gi/PyGObject is visible
.venv/bin/python -m pip install -e ".[dev,llm,server,browser,linux,frames]"
.venv/bin/python -m playwright install chromium   # ~128 MiB, installed to ~/.cache/ms-playwright
```

Then add `pyatspi` to the new virtual environment (no `sudo`; repeat after a fresh `.venv`, or ask
your administrator for `sudo apt install python3-pyatspi`):

```bash
apt-get download python3-pyatspi
dpkg-deb -x python3-pyatspi_*_all.deb /tmp/pyatspi_deb
site=$(.venv/bin/python -c "import sysconfig; print(sysconfig.get_paths()['purelib'])")
cp -r /tmp/pyatspi_deb/usr/lib/python3/dist-packages/pyatspi "$site/"
```

`.env` in the repo root needs `FIREWORKS_API_KEY` and `NEXUS_BASE_URL` (both in `.env.example`).
`.venv/bin/python scripts/first_run.py` makes `.env` from `.env.example` and fills `FLEET_TOKEN` with a new
random value; the local fleet-of-one script also generates a temporary token in memory. To join a
real fleet set `FLEET_URL` and the same `FLEET_TOKEN` as the dispatcher in `.env` yourself.

## 3. Tests

```bash
.venv/bin/python -m pytest -q tests
```

Tests marked `windows`, `mac` and `linux` skip when their platform packages are absent. On a
machine whose screen is in use, leave the real-desktop tests out:
`.venv/bin/python -m pytest -q -m "not windows and not mac and not linux"`. Test counts change as
tests are added; take them from pytest's own summary.

Real-desktop tests (launch gedit and gnome-calculator windows, close them again):

```bash
.venv/bin/python -m pytest -q tests/linux -m linux
.venv/bin/python -m pytest -q tests/conformance/test_conformance.py -m linux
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
.venv/bin/python -m mirx.agent_runner --agent linux --name spark --url "$FLEET_URL"
```

and the browser runner (needs a local Practice Office on 127.0.0.1:8770):

```bash
.venv/bin/python -m mirx.server.practice --port 8770
.venv/bin/python -m mirx.agent_runner --agent browser --name spark-browser --url "$FLEET_URL" --office-url http://127.0.0.1:8770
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
