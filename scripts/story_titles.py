"""P2: story cards with the title read back from the canvas capture (three runs a card).

    .venv\\Scripts\\python.exe scripts\\story_titles.py [--runs 3]

Starts a dispatcher and a real Windows runner (dry_run off), sends `card <id>` for every card of
config/story_cards.toml `--runs` times, and lets the runner's own card path draw, read the title
back with one picture call (one redraw on a mismatch, then the card fails and is not stamped), stamp
and keep the card. Captures each finished Paint window to docs/figures/story/<id>_<run>.png and
writes one table to docs/RESULTS.md: titles read correct, seconds to the stamp (read-back included),
strokes, model calls, tokens, cost, served model.
"""

from __future__ import annotations

import argparse
import json
import shutil
import socket
import statistics
import sys
import threading
import time
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from mirx.agent_runner import DispatcherClient, Runner  # noqa: E402
from mirx.env import fleet_token, load_dotenv  # noqa: E402
from mirx.ledger import Ledger  # noqa: E402
from mirx.results_doc import write_section  # noqa: E402
from mirx.router import Router  # noqa: E402
from mirx.server.dispatcher import create_app  # noqa: E402
from mirx.story import load_sheet  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--only", default="")
    args = ap.parse_args()
    load_dotenv()
    token = fleet_token()
    from mirx.agents.windows import _enum_visible, _user32
    from mirx.agents.windows_capture import grab_window_png
    # close leftover Paint windows of ours so the runner's Paint launch gets a fresh window
    for w in _enum_visible():
        if w["class"] == "MSPaintApp" and (w["title"] or "").lower().startswith(("canvas", "art_")):
            _user32.PostMessageW(w["hwnd"], 0x0010, 0, 0)
    time.sleep(0.5)
    cards = load_sheet(ROOT / "src" / "mirx" / "config" / "story_cards.toml")
    if args.only:
        cards = [c for c in cards if c["id"] == args.only]
    fig = ROOT / "docs" / "figures" / "story"
    fig.mkdir(parents=True, exist_ok=True)
    work = ROOT / "runs" / "story_titles"
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True, exist_ok=True)
    # a clean card state: no kept plans or last card from earlier runs
    for name in ("story_last.json", "story_state.json"):
        (ROOT / "runs" / name).unlink(missing_ok=True)
    shutil.rmtree(ROOT / "runs" / "story_kept", ignore_errors=True)
    (ROOT / "runs" / "story" / "window.json").unlink(missing_ok=True)
    s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close()
    import uvicorn
    app = create_app(db_path=work / "d.sqlite3", token=token, runs_dir=ROOT / "runs")
    srv = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error"))
    threading.Thread(target=srv.run, daemon=True).start()
    for _ in range(100):
        if srv.started:
            break
        time.sleep(0.05)
    client = DispatcherClient(f"http://127.0.0.1:{port}", token)
    led_path = work / "ledger.jsonl"
    runner = Runner(client, "windows", "laptop-win", dry_run=False, runs_dir=ROOT / "runs",
                    router=Router(Ledger(led_path, machine="laptop-win")))
    runner.register()
    mid = runner.machine_id
    th = threading.Thread(target=runner.loop, kwargs={"once": False, "poll": 0.05, "idle_timeout": 5}, daemon=True)
    th.start()
    rows = []
    try:
        for card in cards:
            for run_no in range(1, args.runs + 1):
                tid = client._call("POST", "/api/tasks", {"machine": mid, "intent": f"card {card['id']}"})["id"]
                end = time.time() + 120
                row = None
                while time.time() < end:
                    row = next((t for t in client._call("GET", "/api/tasks") if t["id"] == tid), None)
                    if row and row["status"] in ("done", "blocked", "stopped"):
                        break
                    time.sleep(0.15)
                led = [r for r in client._call("GET", "/api/ledger?limit=800") if r.get("task_id") == tid]
                drags = sum(1 for r in led if str(r.get("command", "")).startswith(("drag ", "path ")))
                stamps = [r.get("note") for r in led if r.get("command") == "stamp"]
                reads = [r.get("note") for r in led if r.get("command") == "title read-back"]
                calls = [r for r in led if r.get("kind") in ("plan", "decide")]
                tokens = sum((r.get("prompt_tokens") or 0) + (r.get("completion_tokens") or 0) for r in calls)
                costs = [r.get("cost_usd") for r in calls]
                cost = round(sum(costs), 6) if costs and all(c is not None for c in costs) else None
                served = sorted({r.get("served_model") for r in calls if r.get("served_model")})
                secs = None
                if stamps:
                    parts = stamps[-1].split(", ")
                    secs = float(parts[2].split(" ")[0]) if len(parts) > 2 else None
                png = None
                for w in _enum_visible():
                    if w["class"] == "MSPaintApp" and (w["title"] or "").lower().startswith("canvas"):
                        png = grab_window_png(w["hwnd"])
                        break
                if png:
                    (fig / f"{card['id']}_{run_no}.png").write_bytes(png)
                redraws = sum(1 for n in reads if n and n.startswith("expected"))    # block rows from a failed read
                ok = bool(row and row["status"] == "done" and stamps)
                r = {"id": card["id"], "title": card["title"], "run": run_no, "ok": ok,
                     "status": row["status"] if row else "missing", "strokes": drags, "seconds": secs,
                     "stamp": stamps[-1] if stamps else "", "reads": reads, "calls": len(calls),
                     "tokens": tokens, "cost": cost, "served": ", ".join(served),
                     "blocked": (json.loads(row["result"]).get("blocked") if row and row.get("result") else None)}
                rows.append(r)
                print(f"  {card['id']} run {run_no}: {r['status']} strokes={drags} seconds={secs} "
                      f"stamp={r['stamp']!r} reads={reads}", flush=True)
    finally:
        runner._stop = True
        th.join(timeout=10)
        try:
            if getattr(runner, "deck", None) is not None:
                runner.deck.kill_stamp()          # the stamp window child must not outlive the run
        except Exception:  # noqa: BLE001
            pass
        srv.should_exit = True
        for w in _enum_visible():
            if w["class"] == "MSPaintApp" and (w["title"] or "").lower().startswith("canvas"):
                _user32.PostMessageW(w["hwnd"], 0x0010, 0, 0)
    lines = [f"Command: `.venv\\Scripts\\python.exe scripts\\story_titles.py --runs {args.runs}` on the Windows laptop, "
             f"{date.today().isoformat()}, live `auto`, a real Windows runner (card tasks through the dispatcher). "
             f"After each card the title is read back from the canvas capture with one picture call; on a mismatch the "
             f"card is redrawn once, and if it is still wrong the card fails and is not stamped. Seconds run from the "
             f"request to the stamp, read-back included. Paint's Text tool was tried again and is still not driven: "
             f"titles are block capitals of at most 12 characters drawn as strokes planned by Nexus.", "",
             "| Card | Run | Title read back | Stamp | Strokes | Seconds to stamp | Model calls | Tokens | Cost (list) | Served model |",
             "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for r in rows:
        correct = "yes" if r["ok"] else f"NO ({r['status']}; {r['reads'][-1] if r['reads'] else ''})"
        lines.append(f"| {r['title']} (`{r['id']}`) | {r['run']} | {correct} | {r['stamp'] or 'not stamped'} | "
                     f"{r['strokes']} | {r['seconds']} | {r['calls']} | {r['tokens']} | {r['cost']} | {r['served']} |")
    ok_rows = [r for r in rows if r["ok"]]
    secs = [r["seconds"] for r in ok_rows if r["seconds"] is not None]
    if secs:
        lines += ["", f"Titles read correct: {len(ok_rows)}/{len(rows)}; median seconds to the stamp "
                      f"{statistics.median(secs):.2f} (read-back included)."]
    body = "\n".join(lines)
    print("\n" + body)
    write_section(ROOT / "docs" / "RESULTS.md", "Story cards with the title read back (P2)", body)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
