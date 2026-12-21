"""Part A1: the real-microphone clock.

Ten fixed commands spoken into the cockpit page (`/mic-clock`). The page records, from the browser's
own recognition events: the last interim change, the final result, and the first action (from the
dispatcher ledger). This module holds the timing maths and the table writer, so it can be tested
with recorded event timelines and no microphone.
"""

from __future__ import annotations

import json
import math
import statistics
from pathlib import Path

FIXED_COMMANDS = ["scroll down", "scroll up", "page down", "page up", "copy", "paste", "undo", "save",
                  "select all", "go back"]


def row(command: str, said: str, interim_changes: list[float], final_ts: float,
        first_action_ts: float | None) -> dict:
    """One command's row from timestamps in seconds (browser clock for interim/final, dispatcher clock
    for the first action; both run on the same machine)."""
    last_interim = max(interim_changes) if interim_changes else None
    ms = round((first_action_ts - final_ts) * 1000.0, 1) if first_action_ts is not None else None
    return {
        "command": command,
        "said": said,
        "interim_changes": len(interim_changes),
        "last_interim_before_final_ms": round((final_ts - last_interim) * 1000.0, 1) if last_interim is not None else None,
        "ms_to_first_action": ms,
        "ok": ms is not None and said.strip().lower().rstrip(".!?") == command.lower(),
    }


def _finite_number(value) -> bool:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:          # an int too large for a float, e.g. 10**400
        return False


def validate_rows(rows: list[dict]) -> None:
    """Raise ValueError unless every row has the types the summary and the JSON table rely on."""
    if not isinstance(rows, list) or not rows:
        raise ValueError("rows must be a non-empty list of objects")
    for i, r in enumerate(rows):
        if not isinstance(r, dict):
            raise ValueError(f"row {i} must be an object")
        if not isinstance(r.get("command"), str) or not isinstance(r.get("said"), str):
            raise ValueError(f"row {i}: command and said must be strings")
        if not isinstance(r.get("ok"), bool):
            raise ValueError(f"row {i}: ok must be true or false")
        for name in ("ms_to_first_action", "last_interim_before_final_ms"):
            value = r.get(name)
            if value is not None and not _finite_number(value):
                raise ValueError(f"row {i}: {name} must be a finite number or null")


def summarize(rows: list[dict]) -> dict:
    """Median and p90 of the successful rows' milliseconds to first action."""
    validate_rows(rows)
    good = sorted(r["ms_to_first_action"] for r in rows if r.get("ok") and r.get("ms_to_first_action") is not None)
    if not good:
        return {"n": len(rows), "measured": 0, "ok": sum(1 for r in rows if r.get("ok")),
                "median_ms": None, "p90_ms": None}
    p90 = good[min(len(good) - 1, int(round(0.9 * (len(good) - 1))))]
    return {"n": len(rows), "measured": len(good), "ok": sum(1 for r in rows if r.get("ok")),
            "median_ms": round(statistics.median(good), 1), "p90_ms": round(p90, 1)}


def write_table(path: str | Path, rows: list[dict]) -> dict:
    """Write the table (JSON) to `path` and return the summary."""
    path = Path(path)
    summary = summarize(rows)          # validate before touching the disk
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"summary": summary, "rows": rows}, indent=2), encoding="utf-8")
    return summary
