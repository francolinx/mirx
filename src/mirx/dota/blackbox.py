"""Black box for the Dota hands and scout (planner note S-06, docs/fleet/planner/BLACKBOX.md).

One run per match: runs/dota/<match>/blackbox/trace.jsonl + summary.json. One JSON object per
line, appended, never rewritten, with a SHA-256 hash chain (`prev` = hash of the line before it,
empty on the first line). Lines go through a queue to a writer thread so recording never delays a
click. This is the Dota area's own writer: it is NOT interchangeable with src/mirx/blackbox.py
(different folder layout, the hash covers the whole line rather than the sort_keys body, and
verify() returns (ok, lines, reason) rather than (ok, reason)).
"""

from __future__ import annotations

import hashlib
import json
import os
import platform
import queue
import threading
import time
from pathlib import Path


def default_machine() -> str:
    """Machine label for trace lines: MIRX_MACHINE when set, else the host name."""
    return os.environ.get("MIRX_MACHINE") or platform.node() or "unknown"


def _hash(line: str) -> str:
    return hashlib.sha256(line.encode("utf-8")).hexdigest()


class BlackBox:
    """Thread-safe trace writer with a hash chain. Never raises into the caller."""

    def __init__(self, run_dir: str | Path, run_id: str, machine: str | None = None):
        self.dir = Path(run_dir)
        self.dir.mkdir(parents=True, exist_ok=True)
        self.path = self.dir / "trace.jsonl"
        self.run_id = run_id
        self.machine = machine or default_machine()
        self.t0 = time.time()
        self.seq = 0
        self.prev = ""
        # a coach restart mid-match reopens the same run: continue the chain from the last line
        if self.path.exists():
            try:
                lines = [ln for ln in self.path.read_text(encoding="utf-8").splitlines() if ln.strip()]
                if lines:
                    self.seq = int(json.loads(lines[-1]).get("seq") or 0)
                    self.prev = _hash(lines[-1])
            except Exception:  # noqa: BLE001
                pass
        self._q: "queue.Queue[str | None]" = queue.Queue(maxsize=2048)
        self._lock = threading.Lock()
        self._thread = threading.Thread(target=self._run, name="dota-blackbox", daemon=True)
        self._thread.start()
        self.counts: dict[str, int] = {}

    def _run(self) -> None:
        while True:
            item = self._q.get()
            if item is None:
                return
            try:
                with self.path.open("a", encoding="utf-8") as fh:
                    fh.write(item + "\n")
            except Exception:  # noqa: BLE001
                pass

    def line(self, kind: str, **fields) -> None:
        """Queue one line. Kind: command, plan, model, look, gate, act, wait, result, error."""
        try:
            with self._lock:
                seq = self.seq + 1
                now = time.time()
                row = {"seq": seq, "t_ms": int(now * 1000), "ms": int((now - self.t0) * 1000),
                       "run_id": self.run_id, "machine": self.machine, "kind": kind}
                row.update(fields)
                row["prev"] = self.prev
                text = json.dumps(row, default=str)
                # commit seq/prev/counts only after the line is queued: a full queue drops the
                # line without breaking the hash chain of the lines that follow
                self._q.put_nowait(text)
                self.seq = seq
                self.prev = _hash(text)
                self.counts[kind] = self.counts.get(kind, 0) + 1
        except Exception:  # noqa: BLE001 - the box never breaks the hands
            pass

    def close(self, summary: dict | None = None) -> None:
        try:
            self._q.put_nowait(None)
            self._thread.join(timeout=1.0)
        except Exception:  # noqa: BLE001
            pass
        data = {"run_id": self.run_id, "machine": self.machine, "lines": self.seq,
                "counts": dict(self.counts), "total_ms": int((time.time() - self.t0) * 1000)}
        if summary:
            data.update(summary)
        try:
            (self.dir / "summary.json").write_text(json.dumps(data, indent=1), encoding="utf-8")
        except Exception:  # noqa: BLE001
            pass


def verify(run_dir: str | Path) -> tuple[bool, int, str]:
    """Recompute the hash chain of a run's trace.jsonl: (ok, lines, reason)."""
    path = Path(run_dir) / "trace.jsonl"
    if not path.exists():
        return False, 0, "trace.jsonl not found"
    prev = ""
    n = 0
    for raw in path.read_text(encoding="utf-8").splitlines():
        n += 1
        try:
            row = json.loads(raw)
        except Exception:  # noqa: BLE001
            return False, n, f"line {n} is not JSON"
        if row.get("prev") != prev:
            return False, n, f"line {n}: prev does not match the line before"
        stored = row.pop("prev")
        row["prev"] = stored
        prev = _hash(json.dumps(row, default=str))
    return True, n, "ok"
