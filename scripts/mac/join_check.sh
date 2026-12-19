#!/bin/bash
# Saturday kit: join check for the Mac. Runs the hub's scripts/join_fleet_check.py (PASS/FAIL for
# FLEET_URL, FLEET_TOKEN, runner registration and one dry-run round trip). Never prints the token.
# Run from the repository root:  bash scripts/mac/join_check.sh
set -u
cd "$(dirname "$0")/../.." || exit 2
PY=".venv/bin/python"
if [ ! -x "$PY" ]; then PY="python3"; fi
exec "$PY" scripts/join_fleet_check.py "$@"
