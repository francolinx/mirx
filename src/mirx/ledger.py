"""Cost ledger: one JSONL row per step, on every machine. The phone's cost meter reads this."""

from __future__ import annotations

import json
import threading
import time
from collections import defaultdict
from pathlib import Path
from typing import Any, Iterable

FIELDS = (
    "ts", "task_id", "machine", "step",
    "kind",              # see KINDS
    "requested_model",   # "auto" for every model step
    "served_model",      # response.model: the model Nexus Auto actually used
    "prompt_tokens", "completion_tokens", "cached_tokens",
    "latency_ms",
    "ttft_ms",           # time to first token of a streamed call (part C1 deadline measurement)
    "cost_usd",          # None unless a sourced price table is configured; never guessed
    "command",           # the command line or a short label
    "gate",              # "allow" | "confirm" | "block: <rule>" | None
    "note",
    "timing",            # first-action timestamps (H05): t_submit, t_observed, t_first_token, t_first_line, t_first_action
)

# Model steps: plan, decide, extract (meeting), strategy (Dota).
# Free steps: instant (zero-model grammar), replay (saved skill), action (desktop act), gate.
KINDS = ("plan", "decide", "extract", "strategy", "instant", "replay", "action", "gate")
MODEL_KINDS = ("plan", "decide", "extract", "strategy")


class Ledger:
    def __init__(self, path: str | Path, machine: str = "local", on_row=None):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.machine = machine
        self._step = 0
        self._lock = threading.Lock()  # live-mode frames and the planner may log from two threads
        self.on_row = on_row          # optional callback (used by the runner to stream rows)

    def record(self, **fields: Any) -> dict:
        unknown = set(fields) - set(FIELDS)
        if unknown:
            raise KeyError(f"unknown ledger fields: {sorted(unknown)}")
        if fields.get("kind") not in KINDS:
            raise ValueError(f"kind must be one of {KINDS}, got {fields.get('kind')!r}")
        with self._lock:
            row = {name: None for name in FIELDS}
            row.update(fields)
            row["ts"] = round(time.time(), 3)
            row["machine"] = row["machine"] or self.machine
            if row["step"] is None:
                row["step"] = self._step
            self._step = int(row["step"]) + 1
            with self.path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(row, default=str) + "\n")
        if self.on_row is not None:
            self.on_row(dict(row))
        return row


def read(path: str | Path) -> list[dict]:
    with Path(path).open(encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def summarize(rows: Iterable[dict]) -> dict:
    """Totals for the cost meter. Cost stays None when no row carries a cost."""
    by_model: dict[str, dict] = defaultdict(lambda: {"calls": 0, "tokens": 0, "cost_usd": None})
    by_kind: dict[str, int] = defaultdict(int)
    blocked = free_steps = model_steps = unpriced = 0
    for row in rows:
        kind = row.get("kind") or "?"
        by_kind[kind] += 1
        if str(row.get("gate") or "").startswith("block"):
            blocked += 1
        if kind in MODEL_KINDS:
            model_steps += 1
            m = by_model[row.get("served_model") or "unknown"]
            m["calls"] += 1
            m["tokens"] += (row.get("prompt_tokens") or 0) + (row.get("completion_tokens") or 0)
            if row.get("cost_usd") is not None:
                m["cost_usd"] = round((m["cost_usd"] or 0.0) + float(row["cost_usd"]), 8)
            elif row.get("prompt_tokens"):
                unpriced += 1
        elif kind in ("instant", "replay"):
            free_steps += 1
    costs = [m["cost_usd"] for m in by_model.values() if m["cost_usd"] is not None]
    return {
        "unpriced_calls": unpriced,      # > 0 means the dollar total would be partial, so it is withheld
        "by_kind": dict(by_kind),
        "model_steps": model_steps,
        "free_steps": free_steps,
        "blocked": blocked,
        "by_model": {k: dict(v) for k, v in by_model.items()},
        "total_cost_usd": round(sum(costs), 6) if costs and not unpriced else None,
    }
