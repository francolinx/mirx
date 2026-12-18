"""M09: picture mode beside text mode on the Practice Phone, run from the Mac Mini.

Reuses the hub's `scripts/picture_mode.py` run_mode/summary (read-only) but writes its numbers to
`runs/mac_picture_mode.json` instead of the hub-owned docs/RESULTS.md; the table is copied into
docs/fleet/status/mac/RESULTS.md by hand. Screen: the Practice Phone (synthetic canvas on 127.0.0.1),
not a real phone. Live `auto`.

    .venv/bin/python scripts/mac/picture_mode_mac.py [--port 8795] [--only p1,p2]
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
import picture_mode as pm  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8795)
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
            results[mode] = pm.run_mode(mode, tasks, office)
    out = {"tasks": [t.id for t in tasks],
           "summary": {m: pm.summary(rows) for m, rows in results.items()},
           "results": results}
    (ROOT / "runs" / "mac_picture_mode.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps(out["summary"], indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
