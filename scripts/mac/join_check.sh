#!/bin/bash
# Saturday kit: join check for the Mac. PASS/FAIL for FLEET_URL, FLEET_TOKEN, runner registration
# and one dry-run round trip. Runs the hub's scripts/join_fleet_check.py after checking that both
# values are present (the hub script prints FAIL and exits 1 when a value is missing). Never prints the token.
# Run from the repository root:  bash scripts/mac/join_check.sh
set -u
cd "$(dirname "$0")/../.." || exit 2
PY=".venv/bin/python"
if [ ! -x "$PY" ]; then PY="python3"; fi
"$PY" - <<'PY' || exit 1
import os
import pathlib
import sys

p = pathlib.Path(".env")
if p.exists():
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))
missing = []
for name in ("FLEET_URL", "FLEET_TOKEN"):
    if (os.environ.get(name) or "").strip():
        print(f"PASS: {name} is set" + (" (value not shown)" if name == "FLEET_TOKEN" else ""))
    else:
        print(f"FAIL: {name} is not set (put {name}=... in .env)")
        missing.append(name)
if missing:
    print("Result: FAIL (" + ", ".join(missing) + " missing)")
    sys.exit(1)
PY
exec "$PY" scripts/join_fleet_check.py "$@"
