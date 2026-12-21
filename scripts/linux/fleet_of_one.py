"""S08 fleet of one on the Spark: local dispatcher on 127.0.0.1, a linux runner and a browser runner.

Starts the Practice Office, the dispatcher and both runners as child processes (all on 127.0.0.1),
registers through the API, sends one task to each runner plus a never-do task and an approval-gated
task, checks the results and approval queue, then stops everything it started. Never prints the token.

    .venv/bin/python scripts/linux/fleet_of_one.py
"""

from __future__ import annotations

import json
import os
import secrets
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from mirx.env import fleet_token, load_dotenv  # noqa: E402

PY = sys.executable                 # the Python running this script (normally .venv)
RUNS = ROOT / "runs" / "fleet_of_one"
URL = "http://127.0.0.1:18765"
OFFICE = "http://127.0.0.1:18770"


def call(method: str, path: str, body: dict | None = None):
    req = urllib.request.Request(URL + path, method=method,
                                 data=json.dumps(body).encode() if body is not None else None,
                                 headers={"X-Fleet-Token": fleet_token(), "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"{method} {path} -> {e.code} {e.read()[:200]!r}") from None


def wait_http(url: str, seconds: float = 20) -> None:
    end = time.time() + seconds
    while time.time() < end:
        try:
            urllib.request.urlopen(url, timeout=1).read()
            return
        except Exception:
            time.sleep(0.2)
    raise RuntimeError(f"{url} did not come up")


def wait_task(tid: str, statuses=("done", "blocked", "failed"), seconds: float = 90) -> dict:
    end = time.time() + seconds
    row = None
    while time.time() < end:
        tasks = call("GET", "/api/tasks")
        row = next((t for t in tasks if t["id"] == tid), None)
        if row and row["status"] in statuses:
            return row
        time.sleep(0.5)
    raise RuntimeError(f"task {tid} did not finish: {row}")


def main() -> int:
    load_dotenv()
    if not os.environ.get("FLEET_TOKEN"):
        # Local test only: a random token for this dispatcher and its runners, kept in memory.
        os.environ["FLEET_TOKEN"] = secrets.token_hex(16)
    RUNS.mkdir(parents=True, exist_ok=True)
    db = RUNS / "dispatcher.db"
    if db.exists():
        db.unlink()
    env = dict(os.environ)
    procs: list[subprocess.Popen] = []
    log = open(RUNS / "fleet.log", "w", encoding="utf-8")

    def start(args: list[str]) -> subprocess.Popen:
        p = subprocess.Popen(args, cwd=str(ROOT), env=env, stdout=log, stderr=log)
        procs.append(p)
        return p

    try:
        start([PY, "-m", "mirx.server.practice", "--port", "18770"])
        wait_http(OFFICE + "/")
        start([PY, "-m", "mirx.server.dispatcher", "--host", "127.0.0.1", "--port", "18765", "--db", str(db)])
        wait_http(URL + "/health")
        print("dispatcher and Practice Office are up on 127.0.0.1")

        # Both runners register themselves through the API and stay alive pulling tasks.
        start([PY, "-m", "mirx.agent_runner", "--agent", "linux", "--name", "spark", "--url", URL,
               "--office-url", OFFICE, "--approval-timeout", "60", "--runs-dir", str(RUNS)])
        start([PY, "-m", "mirx.agent_runner", "--agent", "browser", "--name", "spark-browser", "--url", URL,
               "--office-url", OFFICE, "--approval-timeout", "60", "--runs-dir", str(RUNS)])
        lin_id = br_id = None
        end = time.time() + 30
        while time.time() < end and not (lin_id and br_id):
            machines = call("GET", "/api/machines")
            for m in machines:
                if m.get("name") == "spark" and m.get("kind") == "linux":
                    lin_id = m["id"]
                if m.get("name") == "spark-browser" and m.get("kind") == "browser":
                    br_id = m["id"]
            time.sleep(0.3)
        if not (lin_id and br_id):
            raise RuntimeError(f"runners did not register: {call('GET', '/api/machines')}")
        print(f"registered linux runner {lin_id} and browser runner {br_id}")

        results = {}
        t1 = call("POST", "/api/tasks", {"machine": lin_id, "intent": "Open Calculator and compute 17 + 25."})["id"]
        results["linux_done"] = wait_task(t1)
        t2 = call("POST", "/api/tasks", {"machine": lin_id, "intent": "Open Terminal and run ls."})["id"]
        results["linux_never_do"] = wait_task(t2)
        t3 = call("POST", "/api/tasks", {"machine": br_id, "intent": "Open the Sheet and enter 42 in cell C3."})["id"]
        results["browser_done"] = wait_task(t3)
        t4 = call("POST", "/api/tasks", {"machine": br_id, "intent": "Open 1Password."})["id"]
        results["browser_never_do"] = wait_task(t4)

        # Approval-gated: the runner must ask the phone and wait; we deny it like the phone would.
        t5 = call("POST", "/api/tasks", {"machine": br_id,
                                         "intent": "Send an email to dana@northwind.test with subject Hello and body: See you soon."})["id"]
        pending = None
        end = time.time() + 60
        while time.time() < end and pending is None:
            rows = call("GET", "/api/approvals?status=pending")
            pending = next((r for r in rows if r["task_id"] == t5), None)
            time.sleep(0.5)
        if pending is None:
            raise RuntimeError("the approval-gated task never asked for approval")
        print(f"approval asked: {pending['command']!r} ({pending['rule']})")
        call("POST", f"/api/approvals/{pending['id']}/decide", {"approve": False})
        results["browser_approval_denied"] = wait_task(t5)

        for k, row in results.items():
            res = row.get("result") or {}
            if isinstance(res, str):
                try:
                    res = json.loads(res)
                except Exception:
                    res = {}
            print(f"{k}: status={row['status']} result_success={res.get('success')} "
                  f"blocked={(res.get('blocked') or '')[:90]}")
        ok = (results["linux_done"]["status"] == "done"
              and results["browser_done"]["status"] == "done"
              and results["linux_never_do"]["status"] in ("blocked", "done")
              and results["browser_never_do"]["status"] in ("blocked", "done")
              and results["browser_approval_denied"]["status"] != "done")
        (RUNS / "results.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
        print("FLEET OF ONE:", "PASS" if ok else "FAIL")
        return 0 if ok else 1
    finally:
        for p in procs:
            p.terminate()
        for p in procs:
            try:
                p.wait(5)
            except Exception:
                p.kill()
        log.close()


if __name__ == "__main__":
    raise SystemExit(main())
