"""End-to-end proof of the Saturday first-contact kit on the simulator (no Steam, no Dota).

    .venv/bin/python scripts/linux/dota_first_contact_e2e.py [--port 18790]

Starts the real coach page app (coach_page.build_app + live.LiveMatch + Strategist) on 127.0.0.1,
posts the scripted Morphling mid match through the same HTTP routes the game uses (/gsi, /team,
/intent) up to the 4:10 death, waits for the death card, then runs `scripts/linux/dota_first_contact.py
--url http://127.0.0.1:<port>` as a subprocess while posting the next seconds at real speed so the
"one sample a second" line sees growth. Live `auto` for the one review. Prints the first-contact
report and exits 0 when every line is PASS or WARN (no FAIL).
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts" / "linux"))

from mirx.dota import bridge, gsi, memory  # noqa: E402
from mirx.dota.gsi_sim import morphling_mid_samples  # noqa: E402
from mirx.dota.live import LiveMatch  # noqa: E402
from mirx.env import load_dotenv  # noqa: E402
from mirx.ledger import Ledger  # noqa: E402
from mirx.router import Router  # noqa: E402

import coach_page  # noqa: E402

GSI_TOKEN, BOT_TOKEN = "fc-e2e-gsi", "fc-e2e-bot"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=18790)
    args = ap.parse_args()
    load_dotenv()
    import uvicorn
    root = ROOT / "runs" / "dota"
    root.mkdir(parents=True, exist_ok=True)
    (root / "first_post.json").unlink(missing_ok=True)
    led = Ledger(ROOT / "runs" / "dota_first_contact_e2e_ledger.jsonl", machine="dota-fc-e2e")
    router = Router(led)
    mem = memory.GameMemory(root=root)
    live = LiveMatch(router, led, root=root, memory=mem).start()
    store = gsi.StateStore(memory=mem, on_post=live.on_post)
    store.live = live
    strategist = bridge.Strategist(router, led, min_interval_s=5.0, task_id="fc-e2e")
    service = coach_page.CoachService(router, led, store, strategist)
    app = coach_page.build_app(GSI_TOKEN, BOT_TOKEN, service, store, strategist)
    base = f"http://127.0.0.1:{args.port}"
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=args.port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    for _ in range(50):
        if server.started:
            break
        time.sleep(0.1)
    if not server.started:
        print("server did not start")
        return 1
    import json

    def post(path: str, body: dict, headers: dict | None = None) -> None:
        data = json.dumps(body).encode()
        req = urllib.request.Request(base + path, data=data, method="POST",
                                     headers={"Content-Type": "application/json", **(headers or {})})
        with urllib.request.urlopen(req, timeout=5) as r:
            r.read()

    samples = morphling_mid_samples()
    use = [s for s in samples if s["clock"] <= 259]
    t0 = time.time()
    for i, s in enumerate(use):
        post(f"/gsi?token={GSI_TOKEN}", s["player"])
        post("/team", {"clock": s["clock"], "rows": s["team"]}, {"X-Bot-Token": BOT_TOKEN})
        if i % 4 == 0:                       # bots ask every 2 game-seconds
            post("/intent", {"token": BOT_TOKEN, "clock": s["clock"], "state": {"clock": s["clock"]}},
                 {"X-Bot-Token": BOT_TOKEN})
        time.sleep(0.05)                     # 20x
    # wait for the death card (window closes 5 s after the death at 4:10 + review time)
    deadline = time.time() + 60
    card = False
    while time.time() < deadline:
        with urllib.request.urlopen(base + "/status", timeout=5) as r:
            st = json.loads(r.read().decode())
        if st.get("deaths"):
            card = True
            break
        time.sleep(0.2)
    print(f"card on /status after {time.time() - t0:.1f} s wall (20x): {card}", flush=True)
    # run first contact while the next seconds arrive at real speed
    proc = subprocess.Popen([sys.executable, str(ROOT / "scripts" / "linux" / "dota_first_contact.py"),
                             "--url", base], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    for s in [x for x in samples if 260 <= x["clock"] <= 268]:
        time.sleep(1.0)
        post(f"/gsi?token={GSI_TOKEN}", s["player"])
        post("/team", {"clock": s["clock"], "rows": s["team"]}, {"X-Bot-Token": BOT_TOKEN})
        post("/intent", {"token": BOT_TOKEN, "clock": s["clock"], "state": {"clock": s["clock"]}},
             {"X-Bot-Token": BOT_TOKEN})
    out, _ = proc.communicate(timeout=30)
    print(out)
    print(f"first_contact exit code: {proc.returncode}")
    server.should_exit = True
    thread.join(timeout=5)
    return 0 if proc.returncode == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
