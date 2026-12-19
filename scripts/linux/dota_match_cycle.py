"""P5 loop (built on the laptop for the Spark, simulator only): one run of the Morphling mid match
at 10x with real Nexus decisions through the bridge's own HTTP endpoint.

    .venv\\Scripts\\python.exe scripts\\linux\\dota_match_cycle.py [--speed 10] [--no-write]

Every 2 game-seconds the script POSTs the team table to the bridge's /intent endpoint (the way the
bot script will); the bridge answers at once from the last decision and decides in the background
(kind strategy). The watcher detectors run on the same team table. Reports bot requests answered,
distinct intents delivered, decisions made by `auto`, fallback count, latency, tokens and cost, and
writes one table to docs/RESULTS.md.
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from fastapi.testclient import TestClient  # noqa: E402

from mirx.dota import bridge  # noqa: E402
from mirx.dota.gsi_sim import morphling_mid_samples  # noqa: E402
from mirx.dota.watcher import Watcher  # noqa: E402
from mirx.env import load_dotenv  # noqa: E402
from mirx.ledger import Ledger, summarize  # noqa: E402
from mirx.results_doc import write_section  # noqa: E402
from mirx.router import Router  # noqa: E402

TOKEN = "cycle-bot-token"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--speed", type=float, default=10.0)
    ap.add_argument("--interval", type=float, default=5.0, help="wall seconds between decisions")
    ap.add_argument("--no-write", action="store_true")
    args = ap.parse_args()
    load_dotenv()
    out = ROOT / "runs" / "dota" / "morphling-mid-sim"
    out.mkdir(parents=True, exist_ok=True)
    led_path = out / "cycle_ledger.jsonl"
    led_path.unlink(missing_ok=True)
    router = Router(Ledger(led_path, machine="dota-cycle"))
    strategist = bridge.Strategist(router, router.ledger, min_interval_s=args.interval, task_id="dota-cycle")
    app = bridge.create_app(TOKEN, strategist)
    client = TestClient(app)
    samples = morphling_mid_samples()
    w = Watcher()
    alerts = []
    requests = answered = 0
    intents_seen = []
    answer_ms = []
    t0 = time.time()
    try:
        for i, s in enumerate(samples):
            for a in w.on_table(s["clock"], s["team"]):
                alerts.append((a["t"], a["text"]))
            if i % 2 == 0:                       # one bot request every 2 game-seconds
                requests += 1
                body = {"kind": "intent", "clock": s["clock"], "team": s["team"],
                        "hero": s["player"].get("hero"), "player": s["player"].get("player"),
                        "events": s.get("events") or []}
                ts = time.perf_counter()
                r = client.post("/intent", json=body, headers={"X-Bot-Token": TOKEN})
                answer_ms.append((time.perf_counter() - ts) * 1000.0)
                if r.status_code == 200:
                    answered += 1
                    data = r.json()
                    intents_seen.append(data.get("intent"))
            time.sleep(max(0.0, 1.0 / args.speed))
        strategist.wait_idle(timeout=60)
    finally:
        pass
    wall = round(time.time() - t0, 1)
    st = strategist.stats()
    rows = [json.loads(l) for l in led_path.read_text(encoding="utf-8").splitlines() if l.strip()]
    model_rows = [r for r in rows if r.get("kind") == "strategy"]
    total = summarize(model_rows)
    lat = [r["latency_ms"] for r in model_rows if r.get("latency_ms") is not None]
    tokens = sum((r.get("prompt_tokens") or 0) + (r.get("completion_tokens") or 0) for r in model_rows)
    costs = [r.get("cost_usd") for r in model_rows]
    cost = round(sum(costs), 6) if costs and all(c is not None for c in costs) else None
    changes = sum(1 for a, b in zip(intents_seen, intents_seen[1:]) if a != b)
    lines = [
        f"Command: `.venv\\Scripts\\python.exe scripts\\linux\\dota_match_cycle.py --speed {args.speed:g}` on the Windows "
        f"laptop, {date.today().isoformat()}, live `auto`. **Built on the laptop for the Spark, simulator only**: the "
        f"scripted Morphling mid match (S-P1, 15 minutes) played at {args.speed:g}x through the bridge's own HTTP "
        f"endpoint; a bot request every 2 game-seconds; the bridge answers at once from the last decision and decides "
        f"in the background (kind strategy, at most one decision every {args.interval:g} wall seconds). The watcher "
        f"detectors ran on the same team table.", "",
        "| Measure | Value |",
        "| --- | --- |",
        f"| Wall time for the 15-minute match | {wall} s ({args.speed:g}x) |",
        f"| Bot requests answered at once | {answered}/{requests} |",
        f"| Median answer time | {statistics.median(answer_ms):.1f} ms |",
        f"| Distinct intents delivered | {len(set(intents_seen))} ({changes} changes) |",
        f"| Decisions by `auto` | {len(model_rows)} (valid {st.get('valid', 0)}, fallbacks {st.get('fallbacks', 0)}) |",
        f"| Decision latency | median {int(statistics.median(lat)) if lat else 0} ms, max {int(max(lat)) if lat else 0} ms |",
        f"| Tokens / cost (list) | {tokens} / ${cost} |",
        f"| Watcher alerts | {len(alerts)}: " + ", ".join(f"{t // 60}:{t % 60:02d} {x}" for t, x in alerts) + " |",
    ]
    body = "\n".join(lines)
    print(body)
    if not args.no_write:
        write_section(ROOT / "docs" / "RESULTS.md",
                      "Morphling mid match cycle at 10x (P5 loop, built on the laptop for the Spark, simulator only)", body)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
