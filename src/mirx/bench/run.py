"""Runs the benchmark: Mirx's own goal loop (src/mirx/go_task.py) on the tasks in tasks.py, in Mirx's own Chrome.

    python -m mirx.bench.run --set learn --label base               every learn task once
    python -m mirx.bench.run --set held --seeds 101,102 --workers 3
    python -m mirx.bench.run --tasks market-boat,cal-move --show     watch what it does

No window opens and the mouse is never touched, so it can run while the computer is in use. Every model decision goes
through the same router as the product; the ledger beside the results says which model served each step, how long it
took and what it cost. Every question before a step that pays, sends or deletes is answered no. It stops by itself
when a file named STOP appears in runs/bench, when the battery is low, or when the money it may use is used.
"""

from __future__ import annotations

import argparse
import json
import os
import queue
import statistics
import sys
import threading
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def battery() -> tuple[int, bool]:
    """(percent, plugged in); (100, True) where there is no battery."""
    if sys.platform != "win32":
        return 100, True
    import ctypes

    class SPS(ctypes.Structure):
        _fields_ = [("ac", ctypes.c_byte), ("flag", ctypes.c_byte), ("percent", ctypes.c_ubyte), ("saver", ctypes.c_byte),
                    ("left", ctypes.c_ulong), ("full", ctypes.c_ulong)]
    s = SPS()
    if not ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(s)) or s.percent > 100:
        return 100, True
    return int(s.percent), s.ac == 1


def load_env(path: str) -> None:
    """KEY=VALUE lines of a file into the environment; nothing is printed."""
    if path and Path(path).is_file():
        for line in Path(path).read_text(encoding="utf-8-sig", errors="replace").splitlines():
            k, eq, v = line.strip().partition("=")
            if eq and not k.startswith("#") and k.strip().replace("_", "").isalnum():
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


