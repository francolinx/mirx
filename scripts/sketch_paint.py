"""Sketch mode benchmark: a clean outline-and-fill picture in Paint, planned by Nexus Auto.

    .venv\\Scripts\\python.exe scripts\\sketch_paint.py "a monkey sitting next to a banana"
    ... --plan-only      one `auto` call and an offline preview; no Paint window, no mouse
    ... --plan-file F    draw a saved plan again (no model call)
    ... --no-overlay     without the on-screen pill and notes

One streamed `auto` call writes the shape list; code turns it into pencil loops and bucket pours in a
Paint window this script launches (sandbox rule: only that window is touched), checks its own capture
of the canvas before and after pouring, and shows what it is doing on the overlay. Moving the mouse
pauses it; the overlay's stop button or Ctrl+Alt+S ends it. Everything is written under
runs/sketch/<name>/: plan.txt, preview.png (expected), final.png (the agent's capture), result.json.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from mirx import sketch  # noqa: E402
from mirx.env import load_dotenv  # noqa: E402
from mirx.ledger import Ledger, read as read_ledger  # noqa: E402
from mirx.overlay import Overlay  # noqa: E402
from mirx.router import Router  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("what")
    ap.add_argument("--name", default="")
    ap.add_argument("--canvas", default="1000x600")
    ap.add_argument("--plan-only", action="store_true")
    ap.add_argument("--plan-file", default="")
    ap.add_argument("--no-overlay", action="store_true")
    ap.add_argument("--effort", default="low")
    ap.add_argument("--keep", type=float, default=6.0, help="seconds the finished picture stays on screen")
    ap.add_argument("--point-ms", type=float, default=4.0, help="pause after each mouse point of a stroke")
    ap.add_argument("--frames", action="store_true", help="record the Paint window at 5 frames a second")
    args = ap.parse_args()
    load_dotenv()
    w, h = (int(v) for v in args.canvas.lower().split("x"))
    slug = args.name or re.sub(r"[^a-z0-9]+", "-", args.what.lower()).strip("-")[:32]
    out = ROOT / "runs" / "sketch" / f"{slug}-{time.strftime('%H%M%S')}"
    out.mkdir(parents=True, exist_ok=True)
    led_path = out / "ledger.jsonl"
    led = Ledger(led_path, machine="laptop-paint")
    router = Router(led)
    tid = f"sketch-{slug}"
    real = not args.plan_only
    ov = Overlay(enabled=real and not args.no_overlay)
    if ov.alive:
        ov.ready.wait(4.0)
    ov.state("Thinking", args.what, "thinking")
    result: dict = {"what": args.what, "canvas": [w, h], "ok": False}
    agent = driver = recorder = None
    t_req = time.time()
    try:
        colours = dict(sketch.DEFAULT_PALETTE)
        if real:
            from PIL import Image
            from mirx.agents.windows import WindowsAgent
            from mirx.sketch_win import open_paint
            agent = WindowsAgent()
            canvas_file = out / "canvas.png"
            Image.new("RGB", (w, h), (255, 255, 255)).save(canvas_file)
            driver, info = open_paint(agent, canvas_file.resolve(), (w, h), stop=ov.stop,
                                      point_delay=args.point_ms / 1000.0)
            colours = dict(driver.colours)
            (out / "uia.txt").write_text(json.dumps({"canvas": info["canvas"], "pencil": info["pencil"],
                                                     "fill": info["fill"], "colours": colours,
                                                     "seen": info["seen"]}, indent=1), encoding="utf-8")
            result["paint_ready_s"] = round(time.time() - t_req, 2)
            result["canvas_on_screen"] = list(info["canvas"])
        t_plan = time.time()
        if args.plan_file:
            plan = sketch.parse_plan(Path(args.plan_file).read_text(encoding="utf-8"), colours, (w, h), args.what)
        else:
            plan = sketch.plan_sketch(router, args.what, colours, (w, h), task_id=tid, effort=args.effort,
                                      on_note=lambda n: ov.state("Planning", n, "thinking"))
        result["plan_s"] = round(time.time() - t_plan, 2)
        (out / "plan.txt").write_text("\n".join(plan.lines) + "\n", encoding="utf-8")
        result.update(shapes=len(plan.shapes), refused_lines=plan.refused[:6])
        rows = [r for r in read_ledger(led_path) if r.get("kind") == "plan"] if led_path.exists() else []
        result["tokens"] = sum((r.get("prompt_tokens") or 0) + (r.get("completion_tokens") or 0) for r in rows)
        result["served"] = sorted({r.get("served_model") for r in rows if r.get("served_model")})
        costs = [r.get("cost_usd") for r in rows]
        result["cost_usd"] = round(sum(costs), 6) if costs and all(c is not None for c in costs) else None

        if not real:
            label = sketch.rasterise(plan)
            regions = sketch.find_regions(plan, label)
            expected = sketch.simulate(plan, regions, sketch.outer_rings(label), sketch.visible_runs(plan, label))
            expected.convert("RGB").save(out / "preview.png")
            result.update(ok=True, pieces=len(regions), preview=str(out / "preview.png"))
        else:
            left, top, cw, ch = driver.canvas

            def say(text, at, kind):
                where = (left + cw + 16, top + int(at[1] * ch / h)) if at else None
                ov.note(text, where, ms=6000 if kind in ("fix", "stop", "pause") else 3200)
                ov.state("Paused" if kind == "pause" else "Working", text,
                         "paused" if kind == "pause" else "working")

            def before_capture():
                ov.hide()
                time.sleep(0.09)

            driver.before_capture = before_capture
            if args.frames:
                from mirx.paint_art import FrameRecorder
                recorder = FrameRecorder(driver.hwnd, out / "frames").start()
            ov.state("Working", f"{len(plan.shapes)} shapes planned", "working")
            sk = sketch.Sketcher(driver, say=say)
            t_draw = time.time()
            stats = sk.draw(plan)
            result["draw_s"] = round(time.time() - t_draw, 2)
            result["total_s"] = round(time.time() - t_req, 2)
            sk.expected.convert("RGB").save(out / "preview.png")
            final = driver.capture()
            if final is not None:
                final.save(out / "final.png")
                result["capture_size"] = list(final.size)
            result.update(stats=stats, mouse_points=driver.points, ok=not stats["stopped"],
                          final=str(out / "final.png"))
            summary = (f"Done in {result['total_s']:.0f} s: {stats['loops']} outlines, {stats['pours']} fills, "
                       f"{stats['lines']} lines" + (f", {stats['repoured'] + stats['redrawn']} repairs"
                                                    if stats["repoured"] + stats["redrawn"] else "") + ".")
            if stats["stopped"]:
                summary = "Stopped before the picture was finished."
            led.record(task_id=tid, kind="action", command="sketch in Paint", note=json.dumps(stats)[:900])
            ov.state("Done" if not stats["stopped"] else "Stopped", summary, "done")
            ov.note(summary, None, ms=int(max(2.0, args.keep) * 1000))
    except Exception as exc:  # noqa: BLE001 - one line for the log, then clean up
        result["error"] = f"{type(exc).__name__}: {exc}"[:400]
        ov.state("Stopped", result["error"][:60], "error")
    finally:
        if recorder is not None:
            recorder.stop()
            result["frames"] = recorder.frames
        (out / "result.json").write_text(json.dumps(result, indent=1, default=str), encoding="utf-8")
        print("RESULT " + json.dumps(result, default=str), flush=True)
        if real:
            time.sleep(max(0.0, args.keep))
        if agent is not None:
            agent.draw_canvas = None
            try:
                agent.close()
            except Exception:  # noqa: BLE001
                pass
        ov.close()
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
