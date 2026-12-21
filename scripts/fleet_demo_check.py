"""Rehearsal for the multi-machine shot (H09): every expected machine online and doing one sandbox task.

    .venv\\Scripts\\python.exe scripts\\fleet_demo_check.py --expect laptop-a,laptop-win --port 8765
    .venv\\Scripts\\python.exe scripts\\fleet_demo_check.py --expect laptop-win,spark --url https://your-laptop-name.your-tailnet.ts.net

Reads FLEET_URL and FLEET_TOKEN from .env (or the environment; --url and --port override FLEET_URL).
Each expected machine must be online (heartbeat within 30 s). Each gets one task of its own kind:
browser -> a Practice Office Sheet task; windows -> Notepad save; linux -> gedit save; mac -> TextEdit
save; mock -> an instant "scroll down". Prints a table and exits 1 if anything failed. Never prints
the token.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from mirx.env import fleet_token, load_dotenv  # noqa: E402


def job_for(kind: str, name: str) -> str:
    if kind == "browser":
        return "In the Sheet, enter 7 in cell A2."
    if kind == "windows":
        return (f"Open Notepad, type the text fleet check {name}, and save the file as "
                f"{ROOT / 'runs' / f'fleet_check_{name}.txt'}.")
    if kind == "linux":
        return f'Open gedit, type the text "fleet check {name}", and save the file as {ROOT / "runs" / f"fleet_check_{name}.txt"}.'
    if kind == "mac":
        return (f"Open TextEdit, type the text fleet check {name}, and save the file as "
                f"{ROOT / 'runs' / f'fleet_check_{name}.txt'}.")
    return "scroll down"                 # mock / unknown kind: instant, no model call


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--expect", required=True, help="comma-separated machine names that must be online")
    ap.add_argument("--url", default="")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--timeout", type=float, default=120.0, help="max seconds to wait for the tasks")
    ap.add_argument("--wait", type=float, default=30.0, help="max seconds to wait for the machines to be online")
    args = ap.parse_args()
    load_dotenv()
    token = fleet_token()
    url = (args.url or os.environ.get("FLEET_URL") or f"http://127.0.0.1:{args.port}").rstrip("/")
    expected = [n.strip() for n in args.expect.split(",") if n.strip()]

    def api(method: str, path: str, body: dict | None = None):
        req = urllib.request.Request(url + path, method=method,
                                     data=json.dumps(body).encode() if body is not None else None,
                                     headers={"X-Fleet-Token": token, "Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=15) as r:
            return json.loads(r.read().decode() or "{}")

    # 1. wait for every expected machine to be online (30 s heartbeat rule)
    machines: dict[str, dict] = {}
    deadline = time.time() + args.wait
    while time.time() < deadline:
        try:
            machines = {m["name"]: m for m in api("GET", "/api/machines")}
        except Exception:  # noqa: BLE001 - dispatcher may still be starting
            machines = {}
        if all(machines.get(n, {}).get("online") for n in expected):
            break
        time.sleep(0.3)

    rows = []
    for name in expected:
        m = machines.get(name)
        if not m:
            rows.append([name, "-", "no", "not registered", "-", "-"])
        elif not m.get("online"):
            rows.append([name, m.get("kind", "-"), "no (away)", "-", "-", "-"])
        else:
            rows.append([name, m.get("kind", "-"), "yes", job_for(m.get("kind", ""), name), "queued", "-"])
    ok = all(r[2] == "yes" for r in rows)

    # 2. send one task of its own kind to each online expected machine, at once
    sent: dict[str, tuple[str, float]] = {}
    if ok:
        for r in rows:
            name = r[0]
            tid = api("POST", "/api/tasks", {"machine": machines[name]["id"], "intent": r[3]})["id"]
            sent[name] = (tid, time.time())
        # 3. wait for all of them
        end = time.time() + args.timeout
        while time.time() < end:
            tasks = {t["id"]: t for t in api("GET", "/api/tasks?limit=100")}
            if all(tasks.get(tid, {}).get("status") in ("done", "blocked") for tid, _ in sent.values()):
                break
            time.sleep(0.3)
        tasks = {t["id"]: t for t in api("GET", "/api/tasks?limit=100")}
        for r in rows:
            tid, t0 = sent[r[0]]
            t = tasks.get(tid, {})
            r[4] = t.get("status", "missing")
            r[5] = f"{time.time() - t0:.1f}s" if r[4] != "queued" else "timeout"
            ok = ok and r[4] == "done"

    widths = [max(len(str(x)) for x in col) for col in zip(*([["machine", "kind", "online", "task", "status", "time"]] + rows))]
    def fmt(cells):
        return "  ".join(str(c).ljust(w) for c, w in zip(cells, widths))
    print(f"dispatcher: {url}")
    print(fmt(["machine", "kind", "online", "task", "status", "time"]))
    print("  ".join("-" * w for w in widths))
    for r in rows:
        task = r[3] if len(r[3]) <= 60 else r[3][:57] + "..."
        print(fmt([r[0], r[1], r[2], task, r[4], r[5]]))
    print("FLEET DEMO CHECK " + ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
