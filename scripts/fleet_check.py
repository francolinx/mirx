"""Check that this machine can reach a Mirx dispatcher (e.g. over Tailscale Serve).

    .venv\\Scripts\\python.exe scripts\\fleet_check.py

Reads FLEET_URL and FLEET_TOKEN from .env (or the environment), reads /api/state, registers a
temporary mock runner named after this host, runs one dry-run instant task ("scroll down", no
model call), removes itself and prints PASS or FAIL lines. Never prints the token. Exit 1 on FAIL.

FLEET_URL may be http://127.0.0.1:8765 or an https:// host with no port (Tailscale Serve).
"""

from __future__ import annotations

import os
import platform
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from mirx.agent_runner import DispatcherClient, Runner  # noqa: E402
from mirx.env import fleet_token, load_dotenv  # noqa: E402

TASK = "scroll down"            # instant grammar: no model call


def main() -> int:
    load_dotenv()
    url = os.environ.get("FLEET_URL", "").strip()
    token = fleet_token()
    fails = 0

    def check(ok: bool, label: str, detail: str = "") -> bool:
        nonlocal fails
        print(("PASS " if ok else "FAIL ") + label + (f" - {detail}" if detail else ""))
        if not ok:
            fails += 1
        return ok

    if not check(bool(url), "FLEET_URL is set", url if url else "put FLEET_URL=... in .env"):
        return 1
    check(bool(token), "FLEET_TOKEN is set")
    if not token:
        return 1
    client = DispatcherClient(url, token, timeout=15)
    try:
        state = client._call("GET", "/api/state")
        check(True, "dispatcher answers /api/state", f"{len(state.get('machines', []))} machine(s) registered")
    except Exception as exc:  # noqa: BLE001 - report, never print the token
        check(False, "dispatcher answers /api/state", f"{type(exc).__name__}: {exc}")
        return 1

    host = (platform.node() or "check").split(".")[0][:24] or "check"
    name = f"check-{host}"
    runs_dir = ROOT / "runs" / "fleet_check"
    shutil.rmtree(runs_dir, ignore_errors=True)
    runner = Runner(client, "mock", name, dry_run=True, runs_dir=runs_dir)
    mid = None
    try:
        runner.register()
        mid = runner.machine_id
        check(True, "registered a temporary mock runner", name)
        posted = client._call("POST", "/api/tasks", {"machine": mid, "intent": TASK})
        tid = posted["id"]
        runner.loop(once=True, idle_timeout=15)
        tasks = client._call("GET", "/api/tasks")
        row = next((t for t in tasks if t["id"] == tid), None)
        ok = bool(row and row["status"] == "done")
        check(ok, "dry-run instant task completed", f"{TASK!r} -> {row['status'] if row else 'missing'}")
    except Exception as exc:  # noqa: BLE001
        check(False, "dry-run instant task completed", f"{type(exc).__name__}: {exc}")
    finally:
        try:
            runner.close()
        except Exception:  # noqa: BLE001
            pass
        if mid:
            try:
                client._call("DELETE", f"/api/machines/{mid}")
                check(True, "removed the temporary runner")
            except Exception as exc:  # noqa: BLE001
                check(False, "removed the temporary runner", type(exc).__name__)
        shutil.rmtree(runs_dir, ignore_errors=True)
    print("FLEET CHECK " + ("PASS" if fails == 0 else f"FAIL ({fails})"))
    return 0 if fails == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
