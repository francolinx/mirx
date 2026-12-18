machine: spark
role: spark
user: darkstar
branch: machine/spark
last_commit: S00 pending
stop_time: 2026-12-19 08:00 local (EST)
nexus: Claude Code Connection: on, Provider: Fireworks, Model: auto
tests_offline: 119 passed, 12 failed (7 conformance need LinuxAgent.act, 7 browser need Chromium; cockpit/fleet see Blockers), 2 skipped; test_windows*.py error at collection on Linux
tests_marked: not run
ready_to_merge: no
requests_open: 1

# Spark builder status

## Done

- S00 preflight: aarch64 Ubuntu 24.04.5, Linux 7.0.0-1025-nvidia, Python 3.12.3, hostname spark-23a1.
  Desktop session: X11, DISPLAY=:1, ubuntu:GNOME, user `darkstar` (Franco explicitly allowed real
  actuation as darkstar in this desktop session; see DECISIONS.md).
- AT-SPI: `gi` + `Atspi 2.0` present; `pyatspi` module was missing, so the Ubuntu noble
  python3-pyatspi deb was downloaded with `apt-get download` and its pure-python `pyatspi` copied into
  `.venv/lib/python3.12/site-packages/` (no sudo). `pyatspi.Registry.getDesktop(0)` sees 22 apps.
- `org.gnome.desktop.interface toolkit-accessibility` turned on for darkstar.
- Apps: `/usr/bin/gnome-text-editor`, `/usr/bin/gedit`, `/usr/bin/gnome-calculator` installed.
- `.venv` created with `--system-site-packages`, `pip install -e ".[dev,llm,server,browser,linux]"`.
- `.env` has FIREWORKS_API_KEY, NEXUS_BASE_URL, FLEET_TOKEN (names checked only).
- Branch `machine/spark` created from `origin/main` (f9b155a).

## In progress

- S01 observe for real.

## Blockers

- `tests/test_windows.py` and `tests/test_windows_guards.py` (hub-owned) fail at collection on Linux:
  `mirx.agents.windows` does `ctypes.windll.user32` at import time and the tests only skip inside the
  body after importing it. Reported in REQUESTS.md #1. Run with `--ignore` on Linux meanwhile.

## Needs Franco

- (optional, to drop the pyatspi workaround after a fresh venv) `sudo apt install python3-pyatspi`
  would put `pyatspi` on the system; not required for the workaround in place.

## Resume note

Continue at S01: narrow ALLOWED_APPS to the text editor and calculator, launch via LinuxAgent, read the
real AT-SPI tree, fix tree_to_elements, save samples under tests/samples/linux/, add marked tests.
