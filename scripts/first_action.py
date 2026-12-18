"""H05: time to first action (docs/fleet/LIVE_LOOP.md Work 1), measured with live Nexus `auto`.

    .venv\\Scripts\\python.exe scripts\\first_action.py [--runs 20] [--conditions 1 2 3 4 5] [--port 8792]

Starts its own dispatcher and Practice Office on 127.0.0.1, then for each cumulative condition
(1 as before, 2 +warm connection, 3 +observe early, 4 +cache-friendly prompt, 5 +short first step)
starts a browser runner subprocess with MIRX_FA=<condition>, runs `--runs` Practice Office tasks
alternating a typed-value first step ("In the Sheet, enter N in cell C3.") and a click-first task
("In Files, create a new folder called ReportsN."), and reads the five timestamps from the ledger
rows the runner streams back. t_submit is the dispatcher's accept time; t_first_action is when the
first command has been carried out. Reports median and 90th percentile in ms, the success rate (the
task is done AND the Practice Office state is right), the served models and cached tokens, and
writes the table to docs/RESULTS.md under "Time to first action".
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import socket
import statistics
import subprocess
import sys
import threading
import time
import urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from mirx.results_doc import write_section  # noqa: E402

TOKEN = "first-action-test-token"
CHECKER = {"X-Checker-Token": "practice-office-checker"}
CONDITIONS = {
    1: "as before",
    2: "+ warm connection (keep-alive after 30 s idle)",
    3: "+ observe early",
    4: "+ cache-friendly prompt",
    5: "+ short first step",
    6: "kept default: 2 + 3 + 5 (cache-friendly prompt dropped)",
}


def free_port(start: int) -> int:
    for port in range(start, start + 40):
        with socket.socket() as s:
            if s.connect_ex(("127.0.0.1", port)) != 0:
                return port
    raise RuntimeError("no free port")


def http(url: str, method: str = "GET", body: dict | None = None, headers: dict | None = None, timeout: float = 15):
    req = urllib.request.Request(url, method=method,
                                 data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Content-Type": "application/json", **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode() or "{}")


class Server:
    def __init__(self, app, port: int):
        import uvicorn
        self.srv = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error"))
        self.thread = threading.Thread(target=self.srv.run, daemon=True)
        self.thread.start()
        for _ in range(100):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=1).read()
                break
            except Exception:
                time.sleep(0.05)

    def stop(self) -> None:
        self.srv.should_exit = True
        self.thread.join(timeout=5)


def pct(values: list[float], q: float) -> float:
    """Nearest-rank percentile (q in 0..1)."""
    if not values:
        return float("nan")
    s = sorted(values)
    idx = min(len(s) - 1, max(0, int(round(q * (len(s) - 1)))))
    return s[idx]


def run_condition(cond: int, runs: int, disp_url: str, office_url: str, port: int, keep: bool, gap: float = 0.0) -> dict:
    from mirx.server.dispatcher import create_app
    dport = int(disp_url.rsplit(":", 1)[1])
    db = ROOT / "runs" / f"first_action_{port}_c{cond}.sqlite3"
    if db.exists():
        db.unlink()
    disp = Server(create_app(db_path=db, token=TOKEN), dport)
    runs_dir = ROOT / "runs" / f"first_action_c{cond}"
    shutil.rmtree(runs_dir, ignore_errors=True)
    stop_file = runs_dir / "stop"
    runs_dir.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, MIRX_FA=str(cond), FLEET_TOKEN=TOKEN, PYTHONPATH=str(ROOT / "src"))
    proc = subprocess.Popen([sys.executable, "-m", "mirx.agent_runner", "--agent", "browser", "--name", "fa",
                             "--url", disp_url, "--office-url", office_url, "--runs-dir", str(runs_dir),
                             "--stop-file", str(stop_file)], env=env)
    H = {"X-Fleet-Token": TOKEN}
    records = []
    try:
        machine = None
        for _ in range(200):
            ms = http(disp_url + "/api/machines", headers=H)
            machine = next((m for m in ms if m["name"] == "fa" and m["online"]), None)
            if machine:
                break
            time.sleep(0.1)
        if not machine:
            raise RuntimeError("runner did not register")
        mid = machine["id"]
        for i in range(runs):
            http(office_url + "/api/reset", method="POST", headers=CHECKER)
            n = i + 1
            if i % 2 == 0:
                intent = f"In the Sheet, enter {n} in cell C3."
                check = lambda s, n=n: (s["sheet"]["cells"].get("C3") == str(n))
            else:
                intent = f"In Files, create a new folder called Reports{n}."
                check = lambda s, n=n: (f"Reports{n}" in s["files"]["folders"])
            posted = http(disp_url + "/api/tasks", method="POST", body={"machine": mid, "intent": intent}, headers=H)
            tid = posted["id"]
            status, result = "queued", {}
            end = time.time() + 90
            while time.time() < end:
                tasks = http(disp_url + "/api/tasks", headers=H)
                row = next((t for t in tasks if t["id"] == tid), None)
                if row and row["status"] in ("done", "blocked"):
                    status = row["status"]
                    try:
                        result = json.loads(row["result"] or "{}")
                    except Exception:
                        result = {}
                    break
                time.sleep(0.1)
            state = http(office_url + "/api/state", headers=CHECKER)
            ok = bool(status == "done" and check(state))
            rows = [r for r in http(disp_url + "/api/ledger?limit=500", headers=H) if r.get("task_id") == tid]
            timing: dict = {}
            for r in rows:
                for k, v in (r.get("timing") or {}).items():
                    if v is not None:
                        timing[k] = v
            plans = [r for r in rows if r.get("kind") == "plan"]
            served = sorted({r.get("served_model") for r in plans if r.get("served_model") and r.get("command") != "keep-alive"})
            rec = {"intent": intent, "status": status, "success": ok, "timing": timing,
                   "served": served, "cached": sum(r.get("cached_tokens") or 0 for r in plans),
                   "prompt": sum(r.get("prompt_tokens") or 0 for r in plans),
                   "keepalive": sum(1 for r in plans if r.get("command") == "keep-alive")}
            records.append(rec)
            print(f"  c{cond} {i + 1}/{runs} {status:7} ok={ok} {intent[:44]:44} "
                  f"ttfa={((timing.get('t_first_action') or 0) - (timing.get('t_submit') or 0)) * 1000:.0f} ms")
            if gap:
                time.sleep(gap)          # deliberate idle between runs (keep-alive test)
        try:
            http(disp_url + f"/api/machines/{mid}", method="DELETE", headers=H)
        except Exception:
            pass
        ka_total = sum(1 for r in http(disp_url + "/api/ledger?limit=500", headers=H)
                       if r.get("command") == "keep-alive")
    finally:
        stop_file.write_text("stop", encoding="ascii")
        try:
            proc.wait(timeout=15)
        except subprocess.TimeoutExpired:
            proc.kill()
        disp.stop()
    good = [r for r in records if r["success"]]
    ttfas = [((r["timing"]["t_first_action"] - r["timing"]["t_submit"]) * 1000) for r in good
             if r["timing"].get("t_first_action") and r["timing"].get("t_submit")]
    served = sorted({m for r in records for m in r["served"]})
    return {"cond": cond, "runs": runs, "success": len(good), "ttfas": ttfas,
            "median": statistics.median(ttfas) if ttfas else None,
            "p90": pct(ttfas, 0.9) if ttfas else None,
            "served": served,
            "cached": sum(r["cached"] for r in records), "prompt": sum(r["prompt"] for r in records),
            "keepalive": ka_total, "records": records}


def run_fast_modes(runs: int, disp_url: str, office_url: str, port: int) -> dict:
    """Instant commands and replay, reported separately (LIVE_LOOP Work 1): the same five timestamps."""
    from mirx.server.dispatcher import create_app
    dport = int(disp_url.rsplit(":", 1)[1])
    db = ROOT / "runs" / f"first_action_{port}_fast.sqlite3"
    if db.exists():
        db.unlink()
    disp = Server(create_app(db_path=db, token=TOKEN), dport)
    runs_dir = ROOT / "runs" / "first_action_fast"
    shutil.rmtree(runs_dir, ignore_errors=True)
    runs_dir.mkdir(parents=True, exist_ok=True)
    stop_file = runs_dir / "stop"
    env = dict(os.environ, FLEET_TOKEN=TOKEN, PYTHONPATH=str(ROOT / "src"))
    env.pop("MIRX_FA", None)                 # kept default
    proc = subprocess.Popen([sys.executable, "-m", "mirx.agent_runner", "--agent", "browser", "--name", "fa-fast",
                             "--url", disp_url, "--office-url", office_url, "--runs-dir", str(runs_dir),
                             "--stop-file", str(stop_file)], env=env)
    H = {"X-Fleet-Token": TOKEN}
    out = {"instant": [], "replay": [], "sources": {}}
    try:
        mid = None
        for _ in range(200):
            mid = next((m["id"] for m in http(disp_url + "/api/machines", headers=H)
                        if m["name"] == "fa-fast" and m["online"]), None)
            if mid:
                break
            time.sleep(0.1)
        if not mid:
            raise RuntimeError("runner did not register")
        for i in range(runs):
            http(office_url + "/api/reset", method="POST", headers=CHECKER)
            intent = "scroll down" if i % 2 == 0 else "In the Sheet, enter 5 in cell C4."
            tid = http(disp_url + "/api/tasks", method="POST", body={"machine": mid, "intent": intent}, headers=H)["id"]
            status, source = "queued", "?"
            end = time.time() + 60
            while time.time() < end:
                row = next((t for t in http(disp_url + "/api/tasks", headers=H) if t["id"] == tid), None)
                if row and row["status"] in ("done", "blocked"):
                    status = row["status"]
                    try:
                        data = json.loads(row["result"] or "{}")
                        source = (data.get("result") or data).get("source", "?")
                    except Exception:
                        source = "?"
                    break
                time.sleep(0.05)
            rows = [r for r in http(disp_url + "/api/ledger?limit=500", headers=H) if r.get("task_id") == tid]
            timing = {}
            for r in rows:
                for k, v in (r.get("timing") or {}).items():
                    if v is not None:
                        timing[k] = v
            ms = ((timing.get("t_first_action") or 0) - (timing.get("t_submit") or 0)) * 1000 if timing.get("t_first_action") else None
            if i % 2 == 0 and ms is not None:
                out["instant"].append(ms)
            elif source == "replay" and ms is not None:
                out["replay"].append(ms)
            out["sources"][source] = out["sources"].get(source, 0) + 1
            print(f"  fast {i + 1}/{runs} {intent[:30]:30} {status} src={source} ttfa={ms:.0f} ms" if ms is not None else "  fast n/a")
        try:
            http(disp_url + f"/api/machines/{mid}", method="DELETE", headers=H)
        except Exception:
            pass
    finally:
        stop_file.write_text("stop", encoding="ascii")
        try:
            proc.wait(timeout=15)
        except subprocess.TimeoutExpired:
            proc.kill()
        disp.stop()
    return out


def table(results: list[dict], runs: int, tasks_note: str) -> str:
    lines = [f"Command: `.venv\\Scripts\\python.exe scripts\\first_action.py --runs {runs}` on the Windows laptop "
             f"(Franco's laptop, 127.0.0.1), {date.today().isoformat()}, live `auto`. Tasks: {tasks_note}.",
             "Time to first action = t_first_action - t_submit, measured on successful runs only (success shown "
             "beside every figure). All times in milliseconds. t_submit = dispatcher accepted the task; "
             "t_observed = observation in hand; t_first_token = first streamed chunk; t_first_line = first complete "
             "command line; t_first_action = first command carried out.", "",
             "| Condition | Success | Median ttfa | p90 ttfa | Median submit->observed | Median submit->first token | "
             "Median submit->first line | Served models | Cached tokens (sum) | Keep-alive calls |",
             "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for r in results:
        recs = [x for x in r["records"] if x["success"]]
        def med(a: str, b: str) -> str:
            vals = [((x["timing"][b] - x["timing"][a]) * 1000) for x in recs if x["timing"].get(a) and x["timing"].get(b)]
            return f"{statistics.median(vals):.0f}" if vals else "n/a"
        lines.append(f"| {r['cond']}: {CONDITIONS[r['cond']]} | {r['success']}/{r['runs']} | "
                     f"{r['median']:.0f} | {r['p90']:.0f} | {med('t_submit', 't_observed')} | "
                     f"{med('t_submit', 't_first_token')} | {med('t_submit', 't_first_line')} | "
                     f"{', '.join(r['served']) or 'n/a'} | {r['cached']} | {r['keepalive']} |")
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=20)
    ap.add_argument("--conditions", type=int, nargs="+", default=[1, 2, 3, 4, 5])
    ap.add_argument("--port", type=int, default=8792)
    ap.add_argument("--no-write", action="store_true")
    ap.add_argument("--gap", type=float, default=0.0, help="seconds of idle between runs (keep-alive test)")
    ap.add_argument("--fast", action="store_true", help="also measure instant commands and replay separately")
    args = ap.parse_args()
    from mirx.env import load_dotenv
    load_dotenv()
    from mirx.server.practice import create_app as create_office
    dport = free_port(args.port)
    oport = free_port(dport + 1)
    disp_url, office_url = f"http://127.0.0.1:{dport}", f"http://127.0.0.1:{oport}"
    office = Server(create_office(), oport)
    results = []
    try:
        for cond in args.conditions:
            print(f"condition {cond}: {CONDITIONS[cond]} ({args.runs} runs)")
            results.append(run_condition(cond, args.runs, disp_url, office_url, args.port, keep=True, gap=args.gap))
        fast = run_fast_modes(args.runs, disp_url, office_url, args.port) if args.fast else None
    finally:
        office.stop()
    if fast:
        def stats(v):
            return (statistics.median(v), pct(v, 0.9)) if v else (float("nan"), float("nan"))
        im, ip = stats(fast["instant"])
        rm, rp = stats(fast["replay"])
        note = "\n".join([
            f"Instant commands and replay, reported separately (`scripts/first_action.py --runs {args.runs} --fast`, kept default, "
            "live `auto`, runs alternating `scroll down` and `In the Sheet, enter 5 in cell C4.`; the Sheet task plans on its "
            "first run and replays afterwards). Time to first action = t_first_action - t_submit in ms; no model call is made "
            "on these paths.", "",
            "| Path | Runs measured | Median ttfa ms | p90 ttfa ms | Model calls |", "| --- | --- | --- | --- | --- |",
            f"| instant (`scroll down`) | {len(fast['instant'])} | {im:.0f} | {ip:.0f} | 0 |",
            f"| replay (saved Sheet skill) | {len(fast['replay'])} | {rm:.0f} | {rp:.0f} | 0 |", "",
            f"Task sources seen: {fast['sources']}."])
        print("\n" + note)
        if not args.no_write:
            write_section(ROOT / "docs" / "RESULTS.md", "Time to first action: instant commands and replay", note)
    body = table(results, args.runs,
                 f"alternating ({args.runs // 2} each) `In the Sheet, enter N in cell C3.` (typed-value first step) and "
                 "`In Files, create a new folder called ReportsN.` (click-first step); each intent is new, so every "
                 "run is planned live (no replay, no instant).")
    print("\n" + body)
    out = ROOT / "runs" / "first_action.json"
    out.write_text(json.dumps(results, indent=1), encoding="utf-8")
    if not args.no_write:
        write_section(ROOT / "docs" / "RESULTS.md", "Time to first action", body)
        print("wrote docs/RESULTS.md section 'Time to first action'")
    return 0


if __name__ == "__main__":
    sys.exit(main())
