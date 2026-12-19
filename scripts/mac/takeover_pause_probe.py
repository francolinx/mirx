"""Part E1 end-to-end on the Mac through the real runner + dispatcher: a task is submitted to the
mac runner (which starts MacTakeoverWatch), a second process posts an untagged mouse move at the
HID tap (what a physical mouse move produces), and the task must pause with state
`paused_by_user` before its first action. Run: .venv/bin/python scripts/mac/takeover_pause_probe.py
"""

from __future__ import annotations

import json
import os
import pathlib
import secrets
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
RUNS = ROOT / "runs" / "takeover_pause"


def free_port(start: int) -> int:
    for port in range(start, start + 40):
        with socket.socket() as s:
            if s.connect_ex(("127.0.0.1", port)) != 0:
                return port
    raise RuntimeError("no free port")


def http(url, method="GET", body=None, headers=None, timeout=20):
    req = urllib.request.Request(url, method=method,
                                 data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Content-Type": "application/json", **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode() or "{}")


def main() -> int:
    from mirx.env import load_dotenv
    load_dotenv()
    token = secrets.token_hex(8)
    port = free_port(18795)
    url = f"http://127.0.0.1:{port}"
    RUNS.mkdir(parents=True, exist_ok=True)
    db = RUNS / "dispatcher.db"
    if db.exists():
        db.unlink()
    runner_dir = RUNS / "runner"
    shutil.rmtree(runner_dir, ignore_errors=True)
    runner_dir.mkdir(parents=True, exist_ok=True)
    from mirx.server.dispatcher import create_app
    import uvicorn
    srv = uvicorn.Server(uvicorn.Config(create_app(db_path=db, token=token), host="127.0.0.1", port=port, log_level="error"))
    th = threading.Thread(target=srv.run, daemon=True)
    th.start()
    for _ in range(100):
        try:
            urllib.request.urlopen(url + "/health", timeout=1).read()
            break
        except Exception:
            time.sleep(0.05)
    env = dict(os.environ, FLEET_TOKEN=token, PYTHONPATH=str(ROOT / "src"))
    proc = subprocess.Popen([sys.executable, "-m", "mirx.agent_runner", "--agent", "mac", "--name", "mac-takeover",
                             "--url", url, "--runs-dir", str(runner_dir), "--stop-file", str(runner_dir / "stop")],
                            env=env)
    H = {"X-Fleet-Token": token}
    result = {"paused": False, "state": None, "blocked": None}
    try:
        mid = None
        for _ in range(200):
            ms = http(url + "/api/machines", headers=H)
            m = next((m for m in ms if m["name"] == "mac-takeover" and m["online"]), None)
            if m:
                mid = m["id"]
                break
            time.sleep(0.1)
        if not mid:
            print("FAIL: runner did not register")
            return 1
        posted = http(url + "/api/tasks", method="POST",
                      body={"machine": mid, "intent": "Open Calculator and compute 17 + 25."}, headers=H)
        tid = posted["id"]
        time.sleep(0.35)          # let the runner pull it and start observing
        poster = ("import Quartz, time\n"
                  "ev = Quartz.CGEventCreateMouseEvent(None, Quartz.kCGEventMouseMoved, (700.0, 420.0), Quartz.kCGMouseButtonLeft)\n"
                  "Quartz.CGEventPost(Quartz.kCGHIDEventTap, ev)\n"
                  "time.sleep(0.05)\n")
        subprocess.run([sys.executable, "-c", poster], check=True, timeout=10)
        end = time.time() + 20
        while time.time() < end:
            row = next((t for t in http(url + "/api/tasks", headers=H) if t["id"] == tid), None)
            if row and row["status"] in ("done", "blocked"):
                try:
                    res = json.loads(row["result"] or "{}")
                except Exception:
                    res = {}
                result = {"paused": res.get("state") == "paused_by_user", "state": res.get("state"),
                          "blocked": res.get("blocked"), "executed": res.get("executed")}
                break
            time.sleep(0.1)
        http(url + f"/api/machines/{mid}", method="DELETE", headers=H)
    finally:
        (runner_dir / "stop").write_text("stop", encoding="ascii")
        try:
            proc.wait(timeout=15)
        except subprocess.TimeoutExpired:
            proc.kill()
        srv.should_exit = True
        th.join(timeout=5)
    (RUNS / "result.json").write_text(json.dumps(result, indent=2))
    print(json.dumps(result))
    return 0 if result["paused"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
