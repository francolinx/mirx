"""One sketch-mode picture in Paint, start to finish: open Paint on a blank canvas, plan with one
streamed `auto` call, draw, check, save the agent's own capture. Used by scripts/sketch_paint.py (the
benchmark) and scripts/mirx_voice.py (the voice strip), so both run exactly the same path."""

from __future__ import annotations

import json
import threading
import time
from pathlib import Path

from . import sketch
from .ledger import read as read_ledger


PALETTE_FILE = Path(__file__).resolve().parents[2] / "runs" / "paint_palette.json"
EARLY_PLAN_JOIN_S = 15.0    # how long to wait for a cancelled parallel plan thread before leaving it


def _load_palette() -> dict | None:
    """The toolbar colours read from this machine's Paint on an earlier run (names and colours), if any."""
    try:
        data = json.loads(PALETTE_FILE.read_text(encoding="utf-8"))
        colours = {str(k): tuple(int(c) for c in v) for k, v in data.items()}
        return colours if len(colours) >= 4 else None
    except Exception:  # noqa: BLE001 - no cache: the plan waits for the window
        return None


def _save_palette(colours: dict) -> None:
    try:
        PALETTE_FILE.parent.mkdir(parents=True, exist_ok=True)
        PALETTE_FILE.write_text(json.dumps({k: list(v) for k, v in colours.items()}), encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass


def change_note(lines: list[str], change: str) -> str:
    """The extra words for the plan call when the person asks to change the picture on the canvas: the
    list it was drawn from goes back to the model, which returns the complete new list."""
    return ("The picture on the canvas was drawn from this shape list:\n" + "\n".join(lines)
            + f"\nNow the person asks: {change}\nReturn the complete new shape list. Keep every line that "
              "should stay exactly as it is, and add or change only what is asked, in the right place in the "
              "back-to-front order.")


def draw_in_paint(router, agent, what: str, out_dir, *, overlay=None, size=(1000, 600), point_delay: float = 0.002,
                  effort: str = "low", plan_text: str | None = None, task_id: str | None = None,
                  frames: bool = False, takeover=None, t_request: float | None = None,
                  base_lines: list[str] | None = None, change: str | None = None, close_first=None,
                  plan_size: tuple[int, int] | None = None, after_draw=None) -> dict:
    """Returns the result row: times, counts, the served model and where the pictures are. The caller
    owns `agent` (and closes its windows) and the overlay. `base_lines` + `change`: redraw the last
    picture with a change. `close_first`: the last picture's window, closed while the plan is written.
    `plan_size`: the model plans the picture for this smaller area (the top-left part of the canvas),
    leaving the rest empty (a picture book writes its words there). `after_draw(sketcher, say)`: called
    when the picture is finished and before the final capture; what it returns is kept as `after`."""
    from PIL import Image
    from .sketch_win import close_paint, open_paint
    extra = change_note(base_lines, change) if (base_lines and change) else ""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    w, h = int(size[0]), int(size[1])
    pw, ph = (int(plan_size[0]), int(plan_size[1])) if plan_size else (w, h)
    t_req = t_request or time.time()
    result: dict = {"what": what, "canvas": [w, h], "ok": False}
    stop = overlay.stop if overlay is not None else None
    say_state = (lambda *a, **k: overlay.state(*a, **k)) if overlay is not None else (lambda *a, **k: None)
    recorder = None
    early = None
    known = _load_palette() if plan_text is None else None
    if known:
        # this machine's toolbar colours are known from an earlier picture: ask for the plan now, while Paint opens
        early = {"cancel": threading.Event()}

        def ask():
            try:
                early["plan"] = sketch.plan_sketch(router, what, known, (pw, ph), task_id=task_id, effort=effort,
                                                   on_note=lambda n: say_state("Planning", n, "thinking"),
                                                   extra=extra, cancel=early["cancel"])
            except Exception as exc:  # noqa: BLE001 - raised again on the main thread
                early["error"] = exc

        early["thread"] = threading.Thread(target=ask, name="mirx-sketch-plan", daemon=True)
        early["thread"].start()
    try:
        if close_first:
            close_paint(agent, close_first)           # the plan is already being written meanwhile
        canvas_file = out / "canvas.png"
        Image.new("RGB", (w, h), (255, 255, 255)).save(canvas_file)
        driver, info = open_paint(agent, canvas_file.resolve(), (w, h), stop=stop, point_delay=point_delay,
                                  takeover=takeover)
        colours = dict(driver.colours)
        (out / "uia.txt").write_text(json.dumps({"canvas": info["canvas"], "pencil": info["pencil"], "fill": info["fill"],
                                                 "colours": colours, "seen": info["seen"]}, indent=1), encoding="utf-8")
        result["paint_ready_s"] = round(time.time() - t_req, 2)
        result["hwnd"] = int(driver.hwnd)
        result["canvas_on_screen"] = list(info["canvas"])
        result["colours"] = len(colours)

        _save_palette(colours)
        if early is not None:
            # the plan was asked for while Paint was opening: bind it to the colours this window really has
            early["thread"].join()
            if "error" in early:
                raise early["error"]
            plan = sketch.parse_plan("\n".join(early["plan"].lines), colours, (w, h), what)
            plan.refused = early["plan"].refused
            result["plan_s"], result["plan_in_parallel"] = early["plan"].seconds, True
        elif plan_text is not None:
            plan = sketch.parse_plan(plan_text, colours, (w, h), what)
            result["plan_s"] = 0.0
        else:
            t_plan = time.time()
            plan = sketch.plan_sketch(router, what, colours, (pw, ph), task_id=task_id, effort=effort,
                                      on_note=lambda n: say_state("Planning", n, "thinking"), extra=extra)
            result["plan_s"] = round(time.time() - t_plan, 2)
            if (pw, ph) != (w, h):                    # planned for a part of the canvas: bind it to the whole canvas
                planned = plan
                plan = sketch.parse_plan("\n".join(planned.lines), colours, (w, h), what)
                plan.refused = planned.refused
        (out / "plan.txt").write_text("\n".join(plan.lines) + "\n", encoding="utf-8")
        result.update(shapes=len(plan.shapes), refused_lines=plan.refused[:6], plan_lines=list(plan.lines))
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
            target = (left + int(at[0] * cw / w), top + int(at[1] * ch / h)) if at else None   # ring on the shape
            overlay.note(text, where, ms=6000 if kind in ("fix", "stop", "pause") else 3200, target=target)
            overlay.state("Paused" if kind == "pause" else "Working", text, "paused" if kind == "pause" else "working")

        def before_capture():
            if overlay is not None:
                overlay.hide()
                time.sleep(0.09)

        driver.before_capture = before_capture
        result["own_capture"] = bool(driver.own_capture)
        if overlay is not None:
            # the strip keeps out of the canvas and the toolbar while the agent's mouse works there
            xs = [left, left + cw] + [p[0] for p in driver.tools.values()] + [p[0] for p in driver.swatches.values()]
            ys = [top + ch] + [p[1] for p in driver.tools.values()] + [p[1] for p in driver.swatches.values()]
            zone = (min(xs) - 40, min(ys) - 40, max(xs) - min(xs) + 80, max(ys) - min(ys) + 50)
            overlay.avoid(zone)
            driver.on_covered = lambda sx, sy: overlay.avoid(zone)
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
        if after_draw is not None and not stats["stopped"]:
            t_after = time.time()
            try:
                result["after"] = after_draw(sk, say)
            except sketch.Stopped:
                stats["stopped"] = True
            result["after_s"] = round(time.time() - t_after, 2)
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
    except sketch.SketchRefused as exc:
        result["error"] = f"SketchRefused: {exc}"[:400]
        result["summary"] = "The model did not return a picture plan for that. Try saying it another way."
    except Exception as exc:  # noqa: BLE001 - one line for the log; the caller cleans up
        result["error"] = f"{type(exc).__name__}: {exc}"[:400]
        result["summary"] = "Could not finish: " + result["error"][:120]
    finally:
        if early is not None and early.get("thread") is not None:
            # the plan was asked for in parallel: if Paint never opened, cancel and join it so it cannot leak
            th = early["thread"]
            if th.is_alive():
                early["cancel"].set()
                th.join(timeout=EARLY_PLAN_JOIN_S)
            if "error" in early and not result.get("error"):
                exc = early["error"]
                result["error"] = f"{type(exc).__name__}: {exc}"[:400]
                result["summary"] = "Could not finish: " + result["error"][:120]
        if recorder is not None:
            recorder.stop()
            result["frames"] = recorder.frames
        agent.draw_canvas = None
        (out / "result.json").write_text(json.dumps(result, indent=1, default=str), encoding="utf-8")
    return result
