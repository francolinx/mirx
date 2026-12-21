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


# Every event Mirx posts carries this tag in kCGEventSourceUserData so takeover detection can
# ignore our own synthetic input (the tag is a marker only; it never encodes a key or a location).
MIRX_EVENT_TAG = 0x4D495258          # "MIRX"
SOURCE_USER_DATA_FIELD = 42          # kCGEventSourceUserData
DEFAULT_HOLD_MS = 60
DEFAULT_DRAG_STEPS = 12
DEFAULT_DRAG_STEP_MS = 12


def bring_to_front(backend, pid: int, *, budget_s: float = 4.0, step_s: float = 0.05,
                   retry_s: float = 0.4, clock=time.time, sleep=time.sleep) -> bool:
    """Ask `backend` to bring `pid` forward until its own front-app check agrees, or the budget
    runs out. The check is the strict one (`backend.front_pid() == pid`, exactly as before);
    activate is retried every retry_s so a LaunchServices request slow to land gets another go.
    Returns True when the app is in front, False when it is not within budget_s."""
    end = clock() + budget_s
    last_try = None
    while True:
        if backend.front_pid() == pid:
            return True
        now = clock()
        if last_try is None or now - last_try >= retry_s:
            backend.activate(pid)
            last_try = now
        if now >= end:
            return False
        sleep(step_s)


def front_refusal(*, owned: bool, pid: int, front_pid: int | None) -> str | None:
    """Why a hardware-level event must be refused, or None. Hardware events land wherever the
    front app is, so only an owned window whose app is the front app may receive them."""
    if not owned:
        return "window was not launched by this agent"
    if front_pid is None or int(front_pid) != int(pid):
        return "the owned app is not the front app"
    return None


def hardware_click_refusal(*, owned: bool, pid: int, front_pid: int | None, x: float, y: float,
                           frame: tuple[float, float, float, float] | None) -> str | None:
    """Why a hardware-level click must be refused, or None when it may be posted.
    A hardware click lands wherever the front app is, so it is allowed only on a window this
    agent owns, whose app is the front app, with the point inside that window's frame."""
    reason = front_refusal(owned=owned, pid=pid, front_pid=front_pid)
    if reason is not None:
        return reason
    if frame is None or frame[2] <= 0 or frame[3] <= 0:
        return "cannot read the owned window's frame"
    wx, wy, ww, wh = frame
    if not (wx <= float(x) <= wx + ww and wy <= float(y) <= wy + wh):
        return "the point is outside the owned window's frame"
    return None


def hardware_drag_refusal(*, owned: bool, pid: int, front_pid: int | None, x1: float, y1: float,
                          x2: float, y2: float,
                          frame: tuple[float, float, float, float] | None) -> str | None:
    """Why a hardware-level drag/swipe must be refused, or None. Both endpoints must be inside the
    owned window's frame, on an owned window whose app is the front app."""
    reason = hardware_click_refusal(owned=owned, pid=pid, front_pid=front_pid, x=x1, y=y1, frame=frame)
    if reason is not None:
        return reason
    return hardware_click_refusal(owned=owned, pid=pid, front_pid=front_pid, x=x2, y=y2, frame=frame)


def text_key(ch: str) -> tuple[int, int] | None:
    """(keycode, Quartz flags) for one character of an app name typed into Spotlight, or None.
    Only characters the phone open guard allows reach this (letters, digits, space, & . -)."""
    if ch == " ":
        return KEYCODES["space"], 0
    if len(ch) == 1 and ch.isalpha() and ch.isupper():
        k = KEYCODES.get(ch.lower())
        return (k, _MOD_FLAGS["shift"]) if k is not None else None
    if len(ch) == 1 and ch in _SHIFTED:          # e.g. "+": chord_key would split on "+"
        return KEYCODES[_SHIFTED[ch]], _MOD_FLAGS["shift"]
    return chord_key(ch)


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


class HumanTakeover(RuntimeError):
    """M-43: a person moved the pointer or used the keyboard; the agent must back off at once."""


