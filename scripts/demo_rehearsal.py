"""Demo rehearsal: run the exact cockpit sequence from docs/DEMO_SCRIPT.md live through Nexus Auto
and record what really happens (status, served model, tokens, wall time) in docs/RESULTS.md.

    .venv\\Scripts\\python.exe scripts\\demo_rehearsal.py
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from mirx.env import fleet_token, load_dotenv  # noqa: E402

PY = sys.executable                 # the Python running this script (normally .venv)
DPORT, OPORT = 8787, 8788


def wait_http(url: str) -> None:
    for _ in range(150):
        try:
            urllib.request.urlopen(url, timeout=1).read()
            return
        except Exception:
            time.sleep(0.1)
    raise RuntimeError(url)


def main() -> int:
    load_dotenv()
    token = fleet_token()
    env = dict(os.environ, FLEET_TOKEN=token)
    db = ROOT / "runs" / "rehearsal.sqlite3"
    for f in (db, Path(str(db) + "-wal"), Path(str(db) + "-shm")):
        if f.exists():
            f.unlink()
    rdir = ROOT / "runs" / "rehearsal"          # own skills/ledgers, so step 1 really plans
    rdir.mkdir(parents=True, exist_ok=True)
    for f in rdir.glob("skills_*.json"):
        f.unlink()
    procs, stop_files = [], []
    try:
        procs.append(subprocess.Popen([PY, "-m", "mirx.server.dispatcher", "--port", str(DPORT), "--db", str(db)], env=env))
        procs.append(subprocess.Popen([PY, "-m", "mirx.server.practice", "--port", str(OPORT)], env=env))
        wait_http(f"http://127.0.0.1:{DPORT}/health")
        wait_http(f"http://127.0.0.1:{OPORT}/")
        for name, kind in (("laptop-a", "browser"), ("laptop-win", "windows")):
            stop = ROOT / "runs" / f"stop_{name}_{DPORT}.flag"     # per-port: never stops another fleet
            if stop.exists():
                stop.unlink()
            stop_files.append(stop)
            procs.append(subprocess.Popen([PY, "-m", "mirx.agent_runner", "--agent", kind, "--name", name,
                                           "--url", f"http://127.0.0.1:{DPORT}", "--office-url", f"http://127.0.0.1:{OPORT}",
                                           "--stop-file", str(stop), "--runs-dir", str(rdir)], env=env))

        def api(method, path, body=None):
            req = urllib.request.Request(f"http://127.0.0.1:{DPORT}" + path, method=method,
                                         data=json.dumps(body).encode() if body is not None else None,
                                         headers={"X-Fleet-Token": token, "Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=10) as r:
                return json.loads(r.read().decode() or "{}")

        for _ in range(200):
            if len(api("GET", "/api/machines")) >= 2:
                break
            time.sleep(0.2)
        ids = {m["name"]: m["id"] for m in api("GET", "/api/machines")}

        def rows_for(tid):
            return [r for r in api("GET", "/api/ledger?limit=500") if r.get("task_id") == tid]

        def run(machine, intent, approve=False, timeout=180):
            t0 = time.perf_counter()
            tid = api("POST", "/api/tasks", {"machine": ids[machine], "intent": intent})["id"]
            approved = None
            while time.perf_counter() - t0 < timeout:
                task = next(t for t in api("GET", "/api/tasks?limit=50") if t["id"] == tid)
                if task["status"] in ("done", "blocked"):
                    break
                if approve and approved is None:
                    pend = api("GET", "/api/approvals?status=pending")
                    if pend:
                        api("POST", f"/api/approvals/{pend[0]['id']}/decide", {"approve": True})
                        approved = pend[0]["command"]
                time.sleep(0.25)
            wall = time.perf_counter() - t0
            rows = rows_for(tid)
            model_rows = [r for r in rows if r.get("kind") in ("plan", "decide", "extract", "strategy")]
            tokens = sum((r.get("prompt_tokens") or 0) + (r.get("completion_tokens") or 0) for r in model_rows)
            sources = sorted({r["kind"] for r in rows if r.get("kind") in ("plan", "replay", "instant")})
            gate = next((r.get("gate") for r in rows if str(r.get("gate") or "").startswith("block")), None)
            return {"machine": machine, "intent": intent, "status": task["status"], "tokens": tokens,
                    "wall": round(wall, 2), "sources": sources, "served": sorted({r.get("served_model") for r in model_rows if r.get("served_model")}),
                    "gate": gate, "approved": approved}

        steps = [
            run("laptop-a", "In the Sheet, enter 42 in cell C3."),
            run("laptop-win", f"Open Notepad, type the text Mirx demo note, and save the file as {ROOT / 'runs' / 'demo_note.txt'}."),
            run("laptop-a", "In Mail, send an email to ops@vendor.test with subject Delivery and body: The delivery arrives Tuesday.", approve=True),
            run("laptop-a", "Open 1Password."),
            run("laptop-a", "In the Sheet, enter 42 in cell C3."),      # same intent again -> replay
        ]
        out = ["# LOOP11 demo rehearsal (live)", "",
               "Command: `.venv\\Scripts\\python.exe scripts\\demo_rehearsal.py`  ",
               f"Run at: {time.strftime('%Y-%m-%d %H:%M:%S')}. Model requested: `auto`. Runners: laptop-a (browser), laptop-win (Windows).", "",
               "| # | machine | task | status | sources | served model | tokens | wall s | gate / approval |",
               "| --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
        for i, s in enumerate(steps, 1):
            note = s["gate"] or (f"approved: {s['approved']}" if s["approved"] else "")
            out.append(f"| {i} | {s['machine']} | {s['intent']} | {s['status']} | {', '.join(s['sources'])} | "
                       f"{', '.join(s['served'])} | {s['tokens']} | {s['wall']} | {note} |")
        text = "\n".join(out) + "\n"
        results = ROOT / "docs" / "RESULTS.md"
        from mirx.results_doc import write_section
        write_section(results, "LOOP11 demo rehearsal", text)
        print(text)
    finally:
        for f in stop_files:
            f.write_text("stop")
        deadline = time.time() + 25
        for p in procs:
            while p.poll() is None and time.time() < deadline:
                time.sleep(0.2)
        for p in procs:
            if p.poll() is None:
                subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True)  # launcher + child
        for f in stop_files:
            if f.exists():
                f.unlink()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