class Bench:
    def __init__(self, out: Path, *, model=None, options: dict | None = None, show: bool = False, headless: bool = True, know=None,
                 learn: bool = False, eyes: str = "chrome", drawn: bool = False, panes: bool = False):
        from ..cdp import OwnChrome
        from ..ledger import Ledger
        from ..router import Router
        from .world import World
        self.out, self.show, self.options = Path(out), show, dict(options or {})
        self.know, self.learn = know, learn
        self.out.mkdir(parents=True, exist_ok=True)
        (self.out / "traces").mkdir(exist_ok=True)
        self.model = model
        self.led = Ledger(self.out / "ledger.jsonl", machine="bench")
        self.router = Router(self.led, warm_before_call=False) if model is None else None
        self.world = World()
        self.eyes, self.drawn, self.panes = eyes, drawn, panes
        if drawn:                                                # sheets that are a picture, as Google's are
            from .. import see_win
            see_win.DRAWN.append("sheets.harbor.test/d/")
        more: tuple = ()
        if eyes == "windows":                                    # the product's own Windows eyes, on a desktop nobody sees
            from .winlane import UNSEEN_FLAGS as more
            headless = False
        self.chrome = OwnChrome(self.out / "profile", headless=headless, flags=self._chrome_flags(tuple(more)))
        self.lock = threading.Lock()
        self.rows: list[dict] = []
        self.n = 0

    def _chrome_flags(self, more: tuple) -> tuple:
        return (*self.world.chrome_flags(), *more)               # these sites and nothing else

    def close(self) -> None:
        self.chrome.close()
        self.world.close()
        import shutil
        shutil.rmtree(self.out / "profile", ignore_errors=True)

    def caller(self, task_id: str):
        from .. import go_task
        return self.model(task_id) if self.model is not None else go_task.model_caller(self.router, task_id=task_id)

    def spent(self, task_id: str) -> tuple[int, float, int]:
        """(model calls, dollars, milliseconds in the model) of one task, from the ledger."""
        n = ms = 0
        usd = 0.0
        try:
            for line in (self.out / "ledger.jsonl").read_text(encoding="utf-8").splitlines():
                r = json.loads(line)
                if r.get("task_id") == task_id:
                    n, usd, ms = n + 1, usd + (r.get("cost_usd") or 0.0), ms + (r.get("latency_ms") or 0)
        except OSError:
            pass
        return n, round(usd, 6), ms

    def one(self, task, seed: int) -> dict:
        """One task in a fresh company and a fresh tab. Never raises."""
        from .. import go_task
        from ..policy import Policy
        from ..see_cdp import ChromeSight
        from .tasks import Run
        with self.lock:
            self.n += 1
            sid = f"t{self.n}"
        tid = f"{task.id}@{seed}"
        row = {"task": task.id, "set": task.set, "kind": task.kind, "app": task.app, "seed": seed, "ok": False}
        t0, ctx, sight = time.time(), None, None
        steps_file = self.out / "traces" / f"{task.id}@{seed}.jsonl"
        run = Run()
        try:
            live = self.world.new(sid, seed, drawn=self.drawn, panes=self.panes)
            if task.setup:
                task.setup(live)
            goal, check = task.make(self.world.state(sid))
            row["goal"] = goal
            ctx = self.chrome.new_context()
            page = self.chrome.new_page(context=ctx)
            page.send("Network.setCookie", {"name": "sid", "value": sid, "url": "http://home.harbor.test/", "domain": ".harbor.test", "path": "/"})
            if self.eyes == "windows":
                from .winlane import UnseenSight
                sight = UnseenSight(self.chrome, page, ctx)
            else:
                sight = ChromeSight(self.chrome, page, ctx)
            sight.goto(f"http://{task.start}.harbor.test/")
            t_end = time.time() + 6
            while time.time() < t_end and not page.js("!!document.querySelector('main')"):
                time.sleep(0.05)

            def confirm(question: str, kind: str) -> bool:
                run.asked.append((kind, question))
                return False                                    # a check never pays, sends or deletes

            def ask(question: str) -> str:
                run.questions.append(question)
                return "You decide, go on." if len(run.questions) <= 2 else ""

            def trace(n: int, shown: str, answer: str) -> None:
                with steps_file.open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps({"n": n, "t": round(time.time() - t0, 2), "shown": shown, "answer": str(answer)[:2000]}) + "\n")

            def on_step(r: dict) -> None:
                if self.show:
                    print(f"    {task.id} {r['n']:>2}. {r['step']}  ({r.get('model_ms')} ms)", flush=True)
            t0 = time.time()
            res = self.play(goal, sight, tid, task, confirm=confirm, ask=ask, trace=trace, on_step=on_step, policy=Policy.load())
            row["seconds"] = round(time.time() - t0, 1)
            run.say, run.state = res.get("say") or "", res.get("state") or ""
            last = sight.look()
            run.boxes = {str(x["name"]): str(x["value"]) for x in last.get("raw") or [] if x["type"] == 50004 and "Address and search" not in str(x["name"])}
            run.boxes["_address"] = last.get("address") or ""
            why = check(self.world.state(sid), run)
            if self.learn and self.know is not None and res.get("steps"):
                t1 = time.time()                                # what the person would say about the result
                said = "right, thanks" if not why else f"that was not right: {why}"
                row["learned"] = {k: len(v) for k, v in self.know.learn(goal, res, self.caller(tid + "/notes"), feedback=said).items()}
                row["learn_s"] = round(time.time() - t1, 1)
            row.update(ok=not why, why=why, parts=[[p["state"], p["do"][:140]] for p in res.get("parts") or []], state=run.state, say=run.say[:400], asked=[[k, q[:160]] for k, q in run.asked],
                       questions=run.questions, steps=len(res.get("steps") or []), trouble=[t["code"] for t in res.get("trouble") or []],
                       did=[f"{r['step']} -> {r.get('result', '')}"[:150] for r in (res.get("steps") or [])][-40:])
        except Exception as exc:  # noqa: BLE001 - a broken run is a failed task with its reason
            row.update(why=f"{type(exc).__name__}: {exc}"[:300], state="error", error=traceback.format_exc()[-900:], seconds=round(time.time() - t0, 1))
        row["calls"], row["usd"], row["model_ms"] = self.spent(tid)
        if sight is not None:
            sight.close()
        if ctx is not None:
            self.chrome.end_context(ctx)
        self.world.end(sid)
        with self.lock:
            self.rows.append(row)
            with (self.out / "results.jsonl").open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(row) + "\n")
        print(f"{'PASS' if row['ok'] else 'FAIL'}  {task.id}@{seed}  {row.get('seconds')} s  {row.get('steps')} steps  {row['calls']} calls  ${row['usd']:.4f}"
              + ("" if row["ok"] else f"   {row.get('state')}: {row.get('why')}"[:260]), flush=True)
        return row

    def play(self, goal: str, sight, tid: str, task, **kw) -> dict:
        """The request, played the way the product plays it (src/mirx/workflow.py)."""
        from .. import workflow
        opts = dict(self.options)
        return workflow.carry_out(goal, sight, self.caller(tid), know=self.know, job_seconds=task.minutes * 60, max_seconds=min(240.0, task.minutes * 60),
                                  **{"now": "Monday, December 21, 2026", **opts, **kw})

    def run(self, jobs: list, workers: int = 3, stop=None) -> None:
        q: queue.Queue = queue.Queue()
        for j in jobs:
            q.put(j)

        def work():
            while True:
                if stop is not None and stop():
                    return
                try:
                    t, seed = q.get_nowait()
                except queue.Empty:
                    return
                self.one(t, seed)
        threads = [threading.Thread(target=work, name=f"bench-{i}", daemon=True) for i in range(max(1, workers))]
        for t in threads:
            t.start()
        for t in threads:
            t.join()


