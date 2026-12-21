"""The black box: one hash-chained trace for everything Mirx does (M-03).

One run is one command: a sentence, one rung test, or a game match. Its files live in
`runs/blackbox/<yyyymmdd>/<hhmmss>_<run_id>/` (`trace.jsonl`, `pictures/`, `summary.json`) and one
line is appended to `runs/blackbox/index.jsonl`. Nothing here is ever committed.

Every line is one JSON object with `seq`, `t_ms`, `ms`, `run_id`, `machine`, `kind`, the fields of
that kind, and `prev` (the SHA-256 of the line before it, empty on the first line). Lines go
through a queue to a writer thread so recording never slows the hands.

Run `python -m mirx.blackbox verify <run folder>` to recompute the chain.
"""

from __future__ import annotations

import hashlib
import json
import os
import queue
import threading
import time
import tomllib
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_ROOT = ROOT / "runs" / "blackbox"
KINDS = ("command", "plan", "model", "look", "gate", "act", "wait", "result", "error")
# text that may be written to the trace word for word (rule 2); anything else is its length only.
# The allowlist lives in config (blackbox.toml or blackbox_typed.toml), never in code; the generic
# app names below always stay allowed so a missing config still records the common demo apps.
TYPED_ALLOWED_FILE = Path(__file__).with_name("blackbox_typed.toml")
_GENERIC_TYPED_ALLOWED = frozenset({"subway surfers", "clock", "calculator", "weather", "maps", "app store"})


def _typed_allowed_file() -> Path | None:
    override = os.environ.get("MIRX_TYPED_ALLOWED_FILE")
    if override:
        return Path(override)
    try:
        from .paths import config_dir
        cfg = config_dir() / "blackbox.toml"
        if cfg.is_file():
            return cfg
    except Exception:  # noqa: BLE001 - fall back to the bundled list
        pass
    return TYPED_ALLOWED_FILE if TYPED_ALLOWED_FILE.is_file() else None


def typed_allowed() -> set[str]:
    """Exact lower-case strings that may appear word for word in the trace (config + MIRX_TYPED_ALLOWED)."""
    allowed = set(_GENERIC_TYPED_ALLOWED)
    path = _typed_allowed_file()
    if path is not None:
        try:
            data = tomllib.loads(path.read_text(encoding="utf-8"))
            raw_allowed = data.get("allowed")
            if isinstance(raw_allowed, list):   # a bare string would be iterated letter by letter
                allowed |= {x.strip().lower() for x in raw_allowed if isinstance(x, str) and x.strip()}
        except Exception:  # noqa: BLE001 - unreadable config: only the generic names stay allowed
            pass
    extra = os.environ.get("MIRX_TYPED_ALLOWED", "")
    allowed |= {s.strip().lower() for s in extra.split(",") if s.strip()}
    return allowed


TYPED_ALLOWED = typed_allowed()

_active_lock = threading.Lock()
_active: "Blackbox | None" = None


def current() -> "Blackbox | None":
    with _active_lock:
        return _active


def set_active(bb: "Blackbox | None") -> None:
    global _active
    with _active_lock:
        _active = bb


def system_name() -> str:
    """The machine name recorded in a trace: windows, mac, linux (or whatever platform says)."""
    import platform
    s = platform.system().lower()
    return {"darwin": "mac", "windows": "windows", "linux": "linux"}.get(s, s or "unknown")


