"""P3: the ten phone chore tasks on the Practice Phone, three runs each through the picture lane.

    .venv\\Scripts\\python.exe scripts\\phone_chores.py [--runs 3] [--port 8795] [--only c1,c4]

Each chore is a task in mirx.evals.suite.CHORE_TASKS (tag phone-chore, picture lane one call per step,
checked on the phone state after a fresh reset). Writes one table to docs/RESULTS.md: successes,
median seconds a task, model calls, tokens, list-price cost. The Practice Phone is a synthetic canvas
screen, not a real phone.
"""

from __future__ import annotations

import argparse
import statistics
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from mirx.env import load_dotenv  # noqa: E402
from mirx.evals.suite import CHORE_TASKS, OfficeServer, run_task_live  # noqa: E402
from mirx.ledger import Ledger  # noqa: E402
from mirx.results_doc import write_section  # noqa: E402
from mirx.router import Router  # noqa: E402

RUNS = ROOT / "runs"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--port", type=int, default=8795)
    ap.add_argument("--only", default="")
    args = ap.parse_args()
    load_dotenv()
    tasks = CHORE_TASKS
    if args.only:
        ids = set(args.only.split(","))
        tasks = [t for t in tasks if t.id in ids]
    ledger_path = RUNS / "phone_chores.jsonl"
    ledger_path.unlink(missing_ok=True)
    skills_path = RUNS / "phone_chores_skills.json"
    skills_path.unlink(missing_ok=True)
    router = Router(Ledger(ledger_path, machine="phone-chores"))
    per_task: dict[str, list[dict]] = {t.id: [] for t in tasks}
    with OfficeServer(args.port) as office:
        for run_no in range(1, args.runs + 1):
            for task in tasks:
                res = run_task_live(task, router, office, ledger_path, skills_path, approve_all=True,
                                    dry_run=False, picture_mode="one_call")
                per_task[task.id].append(res)
                print(f"[run {run_no}] {'PASS' if res['passed'] else 'FAIL'} {task.id} tokens={res['tokens']} "
                      f"wall={res['wall_s']}s calls={res['model_calls']} {res['note'][:50]}", flush=True)
    lines = [f"Command: `.venv\\Scripts\\python.exe scripts\\phone_chores.py --runs {args.runs}` on the Windows laptop, "
             f"{date.today().isoformat()}, live `auto`. Screen: **Practice Phone**, a canvas-drawn synthetic phone screen "
             f"served on 127.0.0.1 (10 apps: Settings, Messages, Photos, Clock, Reminders, Calendar, Weather, Notes, "
             f"Mail, Maps; no readable text in the page structure) - not a real phone. Tasks: the 10 `phone-chore` tasks in "
             f"`mirx.evals.suite.CHORE_TASKS`, picture lane with one call per step (D1-D3), each checked on the phone state "
             f"after a reset; a send/confirm step asks approval (approved in the suite).", "",
             "| Chore | Task | Passed | Median s | Calls (median) | Tokens (median) | Notes |",
             "| --- | --- | --- | --- | --- | --- | --- |"]
    total_pass = total_n = 0
    for task in tasks:
        rows = per_task[task.id]
        passed = sum(1 for r in rows if r["passed"])
        total_pass += passed
        total_n += len(rows)
        med_wall = statistics.median([r["wall_s"] for r in rows])
        med_calls = statistics.median([r["model_calls"] for r in rows])
        med_tok = statistics.median([r["tokens"] for r in rows])
        notes = "; ".join(sorted({(r["note"] or "")[:40] for r in rows if not r["passed"]}))
        lines.append(f"| {task.intent.replace('On the phone, ', '')} | {task.id} | {passed}/{len(rows)} | {med_wall:.2f} | "
                     f"{med_calls:g} | {med_tok:g} | {notes or '-'} |")
    lines += ["", f"Total: **{total_pass}/{total_n}** chore runs passed."]
    body = "\n".join(lines)
    print("\n" + body)
    write_section(ROOT / "docs" / "RESULTS.md", "Phone chores on the Practice Phone (P3)", body)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
