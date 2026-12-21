"""P5 / S-P8 (built on the laptop for the Spark, simulator only): twenty matches, one note - why he dies.

    .venv/bin/python scripts/linux/dota_patterns.py --hero 10 --matches 20 [--no-write]

Subject: cached match JSON files under runs/dota/public/ when DOTA_ACCOUNT_ID is in .env (the number
is never printed; the files must be fetched there first), otherwise the 20 fetched professional
matches with Morphling (S-P6) with the Morphling player in each as the subject and the names removed. Counts are
made in code; one `auto` call writes the coach's note from the counts (validator-checked). Output:
runs/dota/patterns/death_patterns.md and the /patterns page.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from mirx.dota import patterns  # noqa: E402
from mirx.dota.item_coach import DATA, _load  # noqa: E402
from mirx.env import load_dotenv  # noqa: E402
from mirx.ledger import Ledger  # noqa: E402
from mirx.results_doc import write_section  # noqa: E402
from mirx.router import Router  # noqa: E402

OUT = ROOT / "runs" / "dota" / "patterns"


def load_public_matches(pub: Path, limit: int) -> list[dict]:
    """Read cached public match JSON files (runs/dota/public/<match id>.json), at most `limit`."""
    if not pub.exists():
        return []
    out = []
    for p in sorted(pub.glob("*.json")):
        if not p.stem.isdigit():
            continue
        if len(out) >= limit:
            break
        try:
            m = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(m, dict):
            out.append(m)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--hero", type=int, default=10)
    ap.add_argument("--matches", type=int, default=20)
    ap.add_argument("--no-write", action="store_true")
    args = ap.parse_args()
    load_dotenv()
    account = (os.environ.get("DOTA_ACCOUNT_ID") or "").strip()
    subject = "fetched professional matches with Morphling (subject: the Morphling player in each, names removed)"
    matches = []
    if account and args.hero == 10:
        # his own matches: public match JSON cached under runs/dota/public/ (the number is never printed)
        subject = "his own recent matches (DOTA_ACCOUNT_ID set; public match data)"
        matches = load_public_matches(ROOT / "runs" / "dota" / "public", args.matches)
    if not matches:
        subject = "fetched professional matches with Morphling (subject: the Morphling player in each, names removed)"
        manifest = _load("manifest.json", {})
        ids = (manifest.get("match_ids") or [])[:args.matches]
        matches = [m for m in (_load(f"matches/{mid}.json", None) for mid in ids) if isinstance(m, dict)]
    if not matches:
        print("no match data: set DOTA_ACCOUNT_ID and fetch public matches into runs/dota/public, "
              "or install the packaged sample matches (src/mirx/dota/data/matches)")
        return 1
    counts = patterns.counts_from_matches(matches)
    router = Router(Ledger(OUT / "ledger.jsonl", machine="dota-patterns"))
    res = patterns.write_note(router, counts, OUT / "death_patterns.md", task_id="death-patterns")
    page = ("<!doctype html><html><head><meta charset='utf-8'><title>Mirx - death patterns</title>"
            "<style>body{margin:0;background:#0b1120;color:#e2e8f0;font:15px/1.5 system-ui,Segoe UI,sans-serif}"
            "main{max-width:820px;margin:0 auto;padding:16px}pre{background:#0f172a;padding:12px;border-radius:10px;"
            "overflow:auto;font-size:12px}.note{background:#111a2e;border:1px solid #1e293b;border-radius:12px;padding:14px;"
            "white-space:pre-wrap}</style></head><body><main><h1>Why he dies: Morphling</h1>"
            f"<div class='note'>{patterns.__dict__.get('html', lambda x: x)(res['note']) if False else res['note'].replace('<', '&lt;')}</div>"
            "<h2>Counts (made in code)</h2><pre>" + json.dumps(counts, indent=1)[:6000].replace("<", "&lt;") +
            "</pre></main></body></html>")
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "death_patterns.html").write_text(page, encoding="utf-8")
    print(res["note"])
    lines = [
        f"Command: `.venv/bin/python scripts/linux/dota_patterns.py --hero {args.hero} --matches {args.matches}`, "
        f"{date.today().isoformat()}, live `auto`. **Simulator only**; subject: {subject}. Counts are made in code from public OpenDota match data, each with the matches and "
        f"times behind it; one `auto` call writes the coach's note from the counts and validator.py checks every hero, "
        f"number, match id and minute in it. Public data has no positions second by second and local-lobby games are "
        f"not expected to be in it. Needs DOTA_ACCOUNT_ID in .env (never printed) and Expose Public Match Data "
        f"switched on.", "",
        "| Measure | Count | Games | Evidence (match: minute) |",
        "| --- | --- | --- | --- |"]
    for name, key in (("Deaths in 0-10 min", "0_10_min"), ("Deaths in 10-20 min", "10_20_min"),
                      ("Deaths after 20 min", "after_20_min"), ("Deaths in a fight", "in_a_fight"),
                      ("Caught alone", "caught_alone"), ("Behind in levels", "behind_in_levels"),
                      ("Within 30 s of buying", "within_30s_of_buying")):
        b = counts["by_phase"][key] if key in counts["by_phase"] else counts[key]
        ev = ", ".join(f"{e['match']}: {e['minute']}" for e in b["evidence"][:6])
        lines.append(f"| {name} | {b['n']} | {b['games']} | {ev} |")
    tp = counts["two_deaths_in_two_minutes"]
    lines.append(f"| Two deaths in two minutes | {tp['n']} | {tp['games']} | "
                 + ", ".join(f"{e['match']}: {e['minutes'][0]}-{e['minutes'][1]}" for e in tp["evidence"][:6]) + " |")
    lines += ["", f"Note accepted: {'yes' if res['accepted'] else 'no'}; {res['ms']} ms; {res['tokens']} tokens; "
                  f"${res['cost']}; served {res['served']}. Deaths with a hero killer: {counts['deaths_with_hero_killer']} "
                  f"over {counts['matches_N']} matches; deaths with no hero killer: {counts['deaths_with_no_hero_killer']}. "
                  f"Page: runs/dota/patterns/death_patterns.html (/patterns)."]
    body = "\n".join(lines)
    print("\n" + body)
    if not args.no_write:
        write_section(ROOT / "docs" / "RESULTS.md",
                      "Twenty matches, one note (P5, built on the laptop for the Spark, simulator only)", body)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
