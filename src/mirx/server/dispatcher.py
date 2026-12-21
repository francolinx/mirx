"""Dispatcher: machine registry, task queue, approval queue, ledger aggregation, policy distribution.

FastAPI + SQLite, bound to 127.0.0.1 only. Every /api route needs the token (header X-Fleet-Token,
or ?token= for the WebSocket and the cockpit's own fetches); /, /mic-clock and /health are the public
cockpit pages and health check. Serves the phone cockpit at /.

    python -m mirx.server.dispatcher --port 8765
"""

from __future__ import annotations

import argparse
import hmac
import json
import os
import functools
import sqlite3
import threading
import time as _time
import uuid
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Header, HTTPException, Query, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse, JSONResponse

from ..env import fleet_token, load_dotenv
from ..ledger import summarize
from ..paths import config_dir, package_dir
from ..policy import POLICY_FILE

ROOT = Path(__file__).resolve().parents[3]
COCKPIT_DIR = package_dir() / "cockpit"
DEFAULT_DB = ROOT / "runs" / "dispatcher.sqlite3"

SCHEMA = """
CREATE TABLE IF NOT EXISTS machines (
  id TEXT PRIMARY KEY, name TEXT, kind TEXT, status TEXT DEFAULT 'idle',
  info TEXT, last_seen REAL, registered REAL,
  system TEXT, commit_sha TEXT);
CREATE TABLE IF NOT EXISTS tasks (
  id TEXT PRIMARY KEY, machine TEXT, intent TEXT, status TEXT DEFAULT 'queued',
  result TEXT, created REAL, updated REAL);
CREATE TABLE IF NOT EXISTS ledger (
  id INTEGER PRIMARY KEY AUTOINCREMENT, machine TEXT, task_id TEXT, ts REAL, row TEXT);
CREATE TABLE IF NOT EXISTS approvals (
  id INTEGER PRIMARY KEY AUTOINCREMENT, task_id TEXT, machine TEXT, command TEXT, rule TEXT,
  status TEXT DEFAULT 'pending', created REAL, decided REAL);
CREATE TABLE IF NOT EXISTS kv (k TEXT PRIMARY KEY, v TEXT);
CREATE TABLE IF NOT EXISTS tips (
  id INTEGER PRIMARY KEY AUTOINCREMENT, source TEXT, clock TEXT, text TEXT,
  served_model TEXT, cost_usd REAL, ts REAL);
"""


