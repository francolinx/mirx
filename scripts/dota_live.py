"""WP14-16 live run on simulated data (the game is never launched): live coach tips, one strategist
call, and a match review of the saved public match. Writes docs/RESULTS.md and docs/figures/.

    .venv\\Scripts\\python.exe scripts\\dota_live.py
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from fleetdive.dota import bridge, coach, gsi, gsi_sim, review  # noqa: E402
from fleetdive.env import load_dotenv  # noqa: E402
from fleetdive.ledger import Ledger, read  # noqa: E402
from fleetdive.router import Router  # noqa: E402


def main() -> int:
    load_dotenv()
    led = Ledger(ROOT / "runs" / "dota_live.jsonl", machine="strategist")
    if led.path.exists():
        led.path.unlink()
    router = Router(led)
    out = ["# Phase D live runs (simulated state; the game is not launched)", "",
           "Command: `.venv\\Scripts\\python.exe scripts\\dota_live.py`  ",
           f"Run at: {time.strftime('%Y-%m-%d %H:%M:%S')}. Model requested: `auto` for every call.", ""]

    # ---- live coach on the synthetic match ----
    store = gsi.StateStore()
    live = coach.LiveCoach(router, led, min_interval_s=0.0, every_n_posts=4)
    tips = []
    for p in gsi_sim.synthetic_match():
        state = store.update(p)
        tip = live.on_state(state)
        if tip:
            tips.append((state.get("clock"), tip))
    out += ["## Live coach (synthetic match, 8 state posts)", "",
            f"- tips kept: {live.stats.tips}; tips rejected by the fact validator: {live.stats.rejected}; "
            f"rejection rate: {live.stats.rejection_rate * 100:.0f}%",
            f"- tokens: {live.stats.tokens}"]
    for clock, tip in tips:
        out.append(f"- [{clock}s] {tip}")
    if live.stats.rejected_examples:
        out += ["- rejected examples: " + " | ".join(live.stats.rejected_examples[:3])]
    out.append("")

    # ---- strategist bridge: one live call ----
    strat = bridge.Strategist(router, led, min_interval_s=10.0)
    state = {"clock": 900, "team": "radiant", "gold_advantage": 4200, "towers_alive_radiant": 9,
             "towers_alive_dire": 6, "heroes_alive_radiant": 5, "heroes_alive_dire": 3}
    r = strat.decide(state)
    out += ["## Strategist bridge (one live call)", "",
            f"- state: `{json.dumps(state)}`",
            f"- answer: intent `{r['intent']}` source `{r['source']}` latency {r.get('latency_s')} s "
            f"served `{r.get('served_model')}`",
            f"- valid intents {strat.valid}, fallbacks {strat.fallbacks}, calls {strat.calls}", ""]

    # ---- match review of the saved public match ----
    match = json.loads((ROOT / "samples" / "match_9149377385.json").read_text(encoding="utf-8"))
    heroes, items = review.load_names()
    facts = review.build_timeline(match, heroes, items)
    before = len(read(led.path))
    text, ok, bad = review.make_review(router, facts)
    rows = read(led.path)[before:]
    served = next((x.get("served_model") for x in rows if x.get("kind") == "strategy"), "")
    fig = ROOT / "docs" / "figures" / f"match_review_{facts['match_id']}.md"
    fig.write_text(review.render_markdown(text, facts, ok, bad, served), encoding="utf-8")
    out += ["## Match review (public match 9149377385, OpenDota)", "",
            f"- saved to `docs/figures/match_review_{facts['match_id']}.md`; served `{served}`; "
            f"validator: {'passed' if ok else 'REJECTED ' + str(bad[:8])}",
            f"- timeline rows: {len(facts['timeline'])}; players: {len(facts['players'])}", ""]
    text_out = "\n".join(out)
    results = ROOT / "docs" / "RESULTS.md"
    old = results.read_text(encoding="utf-8")
    marker = "\n---\n\n# Phase D live runs\n"
    if marker in old:
        old = old.split(marker)[0]
    results.write_text(old.rstrip() + marker + "\n" + text_out, encoding="utf-8")
    print(text_out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
