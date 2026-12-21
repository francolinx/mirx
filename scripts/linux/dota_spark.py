"""S09: run the Dota coach pipeline on the Spark with simulated data (the game is never launched).

1. Live coach over the synthetic GSI match: gsi.StateStore + coach.LiveCoach, tips through `auto`,
   validator drops anything not in the facts.
2. Strategist bridge over HTTP with the simulator's compact states: cached vs model intent calls.
3. Match review on the saved public match sample.

Writes runs/dota_spark.json and runs/dota/match_review_9149377385.md and prints a summary.

    .venv/bin/python scripts/linux/dota_spark.py
"""

from __future__ import annotations

import json
import os
import secrets
import sys
import threading
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from mirx.dota import bridge, coach, gsi, gsi_sim, review  # noqa: E402
from mirx.env import load_dotenv  # noqa: E402
from mirx.ledger import Ledger, read  # noqa: E402
from mirx.router import Router  # noqa: E402

RUNS = ROOT / "runs"
OUT = RUNS / "dota"
OUT.mkdir(parents=True, exist_ok=True)


def rows_since(led: Ledger, n: int) -> list[dict]:
    return read(led.path)[n:] if led.path.exists() else []


def cost_of(rows: list[dict]):
    model = [r for r in rows if r.get("kind") in ("plan", "decide", "extract", "strategy")]
    if not model:
        return 0.0, 0, []
    if any(r.get("cost_usd") is None for r in model):
        return None, sum((r.get("prompt_tokens") or 0) + (r.get("completion_tokens") or 0) for r in model), \
            sorted({r.get("served_model") for r in model if r.get("served_model")})
    return round(sum(r["cost_usd"] for r in model), 6), \
        sum((r.get("prompt_tokens") or 0) + (r.get("completion_tokens") or 0) for r in model), \
        sorted({r.get("served_model") for r in model if r.get("served_model")})


def part_coach(router: Router, led: Ledger) -> dict:
    store = gsi.StateStore()
    live = coach.LiveCoach(router, led, task_id="dota-live", min_interval_s=0.0, every_n_posts=2)
    tips = []
    for p in gsi_sim.synthetic_match():
        state = store.update(p)
        before = len(led.path.read_text(encoding="utf-8").splitlines()) if led.path.exists() else 0
        tip = live.on_state(state)
        rows = rows_since(led, before)
        tips.append({"clock": state.get("clock"), "tip": tip, "rows": len(rows),
                     "latency_s": round(sum((r.get("latency_ms") or 0) for r in rows) / 1000, 2)})
    cost, tokens, served = cost_of(rows_since(led, 0))
    return {"posts": len(tips), "tips_kept": live.stats.tips, "tips_rejected": live.stats.rejected,
            "rejection_rate": round(live.stats.rejection_rate, 4), "tokens": live.stats.tokens,
            "cost_usd": cost, "served_models": served,
            "tokens_per_tip": round(live.stats.tokens / max(live.stats.tips + live.stats.rejected, 1), 1),
            "tips": tips, "rejected_examples": live.stats.rejected_examples[:3]}


