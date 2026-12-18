"""Local five-runner fleet rehearsal with live `auto` calls (HLOOP06).

    .venv\\Scripts\\python.exe scripts\\fleet_rehearsal.py [--port 8890]

Starts its own dispatcher + Practice Office on spare ports, then five runners on 127.0.0.1:
laptop-a and laptop-b (browser), laptop-win (Windows desktop), and two mock runners (desktop, spark-check)
that answer the instant "scroll down" task with no model call. Runs scripts/fleet_demo_check.py for the
five expected names, saves docs/figures/cockpit_fleet_live_390.png from a fresh headless Chromium at
390 px, and stops everything. This is a rehearsal on ONE laptop: the real fleet uses the Mac, the Spark
and the desktop PC over Tailscale (docs/fleet/WITH_FRANCO.md).
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from mirx.env import fleet_token, load_dotenv  # noqa: E402

NAMES = ["laptop-a", "laptop-b", "laptop-win", "desktop", "spark-check"]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8890)
    args = ap.parse_args()
    load_dotenv()
    token = fleet_token()
    dport, oport = args.port, args.port + 1
    runs = ROOT / "runs" / f"rehearsal_{dport}"
    shutil.rmtree(runs, ignore_errors=True)
    runs.mkdir(parents=True, exist_ok=True)
    db = runs / "dispatcher.sqlite3"
    env = dict(os.environ, FLEET_TOKEN=token, PYTHONPATH=str(ROOT / "src"))
    url, office = f"http://127.0.0.1:{dport}", f"http://127.0.0.1:{oport}"
    procs = []
    stops = []
    try:
        procs.append(subprocess.Popen([sys.executable, "-m", "mirx.server.dispatcher", "--port", str(dport),
                                       "--db", str(db)], env=env))
        procs.append(subprocess.Popen([sys.executable, "-m", "mirx.server.practice", "--port", str(oport)], env=env))
        time.sleep(1.5)
        for name, kind in [("laptop-a", "browser"), ("laptop-b", "browser"), ("laptop-win", "windows"),
                           ("desktop", "mock"), ("spark-check", "mock")]:
            stop = runs / f"stop_{name}"
            stops.append(stop)
            cmd = [sys.executable, "-m", "mirx.agent_runner", "--agent", kind, "--name", name, "--url", url,
                   "--runs-dir", str(runs), "--stop-file", str(stop)]
            if kind == "browser":
                cmd += ["--office-url", office]
            procs.append(subprocess.Popen(cmd, env=env))
        # the rehearsal check: every expected machine online and one task of its own kind
        check = subprocess.run([sys.executable, str(ROOT / "scripts" / "fleet_demo_check.py"),
                                "--expect", ",".join(NAMES), "--port", str(dport)],
                               env=dict(env, FLEET_URL=url), capture_output=True, text=True, timeout=240)
        print(check.stdout)
        if check.returncode != 0:
            print(check.stderr)
            return 1
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            br = pw.chromium.launch()
            page = br.new_page(viewport={"width": 390, "height": 844})
            page.goto(f"{url}/?token={token}", wait_until="domcontentloaded")
            page.wait_for_selector(".machine", timeout=10000)
            page.wait_for_timeout(1200)
            fig = ROOT / "docs" / "figures" / "cockpit_fleet_live_390.png"
            page.screenshot(path=str(fig), full_page=True)
            br.close()
        print("saved", fig.relative_to(ROOT))
        return 0
    finally:
        for s in stops:
            s.write_text("stop", encoding="ascii")
        time.sleep(3)
        for p in procs:
            if p.poll() is None:
                p.terminate()
        for p in procs:
            try:
                p.wait(timeout=10)
            except subprocess.TimeoutExpired:
                p.kill()


if __name__ == "__main__":
    raise SystemExit(main())
