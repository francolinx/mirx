"""A 12-target test window (launched only by scripts/mac/picture_probe.py) for the Mac picture
lane: a borderless 640x480 window drawing 4x3 labelled targets (top-left origin) and recording
every click it receives (window coordinates top-left origin, time down/up) to a JSONL log.

Usage: python grid_window.py <log.jsonl> <ready.json> [idle_seconds]
"""

from __future__ import annotations

import json
import os
import pathlib
import signal
import sys
import time

import AppKit

NAMES = ["Alpha", "Bravo", "Charlie", "Delta", "Echo", "Foxtrot", "Golf", "Hotel", "India", "Juliet", "Kilo", "Lima"]
COLORS = [(0.85, 0.25, 0.25), (0.20, 0.65, 0.30), (0.20, 0.45, 0.85), (0.85, 0.65, 0.10),
          (0.60, 0.25, 0.75), (0.10, 0.65, 0.70), (0.80, 0.40, 0.15), (0.45, 0.45, 0.50),
          (0.70, 0.20, 0.45), (0.30, 0.55, 0.20), (0.25, 0.35, 0.70), (0.65, 0.30, 0.30)]
W, H = 640, 480
TARGETS = [(80 + (i % 4) * 160, 75 + (i // 4) * 160, NAMES[i]) for i in range(12)]   # (cx, cy_top, name)


def main() -> int:
    log_path, ready_path = sys.argv[1], sys.argv[2]
    idle = float(sys.argv[3]) if len(sys.argv) > 3 else 120.0
    state = {"down": None, "last": time.monotonic()}

    def log(row):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(row) + "\n")

    class View(AppKit.NSView):
        def isFlipped(self):
            return True

        def drawRect_(self, rect):
            AppKit.NSColor.colorWithCalibratedRed_green_blue_alpha_(0.08, 0.10, 0.16, 1.0).setFill()
            AppKit.NSRectFill(self.bounds())
            for i, (cx, cy, name) in enumerate(TARGETS):
                r, g, b = COLORS[i]
                AppKit.NSColor.colorWithCalibratedRed_green_blue_alpha_(r, g, b, 1.0).setFill()
                box = AppKit.NSMakeRect(cx - 60, cy - 50, 120, 100)
                AppKit.NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(box, 14, 14).fill()
                attrs = {AppKit.NSFontAttributeName: AppKit.NSFont.boldSystemFontOfSize_(18),
                         AppKit.NSForegroundColorAttributeName: AppKit.NSColor.whiteColor()}
                text = AppKit.NSString.stringWithString_(name)
                size = text.sizeWithAttributes_(attrs)
                text.drawAtPoint_withAttributes_(
                    AppKit.NSMakePoint(cx - size.width / 2.0, cy - size.height / 2.0), attrs)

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
            state["last"] = time.monotonic()

        def mouseUp_(self, event):
            d = state.get("down")
            state["last"] = time.monotonic()
            if d is None:
                return
            state["down"] = None
            log({"x": d["x"], "y": d["y"], "t_down": d["t_down"], "t_up": float(event.timestamp()),
                 "hold_ms": round((float(event.timestamp()) - d["t_down"]) * 1000.0, 2)})

    app = AppKit.NSApplication.sharedApplication()
    app.setActivationPolicy_(AppKit.NSApplicationActivationPolicyRegular)
    win = Window.alloc().initWithContentRect_styleMask_backing_defer_(
        AppKit.NSMakeRect(200, 150, W, H), AppKit.NSWindowStyleMaskBorderless, AppKit.NSBackingStoreBuffered, False)
    win.setContentView_(View.alloc().initWithFrame_(AppKit.NSMakeRect(0, 0, W, H)))
    win.makeKeyAndOrderFront_(None)
    if hasattr(app, "activate"):
        app.activate()
    app.activateIgnoringOtherApps_(True)
    app.finishLaunching()

    def report_ready():
        f = win.frame()
        screen_h = AppKit.NSScreen.mainScreen().frame().size.height
        data = {"pid": os.getpid(), "frame_top_left": [float(f.origin.x), float(screen_h - f.origin.y - f.size.height),
                                                        float(f.size.width), float(f.size.height)],
                "scale": float(AppKit.NSScreen.mainScreen().backingScaleFactor()),
                "targets": [{"name": n, "cx": cx, "cy": cy} for cx, cy, n in TARGETS]}
        pathlib.Path(ready_path).write_text(json.dumps(data), encoding="utf-8")
        return False

    NSTimer = AppKit.NSTimer
    NSTimer.scheduledTimerWithTimeInterval_repeats_block_(0.1, False, lambda _t: report_ready())

    def check_idle():
        if time.monotonic() - state["last"] > idle:
            os._exit(0)
        return True
    NSTimer.scheduledTimerWithTimeInterval_repeats_block_(0.5, True, lambda _t: check_idle())
    signal.signal(signal.SIGTERM, lambda *_: os._exit(0))
    app.run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
