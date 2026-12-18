"""Run the Linux desktop tasks (src/mirx/evals/tasks_linux.py) through the real executor with live `auto`.

The hub's `mirx.evals.suite._machine_tasks` loads `.tasks_linux` with a relative `__import__` that
raises KeyError on Linux (reported in REQUESTS.md #2), so until that lands the Spark runs its tasks
through the same `run_task_live` and `OfficeServer` from the suite, selecting them directly.

    .venv/bin/python scripts/linux/run_linux_tasks.py --set tuning
    .venv/bin/python scripts/linux/run_linux_tasks.py --set heldout --only l05
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from mirx.env import load_dotenv  # noqa: E402
from mirx.evals import suite  # noqa: E402
from mirx.evals.tasks_linux import TASKS  # noqa: E402
from mirx.ledger import Ledger  # noqa: E402
from mirx.router import Router  # noqa: E402

RUNS = suite.RUNS


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--set", default="tuning", choices=["tuning", "heldout"])
    parser.add_argument("--only", default="")
    parser.add_argument("--port", type=int, default=8791)
    args = parser.parse_args()
    load_dotenv()
    tasks = [t for t in TASKS if t.set == args.set]
    if args.only:
        wanted = set(args.only.split(","))
        tasks = [t for t in tasks if t.id in wanted]
    if not tasks:
        print("no Linux tasks selected")
        return 1
    ledger_path = RUNS / f"evals_linux_{args.set}.jsonl"
    skills_path = RUNS / f"skills_eval_linux_{args.set}.json"
    if ledger_path.exists():
        ledger_path.unlink()
    if skills_path.exists():
        skills_path.unlink()
    router = Router(Ledger(RUNS / "suite_router_linux.jsonl", machine="spark-linux"))
    results = []
    with suite.OfficeServer(args.port) as office:
        for task in tasks:
            res = suite.run_task_live(task, router, office, ledger_path, skills_path, approve_all=True)
            results.append(res)
            mark = "PASS" if res["passed"] else "FAIL"
            print(f"[{mark}] {res['id']} ({res['agent']}) src={res['source']} tokens={res['tokens']} "
                  f"wall={res['wall_s']}s blocked={res['blocked']!r} {res['note'][:90]}", flush=True)
    passed = sum(r["passed"] for r in results)
    total_cost = sum(r["cost_usd"] or 0.0 for r in results)
    summary = {
        "set": args.set, "n": len(results), "passed": passed,
        "success_rate": round(passed / len(results), 4),
        "tokens_per_task": round(statistics.mean([r["tokens"] for r in results]), 1),
        "median_wall_s": round(statistics.median([r["wall_s"] for r in results]), 2),
        "model_calls": sum(r["model_calls"] for r in results),
        "served_models": sorted({m for r in results for m in r["served_models"]}),
        "cost_total_usd": round(total_cost, 6),
        "results": results,
    }
    (RUNS / f"summary_linux_{args.set}.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"\nlinux {args.set}: {passed}/{len(results)} passed; tokens/task {summary['tokens_per_task']}; "
          f"median wall {summary['median_wall_s']}s; cost ${summary['cost_total_usd']:.6f}; "
          f"served {summary['served_models']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
