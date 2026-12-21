"""N03: picture steps before and after parts D1-D3, on the Practice Phone (a synthetic canvas, 127.0.0.1).

    .venv\\Scripts\\python.exe scripts\\picture_mode.py [--port 8794] [--only p1,p2]

Runs the eight picture-mode tasks (PICTURE_TASKS in mirx.evals.suite: six tuning, two held-out) twice
through the real executor and live Nexus `auto`:

  before = the old controls path (observe="image", picture_mode="controls"): screenshot -> change gate ->
           observe_image (list up to 16 controls) -> text planner -> click #N
  after  = one call per picture step (picture_mode="one_call", D1-D3): the picture planner makes one
           image call per step (or one streamed `locate` when the request names its target), with a
           second independent locate before a risky click and a closer look at small targets

Prints and writes to docs/RESULTS.md: successes, median seconds a task, tokens, calls, list-price
cost. Practice Phone is a synthetic screen; it is not a real phone.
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


# mode label -> (picture_mode passed to the agent, force text observation instead of the task's own)
MODE_MAP = {
    "before": ("controls", False),     # old controls path: observe="image", list up to 16 controls
    "after": ("one_call", False),      # one call per picture step
    "controls": ("controls", False),
    "picture": ("one_call", False),
    "text": (None, True),              # text mode: observe the page's accessibility text, no picture planner
}


def run_mode(mode: str, tasks, office: OfficeServer) -> list[dict]:
    if mode not in MODE_MAP:
        raise ValueError(f"unknown mode {mode!r}; expected one of {sorted(MODE_MAP)}")
    picture_mode, force_text = MODE_MAP[mode]
    ledger_path = RUNS / f"picture_{mode}.jsonl"
    if ledger_path.exists():
        ledger_path.unlink()
    skills_path = RUNS / f"picture_skills_{mode}.json"
    if skills_path.exists():
        skills_path.unlink()
    router = Router(Ledger(ledger_path, machine=f"picture-{mode}"))
    out = []
    for task in tasks:
        if force_text and task.observe != "text":
            task = dataclasses.replace(task, observe="text")
        res = run_task_live(task, router, office, ledger_path, skills_path, approve_all=True, dry_run=False,
                            picture_mode=picture_mode)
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
        for mode in ("before", "after"):
            print(f"--- {mode} ---")
            results[mode] = run_mode(mode, tasks, office)
    lines = [f"Command: `.venv\\Scripts\\python.exe scripts\\picture_mode.py` on the Windows laptop, {date.today().isoformat()}, "
             "live `auto`. Screen: **Practice Phone**, a canvas-drawn synthetic phone screen served on 127.0.0.1 "
             "(home grid, 12 settings switches, 8 messages; no readable text in the page structure) - not a real phone. "
             "Tasks: the 8 picture-mode tasks in `mirx.evals.suite.PICTURE_TASKS` (6 tuning, 2 held-out; taps, switches, "
             "scrolling, delete with approval). before = old controls path (observe_image lists up to 16 controls, then the "
             "text planner emits click #N); after = one call per picture step (picture.PicturePlanner, parts D1-D3: one "
             "image call per step, streamed `locate` for a named target, a second independent locate before a risky click "
             "and on always_ask agents, crop-and-relook for a box smaller than 2.5% of the picture side).", "",
             "| Path | Passed | Median s/task | Tokens/task | Total tokens | Cost (list) per successful task | Served models |",
             "| --- | --- | --- | --- | --- | --- | --- |"]
    for mode, rows in results.items():
        s = summary(rows)
        cost = f"${s['cost_per_success']:.6f}" if s["cost_per_success"] is not None else "not measured"
        lines.append(f"| {mode} | {s['passed']}/{s['n']} | {s['median_wall']:.2f} | {s['tokens_per_task']} | {s['tokens']} | "
                     f"{cost} | {', '.join(s['served']) or 'none'} |")
    lines += ["", "| task | set | before | tokens | wall s | calls | after | tokens | wall s | calls |",
              "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    bef = {r["id"]: r for r in results["before"]}
    aft = {r["id"]: r for r in results["after"]}
    for t in tasks:
        a, b = bef[t.id], aft[t.id]
        lines.append(f"| {t.id} | {t.set} | {'pass' if a['passed'] else 'FAIL'} | {a['tokens']} | {a['wall_s']} | "
                     f"{a['model_calls']} | {'pass' if b['passed'] else 'FAIL'} | {b['tokens']} | {b['wall_s']} | "
                     f"{b['model_calls']} |")
    body = "\n".join(lines)
    print("\n" + body)
    write_section(ROOT / "docs" / "RESULTS.md", "Picture mode on the Practice Phone: one call per step (D1-D3)", body)
    print("wrote docs/RESULTS.md section 'Picture mode on the Practice Phone: one call per step (D1-D3)'")
    return 0


if __name__ == "__main__":
    sys.exit(main())
