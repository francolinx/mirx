"""Live mode on Linux through the real runner and dispatcher (local, 127.0.0.1 only).

Starts a local dispatcher, builds a plain `Runner` for a `LinuxAgent` (the runner binds its router
to the agent since hub HLOOP29), sends one desktop task, and checks that live frames streamed to
Nexus during the task and reached the dispatcher ledger and summary (the cockpit's live tile data).

    .venv/bin/python scripts/linux/live_fleet_check.py

Writes runs/live_fleet.json and prints PASS/FAIL. Never prints a token.
"""

from __future__ import annotations

import json
import os
import secrets
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from mirx.agent_runner import DispatcherClient, Runner  # noqa: E402
from mirx.env import load_dotenv  # noqa: E402

PY = sys.executable                 # the Python running this script (normally .venv)
RUNS = ROOT / "runs" / "live_fleet"
URL = "http://127.0.0.1:18766"


def call(method: str, path: str, body: dict | None = None, token: str = ""):
    req = urllib.request.Request(URL + path, method=method,
                                 data=json.dumps(body).encode() if body is not None else None,
                                 headers={"X-Fleet-Token": token, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read() or b"{}")


def main() -> int:
    load_dotenv()
    token = os.environ.get("FLEET_TOKEN") or secrets.token_hex(16)
    os.environ["FLEET_TOKEN"] = token
    RUNS.mkdir(parents=True, exist_ok=True)
    db = RUNS / "dispatcher.db"
    if db.exists():
        db.unlink()
    skills = RUNS / "skills_spark-live.json"
    if skills.exists():
        skills.unlink()                  # fresh run, not a replay: the task takes the full planner path
    log = open(RUNS / "dispatcher.log", "w", encoding="utf-8")
    proc = subprocess.Popen([PY, "-m", "mirx.server.dispatcher", "--host", "127.0.0.1", "--port", "18766",
                             "--db", str(db)], cwd=str(ROOT), env=dict(os.environ), stdout=log, stderr=log)
    result: dict = {"date": time.strftime("%Y-%m-%d %H:%M:%S"), "machine": __import__("socket").gethostname()}
    try:
        end = time.time() + 20
        while time.time() < end:
            try:
                urllib.request.urlopen(URL + "/health", timeout=1).read()
                break
            except Exception:
                time.sleep(0.2)
        runner = Runner(DispatcherClient(URL, token), "linux", "spark-live", dry_run=False, runs_dir=RUNS)
        th = threading.Thread(target=runner.loop, kwargs={"once": True, "idle_timeout": 90}, daemon=True)
        th.start()
        mid = None
        end = time.time() + 30
        while time.time() < end and mid is None:
            for m in call("GET", "/api/machines", token=token):
                if m.get("name") == "spark-live":
                    mid = m["id"]
            time.sleep(0.2)
        if mid is None:
            raise RuntimeError("runner did not register")
        t0 = time.time()
        tid = call("POST", "/api/tasks", {"machine": mid, "intent": "Open Calculator and compute 17 + 25. Then clear and compute 6 * 7."}, token=token)["id"]
        th.join(timeout=120)
        wall = round(time.time() - t0, 2)
        tasks = call("GET", "/api/tasks", token=token)
        row = next(t for t in tasks if t["id"] == tid)
        res = row.get("result") or {}
        if isinstance(res, str):
            res = json.loads(res)
        rows = [r for r in call("GET", "/api/ledger?limit=500", token=token) if r.get("task_id") == tid]
        live_rows = [r for r in rows if r.get("command") == "live frame"]
        live_note = next((r for r in rows if r.get("command") == "live screen"), None)
        summary = call("GET", "/api/summary", token=token)
        result.update({
            "task_id": tid, "status": row.get("status"), "success": res.get("success"), "wall_s": wall,
            "live_rows": len(live_rows),
            "live_tokens": sum((r.get("prompt_tokens") or 0) + (r.get("completion_tokens") or 0) for r in live_rows),
            "live_cost_usd": (round(sum(r["cost_usd"] for r in live_rows), 6)
                              if live_rows and all(r.get("cost_usd") is not None for r in live_rows) else None),
            "live_note": live_note.get("note") if live_note else None,
            "agent_last_live": getattr(runner.agent, "last_live", None) if runner.agent else None,
            "summary_live": summary.get("live"),
            "served_models": sorted({r.get("served_model") for r in live_rows if r.get("served_model")}),
        })
        result["pass"] = bool(res.get("success") and len(live_rows) >= 1 and live_note is not None
                              and (summary.get("live") or {}).get("frames", 0) >= 1
                              and result["live_tokens"] > 0)
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except Exception:
            proc.kill()
        log.close()
    (ROOT / "runs" / "live_fleet.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))
    print("LIVE FLEET CHECK:", "PASS" if result.get("pass") else "FAIL")
    return 0 if result.get("pass") else 1


if __name__ == "__main__":
    raise SystemExit(main())
