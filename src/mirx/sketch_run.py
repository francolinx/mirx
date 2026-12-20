"""One sketch-mode picture in Paint, start to finish: open Paint on a blank canvas, plan with one
streamed `auto` call, draw, check, save the agent's own capture. Used by scripts/sketch_paint.py (the
benchmark) and scripts/mirx_voice.py (the voice strip), so both run exactly the same path."""

from __future__ import annotations

import json
import time
from pathlib import Path

from . import sketch
from .ledger import read as read_ledger


def draw_in_paint(router, agent, what: str, out_dir, *, overlay=None, size=(1000, 600), point_delay: float = 0.002,
                  effort: str = "low", plan_text: str | None = None, task_id: str | None = None,
                  frames: bool = False, takeover=None, t_request: float | None = None) -> dict:
    """Returns the result row: times, counts, the served model and where the pictures are. The caller
    owns `agent` (and closes its windows) and the overlay."""
    from PIL import Image
    from .sketch_win import open_paint
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    w, h = int(size[0]), int(size[1])
    t_req = t_request or time.time()
    result: dict = {"what": what, "canvas": [w, h], "ok": False}
    stop = overlay.stop if overlay is not None else None
    say_state = (lambda *a, **k: overlay.state(*a, **k)) if overlay is not None else (lambda *a, **k: None)
    recorder = None
    try:
        canvas_file = out / "canvas.png"
        Image.new("RGB", (w, h), (255, 255, 255)).save(canvas_file)
        driver, info = open_paint(agent, canvas_file.resolve(), (w, h), stop=stop, point_delay=point_delay,
                                  takeover=takeover)
        colours = dict(driver.colours)
        (out / "uia.txt").write_text(json.dumps({"canvas": info["canvas"], "pencil": info["pencil"], "fill": info["fill"],
                                                 "colours": colours, "seen": info["seen"]}, indent=1), encoding="utf-8")
        result["paint_ready_s"] = round(time.time() - t_req, 2)
        result["canvas_on_screen"] = list(info["canvas"])
        result["colours"] = len(colours)

        t_plan = time.time()
        if plan_text is not None:
            plan = sketch.parse_plan(plan_text, colours, (w, h), what)
        else:
            plan = sketch.plan_sketch(router, what, colours, (w, h), task_id=task_id, effort=effort,
                                      on_note=lambda n: say_state("Planning", n, "thinking"))
        result["plan_s"] = round(time.time() - t_plan, 2)
        (out / "plan.txt").write_text("\n".join(plan.lines) + "\n", encoding="utf-8")
        result.update(shapes=len(plan.shapes), refused_lines=plan.refused[:6])
        led_path = getattr(getattr(router, "ledger", None), "path", None)
        rows = [r for r in read_ledger(led_path) if r.get("kind") == "plan" and r.get("task_id") == task_id] \
            if led_path and Path(led_path).exists() else []
        result["tokens"] = sum((r.get("prompt_tokens") or 0) + (r.get("completion_tokens") or 0) for r in rows)
        result["served"] = sorted({r.get("served_model") for r in rows if r.get("served_model")})
        costs = [r.get("cost_usd") for r in rows]
        result["cost_usd"] = round(sum(costs), 6) if costs and all(c is not None for c in costs) else None

        left, top, cw, ch = driver.canvas

        def say(text, at, kind):
            if overlay is None:
                return
            where = (left + cw + 16, top + int(at[1] * ch / h)) if at else None
            overlay.note(text, where, ms=6000 if kind in ("fix", "stop", "pause") else 3200)
            overlay.state("Paused" if kind == "pause" else "Working", text, "paused" if kind == "pause" else "working")

        def before_capture():
            if overlay is not None:
                overlay.hide()
                time.sleep(0.09)

        driver.before_capture = before_capture
        first = {}
        real_stroke = driver.stroke

        def timed_stroke(pts, slow=False):
            first.setdefault("t", time.time())
            return real_stroke(pts, slow=slow)

        driver.stroke = timed_stroke
        if frames:
            from .paint_art import FrameRecorder
            recorder = FrameRecorder(driver.hwnd, out / "frames").start()
        say_state("Working", f"{len(plan.shapes)} shapes planned", "working")
        sk = sketch.Sketcher(driver, say=say)
        t_draw = time.time()
        stats = sk.draw(plan)
        result["draw_s"] = round(time.time() - t_draw, 2)
        result["first_stroke_s"] = round(first["t"] - t_req, 2) if "t" in first else None
        result["total_s"] = round(time.time() - t_req, 2)
        sk.expected.convert("RGB").save(out / "preview.png")
        final = driver.capture()
        if final is not None:
            final.save(out / "final.png")
            result["capture_size"] = list(final.size)
        result.update(stats=stats, mouse_points=driver.points, ok=not stats["stopped"], final=str(out / "final.png"))
        result["summary"] = ("Stopped before the picture was finished." if stats["stopped"] else
                             f"Done in {result['total_s']:.0f} s: {stats['loops']} outlines, {stats['pours']} fills, "
                             f"{stats['lines']} lines"
                             + (f", {stats['repoured'] + stats['redrawn']} repairs" if stats["repoured"] + stats["redrawn"] else "")
                             + ".")
        if getattr(router, "ledger", None) is not None:
            router.ledger.record(task_id=task_id, kind="action", command="sketch in Paint", note=json.dumps(stats)[:900])
    except Exception as exc:  # noqa: BLE001 - one line for the log; the caller cleans up
        result["error"] = f"{type(exc).__name__}: {exc}"[:400]
        result["summary"] = "Could not finish: " + result["error"][:120]
    finally:
        if recorder is not None:
            recorder.stop()
            result["frames"] = recorder.frames
        agent.draw_canvas = None
        (out / "result.json").write_text(json.dumps(result, indent=1, default=str), encoding="utf-8")
    return result
