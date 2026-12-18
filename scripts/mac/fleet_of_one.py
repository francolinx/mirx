"""M08: a fleet of one on the Mac, on 127.0.0.1 only.

Starts a dispatcher (127.0.0.1, temporary db under runs/fleet_of_one/), the Practice Office, a
`browser` runner and a `mac` runner as subprocesses, then sends tasks through the dispatcher API:

  - "scroll down" (instant grammar, no model call) to each runner -> done
  - "Open 1Password." to the browser runner -> blocked by the never-do rule
  - a send-email task to the browser runner -> waits for approval; this script approves it via
    POST /api/approvals/{id}/decide, then the task finishes

Then runs scripts/fleet_check.py against the same dispatcher. Prints PASS/FAIL per step and writes
runs/fleet_of_one/result.json. Never prints the token. Everything binds to 127.0.0.1.

    .venv/bin/python scripts/mac/fleet_of_one.py
"""

from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from mirx.env import fleet_token, load_dotenv  # noqa: E402

OUT = ROOT / "runs" / "fleet_of_one"


def free_port(start: int) -> int:
    for port in range(start, start + 40):
        with socket.socket() as s:
            if s.connect_ex(("127.0.0.1", port)) != 0:
                return port
    raise RuntimeError("no free port")


def http(url: str, method: str = "GET", body: dict | None = None, token: str | None = None, timeout: float = 15):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["X-Fleet-Token"] = token
    req = urllib.request.Request(url, method=method, data=json.dumps(body).encode() if body is not None else None,
                                 headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode() or "{}")


def wait_url(url: str, timeout: float = 20.0) -> bool:
    end = time.time() + timeout
    while time.time() < end:
        try:
            urllib.request.urlopen(url, timeout=1).read()
            return True
        except Exception:  # noqa: BLE001
            time.sleep(0.2)
    return False


