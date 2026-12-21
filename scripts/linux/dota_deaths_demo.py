"""P5 / S-P5 (simulator only): the death review on the scripted
Morphling mid match, measured over 10 runs.

    .venv/bin/python scripts/linux/dota_deaths_demo.py [--runs 10] [--no-write]

Builds the 15-minute match from the fixture (S-P1), computes the death windows and facts in code
(S-P4), asks Nexus `auto` once per window (plus one call for the pattern), checks every answer with
the fact validator (a rejected review is retried once, then shown as "no review (rejected)"), writes
runs/dota/morphling-mid-sim/deaths/, renders the /deaths page, saves a picture of it and writes one
table to docs/RESULTS.md.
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
from mirx.dota.death_page import render_deaths_html  # noqa: E402
from mirx.dota.death_review import review_match  # noqa: E402
from mirx.dota.deaths import compute_deaths, write_deaths  # noqa: E402
from mirx.dota.gsi_sim import morphling_mid_samples  # noqa: E402
from mirx.env import load_dotenv  # noqa: E402
from mirx.ledger import Ledger  # noqa: E402
from mirx.results_doc import write_section  # noqa: E402
from mirx.router import Router  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=10)
    ap.add_argument("--no-write", action="store_true")
    args = ap.parse_args()
    if args.runs < 1:
        ap.error("--runs must be 1 or more")
    load_dotenv()
    samples = morphling_mid_samples()
    match_dir = ROOT / "runs" / "dota" / "morphling-mid-sim"
    (match_dir / "deaths").mkdir(parents=True, exist_ok=True)
    for old in (match_dir / "deaths").glob("*.json"):
        if old.stem.isdigit():
            old.unlink()                  # a fixture with fewer deaths must not leave stale windows
    write_deaths(samples, match_dir / "deaths", match_id="morphling-mid-sim")
    windows = compute_deaths(samples)
    led_path = match_dir / "review_ledger.jsonl"
    led_path.unlink(missing_ok=True)
    router = Router(Ledger(led_path, machine="dota-deaths"))
    rows = []
    last = None
    for run_no in range(1, args.runs + 1):
        t0 = time.time()
        res = review_match(router, windows, task_id=f"deaths-{run_no}")
        wall = time.time() - t0
        wins = res["windows"]
        accepted = sum(1 for w in wins if w["accepted"])
        rejected = len(wins) - accepted
        ms = [w["ms"] for w in wins]
        tokens = sum(w["tokens"] for w in wins) + res["pattern_tokens"]
        cost = round(sum(w["cost"] for w in wins) + res["pattern_cost"], 6)
        served = sorted({w["served"] for w in wins if w["served"]} | ({res["pattern_served"]} if res["pattern_served"] else set()))
        row = {"run": run_no, "windows": len(wins), "accepted": accepted, "rejected": rejected,
               "pattern_ok": res["pattern_accepted"], "median_ms": int(statistics.median(ms)) if ms else 0,
               "max_ms": max(ms) if ms else 0, "wall": round(wall, 1), "tokens": tokens, "cost": cost,
               "served": ", ".join(served)}
        rows.append(row)
        last = res
        print(f"  run {run_no}: accepted {accepted}/{len(wins)}, pattern {'ok' if res['pattern_accepted'] else 'REJECTED'}, "
              f"median {row['median_ms']} ms a review, {tokens} tok, ${cost}", flush=True)
    # the page uses the last run's reviews; all counts of all runs are in the table
    (match_dir / "deaths").mkdir(parents=True, exist_ok=True)
    (match_dir / "deaths" / "reviews.json").write_text(
        json.dumps({"windows": {str(w["n"]): w for w in last["windows"]}, "pattern": last["pattern"]},
                   indent=1), encoding="utf-8")
    page_path = match_dir / "deaths.html"
    page_path.write_text(render_deaths_html(match_dir, samples, "morphling-mid-sim", simulated=True), encoding="utf-8")
    fig = ROOT / "docs" / "figures" / "dota_deaths_page.png"
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            br = pw.chromium.launch()
            pg = br.new_page(viewport={"width": 900, "height": 1400}, device_scale_factor=1)
            pg.goto(page_path.resolve().as_uri(), wait_until="load")
            fig.parent.mkdir(parents=True, exist_ok=True)
            pg.screenshot(path=str(fig), full_page=True)
            br.close()
        print("saved", fig)
    except Exception as exc:  # noqa: BLE001 - the picture is a convenience
        print("no picture:", exc, "(optional: pip install -e \".[browser]\" and python -m playwright install chromium)")
    total_w = sum(r["windows"] for r in rows)
    total_acc = sum(r["accepted"] for r in rows)
    total_pat = sum(1 for r in rows if r["pattern_ok"])
    lines = [
        f"Command: `.venv/bin/python scripts/linux/dota_deaths_demo.py --runs {args.runs}`, "
        f"{date.today().isoformat()}, live `auto`. **Simulator only**: the scripted "
        f"Morphling mid match from `tests/linux/fixtures/dota/morphling_mid.json` (S-P1; 15 minutes, 5 scripted deaths, "
        f"12:00 and 12:40 share one window -> 4 windows). Facts are computed in code from the per-second samples and the "
        f"team feed (S-P4; zone table approximate). One `auto` call per window (kind strategy) plus one pattern call; "
        f"every answer is checked by validator.py against the facts; a rejected review is retried once, then shown as "
        f"'no review (rejected)'. Cost is list price from config/prices.toml.", "",
        "| Run | Windows | Reviews accepted | Rejected | Pattern accepted | Median ms a review | Max ms | Wall s | Tokens | Cost (list) | Served model |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for r in rows:
        lines.append(f"| {r['run']} | {r['windows']} | {r['accepted']} | {r['rejected']} | "
                     f"{'yes' if r['pattern_ok'] else 'no'} | {r['median_ms']} | {r['max_ms']} | {r['wall']} | "
                     f"{r['tokens']} | {r['cost']} | {r['served']} |")
    lines += ["", f"Totals over {len(rows)} runs: reviews accepted {total_acc}/{total_w}, rejected {total_w - total_acc}; "
                  f"pattern accepted {total_pat}/{len(rows)}. Page picture: `docs/figures/dota_deaths_page.png`."]
    body = "\n".join(lines)
    print("\n" + body)
    if not args.no_write:
        write_section(ROOT / "docs" / "RESULTS.md",
                      "Deaths review (P5, simulator only)", body)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