def create_app(db_path: str | Path | None = None, token: str | None = None,
               cockpit_dir: str | Path | None = None, runs_dir: str | Path | None = None) -> FastAPI:
    load_dotenv()
    token = token if token is not None else os.environ.get("FLEET_TOKEN", "")
    if not token:
        raise RuntimeError("FLEET_TOKEN is not set. Put it in .env (never commit it); "
                           "run `python scripts/first_run.py` to create .env and a token.")
    db_path = Path(db_path) if db_path else DEFAULT_DB
    db_path.parent.mkdir(parents=True, exist_ok=True)
    cockpit = Path(cockpit_dir) if cockpit_dir else COCKPIT_DIR
    runs = Path(runs_dir) if runs_dir else ROOT / "runs"
    conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    # older databases predate the system/commit columns (H04): add them in place
    cols = {r["name"] for r in conn.execute("PRAGMA table_info(machines)").fetchall()}
    for col in ("system", "commit_sha"):
        if col not in cols:
            conn.execute(f"ALTER TABLE machines ADD COLUMN {col} TEXT")
    conn.commit()
    app = FastAPI(title="Mirx dispatcher", docs_url=None, redoc_url=None, openapi_url=None)
    app.state.token = token
    app.state.db = conn
    db_lock = threading.RLock()
    prepares: dict[str, dict] = {}          # B1: one pending prepare per machine (in memory, never stored)
    frames: dict[str, dict] = {}            # I1: newest live frame per machine (memory only, never stored)
    watched: dict[str, float] = {}          # I1: when a cockpit last fetched this machine's frame

    def locked(fn):
        @functools.wraps(fn)
        def wrapper(*a, **k):
            with db_lock:
                return fn(*a, **k)
        return wrapper

    def auth(x_fleet_token: str | None, token_q: str | None) -> None:
        # constant-time compare: no timing hint about the token
        if not hmac.compare_digest((x_fleet_token or token_q or "").encode(), token.encode()):
            raise HTTPException(status_code=401, detail="missing or wrong token (send X-Fleet-Token from .env)")

    def now() -> float:
        return round(_time.time(), 3)

    def policy_text() -> str:
        row = conn.execute("SELECT v FROM kv WHERE k='policy'").fetchone()
        if row:
            return row["v"]
        return POLICY_FILE.read_text(encoding="utf-8") if POLICY_FILE.exists() else ""

    # ---------- machines ----------

    @app.post("/api/register")
    @locked
    def register(body: dict, request: Request, x_fleet_token: str | None = Header(None)):
        auth(x_fleet_token, request.query_params.get("token"))
        name, kind = str(body.get("name") or "machine"), str(body.get("kind") or "mock")
        system, commit = str(body.get("system") or ""), str(body.get("commit") or "")
        mid = str(body.get("machine_id") or uuid.uuid4().hex[:8])
        conn.execute("INSERT INTO machines(id,name,kind,status,info,last_seen,registered,system,commit_sha) "
                     "VALUES(?,?,?,?,?,?,?,?,?) "
                     "ON CONFLICT(id) DO UPDATE SET name=excluded.name, kind=excluded.kind, status='idle', "
                     "info=excluded.info, last_seen=excluded.last_seen, system=excluded.system, "
                     "commit_sha=excluded.commit_sha",
                     (mid, name, kind, "idle", json.dumps(body.get("info") or {}), now(), now(), system, commit))
        conn.commit()
        return {"machine_id": mid, "policy": policy_text()}

    @app.post("/api/machines/{mid}/heartbeat")
    @locked
    def heartbeat(mid: str, body: dict | None = None, request: Request = None,
                  x_fleet_token: str | None = Header(None)):
        auth(x_fleet_token, request.query_params.get("token"))
        status = (body or {}).get("status", "idle")
        cur = conn.execute("UPDATE machines SET last_seen=?, status=? WHERE id=?", (now(), status, mid))
        conn.commit()
        # unknown id: still 200 and ok (older runners ignore the body), but says it matched nothing
        return {"ok": True, "known": cur.rowcount > 0}

    @app.get("/api/machines")
    @locked
    def machines(request: Request, x_fleet_token: str | None = Header(None)):
        auth(x_fleet_token, request.query_params.get("token"))
        rows = conn.execute("SELECT * FROM machines ORDER BY registered").fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["info"] = json.loads(d["info"] or "{}")
            d["commit"] = d.pop("commit_sha", None) or ""
            d["online"] = bool(d["last_seen"] and now() - d["last_seen"] < 30)   # 30 s without a heartbeat = away
            d["state"] = ("busy" if d["status"] == "busy" else "idle") if d["online"] else "away"
            d["thumbnail"] = d["info"].pop("thumbnail", None)
            out.append(d)
        return out

    @app.delete("/api/machines/{mid}")
    @locked
    def remove_machine(mid: str, request: Request, x_fleet_token: str | None = Header(None)):
        """Forget a machine that is gone (e.g. the fleet check's own mock runner)."""
        auth(x_fleet_token, request.query_params.get("token"))
        conn.execute("DELETE FROM machines WHERE id=?", (mid,))
        conn.commit()
        frames.pop(mid, None)
        watched.pop(mid, None)
        return {"ok": True, "removed": mid}

    # ---------- live screens (I1): newest JPEG per machine, memory only ----------

    @app.post("/api/machines/{mid}/frame")
    async def post_frame(mid: str, request: Request, x_fleet_token: str | None = Header(None),
                         x_frame_label: str | None = Header(None)):
        auth(x_fleet_token, request.query_params.get("token"))
        data = await request.body()
        if not data or len(data) > 1_500_000:
            raise HTTPException(400, "frame must be a non-empty JPEG under 1.5 MB")
        seq = int((frames.get(mid) or {}).get("seq", 0)) + 1
        frames[mid] = {"jpeg": data, "seq": seq, "ts": now(), "label": (x_frame_label or "")[:120]}
        return {"ok": True, "seq": seq}

    @app.get("/api/machines/{mid}/frame")
    def get_frame(mid: str, request: Request, x_fleet_token: str | None = Header(None), since: int = 0):
        """The newest frame for this machine, or 204 when there is nothing newer than `since`."""
        from fastapi.responses import Response
        auth(x_fleet_token, request.query_params.get("token"))
        watched[mid] = now()
        f = frames.get(mid)
        if not f or f["seq"] <= since:
            return Response(status_code=204)
        return Response(content=f["jpeg"], media_type="image/jpeg",
                        headers={"X-Frame-Seq": str(f["seq"]), "X-Frame-Label": f["label"],
                                 "Cache-Control": "no-store"})

    @app.get("/api/machines/{mid}/watching")
    def watching(mid: str, request: Request, x_fleet_token: str | None = Header(None)):
        """True while a cockpit fetched this machine's frame in the last 2.5 s."""
        auth(x_fleet_token, request.query_params.get("token"))
        return {"watching": (now() - watched.get(mid, 0.0)) < 2.5}

    # ---------- coach tips (one-way cards, e.g. a Dota coach) ----------

    @app.post("/api/tips")
    @locked
    def add_tip(body: dict, request: Request, x_fleet_token: str | None = Header(None)):
        auth(x_fleet_token, request.query_params.get("token"))
        text = str(body.get("text") or "").strip()
        if not text:
            raise HTTPException(400, "text is required")
        cost = body.get("cost_usd")
        if cost is not None:
            try:
                cost = float(cost)
            except (TypeError, ValueError):
                raise HTTPException(400, "cost_usd must be a number")
        cur = conn.execute("INSERT INTO tips(source,clock,text,served_model,cost_usd,ts) VALUES(?,?,?,?,?,?)",
                           (str(body.get("source") or "coach")[:40], str(body.get("clock") or "")[:20], text[:400],
                            str(body.get("served_model") or "")[:60], cost, now()))
        conn.commit()
        return {"id": cur.lastrowid, "ts": now()}

    @app.get("/api/tips")
    @locked
    def tips(request: Request, x_fleet_token: str | None = Header(None), limit: int = 20):
        auth(x_fleet_token, request.query_params.get("token"))
        rows = conn.execute("SELECT * FROM tips ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in reversed(rows)]

    # ---------- tasks ----------

    @app.post("/api/tasks")
    @locked
    def submit(body: dict, request: Request, x_fleet_token: str | None = Header(None)):
        auth(x_fleet_token, request.query_params.get("token"))
        intent, machine = str(body.get("intent") or "").strip(), body.get("machine")
        if not intent:
            raise HTTPException(400, "intent is required")
        if not machine:
            raise HTTPException(400, "machine is required")
        if not isinstance(machine, str):
            raise HTTPException(400, "machine must be a string")
        if not conn.execute("SELECT 1 FROM machines WHERE id=?", (machine,)).fetchone():
            raise HTTPException(404, f"unknown machine {machine}")
        tid = uuid.uuid4().hex[:10]
        conn.execute("INSERT INTO tasks(id,machine,intent,status,created,updated) VALUES(?,?,?,'queued',?,?)",
                     (tid, machine, intent, now(), now()))
        conn.commit()
        return {"id": tid, "machine": machine, "status": "queued"}

    @app.post("/api/prepare")
    @locked
    def prepare(body: dict, request: Request, x_fleet_token: str | None = Header(None)):
        """Part B1: the cockpit sends a stable interim transcript while the person is still speaking.
        The runner may do read-only work for it; nothing is executed for a prepare."""
        auth(x_fleet_token, request.query_params.get("token"))
        text, machine = str(body.get("text") or "").strip(), body.get("machine")
        if not text:
            raise HTTPException(400, "text is required")
        if not machine:
            raise HTTPException(400, "machine is required")
        if not isinstance(machine, str):
            raise HTTPException(400, "machine must be a string")
        if not conn.execute("SELECT 1 FROM machines WHERE id=?", (machine,)).fetchone():
            raise HTTPException(404, f"unknown machine {machine}")
        prepares[machine] = {"text": text[:400], "ts": now()}
        return {"ok": True}

    @app.get("/api/machines/{mid}/tasks/next")
    def next_task(mid: str, request: Request, x_fleet_token: str | None = Header(None), wait: float = 0.0):
        """Pull the next queued task. `wait` (seconds, max 2) long-polls: the runner gets a task the moment
        it is queued instead of on the next poll tick (time to first action, and it wakes at once for voice)."""
        auth(x_fleet_token, request.query_params.get("token"))
        deadline = _time.time() + max(0.0, min(float(wait or 0.0), 2.0))
        while True:
            with db_lock:
                conn.execute("UPDATE machines SET last_seen=?, status='idle' WHERE id=?", (now(), mid))
                row = conn.execute("SELECT * FROM tasks WHERE machine=? AND status='queued' ORDER BY created LIMIT 1",
                                   (mid,)).fetchone()
                if row:
                    conn.execute("UPDATE tasks SET status='running', updated=? WHERE id=?", (now(), row["id"]))
                    conn.execute("UPDATE machines SET status='busy', last_seen=? WHERE id=?", (now(), mid))
                    conn.commit()
                    return {"task": {"id": row["id"], "intent": row["intent"], "machine": mid,
                                     "created": row["created"]},             # created = t_submit (H05)
                            "prepare": prepares.pop(mid, None)}
                prep = prepares.pop(mid, None)
                conn.commit()
                if prep is not None:
                    return {"task": None, "prepare": prep}
            if _time.time() >= deadline:
                return {"task": None, "prepare": None}
            _time.sleep(0.02)

    @app.post("/api/tasks/{tid}/result")
    @locked
    def result(tid: str, body: dict, request: Request, x_fleet_token: str | None = Header(None)):
        auth(x_fleet_token, request.query_params.get("token"))
        status = "done" if body.get("success") else "blocked"
        cur = conn.execute("UPDATE tasks SET status=?, result=?, updated=? WHERE id=?",
                           (status, json.dumps(body.get("result") or body), now(), tid))
        if cur.rowcount:
            conn.execute("UPDATE machines SET status='idle', last_seen=? WHERE id=(SELECT machine FROM tasks WHERE id=?)",
                         (now(), tid))
        conn.commit()
        # unknown task id: still 200 and ok (backward-compatible), with known=false so a caller can tell
        return {"ok": True, "known": cur.rowcount > 0}

    @app.post("/api/tasks/{tid}/ledger")
    @locked
    def push_ledger(tid: str, body: dict, request: Request, x_fleet_token: str | None = Header(None)):
        auth(x_fleet_token, request.query_params.get("token"))
        rows = body.get("rows")
        if rows is None:
            rows = []
        if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
            raise HTTPException(400, "rows must be a list of ledger rows")
        for row in rows:
            if row.get("machine") is not None and not isinstance(row.get("machine"), str):
                raise HTTPException(400, "ledger row machine must be a string")
            for key in ("ts", "cost_usd", "prompt_tokens", "completion_tokens"):
                val = row.get(key)
                if val is not None and (isinstance(val, bool) or not isinstance(val, (int, float))):
                    raise HTTPException(400, f"ledger row {key} must be a number")
        for row in rows:
            conn.execute("INSERT INTO ledger(machine,task_id,ts,row) VALUES(?,?,?,?)",
                         (row.get("machine"), tid, row.get("ts") or now(), json.dumps(row)))
        conn.commit()
        return {"accepted": len(rows)}

    @app.get("/api/tasks/{tid}/status")
    @locked
    def task_status(tid: str, request: Request, x_fleet_token: str | None = Header(None)):
        """Just the status of one task (the draw planner asks this to stop within a stroke)."""
        auth(x_fleet_token, request.query_params.get("token"))
        row = conn.execute("SELECT status FROM tasks WHERE id=?", (tid,)).fetchone()
        return {"status": row["status"] if row else "missing"}

    @app.post("/api/tasks/{tid}/stop")
    @locked
    def stop_task(tid: str, request: Request, x_fleet_token: str | None = Header(None)):
        """The cockpit's Stop on a paused task ("You took control"): mark it stopped."""
        auth(x_fleet_token, request.query_params.get("token"))
        conn.execute("UPDATE tasks SET status='stopped', updated=? WHERE id=? AND status IN ('running','blocked','queued')",
                     (now(), tid))
        conn.commit()
        return {"ok": True}

    @app.get("/api/tasks")
    @locked
    def tasks(request: Request, x_fleet_token: str | None = Header(None), limit: int = 50):
        auth(x_fleet_token, request.query_params.get("token"))
        rows = conn.execute("SELECT * FROM tasks ORDER BY created DESC LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in rows]

    # ---------- drafts (meeting commitments) ----------

    @app.post("/api/drafts")
    @locked
    def add_draft(body: dict, request: Request, x_fleet_token: str | None = Header(None)):
        """A meeting commitment becomes a draft task in the approval queue; nothing runs until approved."""
        auth(x_fleet_token, request.query_params.get("token"))
        intent = str(body.get("intent") or "").strip()
        if not intent:
            raise HTTPException(400, "intent is required")
        quote = str(body.get("quote") or "")[:120]
        rule = f"draft from {body.get('speaker') or 'meeting'}: \"{quote}\""
        cur = conn.execute("INSERT INTO approvals(task_id,machine,command,rule,status,created) "
                           "VALUES('draft',?,?,?,'pending',?)",
                           (str(body.get("source") or "meeting"), intent, rule, now()))
        conn.commit()
        return {"approval_id": cur.lastrowid, "status": "pending"}

    # ---------- approvals ----------

    @app.post("/api/tasks/{tid}/approvals")
    @locked
    def ask_approval(tid: str, body: dict, request: Request, x_fleet_token: str | None = Header(None)):
        auth(x_fleet_token, request.query_params.get("token"))
        for key in ("machine", "command", "rule"):
            val = body.get(key)
            if val is not None and not isinstance(val, str):
                raise HTTPException(400, f"{key} must be a string")
            if not isinstance(val, str) or not val.strip():
                raise HTTPException(400, f"{key} is required")
        cur = conn.execute("INSERT INTO approvals(task_id,machine,command,rule,status,created) VALUES(?,?,?,?,'pending',?)",
                           (tid, body.get("machine"), body.get("command"), body.get("rule"), now()))
        conn.commit()
        return {"approval_id": cur.lastrowid, "status": "pending"}

    @app.get("/api/approvals")
    @locked
    def approvals(request: Request, x_fleet_token: str | None = Header(None), status: str | None = None):
        auth(x_fleet_token, request.query_params.get("token"))
        if status:
            rows = conn.execute("SELECT * FROM approvals WHERE status=? ORDER BY created DESC", (status,)).fetchall()
        else:
            rows = conn.execute("SELECT * FROM approvals ORDER BY created DESC LIMIT 50").fetchall()
        return [dict(r) for r in rows]

    @app.get("/api/approvals/{aid}")
    @locked
    def approval(aid: int, request: Request, x_fleet_token: str | None = Header(None)):
        auth(x_fleet_token, request.query_params.get("token"))
        row = conn.execute("SELECT * FROM approvals WHERE id=?", (aid,)).fetchone()
        if not row:
            raise HTTPException(404, "no such approval")
        return dict(row)

    @app.post("/api/approvals/{aid}/decide")
    @locked
    def decide_approval(aid: int, body: dict, request: Request, x_fleet_token: str | None = Header(None)):
        auth(x_fleet_token, request.query_params.get("token"))
        row = conn.execute("SELECT * FROM approvals WHERE id=?", (aid,)).fetchone()
        if not row:
            raise HTTPException(404, "no such approval")
        if row["status"] != "pending":
            return {"ok": True, "status": row["status"]}
        status = "approved" if body.get("approve") else "denied"
        conn.execute("UPDATE approvals SET status=?, decided=? WHERE id=?", (status, now(), aid))
        conn.commit()
        return {"ok": True, "status": status}

    # ---------- ledger & summary ----------

    @app.get("/api/ledger")
    @locked
    def ledger_rows(request: Request, x_fleet_token: str | None = Header(None), limit: int = 200):
        auth(x_fleet_token, request.query_params.get("token"))
        rows = conn.execute("SELECT * FROM ledger ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [json.loads(r["row"]) for r in reversed(rows)]

    def _summary() -> dict:
        rows = [json.loads(r["row"]) for r in conn.execute("SELECT row FROM ledger ORDER BY id").fetchall()]
        total = summarize(rows)
        per_machine = {}
        for m in {r.get("machine") or "?" for r in rows}:
            per_machine[m] = summarize([r for r in rows if (r.get("machine") or "?") == m])
        live = [r for r in rows if r.get("command") == "live frame"]
        live_stats = {"frames": len(live), "tokens": 0, "cost_usd": None, "per_minute_usd": None, "span_s": 0.0}
        if live:
            live_stats["tokens"] = sum((r.get("prompt_tokens") or 0) + (r.get("completion_tokens") or 0) for r in live)
            costs = [r.get("cost_usd") for r in live]
            ts = [r.get("ts") for r in live if r.get("ts")]
            span = (max(ts) - min(ts)) if len(ts) >= 2 else 0.0
            live_stats["span_s"] = round(span, 1)
            if all(c is not None for c in costs):
                total_cost = round(sum(costs), 8)
                live_stats["cost_usd"] = total_cost
                live_stats["per_minute_usd"] = round(total_cost / (max(span, 1.0) / 60.0), 6)
        return {"total": total, "per_machine": per_machine, "rows": len(rows), "live": live_stats}

    @app.get("/api/summary")
    @locked
    def summary(request: Request, x_fleet_token: str | None = Header(None)):
        auth(x_fleet_token, request.query_params.get("token"))
        return _summary()

    def _story_cards() -> dict:
        """N13: the story-card cue sheet (config/story_cards.toml) and the last card drawn."""
        from ..story import SheetError, load_sheet
        path = config_dir() / "story_cards.toml"
        try:
            cards, err = load_sheet(path), None
        except (SheetError, OSError) as exc:
            cards, err = [], str(exc)
        last = None
        try:
            last = json.loads((runs / "story_state.json").read_text(encoding="utf-8")).get("last")
        except Exception:  # noqa: BLE001 - no card drawn yet
            pass
        return {"cards": cards, "error": err, "last": last}

    @app.get("/api/story_cards")
    @locked
    def story_cards(request: Request, x_fleet_token: str | None = Header(None)):
        auth(x_fleet_token, request.query_params.get("token"))
        return _story_cards()

    @app.get("/api/state")
    @locked
    def state(request: Request, x_fleet_token: str | None = Header(None)):
        """One snapshot for the cockpit: machines, recent tasks, pending approvals, meter."""
        auth(x_fleet_token, request.query_params.get("token"))
        return {
            "machines": machines(request, x_fleet_token),
            "tasks": tasks(request, x_fleet_token, limit=15),
            "approvals": approvals(request, x_fleet_token, status="pending"),
            "summary": _summary(),
            "ledger": ledger_rows(request, x_fleet_token, limit=80),
            "tips": tips(request, x_fleet_token, limit=10),
            "story_cards": _story_cards(),
            "server_time": now(),
        }

    # ---------- policy distribution ----------

    @app.get("/api/policy")
    @locked
    def get_policy(request: Request, x_fleet_token: str | None = Header(None)):
        auth(x_fleet_token, request.query_params.get("token"))
        return {"policy": policy_text()}

    @app.post("/api/policy")
    @locked
    def set_policy(body: dict, request: Request, x_fleet_token: str | None = Header(None)):
        auth(x_fleet_token, request.query_params.get("token"))
        text = str(body.get("policy") or "")
        if "[policy]" not in text:
            raise HTTPException(400, "policy must contain a [policy] section")
        conn.execute("INSERT INTO kv(k,v) VALUES('policy',?) ON CONFLICT(k) DO UPDATE SET v=excluded.v", (text,))
        conn.commit()
        return {"ok": True}

    # ---------- websocket push ----------

    @app.websocket("/ws")
    async def ws(sock: WebSocket, token_q: str = Query("", alias="token")):
        if not hmac.compare_digest(token_q.encode(), token.encode()):
            await sock.close(code=4401)
            return
        await sock.accept()
        try:
            while True:
                await sock.receive_text()          # client pings; we reply with state
                await sock.send_json({"type": "state"})
        except WebSocketDisconnect:
            return

    # ---------- cockpit ----------

    @app.get("/", response_class=HTMLResponse)
    @locked
    def cockpit_page():
        index = cockpit / "index.html"
        if not index.exists():
            return HTMLResponse("<h1>Mirx</h1><p>Cockpit not built yet.</p>")
        return HTMLResponse(index.read_text(encoding="utf-8"))

    @app.get("/mic-clock", response_class=HTMLResponse)
    @locked
    def mic_clock_page():
        """Part A1: the real-microphone clock page (ten fixed commands)."""
        page = cockpit / "mic_clock.html"
        if not page.exists():
            return HTMLResponse("<h1>Mic clock</h1><p>Page missing.</p>")
        return HTMLResponse(page.read_text(encoding="utf-8"))

    @app.post("/api/mic_clock")
    @locked
    def save_mic_clock(body: dict, request: Request, x_fleet_token: str | None = Header(None)):
        """Part A1: write the ten-command table to runs/mic_clock.json and return its summary."""
        from ..mic_clock import write_table
        auth(x_fleet_token, request.query_params.get("token"))
        rows = body.get("rows")
        if not isinstance(rows, list) or not rows:
            raise HTTPException(400, "rows are required")
        if not all(isinstance(row, dict) for row in rows):
            raise HTTPException(400, "rows must be a list of row objects")
        path = runs / "mic_clock.json"
        summary = write_table(path, rows)
        return {"ok": True, "path": str(path), "summary": summary}

    @app.get("/health")
    @locked
    def health():
        return {"ok": True}

    return app


def main() -> None:
    import uvicorn

    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--db", default=str(DEFAULT_DB))
    args = parser.parse_args()
    if args.host not in ("127.0.0.1", "localhost"):
        raise SystemExit("refusing to bind to a non-loopback address")
    app = create_app(db_path=args.db, token=fleet_token())
    print(f"Mirx dispatcher on http://127.0.0.1:{args.port}  (token required; see .env)")
    uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