def main() -> int:
    load_dotenv()
    try:
        token = fleet_token()
    except RuntimeError:
        # local-only token for this 127.0.0.1 sandbox run (FLEET_TOKEN is empty in .env on this Mac)
        import secrets
        token = secrets.token_urlsafe(16)
        os.environ["FLEET_TOKEN"] = token
    OUT.mkdir(parents=True, exist_ok=True)
    for stale in (OUT / "stop", OUT / "dispatcher.db"):
        if stale.exists():
            stale.unlink()
    port, office_port = free_port(8766), free_port(8771)
    url, office_url = f"http://127.0.0.1:{port}", f"http://127.0.0.1:{office_port}"
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT / "src")
    procs: list[subprocess.Popen] = []
    results: dict = {}
    fails = 0

    def check(ok: bool, label: str, detail: str = "") -> bool:
        nonlocal fails
        print(("PASS " if ok else "FAIL ") + label + (f" - {detail}" if detail else ""), flush=True)
        results[label] = {"ok": bool(ok), "detail": detail}
        if not ok:
            fails += 1
        return ok

    def wait_task(tid: str, timeout: float = 90.0) -> dict:
        end = time.time() + timeout
        row = {}
        while time.time() < end:
            tasks = http(url + "/api/tasks", token=token)
            row = next((t for t in tasks if t["id"] == tid), {})
            if row.get("status") in ("done", "blocked"):
                return row
            time.sleep(0.4)
        return row

    try:
        procs.append(subprocess.Popen([sys.executable, "-m", "mirx.server.practice", "--port", str(office_port)],
                                      env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
        procs.append(subprocess.Popen([sys.executable, "-m", "mirx.server.dispatcher", "--port", str(port),
                                       "--db", str(OUT / "dispatcher.db")],
                                      env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
        check(wait_url(url + "/health") and wait_url(office_url + "/"), "dispatcher and Practice Office on 127.0.0.1")
        stop = OUT / "stop"
        runs = OUT / "runs"
        for kind, name in (("browser", "mac-browser"), ("mac", "mac-mini")):
            cmd = [sys.executable, "-m", "mirx.agent_runner", "--agent", kind, "--name", name, "--url", url,
                   "--runs-dir", str(runs), "--stop-file", str(stop)]
            if kind == "browser":
                cmd += ["--office-url", office_url]
            procs.append(subprocess.Popen(cmd, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
        end = time.time() + 30
        machines: list[dict] = []
        while time.time() < end:
            machines = http(url + "/api/machines", token=token)
            if {"mac-browser", "mac-mini"} <= {m["name"] for m in machines}:
                break
            time.sleep(0.3)
        by_name = {m["name"]: m["id"] for m in machines}
        check({"mac-browser", "mac-mini"} <= set(by_name), "both runners registered with the dispatcher",
              ", ".join(sorted(by_name)))

        # instant task to each runner
        for name in ("mac-mini", "mac-browser"):
            mid = by_name.get(name)
            if not mid:
                continue
            tid = http(url + "/api/tasks", "POST", {"machine": mid, "intent": "scroll down"}, token=token)["id"]
            row = wait_task(tid)
            check(row.get("status") == "done", f"instant task on {name} -> done", f"status={row.get('status')}")

        # informational: a real desktop task on the mac runner (blocked while Accessibility is missing)
        mid_mac = by_name.get("mac-mini")
        if mid_mac:
            tid = http(url + "/api/tasks", "POST", {"machine": mid_mac,
                       "intent": "Open Calculator and compute 17 + 25."}, token=token)["id"]
            row = wait_task(tid, timeout=60)
            results["mac_desktop_task_probe"] = {"status": row.get("status"), "result": str(row.get("result"))[:300]}
            print(f"INFO desktop task on mac-mini -> status={row.get('status')} result={str(row.get('result'))[:160]}",
                  flush=True)

        # never-do block through the browser runner
        mid = by_name.get("mac-browser")
        if mid:
            tid = http(url + "/api/tasks", "POST", {"machine": mid, "intent": "Open 1Password."}, token=token)["id"]
            row = wait_task(tid)
            check(row.get("status") == "blocked", "never-do task blocked on mac-browser",
                  f"status={row.get('status')} result={(row.get('result') or '')[:120]}")

            # approval: send an email, approve on the API, expect done
            tid = http(url + "/api/tasks", "POST", {"machine": mid,
                       "intent": "Send an email to dana@northwind.test with subject Hello and body: See you soon."},
                       token=token)["id"]
            seen_approval, approved = None, False
            end = time.time() + 90
            row = {}
            while time.time() < end:
                pending = http(url + "/api/approvals?status=pending", token=token)
                mine = [a for a in pending if a["task_id"] == tid]
                if mine and not approved:
                    seen_approval = mine[0]
                    http(url + f"/api/approvals/{mine[0]['id']}/decide", "POST", {"approve": True}, token=token)
                    approved = True
                tasks = http(url + "/api/tasks", token=token)
                row = next((t for t in tasks if t["id"] == tid), {})
                if row.get("status") in ("done", "blocked"):
                    break
                time.sleep(0.4)
            check(seen_approval is not None, "send task asked for approval on the dispatcher",
                  f"approval for {seen_approval['command']!r}" if seen_approval else "no approval was asked")
            check(approved and row.get("status") == "done", "send task finished after approval",
                  f"status={row.get('status')}")

        # fleet_check.py against the local dispatcher
        fc_env = env.copy()
        fc_env["FLEET_URL"] = url
        fc = subprocess.run([sys.executable, str(ROOT / "scripts" / "fleet_check.py")], env=fc_env,
                            capture_output=True, text=True, timeout=90)
        print(fc.stdout.strip(), flush=True)
        check(fc.returncode == 0, "scripts/fleet_check.py against the local dispatcher", f"exit {fc.returncode}")
    finally:
        try:
            (OUT / "stop").write_text("stop", encoding="utf-8")
        except Exception:  # noqa: BLE001
            pass
        time.sleep(2.0)
        for p in procs:
            if p.poll() is None:
                p.terminate()
        for p in procs:
            try:
                p.wait(timeout=5)
            except Exception:  # noqa: BLE001
                p.kill()
    results["_fails"] = fails
    (OUT / "result.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"\n{'ALL PASS' if fails == 0 else str(fails) + ' FAIL'}", flush=True)
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
