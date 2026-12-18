"""PyObjC backend for the macOS desktop agent: ApplicationServices (accessibility) and Quartz
(events, window list, window capture). Everything that touches macOS lives here, behind a small
method surface, so `mac.py` can be driven by a fake backend in offline tests.

Nothing here raises a permission prompt: `trusted()` and `screen_capture_trusted()` are the
read-only preflight checks (AXIsProcessTrusted / CGPreflightScreenCaptureAccess).
"""

from __future__ import annotations

import os
import signal
import subprocess
import time

# Virtual key codes (HIToolbox Events.h) for the keys and in-app chords the guard allows.
KEYCODES = {
    "a": 0, "s": 1, "d": 2, "f": 3, "h": 4, "g": 5, "z": 6, "x": 7, "c": 8, "v": 9,
    "b": 11, "q": 12, "w": 13, "e": 14, "r": 15, "y": 16, "t": 17,
    "1": 18, "2": 19, "3": 20, "4": 21, "6": 22, "5": 23, "=": 24, "9": 25, "7": 26, "-": 27,
    "8": 28, "0": 29, "]": 30, "o": 31, "u": 32, "[": 33, "i": 34, "p": 35, "l": 37, "j": 38,
    "'": 39, "k": 40, ";": 41, "\\": 42, ",": 43, "/": 44, "n": 45, "m": 46, ".": 47,
    "tab": 48, "space": 49, "`": 50, "delete": 51, "backspace": 51, "esc": 53, "escape": 53,
    "enter": 36, "return": 36, "left": 123, "right": 124, "down": 125, "up": 126,
    "home": 115, "end": 119, "pageup": 116, "pagedown": 121, "forwarddelete": 117,
}
_MOD_FLAGS = {
    "cmd": 0x100000, "command": 0x100000, "meta": 0x100000, "super": 0x100000, "mod": 0x100000,
    "shift": 0x020000, "alt": 0x080000, "option": 0x080000, "opt": 0x080000,
    "ctrl": 0x040000, "control": 0x040000,
}
# Characters that need Shift on a US keyboard, mapped to the key they sit on.
_SHIFTED = {"+": "=", "*": "8", "(": "9", ")": "0", "%": "5", "_": "-", ":": ";", '"': "'",
            "<": ",", ">": ".", "?": "/", "~": "`", "{": "[", "}": "]", "|": "\\", "!": "1",
            "@": "2", "#": "3", "$": "4", "^": "6", "&": "7"}


def chord_key(keys: str) -> tuple[int, int] | None:
    """(keycode, Quartz flags) for a key or chord, or None if any part is unknown.
    Callers must check `guards.chord_allowed(keys, "mac")` first."""
    flags, keycode = 0, None
    for part in [p.strip().lower() for p in keys.split("+") if p.strip()]:
        if part in _MOD_FLAGS:
            flags |= _MOD_FLAGS[part]
        elif keycode is None and part in KEYCODES:
            keycode = KEYCODES[part]
        elif keycode is None and len(part) == 1:
            ch = part.lower() if part.lower() in KEYCODES else part
            if ch in _SHIFTED:
                keycode, flags = KEYCODES[_SHIFTED[ch]], flags | _MOD_FLAGS["shift"]
            elif ch in KEYCODES:
                keycode = KEYCODES[ch]
            else:
                return None
        else:
            return None
    return None if keycode is None else (keycode, flags)


