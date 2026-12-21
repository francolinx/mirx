"""Capture a 390 px cockpit screenshot with three machines working at once (live Nexus Auto).

    .venv\\Scripts\\python.exe scripts\\cockpit_shot.py

Starts dispatcher + Practice Office + 2 browser runners + 1 Windows runner as subprocesses, sends
three tasks together, screenshots the cockpit mid-flight and after, then stops everything cleanly.
Saves docs/figures/cockpit_parallel_390.png and docs/figures/cockpit_parallel_after_390.png.
"""

from __future__ import annotations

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
DPORT, OPORT = 8785, 8786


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
    db = ROOT / "runs" / "shot.sqlite3"
    for f in (db, Path(str(db) + "-wal"), Path(str(db) + "-shm")):
        if f.exists():
            f.unlink()
    procs = []
    stop_files = []
    try:
        procs.append(subprocess.Popen([PY, "-m", "mirx.server.dispatcher", "--port", str(DPORT), "--db", str(db)], env=env))
        procs.append(subprocess.Popen([PY, "-m", "mirx.server.practice", "--port", str(OPORT)], env=env))
        wait_http(f"http://127.0.0.1:{DPORT}/health")
        wait_http(f"http://127.0.0.1:{OPORT}/")
        for name, kind in (("laptop-a", "browser"), ("laptop-b", "browser"), ("laptop-win", "windows")):
            stop = ROOT / "runs" / f"stop_{name}_{DPORT}.flag"     # per-port: never stops another fleet
            if stop.exists():
                stop.unlink()
            stop_files.append(stop)
            procs.append(subprocess.Popen([PY, "-m", "mirx.agent_runner", "--agent", kind, "--name", name,
                                           "--url", f"http://127.0.0.1:{DPORT}", "--office-url", f"http://127.0.0.1:{OPORT}",
                                           "--stop-file", str(stop), "--runs-dir", str(ROOT / "runs" / "shot")], env=env))
        import json

        def api(method, path, body=None):
            req = urllib.request.Request(f"http://127.0.0.1:{DPORT}" + path, method=method,
                                         data=json.dumps(body).encode() if body is not None else None,
                                         headers={"X-Fleet-Token": token, "Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=10) as r:
                return json.loads(r.read().decode() or "{}")

        for _ in range(200):
            ms = api("GET", "/api/machines")
            if len(ms) >= 3:
                break
            time.sleep(0.2)
        ids = {m["name"]: m["id"] for m in api("GET", "/api/machines")}
        jobs = [(ids["laptop-a"], "In the Sheet, enter 11 in cell A1."),
                (ids["laptop-b"], "In the Sheet, enter 22 in cell B2."),
                (ids["laptop-win"], "Open Calculator and compute 6 times 7.")]
        from playwright.sync_api import sync_playwright
        fig = ROOT / "docs" / "figures"
        with sync_playwright() as pw:
            br = pw.chromium.launch()
            page = br.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=2)
            page.goto(f"http://127.0.0.1:{DPORT}/?token={token}", wait_until="domcontentloaded")
            page.wait_for_selector(".machine", timeout=10000)
            for m, intent in jobs:
                api("POST", "/api/tasks", {"machine": m, "intent": intent})
            # mid-flight: wait until steps from at least two machines are visible
            for _ in range(120):
                page.wait_for_timeout(250)
                names = page.eval_on_selector_all(".step .model", "els => els.map(e => e.innerText).join(' ')")
                if "laptop-a" in names and ("laptop-win" in names or "laptop-b" in names):
                    break
            page.screenshot(path=str(fig / "cockpit_parallel_390.png"), full_page=False)
            for _ in range(200):
                tasks = {t["id"]: t["status"] for t in api("GET", "/api/tasks?limit=20")}
                if all(tasks.get(tid) in ("done", "blocked") for _, tid in [(0, t["id"]) for t in api("GET", "/api/tasks?limit=20") if t["intent"] in [j[1] for j in jobs]]):
                    break
                time.sleep(0.3)
            page.wait_for_timeout(1800)
            page.screenshot(path=str(fig / "cockpit_parallel_after_390.png"), full_page=False)
            br.close()
        print("saved docs/figures/cockpit_parallel_390.png and cockpit_parallel_after_390.png")
        for t in api("GET", "/api/tasks?limit=20"):
            print(" ", t["intent"], "->", t["status"])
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
