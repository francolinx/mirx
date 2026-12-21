"""Check a running scripts\\demo.ps1 fleet end to end (no browser of yours is touched).

    .venv\\Scripts\\python.exe scripts\\demo_check.py [--port 8765]

Waits for the three runners, loads the cockpit in a headless Chromium with a fresh profile, sends
one task to each machine, waits for results and saves runs/demo_check_390.png. Exits 1 on failure.
"""

from __future__ import annotations

import json
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from mirx.env import fleet_token, load_dotenv  # noqa: E402

URL = "http://127.0.0.1:8765"
JOBS = {"laptop-a": "In the Sheet, enter 7 in cell A2.",
        "laptop-b": "Open Calendar.",
        "laptop-win": f"Open Notepad, type the text demo check, and save the file as {ROOT / 'runs' / 'demo_check.txt'}."}


def main() -> int:
    global URL
    if "--port" in sys.argv:
        URL = f"http://127.0.0.1:{sys.argv[sys.argv.index('--port') + 1]}"
    load_dotenv()
    token = fleet_token()

    def api(method, path, body=None):
        req = urllib.request.Request(URL + path, method=method,
                                     data=json.dumps(body).encode() if body is not None else None,
                                     headers={"X-Fleet-Token": token, "Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=10) as r:
            return json.loads(r.read().decode() or "{}")

    ids = {}
    deadline = time.time() + 30          # a closed port can take ~2 s per refused connect on Windows
    while time.time() < deadline:
        try:
            ids = {m["name"]: m["id"] for m in api("GET", "/api/machines") if m.get("online")}
        except Exception:
            pass
        if set(JOBS) <= set(ids):
            break
        time.sleep(0.2)
    print("machines online:", sorted(ids))
    missing = sorted(set(JOBS) - set(ids))
    if missing:
        print("missing machines:", ", ".join(missing),
              "- start the demo first: powershell -ExecutionPolicy Bypass -File scripts\\demo.ps1 -NoBrowser")
        return 1
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        br = pw.chromium.launch()
        page = br.new_page(viewport={"width": 390, "height": 844})
        page.goto(f"{URL}/?token={token}", wait_until="domcontentloaded")
        page.wait_for_selector(".machine", timeout=10000)
        shown = page.eval_on_selector_all(".machine", "els => els.length")
        print("cockpit machines shown:", shown)
        tids = {name: api("POST", "/api/tasks", {"machine": ids[name], "intent": intent})["id"]
                for name, intent in JOBS.items()}
        status = {}
        for _ in range(400):
            status = {t["id"]: t["status"] for t in api("GET", "/api/tasks?limit=20")}
            if all(status.get(t) in ("done", "blocked", "failed") for t in tids.values()):
                break
            time.sleep(0.3)
        page.wait_for_timeout(1500)
        page.screenshot(path=str(ROOT / "runs" / "demo_check_390.png"))
        br.close()
    ok = shown >= 3
    for name, t in tids.items():
        print(f"  {name}: {JOBS[name]!r} -> {status.get(t)}")
        ok = ok and status.get(t) == "done"
    print("DEMO CHECK", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