def part_bridge(router: Router, led: Ledger) -> dict:
    import uvicorn
    token = secrets.token_hex(8)
    strat = bridge.Strategist(router, led, min_interval_s=10.0, task_id="dota-bridge")
    app = bridge.create_app(token, strat)
    port = 18761
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error")
    server = uvicorn.Server(config)
    th = threading.Thread(target=server.run, daemon=True)
    th.start()
    for _ in range(100):
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{port}/stats", timeout=1)
            break
        except Exception:
            # 403 still means the server is up
            try:
                req = urllib.request.Request(f"http://127.0.0.1:{port}/stats", headers={"X-Bot-Token": token})
                urllib.request.urlopen(req, timeout=1).read()
                break
            except Exception:
                time.sleep(0.1)
    states = [
        {"clock": 600, "team": "radiant", "gold_advantage": 800, "towers_alive_radiant": 9, "towers_alive_dire": 9,
         "heroes_alive_radiant": 5, "heroes_alive_dire": 5},
        {"clock": 615, "team": "radiant", "gold_advantage": 1200, "towers_alive_radiant": 9, "towers_alive_dire": 9,
         "heroes_alive_radiant": 5, "heroes_alive_dire": 5},
        {"clock": 640, "team": "radiant", "gold_advantage": 4200, "towers_alive_radiant": 9, "towers_alive_dire": 6,
         "heroes_alive_radiant": 5, "heroes_alive_dire": 3},
        {"clock": 655, "team": "radiant", "gold_advantage": 3000, "towers_alive_radiant": 8, "towers_alive_dire": 6,
         "heroes_alive_radiant": 4, "heroes_alive_dire": 4},
        {"clock": 690, "team": "radiant", "gold_advantage": 500, "towers_alive_radiant": 7, "towers_alive_dire": 6,
         "heroes_alive_radiant": 3, "heroes_alive_dire": 5},
    ]
    calls = []
    before = len(led.path.read_text(encoding="utf-8").splitlines()) if led.path.exists() else 0
    for i, st in enumerate(states):
        if i in (2, 4):
            time.sleep(10.2)                     # let the 10 s window pass so the next call reaches the model
        t0 = time.perf_counter()
        req = urllib.request.Request(f"http://127.0.0.1:{port}/intent", method="POST",
                                     data=json.dumps(st).encode(),
                                     headers={"Content-Type": "application/json", "X-Bot-Token": token})
        with urllib.request.urlopen(req, timeout=30) as r:
            ans = json.loads(r.read().decode())
        calls.append({"clock": st["clock"], "gold_advantage": st["gold_advantage"], "intent": ans.get("intent"),
                      "source": ans.get("source"), "latency_s": round(time.perf_counter() - t0, 3),
                      "served_model": ans.get("served_model")})
    rows = rows_since(led, before)
    cost, tokens, served = cost_of(rows)
    server.should_exit = True
    th.join(timeout=5)
    return {"posts": len(calls), "model_calls": strat.calls, "valid_intents": strat.valid,
            "fallbacks": strat.fallbacks, "latencies_s": strat.latencies,
            "median_latency_s": round(sorted(strat.latencies)[len(strat.latencies) // 2], 3) if strat.latencies else None,
            "tokens": tokens, "cost_usd": cost, "served_models": served, "calls": calls}


def part_review(router: Router, led: Ledger) -> dict:
    match = json.loads((ROOT / "samples" / "match_9149377385.json").read_text(encoding="utf-8"))
    heroes, items = review.load_names()
    facts = review.build_timeline(match, heroes, items)
    before = len(led.path.read_text(encoding="utf-8").splitlines()) if led.path.exists() else 0
    t0 = time.perf_counter()
    text, ok, bad = review.make_review(router, facts, task_id="dota-review")
    wall = round(time.perf_counter() - t0, 2)
    rows = rows_since(led, before)
    cost, tokens, served = cost_of(rows)
    fig = OUT / f"match_review_{facts['match_id']}.md"
    fig.write_text(review.render_markdown(text, facts, ok, bad, (served or [""])[0]), encoding="utf-8")
    return {"match_id": facts["match_id"], "timeline_rows": len(facts["timeline"]), "players": len(facts["players"]),
            "validator_passed": ok, "rejected_terms": bad[:10], "tokens": tokens, "cost_usd": cost,
            "served_models": served, "wall_s": wall, "figure": str(fig.relative_to(ROOT))}


def main() -> int:
    load_dotenv()
    led = Ledger(RUNS / "dota_spark.jsonl", machine="strategist")
    if led.path.exists():
        led.path.unlink()
    router = Router(led)
    results = {"date": time.strftime("%Y-%m-%d %H:%M:%S"), "machine": __import__("socket").gethostname(), "user": os.environ.get("USER", "")}
    results["coach"] = part_coach(router, led)
    results["bridge"] = part_bridge(router, led)
    results["review"] = part_review(router, led)
    (RUNS / "dota_spark.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(json.dumps(results, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
