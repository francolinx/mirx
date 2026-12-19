"""A tiny test window (launched only by scripts/mac/click_probe.py / key_probe.py) that records
every mouse click it receives (position in window coordinates, time down and time up) and every
key press it receives (keycode and modifier flags only, never text).

Usage: python click_window.py <log.jsonl> <ready.json> [idle_seconds]
Writes the window's frame to ready.json once it is on screen, then appends one JSON line per
click pair (mouseDown + mouseUp) to log.jsonl. Exits after idle_seconds (default 60) or SIGTERM.
"""

from __future__ import annotations

import json
import os
import pathlib
import signal
import sys
import time

import AppKit


def main() -> int:
    log_path, ready_path = sys.argv[1], sys.argv[2]
    idle = float(sys.argv[3]) if len(sys.argv) > 3 else 60.0
    state = {"down": None, "last": time.monotonic()}

    def _log(row):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(row) + "\n")

    class Window(AppKit.NSWindow):
        def canBecomeKeyWindow(self):
            return True

        def canBecomeMainWindow(self):
            return True

        def mouseDown_(self, event):
            loc = event.locationInWindow()
            h = self.frame().size.height
            state["down"] = {"x": round(float(loc.x), 2), "y": round(float(h - loc.y), 2),
                             "t_down": float(event.timestamp())}
            state["drag_last"] = None
            state["drag_points"] = 0
            state["last"] = time.monotonic()

        def mouseDragged_(self, event):
            d = state.get("down")
            state["last"] = time.monotonic()
            if d is None:
                return
            loc = event.locationInWindow()
            h = self.frame().size.height
            state["drag_last"] = {"x": round(float(loc.x), 2), "y": round(float(h - loc.y), 2)}
            state["drag_points"] = state.get("drag_points", 0) + 1

        def mouseUp_(self, event):
            d = state.get("down")
            state["last"] = time.monotonic()
            if d is None:
                return
            state["down"] = None
            last = state.get("drag_last")
            points = state.get("drag_points", 0)
            if last is not None and points > 0:
                # M-P1: a drag/swipe (mouseDown, dragged steps, mouseUp): start, end, distance, time
                row = {"kind": "drag", "x1": d["x"], "y1": d["y"], "x2": last["x"], "y2": last["y"],
                       "dx": round(last["x"] - d["x"], 2), "dy": round(last["y"] - d["y"], 2),
                       "points": points, "t_down": d["t_down"], "t_up": float(event.timestamp()),
                       "duration_ms": round((float(event.timestamp()) - d["t_down"]) * 1000.0, 2)}
            else:
                row = {"kind": "click", "x": d["x"], "y": d["y"], "t_down": d["t_down"],
                       "t_up": float(event.timestamp()),
                       "hold_ms": round((float(event.timestamp()) - d["t_down"]) * 1000.0, 2)}
            _log(row)

        def keyDown_(self, event):
            state["last"] = time.monotonic()
            _log({"kind": "key", "keycode": int(event.keyCode()), "flags": int(event.modifierFlags()),
                  "chars": str(event.characters() or "")})

        def performKeyEquivalent_(self, event):
            state["last"] = time.monotonic()
            _log({"kind": "key", "keycode": int(event.keyCode()), "flags": int(event.modifierFlags()),
                  "chars": str(event.characters() or "")})
            return True

    app = AppKit.NSApplication.sharedApplication()
    app.setActivationPolicy_(AppKit.NSApplicationActivationPolicyRegular)
    rect = AppKit.NSMakeRect(300, 200, 420, 320)
    win = Window.alloc().initWithContentRect_styleMask_backing_defer_(
        rect, AppKit.NSWindowStyleMaskTitled | AppKit.NSWindowStyleMaskClosable, AppKit.NSBackingStoreBuffered, False)
    win.setTitle_("Mirx click probe")
    app.finishLaunching()
    win.makeKeyAndOrderFront_(None)
    win.orderFrontRegardless()
    if hasattr(app, "activate"):
        app.activate()
    app.activateIgnoringOtherApps_(True)

    def report_ready():
        f = win.frame()
        screen_h = AppKit.NSScreen.mainScreen().frame().size.height
        data = {"pid": os.getpid(), "frame_top_left": [float(f.origin.x), float(screen_h - f.origin.y - f.size.height),
                                                                     float(f.size.width), float(f.size.height)],
                "scale": float(AppKit.NSScreen.mainScreen().backingScaleFactor())}
        pathlib.Path(ready_path).write_text(json.dumps(data), encoding="utf-8")
        return False

    NSTimer = AppKit.NSTimer
    NSTimer.scheduledTimerWithTimeInterval_repeats_block_(0.1, False, lambda _t: report_ready())

    def re_activate(_t=None):
        if hasattr(app, "activate"):
            app.activate()
        app.activateIgnoringOtherApps_(True)
        return False
    NSTimer.scheduledTimerWithTimeInterval_repeats_block_(0.4, False, re_activate)
    NSTimer.scheduledTimerWithTimeInterval_repeats_block_(0.9, False, re_activate)

    def check_idle(_t=None):
        if time.monotonic() - state["last"] > idle:
            os._exit(0)                      # hard exit: a test window must never outlive its test
    NSTimer.scheduledTimerWithTimeInterval_repeats_block_(0.5, True, lambda _t: check_idle())
    signal.signal(signal.SIGTERM, lambda *_: os._exit(0))
    app.run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
