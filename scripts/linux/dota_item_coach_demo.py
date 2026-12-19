"""P5 / S-P6 / P6 point 6 (built on the laptop for the Spark, simulator only): the item coach on the
scripted match.

    .venv/bin/python scripts/linux/dota_item_coach_demo.py [--no-write]

Walks the 15 minutes of the Morphling fixture one sample a second. The build order for each phase
comes from the sampled games (items bought in that phase by at least 20% of games, ranked by share;
components folded into their finished item). A tip is about the next item on the phase order that he
does not own, or a component of it, and says what it builds into. Causes: the next item changes, gold
crosses the cost of the next item or one of its components (the same item is not suggested twice
unless his gold fell below its cost and came back), health drops under 35%, the enemy mid has been
unseen 8 seconds, and the 5:00 and 10:00 last-hit checkpoints. At most one tip every 20 seconds.
Each tip is one `auto` call (kind strategy), checked by validate_item_tip; a rejected tip is dropped
and counted. Writes one table to docs/RESULTS.md: the build orders, tips a minute, rejection rate,
and seconds from the second that caused a tip to the tip.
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
    orders = ic.build_orders()
    tracker = ic.ItemTipTracker(orders)
    last_tip_t = -999.0
    prev_low = False
    prev_missing = False
    tips = []
    causes = 0
    for s in samples:
        clock = s["clock"]
        if clock > 900:
            break
        me = next((r for r in s["team"] if r.get("hero") == "npc_dota_hero_morphling"
                   and r.get("team") == "radiant"), s["team"][0])
        items = [v.get("name") for v in (s["player"].get("items") or {}).values()
                 if v.get("name") not in (None, "", "empty", "item_none")]
        gold = int(s["player"]["player"]["gold"])
        hp = round((me.get("health") or 0) / max(1, me.get("max_health") or 1), 3)
        enemy_mid = next((r for r in s["team"] if r.get("team") == "dire" and r.get("lane") == "mid"), {})
        missing = (not enemy_mid.get("visible", True)) and float(enemy_mid.get("last_seen_s") or 0) >= 8.0
        low = hp < 0.35
        item_cause, cause_item = tracker.note(clock, gold, items)
        reason = None
        if item_cause:
            reason = f"{item_cause}: {cause_item}"
        elif low and not prev_low:
            reason = "low health"
            cause_item = None
        elif missing and not prev_missing:
            reason = "enemy mid missing"
            cause_item = None
        elif clock in (300, 600):
            reason = "last-hit checkpoint"
            cause_item = None
        prev_low, prev_missing = low, missing
        if reason is None:
            continue
        causes += 1
        if clock - last_tip_t < ic.TIP_INTERVAL_S:
            continue                      # at most one tip every 20 seconds
        last_tip_t = clock
        opponent_id = ic.hero_id_by_name(enemy_mid.get("hero"))
        facts = ic.live_facts(clock, gold, items, opponent_id=opponent_id,
                              last_hits=s["player"]["player"].get("last_hits"),
                              health_frac=hp, summary=summary, cause=reason,
                              cause_item=cause_item, orders=orders,
                              suggested_blocked=tracker.repeat_blocked(gold, exclude=cause_item))
        t0 = time.time()
        res = ic.coach_tip(router, facts, task_id="item-coach")
        silent = (not res["accepted"]) and res["bad"] == ["nothing said"]
        tip = {"t": clock, "cause": reason, "item": cause_item, "is_item": bool(item_cause),
               "silent": silent, **res, "delay_s": round(time.time() - t0, 2)}
        tips.append(tip)
        status = "ok" if res["accepted"] else ("silent" if silent else "REJECTED")
        print(f"  {clock // 60}:{clock % 60:02d} [{reason}] {status} "
              f"{res['ms']} ms  {res['tip'] or res['bad']}", flush=True)
    accepted = sum(1 for t in tips if t["accepted"])
    silent_n = sum(1 for t in tips if t["silent"])
    rejected_n = len(tips) - accepted - silent_n
    item_tips = [t for t in tips if t["is_item"]]
    minutes = 15.0
    ms = [t["ms"] for t in tips]
    order_lines = []
    for phase in ic.PHASES:
        rows = orders.get(phase, [])
        text = ", ".join(f"{r['name']} {r['games']}/{r['n']} ({round(100 * r['share'])}%)" for r in rows)
        order_lines.append(f"- {phase}: {text or '(none)'}")
    lines = [
        f"Command: `.venv/bin/python scripts/linux/dota_item_coach_demo.py` on the Spark, "
        f"{date.today().isoformat()}, live `auto`. **Simulator only** (scripted Morphling mid match, S-P1), "
        f"one sample a second, at most one tip every 20 s. Build order a phase from the {summary['games']} "
        f"fetched professional Morphling games (none were mid, pooled and labelled): items bought in that "
        f"phase by at least 20% of games, ranked by share; components folded into their finished item. "
        f"A tip is about the next item on the phase order he does not own, or a component of it, and says "
        f"what it builds into. Causes: next item changes, gold crosses the cost of the next item or a "
        f"component (same item not suggested twice unless gold fell below its cost and came back), low "
        f"health, enemy mid unseen 8 s, the 5:00 and 10:00 last-hit checkpoints. The enemy mid in the "
        f"fixture is Lina, with fewer than {ic.MIN_OPPONENT_GAMES} sampled games, so the opponent is left "
        f"out of the facts. Checked by validate_item_tip (only the next item or its components; the item "
        f"named must be the cause item; a component tip must say what it builds into; 'affordable' never "
        f"below cost). Cost is list price from config/prices.toml.", "",
        "Build orders:", *order_lines, "",
        "| Clock | Cause | Tip accepted | Delay ms | Tokens | Cost (list) | Served model | Tip |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |"]
    for t in tips:
        verdict = "yes" if t["accepted"] else ("silent" if t["silent"] else "no")
        lines.append(f"| {t['t'] // 60}:{t['t'] % 60:02d} | {t['cause']} | {verdict} | "
                     f"{t['ms']} | {t['tokens']} | {round(t['cost'], 6)} | {t['served']} | {t['tip'] or ''} |")
    produced = accepted + rejected_n
    lines += ["", f"Calls: {len(tips)} over 15 minutes (**{len(tips) / minutes:.2f} calls a minute**), of which "
                  f"**{len(item_tips)} item calls** (limit 8, plus last-hit checkpoints and low-health calls); "
                  f"tips kept {accepted}, **rejected {rejected_n}/{produced} ({(100.0 * rejected_n / produced) if produced else 0:.0f}% "
                  f"rejection rate)**, silent (model replied nothing) {silent_n}; median "
                  f"{int(statistics.median(ms)) if ms else 0} ms from the cause second to the tip (max {max(ms) if ms else 0} ms); "
                  f"{causes} cause seconds, {causes - len(tips)} held back by the 20-second interval."]
    body = "\n".join(lines)
    print("\n" + body)
    if not args.no_write:
        write_section(ROOT / "docs" / "RESULTS.md",
                      "Item coach on the scripted match (P5, built on the laptop for the Spark, simulator only)", body)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
