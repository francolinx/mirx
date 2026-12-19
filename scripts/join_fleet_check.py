"""One command a machine runs to join the fleet: prints PASS or FAIL for the four checks.

    .venv\\Scripts\\python.exe scripts\\join_fleet_check.py

Reads FLEET_URL and FLEET_TOKEN from .env (or the environment). Checks, in order:
  1. the dispatcher is reachable at FLEET_URL
  2. the token is accepted
  3. a runner registers (a temporary mock runner named join-<host>)
  4. one dry-run task round trip completes (instant grammar, no model call)
The last line is exactly `PASS` or `FAIL: <reason>`. Exit code 0 on PASS, 1 on FAIL. Never prints the token.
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

TASK = "scroll down"


def main() -> int:
    load_dotenv()
    url = os.environ.get("FLEET_URL", "").strip()
    token = fleet_token()
    fails: list[str] = []

    def check(ok: bool, label: str, detail: str = "") -> bool:
        print(("ok   " if ok else "FAIL ") + label + (f" - {detail}" if detail else ""))
        if not ok:
            fails.append(label)
        return ok

    if not check(bool(url), "FLEET_URL is set", url or "put FLEET_URL=... in .env"):
        print("FAIL: FLEET_URL is not set")
        return 1
    if not check(bool(token), "FLEET_TOKEN is set", "" if token else "put FLEET_TOKEN=... in .env"):
        print("FAIL: FLEET_TOKEN is not set")
        return 1
    client = DispatcherClient(url, token, timeout=15)
    try:
        import urllib.request
        with urllib.request.urlopen(client.address("/health"), timeout=15) as r:
            r.read()
        check(True, "dispatcher reachable", url)
    except Exception as exc:  # noqa: BLE001 - never print the token
        check(False, "dispatcher reachable", f"{type(exc).__name__}: {str(exc)[:120]}")
        print("FAIL: dispatcher not reachable at FLEET_URL")
        return 1
    try:
        state = client._call("GET", "/api/state")
        check(True, "token accepted", f"{len(state.get('machines', []))} machine(s) registered")
    except Exception as exc:  # noqa: BLE001 - 401 shows here; never print the token
        check(False, "token accepted", f"{type(exc).__name__}: {str(exc)[:120]}")
        print("FAIL: token not accepted")
        return 1
    host = (platform.node() or "join").split(".")[0][:24] or "join"
    name = f"join-{host}"
    runs_dir = ROOT / "runs" / "join_check"
    shutil.rmtree(runs_dir, ignore_errors=True)
    runner = Runner(client, "mock", name, dry_run=True, runs_dir=runs_dir)
    mid = None
    try:
        runner.register()
        mid = runner.machine_id
        check(True, "runner registered", name)
        tid = client._call("POST", "/api/tasks", {"machine": mid, "intent": TASK})["id"]
        runner.loop(once=True, idle_timeout=15)
        row = next((t for t in client._call("GET", "/api/tasks") if t["id"] == tid), None)
        check(bool(row and row["status"] == "done"), "dry-run task round trip",
              f"{TASK!r} -> {row['status'] if row else 'missing'}")
    except Exception as exc:  # noqa: BLE001
        check(False, "runner registered / dry-run task round trip", f"{type(exc).__name__}: {str(exc)[:120]}")
    finally:
        try:
            runner.close()
        except Exception:  # noqa: BLE001
            pass
        if mid:
            try:
                client._call("DELETE", f"/api/machines/{mid}")
            except Exception:  # noqa: BLE001
                pass
        shutil.rmtree(runs_dir, ignore_errors=True)
    print("PASS" if not fails else f"FAIL: {', '.join(fails)}")
    return 0 if not fails else 1


if __name__ == "__main__":
    raise SystemExit(main())
