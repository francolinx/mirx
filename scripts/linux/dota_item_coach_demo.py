"""P5 / S-P6 (built on the laptop for the Spark, simulator only): the item coach on the scripted match.

    .venv\\Scripts\\python.exe scripts\\linux\\dota_item_coach_demo.py [--no-write]

Walks the 15 minutes of the Morphling fixture one sample a second. Causes for a tip: the next
allowed item becomes affordable (gold crosses its cost), health drops under 35% (regeneration and
walk back), the enemy mid has been unseen 8 seconds, and the 5:00 and 10:00 last-hit checkpoints.
At most one tip every 20 seconds. Each tip is one `auto` call (kind strategy), checked by
validate_item_tip; a rejected tip is dropped and counted. Writes one table to docs/RESULTS.md:
tips a minute, rejection rate, and seconds from the second that caused a tip to the tip.
"""

from __future__ import annotations

import argparse
import statistics
import sys
import time
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from mirx.dota import item_coach as ic  # noqa: E402
from mirx.dota.gsi_sim import morphling_mid_samples  # noqa: E402
from mirx.env import load_dotenv  # noqa: E402
from mirx.ledger import Ledger  # noqa: E402
from mirx.results_doc import write_section  # noqa: E402
from mirx.router import Router  # noqa: E402

OPPONENT_ID = 39            # Queen of Pain (the enemy mid in the fixture is Lina; the facts use a fetched hero row)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-write", action="store_true")
    args = ap.parse_args()
    load_dotenv()
    samples = morphling_mid_samples()
    led_path = ROOT / "runs" / "dota" / "morphling-mid-sim" / "item_coach_ledger.jsonl"
    led_path.parent.mkdir(parents=True, exist_ok=True)
    led_path.unlink(missing_ok=True)
    router = Router(Ledger(led_path, machine="dota-item-coach"))
    summary = ic.sample_summary()
    last_tip_t = -999.0
    prev_afford: set[str] = set()
    prev_missing = False
    tips = []
    causes = 0
    for s in samples:
        clock = s["clock"]
        if clock > 900:
            break
        me = next(r for r in s["team"] if r.get("player_id") == 0)
        items = [v.get("name") for v in (s["player"].get("items") or {}).values() if v.get("name") != "item_none"]
        gold = int(s["player"]["player"]["gold"])
        facts = ic.live_facts(clock, gold, items, opponent_id=OPPONENT_ID,
                              last_hits=s["player"]["player"].get("last_hits"),
                              health_frac=round((me.get("health") or 0) / max(1, me.get("max_health") or 1), 3),
                              summary=summary)
        afford = set(facts["can_afford"])
        enemy_mid = next((r for r in s["team"] if r.get("team") == "dire" and r.get("lane") == "mid"), {})
        missing = (not enemy_mid.get("visible", True)) and float(enemy_mid.get("last_seen_s") or 0) >= 8.0
        reason = None
        if afford - prev_afford:
            reason = "affordable: " + sorted(afford - prev_afford)[0]
        elif (facts.get("health_frac") or 1) < 0.35 and not prev_missing:
            reason = "low health"
        elif missing and not prev_missing:
            reason = "enemy mid missing"
        elif clock in (300, 600):
            reason = "last-hit checkpoint"
        prev_afford, prev_missing = afford, missing
        if reason is None:
            continue
        causes += 1
        if clock - last_tip_t < ic.TIP_INTERVAL_S:
            continue                      # at most one tip every 20 seconds
        last_tip_t = clock
        facts["cause"] = reason
        t0 = time.time()
        res = ic.coach_tip(router, facts, task_id="item-coach")
        tip = {"t": clock, "cause": reason, **res, "delay_s": round(time.time() - t0, 2)}
        tips.append(tip)
        print(f"  {clock // 60}:{clock % 60:02d} [{reason}] {'ok' if res['accepted'] else 'REJECTED'} "
              f"{res['ms']} ms  {res['tip'] or res['bad']}", flush=True)
    accepted = sum(1 for t in tips if t["accepted"])
    minutes = 15.0
    ms = [t["ms"] for t in tips]
    lines = [
        f"Command: `.venv\\Scripts\\python.exe scripts\\linux\\dota_item_coach_demo.py` on the Windows laptop, "
        f"{date.today().isoformat()}, live `auto`. **Built on the laptop for the Spark, simulator only**: the item "
        f"coach walked over the 15 minutes of the scripted Morphling mid match (S-P1), one sample a second, at most "
        f"one tip every 20 s. Causes: an allowed item becomes affordable, health under 35%, enemy mid unseen 8 s, "
        f"the 5:00 and 10:00 last-hit checkpoints. Each tip is one `auto` call (kind strategy), checked by "
        f"validate_item_tip (an item outside the phase list and the sampled purchases is rejected, an owned item is "
        f"never suggested, 'affordable' never fires below the cost). Data: OpenDota itemPopularity (hero 10) and "
        f"{summary['games']} fetched professional Morphling games; none of those had Morphling mid, so the sampled "
        f"numbers are pooled over all of them and labelled so (lh5 median {summary['pooled']['lh5_median']}, "
        f"lh10 median {summary['pooled']['lh10_median']}). Cost is list price from config/prices.toml.", "",
        "| Clock | Cause | Tip accepted | Delay ms | Tokens | Cost (list) | Served model | Tip |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |"]
    for t in tips:
        lines.append(f"| {t['t'] // 60}:{t['t'] % 60:02d} | {t['cause']} | {'yes' if t['accepted'] else 'no'} | "
                     f"{t['ms']} | {t['tokens']} | {round(t['cost'], 6)} | {t['served']} | {t['tip'] or ''} |")
    lines += ["", f"Tips: {len(tips)} over 15 minutes (**{len(tips) / minutes:.2f} tips a minute**); rejected "
                  f"{len(tips) - accepted}/{len(tips)} (**{(100.0 * (len(tips) - accepted) / len(tips)) if tips else 0:.0f}% "
                  f"rejection rate**); median {int(statistics.median(ms)) if ms else 0} ms from the cause second to the "
                  f"tip (max {max(ms) if ms else 0} ms); {causes} cause seconds, {causes - len(tips)} held back by the "
                  f"20-second interval."]
    body = "\n".join(lines)
    print("\n" + body)
    if not args.no_write:
        write_section(ROOT / "docs" / "RESULTS.md",
                      "Item coach on the scripted match (P5, built on the laptop for the Spark, simulator only)", body)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