def _sha(line_without_prev: dict) -> str:
    data = json.dumps(line_without_prev, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def safe_typed(text: str) -> str:
    """Typed text as it may appear in the trace: word for word only when it is on the allowed list
    (app names, the listed places), otherwise just its length. Never a key, token or password."""
    t = (text or "").strip()
    if t.lower() in typed_allowed():
        return t
    return f"<{len(t)} chars>"


class Blackbox:
    """One traced run. `write()` is non-blocking; a writer thread appends the lines in order."""

    def __init__(self, command: str = "", *, source: str = "script", target: str = "phone",
                 machine: str | None = None, root: str | Path | None = None, run_id: str | None = None,
                 auto_start: bool = True):
        self.root = Path(root) if root else DEFAULT_ROOT
        self.machine = machine or system_name()          # this machine, not always "mac"
        self._lock = threading.Lock()                    # seq, prev and the queue stay in the same order
        self.run_id = run_id or uuid.uuid4().hex[:10]
        now = time.localtime()
        stamp = time.strftime("%Y%m%d", now)
        self.dir = self.root / stamp / f"{time.strftime('%H%M%S', now)}_{self.run_id}"
        self.pictures = self.dir / "pictures"
        self.trace_path = self.dir / "trace.jsonl"
        self.command = command
        self.source, self.target = source, target
        self.started_at = time.time()
        self._seq = 0
        self._prev = ""
        self._counts = {"model_calls": 0, "looks": 0, "acts": 0, "refused": 0}
        self._first_action_ms: float | None = None
        self._slowest = {"kind": None, "ms": 0.0}
        self._queue: "queue.Queue[dict | None]" = queue.Queue()
        self._writer: threading.Thread | None = None
        self._closed = False
        self._ok: bool | None = None
        self._reason = ""
        if auto_start:
            self.start()

    # ---------- lifecycle ----------
    def start(self) -> "Blackbox":
        self.dir.mkdir(parents=True, exist_ok=True)
        self.pictures.mkdir(parents=True, exist_ok=True)
        self._writer = threading.Thread(target=self._drain, daemon=True)
        self._writer.start()
        set_active(self)
        self.write("command", text=self.command, source=self.source, target=self.target)
        return self

    def _drain(self) -> None:
        while True:
            line = self._queue.get()
            if line is None:
                self._queue.task_done()
                return
            try:
                with self.trace_path.open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps(line, separators=(",", ":"), default=str) + "\n")
            except OSError:
                pass
            self._queue.task_done()

    def write(self, kind: str, **fields) -> dict:
        """Append one line (queued). Returns the line as recorded (seq, hash chain filled in)."""
        if kind not in KINDS:
            raise ValueError(f"unknown blackbox kind {kind!r}")
        with self._lock:
            self._seq += 1
            now = time.time()
            line = {"seq": self._seq, "t_ms": int(now * 1000), "ms": int((now - self.started_at) * 1000),
                    "run_id": self.run_id, "machine": self.machine, "kind": kind}
            line.update(fields)
            body = dict(line)
            body["prev"] = self._prev
            self._prev = _sha({k: v for k, v in body.items() if k != "prev"})
            line["prev"] = body["prev"]
            line["hash"] = self._prev
            if kind == "model":
                self._counts["model_calls"] += 1
            elif kind == "look":
                self._counts["looks"] += 1
            elif kind == "act":
                self._counts["acts"] += 1
                if self._first_action_ms is None:
                    self._first_action_ms = float(line["ms"])
            elif kind == "gate" and str(fields.get("verdict", "")).lower() in ("refuse", "block", "deny"):
                self._counts["refused"] += 1
            if self._slowest["kind"] is None or float(line["ms"]) > self._slowest["ms"]:
                self._slowest = {"kind": kind, "ms": float(line["ms"])}
            if self._writer is not None and not self._closed:
                self._queue.put(line)                    # queued under the lock: file order == seq order
        return line

    def picture(self, png: bytes | None, name: str) -> str | None:
        """Save one picture in the run's pictures/ folder (never committed); returns its file name."""
        if not png:
            return None
        try:
            self.pictures.mkdir(parents=True, exist_ok=True)
            fname = name if name.endswith(".png") else f"{name}.png"
            (self.pictures / fname).write_bytes(png)
            return fname
        except OSError:
            return None

    def finish(self, ok: bool, reason: str = "") -> dict:
        """Write the result line, summary.json and the index line; stop the writer."""
        if self._closed:
            return {}
        self._ok, self._reason = bool(ok), reason
        self.write("result", ok=bool(ok), reason=reason,
                   total_ms=int((time.time() - self.started_at) * 1000),
                   first_action_ms=self._first_action_ms, slowest=self._slowest, **self._counts)
        self._queue.join()
        with self._lock:
            self._closed = True
            self._queue.put(None)
        if self._writer is not None:
            self._writer.join(timeout=2.0)
        summary = {"run_id": self.run_id, "command": self.command, "source": self.source,
                   "target": self.target, "machine": self.machine,
                   "started": self.started_at, "ok": bool(ok), "reason": reason,
                   "total_ms": int((time.time() - self.started_at) * 1000),
                   "first_action_ms": self._first_action_ms, "slowest": self._slowest,
                   **self._counts, "dir": str(self.dir)}
        try:
            (self.dir / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
            index = self.root / "index.jsonl"
            index.parent.mkdir(parents=True, exist_ok=True)
            with index.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(summary, separators=(",", ":"), default=str) + "\n")
        except OSError:
            pass
        if current() is self:
            set_active(None)
        return summary

    # ---------- ledger feed ----------
    def on_ledger_row(self, row: dict) -> None:
        """Ledger `on_row` callback: one `model` line per model call, from the ledger itself."""
        kind = row.get("kind")
        if kind == "gate":
            gate = str(row.get("gate") or "")
            verdict = "allow" if gate == "allow" else ("confirm" if gate == "confirm" else "refuse")
            self.write("gate", action=row.get("command"), verdict=verdict,
                       rule=row.get("note") or gate)
            return
        if kind not in ("plan", "decide", "extract", "strategy"):
            return
        note = row.get("note") or ""
        tokens = int(row.get("completion_tokens") or 0)
        outcome = "ok"
        if note == "deadline_missed":
            outcome = "timeout"
        elif note == "empty reply" or (tokens == 0 and row.get("prompt_tokens")):
            outcome = "empty"
        self.write("model", purpose=row.get("command") or row.get("label") or kind,
                   requested_model=row.get("requested_model"), served_model=row.get("served_model"),
                   latency_ms=row.get("latency_ms"), ttft_ms=row.get("ttft_ms"),
                   prompt_tokens=row.get("prompt_tokens"), completion_tokens=row.get("completion_tokens"),
                   outcome=outcome)

    def __enter__(self) -> "Blackbox":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.finish(exc_type is None, "" if exc_type is None else f"{exc_type.__name__}: {exc}")


