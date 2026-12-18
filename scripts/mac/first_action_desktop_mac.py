"""Time to first action for the macOS desktop agent on the Mac Mini, live `auto`.

Same five ledger timestamps as scripts/first_action.py and scripts/linux/first_action_desktop.py,
but the runner is `--agent mac` and the tasks are Mac desktop tasks (Calculator sum, TextEdit note
saved in runs/). Starts its own dispatcher on 127.0.0.1 and stops it again.

    .venv/bin/python scripts/mac/first_action_desktop_mac.py [--runs 4]
"""

from __future__ import annotations

import argparse
import json
import os
import secrets
import shutil
import socket
import statistics
import subprocess
import sys
import threading
import time as _time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from mirx.env import load_dotenv  # noqa: E402

RUNS = ROOT / "runs" / "fa_desktop_mac"


def free_port(start: int) -> int:
    for port in range(start, start + 40):
        with socket.socket() as s:
            if s.connect_ex(("127.0.0.1", port)) != 0:
                return port
    raise RuntimeError("no free port")


def http(url: str, method: str = "GET", body: dict | None = None, headers: dict | None = None, timeout: float = 20):
    req = urllib.request.Request(url, method=method,
                                 data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Content-Type": "application/json", **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode() or "{}")


def p90(values):
    s = sorted(values)
    return s[min(len(s) - 1, max(0, int(round(0.9 * (len(s) - 1)))))]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=4)
    ap.add_argument("--port", type=int, default=18793)
    args = ap.parse_args()
    load_dotenv()
    token = secrets.token_hex(8)
    port = free_port(args.port)
    url = f"http://127.0.0.1:{port}"
    db = RUNS / "fa.db"
    RUNS.mkdir(parents=True, exist_ok=True)
    if db.exists():
        db.unlink()
    runs_dir = RUNS / "runner"
    shutil.rmtree(runs_dir, ignore_errors=True)
    runs_dir.mkdir(parents=True, exist_ok=True)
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
            _time.sleep(0.05)
    env = dict(os.environ, FLEET_TOKEN=token, PYTHONPATH=str(ROOT / "src"))
    proc = subprocess.Popen([sys.executable, "-m", "mirx.agent_runner", "--agent", "mac", "--name", "mac-fa",
                             "--url", url, "--runs-dir", str(runs_dir), "--stop-file", str(runs_dir / "stop")], env=env)
    H = {"X-Fleet-Token": token}
    records = []
    try:
        mid = None
        for _ in range(200):
            ms = http(url + "/api/machines", headers=H)
            m = next((m for m in ms if m["name"] == "mac-fa" and m["online"]), None)
            if m:
                mid = m["id"]
                break
            _time.sleep(0.1)
        if not mid:
            raise RuntimeError("runner did not register")
        for i in range(args.runs):
            # Every intent is new, so every run is planned live (no replay of a saved skill).
            if i % 2 == 0:
                intent = f"Open Calculator and compute {17 + i} + {25 + i}."
                note = None
            else:
                note = RUNS / f"note_{i}.txt"
                intent = f'Open TextEdit, type the text "Mirx note {40 + i}", and save the file as {note}.'
                if note.exists():
                    note.unlink()
            posted = http(url + "/api/tasks", method="POST", body={"machine": mid, "intent": intent}, headers=H)
            tid = posted["id"]
            status, res = "queued", {}
            end = _time.time() + 90
            while _time.time() < end:
                row = next((t for t in http(url + "/api/tasks", headers=H) if t["id"] == tid), None)
                if row and row["status"] in ("done", "blocked"):
                    status = row["status"]
                    try:
                        res = json.loads(row["result"] or "{}")
                    except Exception:
                        res = {}
                    break
                _time.sleep(0.1)
            rows = [r for r in http(url + "/api/ledger?limit=500", headers=H) if r.get("task_id") == tid]
            timing = {}
            for r in rows:
                for k, v in (r.get("timing") or {}).items():
                    if v is not None:
                        timing[k] = v
            ttfa = ((timing.get("t_first_action") or 0) - (timing.get("t_submit") or 0)) * 1000
            ok = status == "done" and bool(res.get("success"))
            served = sorted({r.get("served_model") for r in rows if r.get("served_model") and r.get("kind") == "plan"})
            tokens = sum(int(r.get("prompt_tokens") or 0) + int(r.get("completion_tokens") or 0) for r in rows)
            cost = sum(float(r.get("cost_usd") or 0.0) for r in rows)
            rec = {"intent": intent, "status": status, "success": ok, "ttfa_ms": round(ttfa),
                   "tokens": tokens, "cost_usd": round(cost, 8), "timing": timing, "served": served,
                   "source": res.get("source"), "blocked": res.get("blocked")}
            records.append(rec)
            print(f"{i + 1}/{args.runs} {status:7} ok={ok} ttfa={ttfa:.0f} ms tok={tokens} {intent[:52]}", flush=True)
        http(url + f"/api/machines/{mid}", method="DELETE", headers=H)
    finally:
        (runs_dir / "stop").write_text("stop", encoding="ascii")
        try:
            proc.wait(timeout=15)
        except subprocess.TimeoutExpired:
            proc.kill()
        srv.should_exit = True
        th.join(timeout=5)
    good = [r["ttfa_ms"] for r in records if r["success"]]
    out = {"runs": len(records), "success": len(good), "median_ttfa_ms": statistics.median(good) if good else None,
           "p90_ttfa_ms": p90(good) if good else None, "records": records}
    (RUNS / "results.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps({k: out[k] for k in ("runs", "success", "median_ttfa_ms", "p90_ttfa_ms")}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
