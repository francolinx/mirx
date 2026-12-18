"""H07: picture mode beside text mode on the Practice Phone (a synthetic canvas screen, 127.0.0.1).

    .venv\\Scripts\\python.exe scripts\\picture_mode.py [--port 8794] [--only p1,p2]

Runs the eight picture-mode tasks (PICTURE_TASKS in mirx.evals.suite: six tuning, two held-out) twice
through the real executor and live Nexus `auto`: once with the browser agent in picture mode
(observe="image": page screenshot -> change gate -> observe_image) and once in text mode
(observe="text": the DOM walk sees only a canvas, no readable text). Prints and writes to
docs/RESULTS.md: success, tokens, list-price cost and wall time per mode and per task. Practice Phone
is a synthetic screen; it is not a real phone.
"""

from __future__ import annotations

import argparse
import dataclasses
import statistics
import sys
import time
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from mirx.env import load_dotenv  # noqa: E402
from mirx.evals.suite import PICTURE_TASKS, OfficeServer, run_task_live  # noqa: E402
from mirx.ledger import Ledger  # noqa: E402
from mirx.results_doc import write_section  # noqa: E402
from mirx.router import Router  # noqa: E402

RUNS = ROOT / "runs"


def run_mode(mode: str, tasks, office: OfficeServer) -> list[dict]:
    ledger_path = RUNS / f"picture_{mode}.jsonl"
    if ledger_path.exists():
        ledger_path.unlink()
    skills_path = RUNS / f"picture_skills_{mode}.json"
    if skills_path.exists():
        skills_path.unlink()
    router = Router(Ledger(ledger_path, machine=f"picture-{mode}"))
    out = []
    for task in tasks:
        t = task if mode == "picture" else dataclasses.replace(task, observe="text")
        res = run_task_live(t, router, office, ledger_path, skills_path, approve_all=True, dry_run=False)
        out.append(res)
        print(f"[{mode:7}] {'PASS' if res['passed'] else 'FAIL'} {task.id} tokens={res['tokens']} "
              f"wall={res['wall_s']}s calls={res['model_calls']} {res['note'][:60]}", flush=True)
    return out


def summary(rows: list[dict]) -> dict:
    passed = sum(r["passed"] for r in rows)
    tokens = sum(r["tokens"] for r in rows)
    costs = [r["cost_usd"] for r in rows if r["model_calls"]]
    unpriced = any(c is None for c in costs)
    total_cost = None if unpriced else round(sum(costs), 6)
    return {"passed": passed, "n": len(rows), "tokens": tokens,
            "tokens_per_task": round(tokens / len(rows), 1) if rows else 0,
            "cost_total": total_cost,
            "cost_per_success": (round(total_cost / passed, 6) if passed and total_cost is not None else None),
            "median_wall": statistics.median([r["wall_s"] for r in rows]) if rows else 0,
            "served": sorted({m for r in rows for m in r["served_models"]})}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8794)
    ap.add_argument("--only", default="")
    args = ap.parse_args()
    load_dotenv()
    tasks = PICTURE_TASKS
    if args.only:
        ids = set(args.only.split(","))
        tasks = [t for t in tasks if t.id in ids]
    results = {}
    with OfficeServer(args.port) as office:
        for mode in ("picture", "text"):
            print(f"--- {mode} mode ---")
            results[mode] = run_mode(mode, tasks, office)
    lines = [f"Command: `.venv\\Scripts\\python.exe scripts\\picture_mode.py` on the Windows laptop, {date.today().isoformat()}, "
             "live `auto`. Screen: **Practice Phone**, a canvas-drawn synthetic phone screen served on 127.0.0.1 "
             "(home grid, 12 settings switches, 8 messages; no readable text in the page structure) - not a real phone. "
             "Tasks: the 8 picture-mode tasks in `mirx.evals.suite.PICTURE_TASKS` (6 tuning, 2 held-out; taps, switches, "
             "scrolling, delete with approval). Picture mode = screenshot -> change gate (16x16 grey grid) -> one "
             "`observe_image` call per changed frame; text mode = DOM walk (sees nothing on this page).", "",
             "| Mode | Passed | Tokens/task | Total tokens | Cost (list) per successful task | Median wall s | Served models |",
             "| --- | --- | --- | --- | --- | --- | --- |"]
    for mode, rows in results.items():
        s = summary(rows)
        cost = f"${s['cost_per_success']:.6f}" if s["cost_per_success"] is not None else "not measured"
        lines.append(f"| {mode} | {s['passed']}/{s['n']} | {s['tokens_per_task']} | {s['tokens']} | {cost} | "
                     f"{s['median_wall']:.2f} | {', '.join(s['served']) or 'none'} |")
    lines += ["", "| task | set | picture mode | tokens | wall s | text mode | tokens | wall s |",
              "| --- | --- | --- | --- | --- | --- | --- | --- |"]
    pic = {r["id"]: r for r in results["picture"]}
    txt = {r["id"]: r for r in results["text"]}
    for t in tasks:
        a, b = pic[t.id], txt[t.id]
        lines.append(f"| {t.id} | {t.set} | {'pass' if a['passed'] else 'FAIL'} | {a['tokens']} | {a['wall_s']} | "
                     f"{'pass' if b['passed'] else 'FAIL'} | {b['tokens']} | {b['wall_s']} |")
    lines += ["", "Picture mode costs more per task than text mode does on a page that has text (each changed frame is "
              "one image model call). It is used only where there is no accessibility text to read."]
    body = "\n".join(lines)
    print("\n" + body)
    write_section(ROOT / "docs" / "RESULTS.md", "Picture mode on the Practice Phone", body)
    print("wrote docs/RESULTS.md section 'Picture mode on the Practice Phone'")
    return 0


if __name__ == "__main__":
    sys.exit(main())
