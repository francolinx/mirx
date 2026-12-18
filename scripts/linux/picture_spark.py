"""S10: picture mode vs text mode on the Practice Phone, run on the DGX Spark (live `auto`).

Uses the hub's picture-mode runner pieces (`scripts/picture_mode.py`: run_mode, summary) and the
8 PICTURE_TASKS from mirx.evals.suite. Writes runs/picture_spark.json; prints the table.

    .venv/bin/python scripts/linux/picture_spark.py [--port 18794] [--only p1,p2]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from mirx.env import load_dotenv  # noqa: E402
from mirx.evals.suite import PICTURE_TASKS, OfficeServer  # noqa: E402
import picture_mode  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=18794)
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
            print(f"--- {mode} mode ---", flush=True)
            results[mode] = picture_mode.run_mode(mode, tasks, office)
    out = {mode: {"summary": picture_mode.summary(rows), "rows": rows} for mode, rows in results.items()}
    (ROOT / "runs" / "picture_spark.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    for mode, data in out.items():
        s = data["summary"]
        print(f"{mode}: {s['passed']}/{s['n']} passed; tokens/task {s['tokens_per_task']}; "
              f"total tokens {s['tokens']}; cost/success {s['cost_per_success']}; "
              f"median wall {s['median_wall']:.2f}s; served {s['served']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
