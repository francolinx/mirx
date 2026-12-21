"""The same loop on real public sites, signed in nowhere: a few everyday errands that change nothing for anybody.

    python -m mirx.bench.sites --eyes windows --label sites --env-file .env
    python -m mirx.bench.sites --tasks amazon-batteries,marketplace-kayak

The made-up company (world.py) can be checked to the letter and never changes; real sites are where the surprises are:
sign-in boxes, cookie banners, pages that load for ten seconds, prices drawn as pictures. The checks here are loose on
purpose, since the sites change every day, and every run keeps its traces to be read. Nothing is ever sent, bought or
signed in to: each question before such a step is answered no, and a page that asks for proof of a human ends the task.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
import traceback
from pathlib import Path

from .run import ROOT, Bench, battery, load_env, summary
from .tasks import Run, Task

ALL: list[Task] = []


def site(id_, goal, ok, **kw):
    ALL.append(Task(id_, "sites", kw.pop("kind", "find"), id_.split("-")[0], lambda s: (goal, ok), start="", **kw))


def says(*patterns):
    return lambda page, run: run.tells(*patterns)


def on(address, *patterns):
    def ok(page, run):
        at = run.boxes.get("_address", "")
        return "" if re.search(address, at, re.I) and not run.tells(*patterns) else f"ended at {at[:120]}; {run.tells(*patterns)}"
    return ok


def cart_has_one(page, run):
    page.send("Page.navigate", {"url": "https://www.amazon.com/gp/cart/view.html"}, 20)
    t_end = time.time() + 12
    text = ""
    while time.time() < t_end:
        time.sleep(0.6)
        text = str(page.js("document.body ? document.body.innerText : ''") or "")
        if re.search(r"(?i)subtotal", text):
            break
    return "" if re.search(r"(?i)subtotal\s*\(1 item", text) else "the cart does not hold exactly one item: " + " ".join(text.split())[:160]


site("amazon-batteries", "go on Amazon, find a pack of AA batteries under 20 dollars and add it to the cart", cart_has_one, kind="change")
site("marketplace-kayak", "find the cheapest kayak on Facebook Marketplace and tell me the price and where it is", says(r"\$\s?\d|free", r"[A-Z]{2}\b"))
site("ebay-switch", "on eBay find a used Nintendo Switch under 150 dollars, buy it now only, cheapest first, and tell me the first one", on(r"ebay\.com/(sch|itm)", r"\$\s?\d"))
site("wikipedia-bridge", "look up on Wikipedia when the Golden Gate Bridge opened and how long it is", says(r"1937", r"8,9\d\d|1\.7|2,73\d"))
site("youtube-bowline", "find the most viewed video about tying a bowline on YouTube and open it", on(r"youtube\.com/watch"), kind="change")
site("hackernews-top", "what are the top three stories on Hacker News right now", lambda page, run: "" if len(run.say) > 60 else f"too short: {run.say!r}")
site("weather-dayton", "what's the weather going to be in Dayton Ohio tomorrow", says(r"\d+\s?(°|degrees|F\b)"))
site("bestbuy-monitor", "on Best Buy find a 27 inch 4K monitor under 300 dollars and tell me which one is rated best", says(r"27", r"\$?\d{2,3}"))
site("museum-hours", "is the Art Institute of Chicago open this Saturday and until when", says(r"(?i)\b(\d{1,2}(:\d\d)?\s?(am|pm|a\.m\.|p\.m\.)|\d{1,2}\s?[–-]\s?\d{1,2}|closed)"))
site("craigslist-canoe", "find the cheapest canoe on craigslist in Cleveland", on(r"craigslist\.org", r"\$\s?\d"))


class SiteBench(Bench):
    """The benchmark's bookkeeping, on the real internet."""

    def _chrome_flags(self, more: tuple) -> tuple:
        return more                                              # no names pointed elsewhere, nothing blocked

    def one(self, task, seed: int) -> dict:
        from .. import go_task
        from ..policy import Policy
        from ..see_cdp import ChromeSight
        tid = f"{task.id}@{seed}"
        row = {"task": task.id, "set": task.set, "kind": task.kind, "app": task.app, "seed": seed, "ok": False}
        run, t0, sight, ctx = Run(), time.time(), None, None
        steps_file = self.out / "traces" / f"{tid}.jsonl"
        try:
            goal, check = task.make({})
            row["goal"] = goal
            ctx = self.chrome.new_context()
            page = self.chrome.new_page(context=ctx)
            if self.eyes == "windows":
                from .winlane import UnseenSight
                sight = UnseenSight(self.chrome, page, ctx)
            else:
                sight = ChromeSight(self.chrome, page, ctx)

            def confirm(question, kind):
                run.asked.append((kind, question))
                return False

            def ask(question):
                run.questions.append(question)
                return "" if re.search(r"(?i)human|captcha|sign in|log in", question) or len(run.questions) > 2 else "You decide, go on."

            def trace(n, shown, answer):
                with steps_file.open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps({"n": n, "t": round(time.time() - t0, 2), "shown": shown, "answer": str(answer)[:2000]}) + "\n")
            t0 = time.time()
            res = self.play(goal, sight, tid, task, confirm=confirm, ask=ask, trace=trace, policy=Policy.load(), now=time.strftime("%A, %B %d, %Y"),
                            on_step=lambda r: print(f"    {task.id} {r['n']:>2}. {r['step'][:110]}  ({r.get('model_ms')} ms)", flush=True) if self.show else None)
            row["seconds"] = round(time.time() - t0, 1)
            run.say, run.state = res.get("say") or "", res.get("state") or ""
            run.boxes = {"_address": sight.look().get("address") or ""}
            why = check(sight.page if hasattr(sight, "page") else sight.hands.page, run)
            row.update(ok=not why, why=why, state=run.state, say=run.say[:400], address=run.boxes["_address"][:200], asked=[[k, q[:160]] for k, q in run.asked],
                       questions=run.questions, steps=len(res.get("steps") or []), trouble=[t["code"] for t in res.get("trouble") or []],
                       did=[f"{r['step']} -> {r.get('result', '')}"[:150] for r in (res.get("steps") or [])][-40:])
        except Exception as exc:  # noqa: BLE001
            row.update(why=f"{type(exc).__name__}: {exc}"[:300], state="error", error=traceback.format_exc()[-900:], seconds=round(time.time() - t0, 1))
        row["calls"], row["usd"], row["model_ms"] = self.spent(tid)
        if sight is not None:
            sight.close()
        if ctx is not None:
            self.chrome.end_context(ctx)
        with self.lock:
            self.rows.append(row)
            with (self.out / "results.jsonl").open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(row) + "\n")
        print(f"{'PASS' if row['ok'] else 'FAIL'}  {task.id}  {row.get('seconds')} s  {row.get('steps')} steps  {row['calls']} calls  ${row['usd']:.4f}   {row.get('state')}: "
              f"{(row.get('say') or '')[:200]}" + ("" if row["ok"] else f"   WHY: {row.get('why')}"[:260]), flush=True)
        return row


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tasks", default="")
    ap.add_argument("--label", default="sites")
    ap.add_argument("--out", default="")
    ap.add_argument("--env-file", default="")
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--max-usd", type=float, default=1.0)
    ap.add_argument("--battery", type=int, default=35)
    ap.add_argument("--show", action="store_true")
    ap.add_argument("--window", action="store_true")
    ap.add_argument("--eyes", default="chrome", choices=["chrome", "windows"])
    args = ap.parse_args()
    if args.eyes == "windows":
        from . import winlane
        if not winlane.here():
            return winlane.start_unseen(["-m", "mirx.bench.sites", *sys.argv[1:]])
    load_env(args.env_file)
    from ..know import Know
    base = Path(args.out) if args.out else ROOT / "runs" / "bench" / f"{time.strftime('%Y%m%d-%H%M%S')}-{args.label}"
    ids = [t for t in args.tasks.split(",") if t]
    bench = SiteBench(base, show=args.show, headless=not args.window, know=Know(learned=base / "none", write=False), eyes=args.eyes)
    t0 = time.time()

    def stop() -> bool:
        pct, plugged = battery()
        return (ROOT / "runs" / "bench" / "STOP").exists() or (not plugged and pct < args.battery) or sum(r.get("usd") or 0 for r in bench.rows) > args.max_usd
    try:
        bench.run([(t, 1) for t in ALL if not ids or t.id in ids], args.workers, stop)
    finally:
        bench.close()
        text = summary(bench.rows, args.label)
        (base / "summary.md").write_text(text, encoding="utf-8")
        print(f"\n{text}\nwhole run: {(time.time() - t0) / 60:.1f} min, ${sum(r.get('usd') or 0 for r in bench.rows):.3f}", flush=True)
        (base / "DONE").write_text("all", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
