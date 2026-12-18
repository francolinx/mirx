# spark decisions

One line per choice made without asking: date and time, what, why.

- 2026-12-18 07:40 — Franco's starting line explicitly allows real actuation as user `darkstar` on this Spark in this desktop session (X11, DISPLAY=:1); every other sandbox rule (only windows we launch, no Steam/Dota, no browser/files/accounts of Franco's, no sudo, no network changes) still applies. Recorded here as instructed.
- 2026-12-18 07:42 — Enabled `org.gnome.desktop.interface toolkit-accessibility` for darkstar (allowed by SPARK_PLAN S00.4) so apps expose AT-SPI trees.
- 2026-12-18 07:45 — `pyatspi` module absent from system; copied the pure-python `pyatspi` from the Ubuntu noble `python3-pyatspi` deb (fetched with `apt-get download`, no sudo) into `.venv/lib/python3.12/site-packages/`; alternative is `sudo apt install python3-pyatspi` (noted in STATUS Needs Franco).
- 2026-12-18 07:46 — Did not edit hub-owned `tests/test_windows*.py` that fail collection on Linux; reported in REQUESTS.md #1 and run pytest with `--ignore` for them.
