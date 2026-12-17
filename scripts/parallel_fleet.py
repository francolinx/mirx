"""WP10: parallel fleet on one machine. Three runners (two browser sessions with separate profiles,
one Windows runner) take three tasks at once; the same three tasks then run one after another.

    .venv\\Scripts\\python.exe scripts\\parallel_fleet.py

Writes the measured wall times to docs/RESULTS.md. Uses the live Nexus Auto router.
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

from fleetdive.env import fleet_token, load_dotenv  # noqa: E402

PY = str(ROOT / ".venv" / "Scripts" / "python.exe")
DPORT, OPORT = 8781, 8782


def wait_http(url: str, tries: int = 100) -> None:
    for _ in range(tries):
        try:
            urllib.request.urlopen(url, timeout=1).read()
            return
        except Exception:
            time.sleep(0.1)
    raise RuntimeError(f"not up: {url}")


class Api:
    def __init__(self, base: str, token: str):
        self.base, self.token = base, token

    def __call__(self, method: str, path: str, body=None):
        req = urllib.request.Request(self.base + path, method=method,
                                     data=json.dumps(body).encode() if body is not None else None,
                                     headers={"X-Fleet-Token": self.token, "Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=10) as r:
            return json.loads(r.read().decode() or "{}")


def submit_and_wait(api: Api, jobs: list[tuple[str, str]], timeout: float = 240.0) -> float:
    t0 = time.perf_counter()
    ids = [api("POST", "/api/tasks", {"machine": m, "intent": i})["id"] for m, i in jobs]
    pending = set(ids)
    while pending and time.perf_counter() - t0 < timeout:
        for t in api("GET", "/api/tasks?limit=50"):
            if t["id"] in pending and t["status"] in ("done", "blocked"):
                pending.discard(t["id"])
        time.sleep(0.25)
    return time.perf_counter() - t0


def main() -> int:
    load_dotenv()
    token = fleet_token()
    env = dict(os.environ, FLEET_TOKEN=token)
    procs = []
    db = ROOT / "runs" / "parallel.sqlite3"
    for f in (db, db.with_suffix(".sqlite3-wal"), db.with_suffix(".sqlite3-shm")):
        if f.exists():
            f.unlink()
    try:
        procs.append(subprocess.Popen([PY, "-m", "fleetdive.server.dispatcher", "--port", str(DPORT),
                                       "--db", str(db)], env=env))
        procs.append(subprocess.Popen([PY, "-m", "fleetdive.server.practice", "--port", str(OPORT)], env=env))
        wait_http(f"http://127.0.0.1:{DPORT}/health")
        wait_http(f"http://127.0.0.1:{OPORT}/")
        url = f"http://127.0.0.1:{DPORT}"
        runners = [("laptop-a", "browser"), ("laptop-b", "browser"), ("laptop-win", "windows")]
        stop_files = []
        for name, kind in runners:
            stop = ROOT / "runs" / f"stop_{name}_{DPORT}.flag"     # per-port: never stops another fleet
            if stop.exists():
                stop.unlink()
            stop_files.append(stop)
            procs.append(subprocess.Popen([PY, "-m", "fleetdive.agent_runner", "--agent", kind, "--name", name,
                                           "--url", url, "--office-url", f"http://127.0.0.1:{OPORT}",
                                           "--stop-file", str(stop)], env=env))
        api = Api(url, token)
        for _ in range(200):
            ms = api("GET", "/api/machines")
            if len(ms) >= 3:
                break
            time.sleep(0.2)
        ids = {m["name"]: m["id"] for m in api("GET", "/api/machines")}
        assert len(ids) >= 3, ids

        jobs = [
            (ids["laptop-a"], "In the Sheet, enter 11 in cell A1."),
            (ids["laptop-b"], "In the Sheet, enter 22 in cell B2."),
            (ids["laptop-win"], "Open Calculator and compute 6 times 7."),
        ]
        seq_jobs = [        # different intents so skill replay does not short-circuit the comparison
            (ids["laptop-a"], "In the Sheet, enter 33 in cell D4."),
            (ids["laptop-b"], "In the Sheet, enter 44 in cell E5."),
            (ids["laptop-win"], "Open Calculator and compute 8 times 9."),
        ]
        # warm-up: one tiny task per browser runner so Chromium launch time is not counted
        for m in (ids["laptop-a"], ids["laptop-b"]):
            api("POST", "/api/tasks", {"machine": m, "intent": "scroll down"})
        time.sleep(3)

        parallel = submit_and_wait(api, jobs)
        time.sleep(1.5)
        sequential = 0.0
        for job in seq_jobs:
            sequential += submit_and_wait(api, [job])
            time.sleep(0.5)

        tasks = {t["id"]: t for t in api("GET", "/api/tasks?limit=50")}
        recent = sorted(tasks.values(), key=lambda t: t["created"])[-6:]
        done = sum(1 for t in recent if t["status"] == "done")
        summary = api("GET", "/api/summary")["total"]
        out = [
            "# WP10: parallel fleet on one machine", "",
            "Command: `.venv\\Scripts\\python.exe scripts\\parallel_fleet.py`  ",
            f"Run at: {time.strftime('%Y-%m-%d %H:%M:%S')}. Model requested: `auto`. Runners: 2 browser sessions "
            "(separate profiles) + 1 Windows runner, all on this laptop.", "",
            "| mode | wall time for the 3 tasks (s) |", "| --- | --- |",
            f"| 3 in parallel | {parallel:.1f} |", f"| 3 in sequence | {sequential:.1f} |",
            "", f"Speed-up: {sequential / parallel:.2f}x. Last 6 task statuses: {done} done.",
            f"Model steps in ledger: {summary['model_steps']}; served models: "
            f"{', '.join(summary['by_model'].keys()) or 'none'}.", "",
        ]
        text = "\n".join(out)
        results = ROOT / "docs" / "RESULTS.md"
        old = results.read_text(encoding="utf-8")
        marker = "\n---\n\n# WP10 parallel fleet\n"
        if marker in old:
            old = old.split(marker)[0]
        results.write_text(old.rstrip() + marker + "\n" + text, encoding="utf-8")
        print(text)
    finally:
        # graceful stop first (runners close their own Notepad/Calculator/Chromium windows), then terminate
        for f in (ROOT / "runs").glob(f"stop_laptop-*_{DPORT}.flag"):
            try:
                f.write_text("stop")
            except Exception:
                pass
        deadline = time.time() + 25
        for p in procs:
            while p.poll() is None and time.time() < deadline:
                time.sleep(0.2)
        for p in procs:
            if p.poll() is None:
                try:
                    p.terminate()
                except Exception:
                    pass
        for f in (ROOT / "runs").glob(f"stop_laptop-*_{DPORT}.flag"):
            try:
                f.unlink()
            except Exception:
                pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
