"""N12 measurement: draw a picture in Paint, fast (live `auto`, self-launched Paint).

    .venv\\Scripts\\python.exe scripts\\draw_paint.py [--runs 3]

Three prompts, three runs each. One streamed `auto` plan per picture; the executor carries out each
stroke as its line arrives. Measures seconds from the request to the first stroke, to the last
stroke, strokes, strokes a second, tokens, list-price cost and the served model. Saves one picture
of each result to docs/figures/draw_<name>.png from the agent's own window capture.
"""

from __future__ import annotations

import argparse
import sys
import time
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from mirx.agents.windows import WindowsAgent  # noqa: E402
from mirx.draw import DrawPlanner  # noqa: E402
from mirx.env import load_dotenv  # noqa: E402
from mirx.executor import run_task  # noqa: E402
from mirx.ledger import Ledger, read as read_ledger  # noqa: E402
from mirx.policy import Policy  # noqa: E402
from mirx.results_doc import write_section  # noqa: E402
from mirx.router import Router  # noqa: E402

PROMPTS = [("fireworks", "fireworks over a city skyline"),
           ("sailboat", "a sailboat at sunset"),
           ("mirx", "the word MIRX in block letters")]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--no-write", action="store_true")
    args = ap.parse_args()
    load_dotenv()
    out = ROOT / "runs" / "draw"
    out.mkdir(parents=True, exist_ok=True)
    fig = ROOT / "docs" / "figures"
    fig.mkdir(parents=True, exist_ok=True)
    policy = Policy.load()
    rows = []
    for slug, prompt in PROMPTS:
        for run_no in range(1, args.runs + 1):
            agent = WindowsAgent()
            led_path = out / f"ledger_{slug}_{run_no}.jsonl"
            led_path.unlink(missing_ok=True)
            led = Ledger(led_path, machine="laptop-paint")
            try:
                # a fresh blank canvas file (runs/ only): a new Paint window opens on a known-size canvas
                from PIL import Image
                canvas_file = out / f"canvas_{slug}_{run_no}.png"
                Image.new("RGB", (1000, 720), (255, 255, 255)).save(canvas_file)
                hwnd = agent.launch("Paint", str(canvas_file.resolve()))
                agent._wrapper(hwnd).set_focus()
                time.sleep(1.0)
                setup = agent.draw_setup()
                if not setup:
                    print(f"  {slug} run {run_no}: Paint canvas not found", flush=True)
                    continue
                agent.draw_canvas, agent._draw_hwnd = setup["canvas"], setup["hwnd"]
                router = Router(led)
                tid = f"draw-{slug}-{run_no}"
                planner = DrawPlanner(router, prompt, canvas_size=setup["canvas"][2:],
                                      colours=setup["colours"], task_id=tid)
                timing: dict = {}
                t_req = time.time()
                result = run_task(f'draw "{prompt}"', agent, planner, policy, led, dry_run=False,
                                  task_id=tid, max_steps=250, max_rounds=2, timing=timing)
                t_end = time.time()
                png = agent._capture_picture()
                if png and run_no == 1:
                    (fig / f"draw_{slug}.png").write_bytes(png)
                plan_rows = [r for r in read_ledger(led_path) if r.get("task_id") == tid and r.get("kind") == "plan"]
                tokens = sum((r.get("prompt_tokens") or 0) + (r.get("completion_tokens") or 0) for r in plan_rows)
                costs = [r.get("cost_usd") for r in plan_rows]
                cost = round(sum(costs), 6) if costs and all(c is not None for c in costs) else None
                served = sorted({r.get("served_model") for r in plan_rows if r.get("served_model")})
                strokes = planner.parser.strokes
                first = timing.get("t_first_action")
                row = {"slug": slug, "prompt": prompt, "run": run_no, "ok": bool(result.get("success")),
                       "strokes": strokes, "first_s": round(first - t_req, 2) if first else None,
                       "total_s": round(t_end - t_req, 2),
                       "rate": round(strokes / (t_end - t_req), 2) if t_end > t_req else None,
                       "tokens": tokens, "cost_usd": cost, "served": ", ".join(served),
                       "blocked": result.get("blocked")}
                rows.append(row)
                print(f"  {slug} run {run_no}: ok={row['ok']} strokes={strokes} first={row['first_s']} s "
                      f"total={row['total_s']} s rate={row['rate']}/s tokens={tokens} cost={cost} "
                      f"served={row['served']}" + (f" blocked={row['blocked']}" if row["blocked"] else ""),
                      flush=True)
            finally:
                agent.draw_canvas = None
                try:
                    agent.close()
                except Exception:  # noqa: BLE001
                    pass
    lines = [
        f"Command: `.venv\\Scripts\\python.exe scripts\\draw_paint.py --runs {args.runs}` on the Windows laptop, "
        f"{date.today().isoformat()}, live `auto`, Paint launched by the agent (sandbox). One streamed `auto` plan per "
        f"picture (one call, a line per stroke); the executor carries out each line as it arrives. It is one plan, "
        f"streamed: not one model decision per stroke. Seconds from the request to the first stroke and to the last "
        f"stroke; cost is list price from config/prices.toml.", "",
        "| Prompt | Run | Done | Strokes | First stroke s | Last stroke s | Strokes/s | Tokens | Cost (list) | Served model |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for r in rows:
        lines.append(f"| {r['prompt']} | {r['run']} | {'yes' if r['ok'] else 'no'} | {r['strokes']} | {r['first_s']} | "
                     f"{r['total_s']} | {r['rate']} | {r['tokens']} | {r['cost_usd']} | {r['served']} |")
    body = "\n".join(lines)
    print("\n" + body)
    if not args.no_write:
        write_section(ROOT / "docs" / "RESULTS.md", "Draw a picture in Paint, fast (N12)", body)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