class PyObjCBackend:
    """Thin wrapper around ApplicationServices / Quartz / AppKit. macOS only."""

    def __init__(self):
        import AppKit
        import ApplicationServices as AS
        import Quartz as Q
        self.AppKit, self.AS, self.Q = AppKit, AS, Q
        # M-43/M-44 hands-off guard: the repo's own MacTakeoverWatch (mac_takeover.py) watches for
        # a person's untagged mouse/keyboard event; it ignores Mirx's own tagged events.
        from .mac_takeover import MacTakeoverWatch
        self.takeover = MacTakeoverWatch().start()
        self._takeover_override = None       # tests: a stand-in with touched() / clear()
        self.human_quiet_s: float = 5.0

    # ---------- M-43/M-44 hands-off guard ----------
    def human_detected(self) -> bool:
        """True when the person touched the mouse or keyboard (MacTakeoverWatch.touched())."""
        w = self._takeover_override if self._takeover_override is not None else self.takeover
        try:
            return bool(w.touched())
        except Exception:
            return False

    def _note_agent_input(self, pointer: tuple[float, float] | None = None) -> None:
        return None                          # the watch ignores Mirx's own tagged events

    def guard_input(self) -> None:
        """M-43: raise HumanTakeover (send nothing) when the person has taken the mouse/keyboard."""
        if self.human_detected():
            raise HumanTakeover("human has the mouse/keyboard")

    def wait_for_human(self, quiet_s: float | None = None) -> None:
        """Stay passive until the person has been still for quiet_s seconds (default 5 s)."""
        w = self._takeover_override if self._takeover_override is not None else self.takeover
        quiet = self.human_quiet_s if quiet_s is None else float(quiet_s)
        last = time.time()
        while True:
            if self.human_detected():
                last = time.time()
                try:
                    w.clear()
                except Exception:
                    pass
            elif time.time() - last >= quiet:
                return
            time.sleep(0.2)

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
            time.sleep(0.02)
        return None

    def bundle_id(self, pid: int) -> str:
        try:
            app = self.AppKit.NSRunningApplication.runningApplicationWithProcessIdentifier_(pid)
            return str(app.bundleIdentifier() or "") if app is not None else ""
        except Exception:
            return ""

    def _pump_run_loop(self) -> None:
        """NSWorkspace.frontmostApplication() caches its answer inside a process until the run
        loop runs once (seen on macOS 27.3: a background Python read the front app from its
        start forever, even after another app came forward). A zero-interval spin is enough
        (about 0.1 ms) and makes the next read current."""
        try:
            import Foundation
            Foundation.NSRunLoop.currentRunLoop().runUntilDate_(
                Foundation.NSDate.dateWithTimeIntervalSinceNow_(0.0))
        except Exception:
            pass

    def front_pid(self) -> int | None:
        """The process id of the frontmost application (NSWorkspace), or None if unreadable."""
        self._pump_run_loop()
        try:
            app = self.AppKit.NSWorkspace.sharedWorkspace().frontmostApplication()
            return int(app.processIdentifier()) if app is not None else None
        except Exception:
            return None

    def activate(self, pid: int) -> None:
        """Bring the app with this pid to the front.

        NSRunningApplication.activateWithOptions_ is ignored when the caller is not the active
        app on current macOS (measured on macOS 27.3: a background Python calling it never
        brought iPhone Mirroring forward). NSWorkspace.openApplication goes through
        LaunchServices, which is honoured from a background process (measured: phone front in
        0.06 s); activateWithOptions_ stays as the fallback when the bundle URL is unreadable
        or the LaunchServices call raises."""
        try:
            app = self.AppKit.NSRunningApplication.runningApplicationWithProcessIdentifier_(pid)
            if app is None:
                return
            url = app.bundleURL()
            if url is not None:
                cfg = self.AppKit.NSWorkspaceOpenConfiguration.configuration()
                self.AppKit.NSWorkspace.sharedWorkspace().openApplicationAtURL_configuration_completionHandler_(
                    url, cfg, None)
                return
        except Exception:
            pass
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

    def capture_window_image(self, window_id: int):
        """Raw pixels of one window as a PIL RGBA image (no PNG encode), nominal resolution
        (1 pixel = 1 point). None on failure. Used by the game loop (M-24 Step 2)."""
        try:
            from PIL import Image
            Q = self.Q
            opts = Q.kCGWindowImageBoundsIgnoreFraming | getattr(Q, "kCGWindowImageNominalResolution", 1 << 4)
            img = Q.CGWindowListCreateImage(Q.CGRectNull, Q.kCGWindowListOptionIncludingWindow,
                                            int(window_id), opts)
            if img is None:
                return None
            w = int(Q.CGImageGetWidth(img))
            h = int(Q.CGImageGetHeight(img))
            bpr = int(Q.CGImageGetBytesPerRow(img))
            provider = Q.CGImageGetDataProvider(img)
            data = Q.CGDataProviderCopyData(provider) if provider is not None else None
            if data is None:
                return None
            raw = bytes(data)
            return Image.frombuffer("RGBA", (w, h), raw, "raw", "BGRA", bpr, 1)
        except Exception:  # noqa: BLE001
            return None

    # ---------- events (posted to the owned process only) ----------
    def _tag(self, ev) -> None:
        """Mark an event Mirx posts so takeover detection can ignore it."""
        if ev is None:
            return
        try:
            field = getattr(self.Q, "kCGEventSourceUserData", SOURCE_USER_DATA_FIELD)
            self.Q.CGEventSetIntegerValueField(ev, field, MIRX_EVENT_TAG)
        except Exception:
            pass

    def post_key(self, pid: int, keycode: int, flags: int = 0) -> None:
        for down in (True, False):
            ev = self.Q.CGEventCreateKeyboardEvent(None, int(keycode), down)
            if ev is None:
                return
            if flags:
                self.Q.CGEventSetFlags(ev, int(flags))
            self._tag(ev)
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
                    self._tag(ev)
                    self.Q.CGEventPostToPid(int(pid), ev)
            time.sleep(0.01)

    def post_click(self, pid: int, x: float, y: float) -> None:
        for kind in (self.Q.kCGEventLeftMouseDown, self.Q.kCGEventLeftMouseUp):
            ev = self.Q.CGEventCreateMouseEvent(None, kind, (float(x), float(y)), self.Q.kCGMouseButtonLeft)
            if ev is not None:
                self._tag(ev)
                self.Q.CGEventPostToPid(int(pid), ev)
            time.sleep(0.03)

    def hardware_click(self, pid: int, x: float, y: float, *, frame=None, owned: bool = True,
                       hold_ms: int = DEFAULT_HOLD_MS) -> None:
        """Part F1: a real hardware-level left click at global screen point (x, y).

        iPhone Mirroring ignores clicks posted to its process, so this posts at kCGHIDEventTap:
        activate the owned app, confirm it is the front app and the point is inside the owned
        window's frame (otherwise refuse), move, press, hold, build the release after the hold so
        its timestamp shows the hold, release. Every event carries MIRX_EVENT_TAG."""
        reason = hardware_click_refusal(owned=owned, pid=pid, front_pid=self.front_pid(), x=x, y=y, frame=frame)
        if reason == "the owned app is not the front app":
            bring_to_front(self, pid)
            reason = hardware_click_refusal(owned=owned, pid=pid, front_pid=self.front_pid(), x=x, y=y, frame=frame)
        if reason is not None:
            raise RuntimeError(f"refused: {reason}")
        Q = self.Q
        tap = Q.kCGHIDEventTap
        button = Q.kCGMouseButtonLeft

        def make(kind):
            ev = Q.CGEventCreateMouseEvent(None, kind, (float(x), float(y)), button)
            self._tag(ev)
            return ev

        self.guard_input()
        move = make(Q.kCGEventMouseMoved)
        if move is not None:
            Q.CGEventPost(tap, move)
        time.sleep(0.01)
        down = make(Q.kCGEventLeftMouseDown)
        if down is None:
            raise RuntimeError("refused: could not build the mouse-down event")
        Q.CGEventPost(tap, down)
        time.sleep(max(0.0, hold_ms / 1000.0))
        up = make(Q.kCGEventLeftMouseUp)        # built after the hold: its timestamp is now
        if up is not None:
            Q.CGEventPost(tap, up)
        self._note_agent_input((x, y))

    def hardware_drag(self, pid: int, x1: float, y1: float, x2: float, y2: float, *, frame=None,
                      owned: bool = True, hold_ms: int = DEFAULT_HOLD_MS,
                      steps: int = DEFAULT_DRAG_STEPS, step_ms: int = DEFAULT_DRAG_STEP_MS) -> None:
        """M-P1: a hardware-level drag/swipe from (x1, y1) to (x2, y2) at kCGHIDEventTap.

        Same refusal table as hardware_click, checked for BOTH endpoints: owned window, the owned
        app is the front app (activate and retry briefly like the click), both points inside the
        frame. Posts move, press, hold, dragged steps, a short hold at the end, release; every
        event carries MIRX_EVENT_TAG."""
        reason = hardware_drag_refusal(owned=owned, pid=pid, front_pid=self.front_pid(),
                                       x1=x1, y1=y1, x2=x2, y2=y2, frame=frame)
        if reason == "the owned app is not the front app":
            bring_to_front(self, pid)
            reason = hardware_drag_refusal(owned=owned, pid=pid, front_pid=self.front_pid(),
                                           x1=x1, y1=y1, x2=x2, y2=y2, frame=frame)
        if reason is not None:
            raise RuntimeError(f"refused: {reason}")
        Q = self.Q
        tap = Q.kCGHIDEventTap
        button = Q.kCGMouseButtonLeft

        def make(kind, x, y):
            ev = Q.CGEventCreateMouseEvent(None, kind, (float(x), float(y)), button)
            try:
                if kind != Q.kCGEventMouseMoved:
                    Q.CGEventSetIntegerValueField(ev, Q.kCGMouseEventClickState, 1)
            except Exception:  # noqa: BLE001 - click state is best effort
                pass
            self._tag(ev)
            return ev

        self.guard_input()
        move = make(Q.kCGEventMouseMoved, x1, y1)
        if move is not None:
            Q.CGEventPost(tap, move)
        time.sleep(0.01)
        down = make(Q.kCGEventLeftMouseDown, x1, y1)
        if down is None:
            raise RuntimeError("refused: could not build the mouse-down event")
        released = False
        try:
            Q.CGEventPost(tap, down)
            time.sleep(max(0.0, hold_ms / 1000.0))
            n = max(1, int(steps))
            for i in range(1, n + 1):
                ev = make(Q.kCGEventLeftMouseDragged, x1 + (x2 - x1) * i / n, y1 + (y2 - y1) * i / n)
                if ev is not None:
                    Q.CGEventPost(tap, ev)
                if step_ms:
                    time.sleep(step_ms / 1000.0)
            time.sleep(max(0.0, hold_ms / 1000.0))
            up = make(Q.kCGEventLeftMouseUp, x2, y2)        # built after the hold: its timestamp is now
            if up is not None:
                Q.CGEventPost(tap, up)
                released = True
        finally:
            if not released:                               # a held button swallows every later tap
                try:
                    up = make(Q.kCGEventLeftMouseUp, x2, y2)
                    if up is not None:
                        Q.CGEventPost(tap, up)
                except Exception:  # noqa: BLE001
                    pass
        self._note_agent_input((x2, y2))

    def release_mouse(self, pid: int, x: float, y: float, *, frame=None, owned: bool = True) -> None:
        """Post a plain left-mouse-up at (x, y) to release a button that a cut-short drag left held
        (M-13: a held button swallows every later tap). Same refusal table as the click."""
        reason = hardware_click_refusal(owned=owned, pid=pid, front_pid=self.front_pid(), x=x, y=y, frame=frame)
        if reason is not None:
            raise RuntimeError(f"refused: {reason}")
        Q = self.Q
        up = Q.CGEventCreateMouseEvent(None, Q.kCGEventLeftMouseUp, (float(x), float(y)), Q.kCGMouseButtonLeft)
        if up is not None:
            self._tag(up)
            Q.CGEventPost(Q.kCGHIDEventTap, up)

    def hardware_scroll(self, pid: int, x: float, y: float, dy: int, *, frame=None, owned: bool = True,
                        steps: int = 6, step_dy: int = 40, step_ms: int = 30) -> None:
        """A scroll-wheel scroll at global point (x, y) inside the owned window. iPhone Mirroring
        turns a trackpad or wheel scroll into a touch scroll; a mouse drag does not scroll lists on
        the phone. dy < 0 scrolls down (shows lower items), dy > 0 scrolls up. Same refusal table
        as the hardware click: owned window, the owned app is the front app, point inside the frame.
        Every event carries MIRX_EVENT_TAG."""
        reason = hardware_click_refusal(owned=owned, pid=pid, front_pid=self.front_pid(), x=x, y=y, frame=frame)
        if reason == "the owned app is not the front app":
            bring_to_front(self, pid)
            reason = hardware_click_refusal(owned=owned, pid=pid, front_pid=self.front_pid(), x=x, y=y, frame=frame)
        if reason is not None:
            raise RuntimeError(f"refused: {reason}")
        Q = self.Q
        tap = Q.kCGHIDEventTap
        self.guard_input()
        move = Q.CGEventCreateMouseEvent(None, Q.kCGEventMouseMoved, (float(x), float(y)), Q.kCGMouseButtonLeft)
        if move is not None:
            self._tag(move)
            Q.CGEventPost(tap, move)
        time.sleep(0.03)
        n = max(1, int(steps))
        direction = -1 if dy < 0 else 1
        for _ in range(n):
            ev = Q.CGEventCreateScrollWheelEvent(None, Q.kCGScrollEventUnitPixel, 1,
                                                 direction * int(step_dy))
            if ev is None:
                continue
            Q.CGEventSetLocation(ev, (float(x), float(y)))
            self._tag(ev)
            Q.CGEventPost(tap, ev)
            time.sleep(max(0.0, step_ms / 1000.0))
        self._note_agent_input((x, y))

    def hardware_key(self, pid: int, keycode: int, flags: int = 0, *, owned: bool = True,
                     hold_ms: int = 30) -> None:
        """Part F2: a hardware-level key press (down, short hold, up) at kCGHIDEventTap, only when
        the owned app is the front app. Used by the phone lane (iPhone Mirroring ignores events
        posted to its process). Every event carries MIRX_EVENT_TAG."""
        reason = front_refusal(owned=owned, pid=pid, front_pid=self.front_pid())
        if reason == "the owned app is not the front app":
            bring_to_front(self, pid)
            reason = front_refusal(owned=owned, pid=pid, front_pid=self.front_pid())
        if reason is not None:
            raise RuntimeError(f"refused: {reason}")
        Q = self.Q
        tap = Q.kCGHIDEventTap
        self.guard_input()
        for down in (True, False):
            ev = Q.CGEventCreateKeyboardEvent(None, int(keycode), down)
            if ev is None:
                continue
            # Key-down carries the modifiers; key-up clears them (a key-up with modifiers set can
            # leave the session's modifier state stuck, breaking later typing).
            Q.CGEventSetFlags(ev, int(flags) if down else 0)
            self._tag(ev)
            Q.CGEventPost(tap, ev)
            if down:
                time.sleep(max(0.0, hold_ms / 1000.0))
            else:
                time.sleep(0.01)
        self._note_agent_input()
