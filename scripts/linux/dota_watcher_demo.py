"""P5 / S-P7 (built on the laptop for the Spark, simulator only): the watcher on the scripted match.

    .venv/bin/python scripts/linux/dota_watcher_demo.py [--no-write]

Feeds the team table of the 15-minute fixture to the detectors in code (alert line in the same
second), asks Nexus `auto` for one line of why and what to do for each alert (validator-checked; the
alert stands alone if rejected), prints the who-is-ahead answer, and writes one table to
docs/RESULTS.md.
"""

from __future__ import annotations

import argparse
import statistics
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from mirx.dota.gsi_sim import morphling_mid_samples  # noqa: E402
from mirx.dota.watcher import Watcher, explain_alert  # noqa: E402
from mirx.env import load_dotenv  # noqa: E402
from mirx.ledger import Ledger  # noqa: E402
from mirx.results_doc import write_section  # noqa: E402
from mirx.router import Router  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-write", action="store_true")
    args = ap.parse_args()
    load_dotenv()
    try:
        samples = morphling_mid_samples()
    except FileNotFoundError as exc:
        print(f"missing fixture: {exc} (expected tests/linux/fixtures/dota/morphling_mid.json and samples/items.json)")
        return 1
    led_path = ROOT / "runs" / "dota" / "morphling-mid-sim" / "watcher_ledger.jsonl"
    led_path.parent.mkdir(parents=True, exist_ok=True)
    led_path.unlink(missing_ok=True)
    router = Router(Ledger(led_path, machine="dota-watcher"))
    w = Watcher()
    rows = []
    ahead = {}
    for s in samples:
        for a in w.on_table(s["clock"], s["team"]):
            ex = explain_alert(router, a, s["team"], task_id="watcher")
            rows.append({"t": a["t"], "code": a["code"], "text": a["text"], **ex})
            print(f"  {a['t']:4d} s  {a['text']!r:28} explain={'ok' if ex['accepted'] else 'REJECTED'} "
                  f"{ex['ms']} ms  {ex['line']!r}", flush=True)
        if s["clock"] in (300, 600, 840):
            ahead[s["clock"]] = w.who_is_ahead(s["team"])
    accepted = sum(1 for r in rows if r["accepted"])
    ms = [r["ms"] for r in rows]
    lines = [
        f"Command: `.venv/bin/python scripts/linux/dota_watcher_demo.py`, "
        f"{date.today().isoformat()}, live `auto`. **Simulator only**: the team "
        f"table of the scripted Morphling mid match (S-P1) fed once a second to the watcher detectors in code; the "
        f"alert line is built in code (same second), then one `auto` call adds a line of why and what to do, checked by "
        f"validator.py (if rejected the alert stands alone). Timers in timers.toml ship OFF (UNVERIFIED).", "",
        "| Clock | Detector | Alert (code, same second) | Explain accepted | Explain delay ms | Tokens | Cost (list) | Served model | Line |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for r in rows:
        lines.append(f"| {r['t'] // 60}:{r['t'] % 60:02d} | {r['code']} | {r['text']} | "
                     f"{'yes' if r['accepted'] else 'no (alert stands alone)'} | {r['ms']} | {r['tokens']} | "
                     f"{round(r['cost'], 6)} | {r['served']} | {r['line'] or ''} |")
    lines += ["", f"Alerts fired on the fixture: {len(rows)}; explain accepted {accepted}/{len(rows)}; "
                  f"median explain delay {int(statistics.median(ms)) if ms else 0} ms; the alert line itself is "
                  f"in the same second (0 ms: computed in code from the team table). "
                  f"Who is ahead: {ahead.get(300)} (5:00); {ahead.get(600)} (10:00); {ahead.get(840)} (14:00)."]
    body = "\n".join(lines)
    print("\n" + body)
    if not args.no_write:
        write_section(ROOT / "docs" / "RESULTS.md",
                      "Watcher on the scripted match (P5, built on the laptop for the Spark, simulator only)", body)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