def record(kind: str, **fields) -> dict | None:
    """Write a line to the active run; with no open run, open an `untracked` run and write there
    (rule 1: an act with no open run is still recorded). Never raises into the caller."""
    try:
        bb = current()
        if bb is None:
            bb = Blackbox("untracked", source="untracked", target="phone", run_id="untracked", auto_start=True)
            set_active(bb)
        return bb.write(kind, **fields)
    except Exception:  # noqa: BLE001 - recording must never break the hand
        return None


def record_act(what: str, *, where=None, keys=None, why: str | None = None,
               front_ok: bool = True, sent: int = 1, before: str | None = None,
               after: str | None = None, **extra) -> dict | None:
    """The single choke point every sender of phone input calls: writes the `act` line."""
    fields = {"what": what, "where": where, "keys": keys, "why": why, "front_ok": bool(front_ok),
              "sent": sent, "before": before, "after": after}
    fields.update(extra)
    return record("act", **fields)


def attach_ledger(ledger, bb: Blackbox | None = None) -> None:
    """Feed `model` lines into the trace from the ledger's `on_row` callback."""
    target = bb or current()
    if target is None:
        return
    prev = getattr(ledger, "on_row", None)

    def on_row(row: dict) -> None:
        if prev is not None:
            try:
                prev(row)
            except Exception:  # noqa: BLE001
                pass
        target.on_ledger_row(row)

    ledger.on_row = on_row


# ---------- verify ----------

def verify(run_dir: str | Path) -> tuple[bool, str]:
    """Recompute the hash chain of a run folder. Returns (ok, message)."""
    d = Path(run_dir)
    trace = d / "trace.jsonl" if d.is_dir() else d
    if not trace.exists():
        return False, f"no trace at {trace}"
    prev = ""
    n = 0
    try:
        with trace.open(encoding="utf-8") as fh:
            for raw in fh:
                if not raw.strip():
                    continue
                line = json.loads(raw)
                n += 1
                want_prev = line.get("prev", "")
                if want_prev != prev:
                    return False, f"line {line.get('seq')}: prev does not match the line before"
                body = {k: v for k, v in line.items() if k not in ("prev", "hash")}
                h = _sha(body)
                if not line.get("hash"):
                    return False, f"line {line.get('seq')}: hash is missing"
                if line["hash"] != h:
                    return False, f"line {line.get('seq')}: hash does not match its content"
                prev = line["hash"]
    except Exception as exc:  # noqa: BLE001
        return False, f"unreadable trace: {exc}"
    return True, f"chain holds ({n} lines)"


if __name__ == "__main__":
    import sys
    if len(sys.argv) >= 3 and sys.argv[1] == "verify":
        ok, msg = verify(sys.argv[2])
        print(("OK: " if ok else "FAIL: ") + msg)
        raise SystemExit(0 if ok else 1)
    print("usage: python -m mirx.blackbox verify <run folder>")
    raise SystemExit(2)
