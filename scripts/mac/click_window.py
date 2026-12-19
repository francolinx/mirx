"""A tiny test window (launched only by scripts/mac/click_probe.py / key_probe.py) that records
every mouse click it receives (position in window coordinates, time down and time up) and every
key press it receives (keycode and modifier flags only, never text).

Usage: python click_window.py <log.jsonl> <ready.json> [idle_seconds]
Writes the window's frame to ready.json once it is on screen, then appends one JSON line per
click pair (mouseDown + mouseUp) to log.jsonl. Exits after idle_seconds (default 60) or SIGTERM.
"""

from __future__ import annotations

import json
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
            state["last"] = time.monotonic()

        def mouseUp_(self, event):
            d = state.get("down")
            state["last"] = time.monotonic()
            if d is None:
                return
            state["down"] = None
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
    win.makeKeyAndOrderFront_(None)
    app.activateIgnoringOtherApps_(True)
    app.finishLaunching()

    def report_ready():
        f = win.frame()
        screen_h = AppKit.NSScreen.mainScreen().frame().size.height
        data = {"pid": __import__("os").getpid(), "frame_top_left": [float(f.origin.x), float(screen_h - f.origin.y - f.size.height),
                                                                     float(f.size.width), float(f.size.height)],
                "scale": float(AppKit.NSScreen.mainScreen().backingScaleFactor())}
        pathlib.Path(ready_path).write_text(json.dumps(data), encoding="utf-8")
        return False

    NSTimer = AppKit.NSTimer
    NSTimer.scheduledTimerWithTimeInterval_repeats_block_(0.1, False, lambda _t: report_ready())

    def check_idle():
        if time.monotonic() - state["last"] > idle:
            app.terminate_(None)
        return True
    NSTimer.scheduledTimerWithTimeInterval_repeats_block_(0.5, True, lambda _t: check_idle())
    signal.signal(signal.SIGTERM, lambda *_: app.terminate_(None))
    app.run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
