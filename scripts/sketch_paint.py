"""Sketch mode benchmark: a clean outline-and-fill picture in Paint, planned by Nexus Auto.

    .venv\\Scripts\\python.exe scripts\\sketch_paint.py "a monkey sitting next to a banana" [--runs 3]
    ... --plan-only      one `auto` call and an offline preview; no Paint window, no mouse
    ... --plan-file F    draw a saved plan again (no model call)
    ... --no-overlay     without the on-screen pill and notes

One streamed `auto` call writes the shape list; code turns it into pencil loops and bucket pours in a
Paint window this script launches (sandbox rule: only that window is touched), checks its own capture
of the canvas before and after pouring, and shows what it is doing on the overlay. Touching the mouse
or keyboard pauses it; the overlay's stop button or Ctrl+Alt+S ends it. Each run writes plan.txt,
preview.png (expected), final.png (the agent's capture) and result.json under runs/sketch/<name>/.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from mirx import sketch  # noqa: E402
from mirx.env import load_dotenv  # noqa: E402
from mirx.ledger import Ledger  # noqa: E402
from mirx.overlay import Overlay  # noqa: E402
from mirx.router import Router  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("what")
    ap.add_argument("--name", default="")
    ap.add_argument("--canvas", default="1000x600")
    ap.add_argument("--runs", type=int, default=1)
    ap.add_argument("--plan-only", action="store_true")
    ap.add_argument("--plan-file", default="")
    ap.add_argument("--change", default="", help="with --plan-only: then ask for this change to the planned picture")
    ap.add_argument("--no-overlay", action="store_true")
    ap.add_argument("--no-takeover", action="store_true")
    ap.add_argument("--effort", default="low")
    ap.add_argument("--keep", type=float, default=6.0, help="seconds the finished picture stays on screen")
    ap.add_argument("--quick-close", action="store_true",
                    help="end the Paint this run opened at once, so its save question never comes on screen")
    ap.add_argument("--no-voice", action="store_true",
                    help="do not listen for a spoken \"stop\" while drawing (see src/mirx/voice_guard.py)")
    ap.add_argument("--point-ms", type=float, default=2.0, help="pause after each mouse point of a stroke")
    ap.add_argument("--frames", action="store_true", help="record the Paint window at 5 frames a second")
    args = ap.parse_args()
    if args.quick_close:
        os.environ["MIRX_PAINT_QUICK_CLOSE"] = "1"
    load_dotenv()
    w, h = (int(v) for v in args.canvas.lower().split("x"))
    slug = args.name or re.sub(r"[^a-z0-9]+", "-", args.what.lower()).strip("-")[:32]
    base = ROOT / "runs" / "sketch"
    rows = []

    if args.plan_only:
        out = base / f"{slug}-{time.strftime('%H%M%S')}"
        out.mkdir(parents=True, exist_ok=True)
        router = Router(Ledger(out / "ledger.jsonl", machine="laptop-paint"))
        t0 = time.time()
        plan = sketch.plan_sketch(router, args.what, dict(sketch.DEFAULT_PALETTE), (w, h), task_id="sketch-plan",
                                  effort=args.effort)
        (out / "plan.txt").write_text("\n".join(plan.lines) + "\n", encoding="utf-8")
        label = sketch.rasterise(plan)
        regions = sketch.find_regions(plan, label)
        sketch.simulate(plan, regions, sketch.outer_rings(label),
                        sketch.visible_runs(plan, label)).convert("RGB").save(out / "preview.png")
        print("RESULT " + json.dumps({"what": args.what, "ok": True, "plan_s": round(time.time() - t0, 2),
                                      "shapes": len(plan.shapes), "pieces": len(regions),
                                      "refused_lines": plan.refused[:6], "preview": str(out / "preview.png")}), flush=True)
        if args.change:
            from mirx.sketch_run import change_note
            t1 = time.time()
            plan2 = sketch.plan_sketch(router, f"{args.what}; {args.change}", dict(sketch.DEFAULT_PALETTE), (w, h),
                                       task_id="sketch-change", effort=args.effort,
                                       extra=change_note(plan.lines, args.change))
            (out / "plan_changed.txt").write_text("\n".join(plan2.lines) + "\n", encoding="utf-8")
            label2 = sketch.rasterise(plan2)
            regions2 = sketch.find_regions(plan2, label2)
            sketch.simulate(plan2, regions2, sketch.outer_rings(label2),
                            sketch.visible_runs(plan2, label2)).convert("RGB").save(out / "preview_changed.png")
            kept = len(set(plan.lines) & set(plan2.lines))
            print("RESULT " + json.dumps({"change": args.change, "ok": True, "plan_s": round(time.time() - t1, 2),
                                          "shapes": len(plan2.shapes), "pieces": len(regions2),
                                          "lines_kept": kept, "lines_before": len(plan.lines),
                                          "lines_after": len(plan2.lines),
                                          "preview": str(out / "preview_changed.png")}), flush=True)
        return 0

    from mirx.agents.guards import TakeoverWatch
    from mirx.agents.windows import WindowsAgent
    from mirx.sketch_run import draw_in_paint
    stopped = False
    for n in range(1, args.runs + 1):
        out = base / f"{slug}-{time.strftime('%H%M%S')}"
        out.mkdir(parents=True, exist_ok=True)
        router = Router(Ledger(out / "ledger.jsonl", machine="laptop-paint"))
        ov = Overlay(enabled=not args.no_overlay)
        if ov.alive:
            ov.ready.wait(4.0)
        guard = None
        if ov.alive and not args.no_voice:             # the microphone as a brake: "stop" ends the drawing
            try:
                from mirx.voice_guard import VoiceGuard
                guard = VoiceGuard(ov).start()
            except Exception:  # noqa: BLE001 - listening is an extra: it must never keep a drawing from starting
                guard = None
        if args.plan_file:                             # no model call: say what is really happening
            ov.state("Working", f"{args.what}: from the plan saved earlier", "working")
        else:
            ov.state("Thinking", args.what, "thinking")
        takeover = None if args.no_takeover else TakeoverWatch().start()
        agent = WindowsAgent()
        res = {}
        try:
            plan_text = Path(args.plan_file).read_text(encoding="utf-8") if args.plan_file else None
            res = draw_in_paint(router, agent, args.what, out, overlay=ov, size=(w, h),
                                point_delay=args.point_ms / 1000.0, effort=args.effort, plan_text=plan_text,
                                task_id=f"sketch-{slug}-{n}", frames=args.frames, takeover=takeover)
            res["run"] = n
            rows.append(res)
            print("RESULT " + json.dumps(res, default=str), flush=True)
            summary = res.get("summary", "")
            if not res.get("ok") and guard is not None and guard.stop_words:
                summary = f"Stopped by voice. Heard: {guard.stop_words}"
            ov.state("Done" if res.get("ok") else "Stopped", summary, "done" if res.get("ok") else "error")
            c = res.get("canvas_on_screen")                      # beside the picture, never on it
            ov.note(summary, (c[0] + c[2] + 16, c[1] + c[3] - 60) if c else None,
                    ms=int(max(2.0, args.keep) * 1000))
            if ov.stop.wait(max(0.0, args.keep)):      # the picture stays; stop (button or word) ends the wait
                time.sleep(1.5)                        # long enough to read why it stopped
        finally:
            if takeover is not None:
                takeover.stop()
            from mirx.sketch_win import close_paint
            close_paint(agent, res.get("hwnd"))
            if guard is not None:
                guard.close()
                print("VOICE " + json.dumps(guard.report(), default=str), flush=True)
            ov.close()
        if ov.stop.is_set():
            stopped = True
            break
    good = [r for r in rows if r.get("ok")]
    if len(rows) > 1:
        med = lambda k: round(statistics.median(r[k] for r in good), 2) if good else None     # noqa: E731
        print("SUMMARY " + json.dumps({"runs": len(rows), "finished": len(good), "median_total_s": med("total_s"),
                                       "median_plan_s": med("plan_s"), "median_draw_s": med("draw_s"),
                                       "median_first_stroke_s": med("first_stroke_s"),
                                       "repairs": sum(r["stats"]["repoured"] + r["stats"]["redrawn"] for r in good),
                                       "pauses": sum(r["stats"]["pauses"] for r in good)}), flush=True)
    if good:
        return 0
    return 3 if stopped else 1                       # 3: the person stopped it (button, hotkey or the word)


if __name__ == "__main__":
    raise SystemExit(main())
