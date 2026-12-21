"""WP12: cost comparison. Reads the measured WP11 pass-1 (planner) and pass-2 (replay) summary rows
from docs/RESULTS.md and writes the comparison table back to docs/RESULTS.md.

    python -m mirx.evals.cost_table

The two passes are produced by:
    python -m mirx.evals.suite --set tuning --title "(WP11 pass 1: planner, fresh skills)"
    python -m mirx.evals.suite --set tuning --keep-skills --title "(WP11 pass 2: replay on)"

Baselines (labelled, never presented as our cost):
  A. Skydive price-equivalent at $4.60 per hour: OpenAI's published weekly caps (5 h on Pro $100,
     10 h on Pro $200, 25 h on Pro $500 Default; monthly prices) put a Skydive-hour at roughly
     $4.60 if the whole allowance went to Skydive: $100 / 4.33 weeks / 5 h = $4.62/h (same rate for
     the other tiers). Source: https://openai.com/index/meet-skydive/  This is the user's price,
     not OpenAI's cost.
  B. Skydive price-equivalent at $8.00 per hour: the figure implied by the user's own usage
     (about 2 hours of Skydive used about 70% of a weekly allowance: 70% of $100 / 4.33 weeks
     = $16.16 over 2 h = $8.08/h), as recorded in docs/HANDOFF.md section 7. Again the user's
     price, not OpenAI's cost.
Mirx's own dollar cost comes from measured tokens times config/prices.toml (Fireworks' published
per-model list prices, source URL in that file); a pass with an unpriced served model says "not measured".
The Skydive figures are a price-equivalent based on time and are never Mirx's cost.
"""

from __future__ import annotations

import re
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
RESULTS = ROOT / "docs" / "RESULTS.md"
PASS_1_TITLE = "(WP11 pass 1: planner, fresh skills)"
PASS_2_TITLE = "(WP11 pass 2: replay on)"
CMD_PASS_1 = f'python -m mirx.evals.suite --set tuning --title "{PASS_1_TITLE}"'
CMD_PASS_2 = f'python -m mirx.evals.suite --set tuning --keep-skills --title "{PASS_2_TITLE}"'
BASELINE_A = "A: $4.60/h (OpenAI caps price-equivalent, user's price)"
BASELINE_B = "B: $8.00/h (user's own usage figure, HANDOFF section 7)"
SKYDIVE_PER_HOUR = {BASELINE_A: 4.60, BASELINE_B: 8.00}


def parse_pass(title: str) -> dict | None:
    text = RESULTS.read_text(encoding="utf-8")
    marker = f"# Task suite: tuning {title}"
    if marker not in text:
        return None
    block = text.split(marker, 1)[1].split("\n---\n", 1)[0]
    row = next((l for l in block.splitlines() if l.startswith("| tuning |")), None)
    if not row:
        return None
    cells = [c.strip() for c in row.strip("|").split("|")]
    usd = cells[7].lstrip("$") if len(cells) > 7 else ""
    return {"tasks": int(cells[1]), "passed": int(cells[2]),
            "success": float(cells[3].rstrip("%")) / 100.0,
            "tokens_per_task": float(cells[4]), "median_wall_s": float(cells[5]),
            "usd_per_success": float(usd) if re.fullmatch(r"[0-9.]+", usd) else None}


def main() -> int:
    if not RESULTS.exists():
        raise SystemExit(f"{RESULTS} not found; run the WP11 passes first:\n  {CMD_PASS_1}\n  {CMD_PASS_2}")
    p1 = parse_pass(PASS_1_TITLE)
    p2 = parse_pass(PASS_2_TITLE)
    if not p1 or not p2:
        raise SystemExit(
            f"WP11 pass rows not found in {RESULTS}; run the WP11 passes first:\n  {CMD_PASS_1}\n  {CMD_PASS_2}")
    if not p1["success"] or not p2["success"]:
        raise SystemExit("a WP11 pass had 0% success; cost per successful task is undefined")
    if not p1["tokens_per_task"] or not p2["tokens_per_task"]:
        raise SystemExit("a WP11 pass had 0 tokens per task; token reduction is undefined")
    lines = [
        "Command: `python -m mirx.evals.cost_table`  ",
        f"Run at: {time.strftime('%Y-%m-%d %H:%M:%S')}. Inputs: the measured WP11 tuning-set passes "
        f"({p1['tasks']} tasks, live `auto`, same task list, same machine; Practice Office and local Notepad/"
        "Calculator results). **Mirx cost** = measured tokens x Fireworks' published list price for the "
        "served model (`config/prices.toml`, source https://fireworks.ai/pricing), failed tasks included.", "",
        "| mode | tasks | success | tokens/task | tokens per successful task | median wall s | "
        "wall per successful task s | Mirx cost per successful task (list price) |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    stats = {}
    for label, p in (("without replay (planner only)", p1), ("with replay (skills on)", p2)):
        tok_succ = p["tokens_per_task"] / p["success"]
        wall_succ = p["median_wall_s"] / p["success"]
        stats[label] = (tok_succ, wall_succ, p)
        lines.append(f"| {label} | {p['tasks']} | {p['passed']}/{p['tasks']} ({p['success'] * 100:.0f}%) | "
                     f"{p['tokens_per_task']:.0f} | {tok_succ:.0f} | {p['median_wall_s']} | {wall_succ:.2f} | "
                     + (f"${p['usd_per_success']:.6f} |" if p["usd_per_success"] is not None else "not measured |"))
    lines += ["", "For comparison only, a **Skydive price-equivalent based on time**: the user's subscription "
              "price per Skydive-hour applied to Mirx's measured wall time. It is *not* Mirx's cost, "
              "not a bill, and not OpenAI's cost:", "",
              "| mode | baseline | price-equivalent per successful task |", "| --- | --- | --- |"]
    for label, (tok_succ, wall_succ, p) in stats.items():
        for bname, rate in SKYDIVE_PER_HOUR.items():
            lines.append(f"| {label} | {bname} | ${wall_succ / 3600 * rate:.4f} |")
    a_no = stats["without replay (planner only)"][1] / 3600 * SKYDIVE_PER_HOUR[BASELINE_A]
    a_re = stats["with replay (skills on)"][1] / 3600 * SKYDIVE_PER_HOUR[BASELINE_A]
    tok_drop = 1 - stats["with replay (skills on)"][0] / stats["without replay (planner only)"][0]
    lines += ["",
              f"Replay reduced tokens per successful task by {tok_drop * 100:.0f}% "
              f"(success {p1['passed']}/{p1['tasks']} without replay, {p2['passed']}/{p2['tasks']} with replay). "
              f"Wall time per successful task is {stats['with replay (skills on)'][1]:.2f} s with replay vs "
              f"{stats['without replay (planner only)'][1]:.2f} s without; the time-based Skydive "
              f"price-equivalent (Baseline A, not Mirx's cost) is ${a_re:.4f} vs ${a_no:.4f}.", "",
              "Caveats: the suite runs against Practice Office and the local Notepad/Calculator/Paint windows, "
              "not a person's real apps; the Skydive-equivalent assumes a user's full allowance is valued at the "
              "cap price and that their work is as fast as this suite's tasks; it measures wall time only, not "
              "the value of the work.", ""]
    text = "\n".join(lines)
    from mirx.results_doc import write_section
    write_section(RESULTS, "WP12: cost comparison", text)
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