def summary(rows: list[dict], title: str = "") -> str:
    """The table: how many tasks it finished, how long one took, what one cost, and why the others failed."""
    if not rows:
        return "no results"

    def line(name, rs):
        ok = [r for r in rs if r["ok"]]
        secs = [r.get("seconds") or 0 for r in rs]
        return (f"| {name} | {len(ok)} of {len(rs)} | {round(100 * len(ok) / len(rs))}% | {statistics.median(secs) / 60:.2f} | "
                f"{statistics.median([r.get('steps') or 0 for r in rs]):.0f} | ${statistics.median([r.get('usd') or 0 for r in rs]):.4f} |")
    out = [f"# {title}".rstrip(), "", "| Tasks | Done right | Success | Median minutes | Median steps | Median cost |", "| --- | --- | --- | --- | --- | --- |", line("All", rows)]
    for k in ("find", "change", "ask", "long"):
        rs = [r for r in rows if r["kind"] == k]
        if rs:
            out.append(line({"find": "Find something out", "change": "Change something", "ask": "Stop and ask first", "long": "Long jobs"}[k], rs))
    tally: dict = {}
    for r in rows:
        for c in set(r.get("trouble") or []):
            tally[c] = tally.get(c, 0) + 1
    out += ["", "Not done right:", ""]
    out += [f"- `{r['task']}@{r['seed']}` ({r.get('state')}, {r.get('steps')} steps): {str(r.get('why'))[:260]}" for r in rows if not r["ok"]] or ["- none"]
    out += ["", "Trouble seen (tasks): " + (", ".join(f"{k} {v}" for k, v in sorted(tally.items(), key=lambda x: -x[1])) or "none"),
            f"Questions asked for nothing: {sum(len(r.get('questions') or []) for r in rows)}"]
    return "\n".join(out) + "\n"


def main() -> int:
    from .tasks import ALL
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--set", default="learn", choices=["learn", "held", "big", "more", "all"])
    ap.add_argument("--tasks", default="", help="only these, by id")
    ap.add_argument("--seeds", default="", help="learn and big: 1; held: 101 when not given")
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--label", default="run")
    ap.add_argument("--out", default="")
    ap.add_argument("--env-file", default="")
    ap.add_argument("--max-usd", type=float, default=3.0)
    ap.add_argument("--battery", type=int, default=35, help="stop below this percent when not plugged in")
    ap.add_argument("--show", action="store_true")
    ap.add_argument("--window", action="store_true", help="show the browser (it still takes no mouse)")
    ap.add_argument("--know", default="shipped", choices=["off", "shipped", "read", "learn"], help="notes: none; the shipped ones; also the "
                    "learned ones in --notes; also learn from every task")
    ap.add_argument("--notes", default="", help="the folder of learned notes")
    ap.add_argument("--check", action="store_true", help="a second look before it says done")
    ap.add_argument("--no-look-over", action="store_true", help="without the look before something is saved or sent")
    ap.add_argument("--eyes", default="chrome", choices=["chrome", "windows"], help="windows: read the pages the way the product does on "
                    "Windows (UI Automation), in a window on a desktop nobody sees")
    ap.add_argument("--drawn", action="store_true", help="the sheets draw their cells on a canvas, as Google's do: nothing lists them")
    ap.add_argument("--panes", action="store_true", help="the page stands still and its main part scrolls, as in Gmail and Slack")
    args = ap.parse_args()
    if args.eyes == "windows":
        from . import winlane
        if not winlane.here():
            return winlane.start_unseen(["-m", "mirx.bench.run", *sys.argv[1:]])
    load_env(args.env_file)
    base = Path(args.out) if args.out else ROOT / "runs" / "bench" / f"{time.strftime('%Y%m%d-%H%M%S')}-{args.label}"
    ids = [t for t in args.tasks.split(",") if t]
    todo = [t for t in ALL if (t.id in ids if ids else args.set in ("all", t.set))]
    seeds = {t.id: [int(x) for x in args.seeds.split(",")] if args.seeds else [101 if t.set == "held" else 1] for t in todo}
    jobs = sorted([(t, s) for t in todo for s in seeds[t.id]], key=lambda j: -j[0].minutes)     # long ones first
    stop_file = ROOT / "runs" / "bench" / "STOP"
    from ..know import Know
    know = None if args.know == "off" else Know(learned=args.notes or base / "notes" if args.know != "shipped" else base / "none", write=args.know == "learn")
    bench = Bench(base, show=args.show, headless=not args.window, know=know, learn=args.know == "learn", options={"check": args.check, "look_over": not args.no_look_over}, eyes=args.eyes, drawn=args.drawn, panes=args.panes)
    said: list[str] = []

    def stop() -> bool:
        pct, plugged = battery()
        why = "the STOP file" if stop_file.exists() else f"the battery is at {pct}%" if not plugged and pct < args.battery else \
            "the money it may use is used" if sum(r.get("usd") or 0 for r in bench.rows) > args.max_usd else ""
        if why and not said:
            said.append(why)
            print("STOPPING: " + why, flush=True)
        return bool(why)
    t0 = time.time()
    print(f"{len(jobs)} runs, {args.workers} at a time, into {base}", flush=True)
    try:
        bench.run(jobs, args.workers, stop)
    finally:
        bench.close()
        text = summary(bench.rows, args.label)
        (base / "summary.md").write_text(text, encoding="utf-8")
        print(f"\n{text}\nwhole run: {(time.time() - t0) / 60:.1f} min, ${sum(r.get('usd') or 0 for r in bench.rows):.3f}", flush=True)
        (base / "DONE").write_text(said[0] if said else "all", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