class PyObjCBackend:
    """Thin wrapper around ApplicationServices / Quartz / AppKit. macOS only."""

    def __init__(self):
        import AppKit
        import ApplicationServices as AS
        import Quartz as Q
        self.AppKit, self.AS, self.Q = AppKit, AS, Q

    # ---------- permissions ----------
    def trusted(self) -> bool:
        try:
            return bool(self.AS.AXIsProcessTrusted())
        except Exception:
            return False

    def screen_capture_trusted(self) -> bool:
        try:
            return bool(self.Q.CGPreflightScreenCaptureAccess())
        except Exception:
            return False

    # ---------- processes ----------
    def running_pids(self, bundle_id: str) -> list[int]:
        try:
            apps = self.AppKit.NSRunningApplication.runningApplicationsWithBundleIdentifier_(bundle_id) or []
            return [int(a.processIdentifier()) for a in apps]
        except Exception:
            return []

    def launch(self, app_path: str, bundle_id: str, open_path: str | None = None) -> int | None:
        """Start a NEW instance (`open -na [file]`) and return its pid, or None if none appeared."""
        before = set(self.running_pids(bundle_id))
        argv = ["open", "-na", app_path] + ([str(open_path)] if open_path else [])
        subprocess.run(argv, check=False, capture_output=True, timeout=15)
        end = time.time() + 10
        while time.time() < end:
            new = [p for p in self.running_pids(bundle_id) if p not in before]
            if new:
                return max(new)
            time.sleep(0.2)
        return None

    def bundle_id(self, pid: int) -> str:
        try:
            app = self.AppKit.NSRunningApplication.runningApplicationWithProcessIdentifier_(pid)
            return str(app.bundleIdentifier() or "") if app is not None else ""
        except Exception:
            return ""

    def activate(self, pid: int) -> None:
        try:
            app = self.AppKit.NSRunningApplication.runningApplicationWithProcessIdentifier_(pid)
            if app is not None:
                app.activateWithOptions_(self.AppKit.NSApplicationActivateIgnoringOtherApps)
        except Exception:
            pass

    def terminate(self, pid: int) -> None:
        try:
            app = self.AppKit.NSRunningApplication.runningApplicationWithProcessIdentifier_(pid)
            if app is not None:
                app.terminate()
        except Exception:
            pass

    def pid_alive(self, pid: int) -> bool:
        try:
            os.kill(pid, 0)
            return True
        except OSError:
            return False

    def force_kill(self, pid: int) -> None:
        """Last resort in close(): SIGTERM, then SIGKILL, only for a pid this agent launched."""
        for sig in (signal.SIGTERM, signal.SIGKILL):
            try:
                os.kill(pid, sig)
            except OSError:
                return
            time.sleep(0.3)
            if not self.pid_alive(pid):
                return

    # ---------- accessibility elements ----------
    def app_element(self, pid: int):
        el = self.AS.AXUIElementCreateApplication(pid)
        try:
            self.AS.AXUIElementSetMessagingTimeout(el, 2.0)
        except Exception:
            pass
        return el

    def windows(self, pid: int) -> list:
        try:
            wins = self.attr(self.app_element(pid), "AXWindows")
            return list(wins) if wins is not None else []
        except Exception:
            return []

    def window_id(self, pid: int, ax_window) -> int | None:
        """The CGWindowID (a stable int) of an AX window, matched by its frame in the CG window
        list of the same process; None when it cannot be matched."""
        frame = self.frame(ax_window)
        if frame is None:
            return None
        x, y, w, h = frame
        best, best_d = None, 80.0
        for cg in self.cg_windows(pid):
            if cg["layer"] != 0 or cg["w"] <= 0 or cg["h"] <= 0:
                continue
            d = max(abs(cg["x"] - x), abs(cg["y"] - y), abs(cg["w"] - w), abs(cg["h"] - h))
            if d < best_d:
                best, best_d = cg["id"], d
        return best

    def same_element(self, a, b) -> bool:
        if a is b:
            return True
        try:
            from CoreFoundation import CFEqual
            return bool(CFEqual(a, b))
        except Exception:
            return False

    def attr(self, el, name: str):
        """Attribute value, or None when the attribute is absent or unreadable."""
        if el is None:
            return None
        try:
            err, value = self.AS.AXUIElementCopyAttributeValue(el, name, None)
        except Exception:
            return None
        return value if err == 0 else None

    def attrs(self, el) -> list[str]:
        try:
            err, names = self.AS.AXUIElementCopyAttributeNames(el, None)
            return [str(n) for n in names] if err == 0 and names is not None else []
        except Exception:
            return []

    def actions(self, el) -> list[str]:
        try:
            err, names = self.AS.AXUIElementCopyActionNames(el, None)
            return [str(n) for n in names] if err == 0 and names is not None else []
        except Exception:
            return []

    def perform(self, el, action: str) -> bool:
        try:
            return self.AS.AXUIElementPerformAction(el, action) == 0
        except Exception:
            return False

    def is_settable(self, el, name: str) -> bool:
        try:
            err, ok = self.AS.AXUIElementIsAttributeSettable(el, name, None)
            return err == 0 and bool(ok)
        except Exception:
            return False

    def set_value(self, el, value) -> bool:
        return self.set_attr(el, "AXValue", value)

    def set_attr(self, el, name: str, value) -> bool:
        try:
            return self.AS.AXUIElementSetAttributeValue(el, name, value) == 0
        except Exception:
            return False

    def window_pid(self, el) -> int | None:
        try:
            err, pid = self.AS.AXUIElementGetPid(el, None)
            return int(pid) if err == 0 else None
        except Exception:
            return None

    def frame(self, el) -> tuple[float, float, float, float] | None:
        """(x, y, width, height) of an element in screen coordinates, or None."""
        pos, size = self.attr(el, "AXPosition"), self.attr(el, "AXSize")
        if pos is None or size is None:
            return None
        try:
            ok1, pt = self.AS.AXValueGetValue(pos, self.AS.kAXValueCGPointType, None)
            ok2, sz = self.AS.AXValueGetValue(size, self.AS.kAXValueCGSizeType, None)
            if not (ok1 and ok2):
                return None
            return float(pt.x), float(pt.y), float(sz.width), float(sz.height)
        except Exception:
            return None

    # ---------- CG window list (no Accessibility needed; Screen Recording for names/capture) ----------
    def cg_windows(self, pid: int | None = None) -> list[dict]:
        try:
            infos = self.Q.CGWindowListCopyWindowInfo(self.Q.kCGWindowListOptionAll, self.Q.kCGNullWindowID) or []
        except Exception:
            return []
        out = []
        for w in infos:
            try:
                wpid = int(w.get("kCGWindowOwnerPID", -1))
                if pid is not None and wpid != pid:
                    continue
                b = w.get("kCGWindowBounds") or {}
                out.append({"id": int(w.get("kCGWindowNumber")), "pid": wpid,
                            "owner": str(w.get("kCGWindowOwnerName") or ""),
                            "name": str(w.get("kCGWindowName") or ""),
                            "layer": int(w.get("kCGWindowLayer", 0)),
                            "x": float(b.get("X", 0)), "y": float(b.get("Y", 0)),
                            "w": float(b.get("Width", 0)), "h": float(b.get("Height", 0))})
            except Exception:
                continue
        return out

    def capture_window(self, window_id: int) -> bytes | None:
        """PNG bytes of one window (CGWindowID), or None when it cannot be captured."""
        try:
            img = self.Q.CGWindowListCreateImage(
                self.Q.CGRectNull, self.Q.kCGWindowListOptionIncludingWindow, int(window_id),
                self.Q.kCGWindowImageBoundsIgnoreFraming)
            if img is None:
                return None
            rep = self.AppKit.NSBitmapImageRep.alloc().initWithCGImage_(img)
            data = rep.representationUsingType_properties_(self.AppKit.NSPNGFileType, None)
            return bytes(data) if data is not None else None
        except Exception:
            return None

    # ---------- events (posted to the owned process only) ----------
    def post_key(self, pid: int, keycode: int, flags: int = 0) -> None:
        for down in (True, False):
            ev = self.Q.CGEventCreateKeyboardEvent(None, int(keycode), down)
            if ev is None:
                return
            if flags:
                self.Q.CGEventSetFlags(ev, int(flags))
            self.Q.CGEventPostToPid(int(pid), ev)
            time.sleep(0.02)

    def post_text(self, pid: int, text: str) -> None:
        """Unicode text events to one process: the text is delivered literally, no key codes."""
        for i in range(0, len(text), 16):
            chunk = text[i:i + 16]
            for down in (True, False):
                ev = self.Q.CGEventCreateKeyboardEvent(None, 0, down)
                if ev is not None:
                    self.Q.CGEventKeyboardSetUnicodeString(ev, len(chunk), chunk)
                    self.Q.CGEventPostToPid(int(pid), ev)
            time.sleep(0.01)

    def post_click(self, pid: int, x: float, y: float) -> None:
        for kind in (self.Q.kCGEventLeftMouseDown, self.Q.kCGEventLeftMouseUp):
            ev = self.Q.CGEventCreateMouseEvent(None, kind, (float(x), float(y)), self.Q.kCGMouseButtonLeft)
            if ev is not None:
                self.Q.CGEventPostToPid(int(pid), ev)
            time.sleep(0.03)
