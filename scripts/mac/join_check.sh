#!/bin/bash
# Saturday kit: join check for the Mac. PASS or FAIL for FLEET_URL, FLEET_TOKEN, runner
# registration and one dry-run round trip against the dispatcher. Never prints the token.
# Run from the repository root:  bash scripts/mac/join_check.sh
set -u
cd "$(dirname "$0")/../.." || exit 2
PY=".venv/bin/python"
if [ ! -x "$PY" ]; then PY="python3"; fi
"$PY" - <<'PY'
import json
import os
import pathlib
import sys
import urllib.error
import urllib.request


def load_env():
    p = pathlib.Path(".env")
    if p.exists():
        for line in p.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def call(url, method="GET", body=None, token=None, timeout=10):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["X-Fleet-Token"] = token
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, method=method, data=data, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode() or "{}")


def line(ok, name, detail=""):
    print(f"{'PASS' if ok else 'FAIL'}: {name}" + (f" ({detail})" if detail else ""))
    return ok


load_env()
url = (os.environ.get("FLEET_URL") or "").strip().rstrip("/")
token = (os.environ.get("FLEET_TOKEN") or "").strip()
ok = True
ok &= line(bool(url), "FLEET_URL is set", url.split("://", 1)[0] + "://..." if url else "missing in .env")
ok &= line(bool(token), "FLEET_TOKEN is set", "value not shown")
if not (url and token):
    print("Result: FAIL (set FLEET_URL and FLEET_TOKEN in .env, then run again)")
    sys.exit(1)

mid = None
try:
    reg = call(f"{url}/api/register", "POST", {
        "name": "mac-join-check", "kind": "mac",
        "system": f"macOS {os.uname().release}", "info": {"check": "join_check"}}, token)
    mid = reg.get("machine_id")
    ok &= line(bool(mid), "runner registration", f"machine_id {mid}")
except Exception as exc:  # noqa: BLE001
    ok &= line(False, "runner registration", f"{type(exc).__name__}: {str(exc)[:120]}")
    mid = None

if mid:
    try:
        task = call(f"{url}/api/tasks", "POST", {"intent": "join check: dry-run round trip", "machine": mid}, token)
        tid = task.get("id")
        pulled = call(f"{url}/api/machines/{mid}/tasks/next", "GET", None, token)
        got = (pulled.get("task") or {}).get("id")
        call(f"{url}/api/tasks/{tid}/result", "POST",
             {"success": True, "result": {"dry_run": True, "state": "done", "note": "join check"}}, token)
        ok &= line(bool(tid) and tid == got, "dry-run round trip", "task queued, pulled, result posted")
    except Exception as exc:  # noqa: BLE001
        ok &= line(False, "dry-run round trip", f"{type(exc).__name__}: {str(exc)[:120]}")
    try:
        call(f"{url}/api/machines/{mid}", "DELETE", None, token)
    except Exception:  # noqa: BLE001
        pass

print("Result: PASS" if ok else "Result: FAIL")
sys.exit(0 if ok else 1)
PY
