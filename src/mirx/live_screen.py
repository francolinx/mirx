"""Part I1: live screens in the cockpit.

The runner sends JPEG frames of its own machine while a cockpit is watching that machine: longest
side 720 pixels, at most 4 a second, only when the picture changed. Frames live only in the
dispatcher's memory; nothing is stored. When the front window belongs to a forbidden app a blank
frame with a label is sent instead of the screen.
"""

from __future__ import annotations

import threading
import time
from io import BytesIO

MAX_SIDE = 720
MIN_INTERVAL = 0.25        # at most 4 frames a second
BLANK_LABEL = "hidden: forbidden app in front"


def encode_jpeg(picture, max_side: int = MAX_SIDE, quality: int = 70) -> bytes:
    """PNG bytes or a PIL image -> JPEG bytes with the longest side at most `max_side`."""
    from PIL import Image
    img = Image.open(BytesIO(picture)) if isinstance(picture, (bytes, bytearray)) else picture
    img = img.convert("RGB")
    w, h = img.size
    scale = min(1.0, float(max_side) / max(w, h, 1))
    if scale < 1.0:
        img = img.resize((max(1, int(w * scale)), max(1, int(h * scale))))
    buf = BytesIO()
    img.save(buf, format="JPEG", quality=quality)
    return buf.getvalue()


def blank_jpeg(width: int = 320, height: int = 180) -> bytes:
    """A plain dark frame that replaces the screen when a forbidden app is in front."""
    from PIL import Image
    buf = BytesIO()
    Image.new("RGB", (width, height), (15, 23, 42)).save(buf, format="JPEG", quality=70)
    return buf.getvalue()


def is_forbidden(front_app: str, forbidden: list[str] | None) -> str | None:
    """The forbidden app's policy name when `front_app` (an exe name or an app name) matches one."""
    f = (front_app or "").strip().lower()
    if f.endswith(".exe"):
        f = f[:-4]
    if not f:
        return None
    for app in forbidden or []:
        a = str(app).strip().lower()
        if a and (f == a or f.replace(" ", "") == a.replace(" ", "")):
            return str(app)
    return None


def front_app_windows() -> str:
    """Executable name of the foreground window's process on Windows, '' otherwise."""
    import sys
    if sys.platform != "win32":
        return ""
    try:
        import ctypes
        from ctypes import wintypes
        hwnd = ctypes.windll.user32.GetForegroundWindow()
        if not hwnd:
            return ""
        pid = wintypes.DWORD()
        ctypes.windll.user32.GetWindowThreadProcessId(wintypes.HWND(hwnd), ctypes.byref(pid))
        from .agents.windows import _exe_name
        return _exe_name(int(pid.value))
    except Exception:  # noqa: BLE001 - unknown front app: nothing is hidden
        return ""


def front_app_mac() -> str:
    """Name of the frontmost application on macOS, '' when unknown."""
    try:
        from .agents.mac_ax import front_app_name
        return front_app_name()
    except Exception:  # noqa: BLE001 - no PyObjC or unreadable: unknown
        return ""


def _linux_process_name(pid: int) -> str:
    """Executable basename (or comm) of a Linux process, '' when unreadable."""
    import os
    from pathlib import Path
    try:
        exe = os.path.basename(os.readlink(f"/proc/{int(pid)}/exe"))
    except OSError:
        exe = ""
    if exe:
        return exe
    try:
        return Path(f"/proc/{int(pid)}/comm").read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        return ""


def front_app_linux() -> str:
    """Name of the active X11 window's process on Linux, '' when unknown."""
    try:
        from .agents.linux_dota import active_window_pid
        pid = active_window_pid()
        if not pid or int(pid) <= 0:
            return ""
        return _linux_process_name(int(pid))
    except Exception:  # noqa: BLE001 - no X11 or no xprop: unknown
        return ""


def front_app() -> str:
    """Name of the frontmost app on this platform ('' only when it cannot be read)."""
    import sys
    if sys.platform == "win32":
        return front_app_windows()
    if sys.platform == "darwin":
        return front_app_mac()
    if sys.platform.startswith("linux"):
        return front_app_linux()
    return ""


class LiveScreenSender:
    """Sends changed frames while `watching()` is true. `capture()` returns PNG bytes or None,
    `post(jpeg_bytes, label)` sends one frame, `front_app()` names the front app ('' if unknown)."""

    def __init__(self, capture, post, watching, front_app=None, forbidden=None,
                 interval: float = MIN_INTERVAL, max_side: int = MAX_SIDE):
        from .agents.frames import ChangeGate
        self.capture, self.post, self.watching = capture, post, watching
        self.front_app = front_app or (lambda: "")
        self.forbidden = list(forbidden or [])
        self.interval, self.max_side = interval, max_side
        self.gate = ChangeGate()
        self.sent = 0            # real frames sent
        self.blanks = 0          # blank frames sent instead of a forbidden app
        self.last_size: tuple[int, int] | None = None        # size of the JPEG sent (longest side <= 720)
        self.last_full_size: tuple[int, int] | None = None   # size of the captured picture before scaling
        self._state: str | None = None
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def step(self) -> str:
        """One cycle: "idle" (not watched), "blank" (forbidden app in front), "sent", "same", "none"."""
        if not self.watching():
            if self._state is not None:
                self.gate.reset()             # a new viewer gets a fresh frame even if the screen is unchanged
                self._state = None
            return "idle"
        app = self.front_app()
        # when a forbidden list is set, an unreadable front app is treated as forbidden (fail closed)
        bad = is_forbidden(app, self.forbidden) if (app or "").strip(". ") else ("unknown" if self.forbidden else "")
        if bad:
            if self._state != "blank":
                self.post(blank_jpeg(), BLANK_LABEL)
                self.blanks += 1
                self._state = "blank"
                self.gate.reset()             # the next real frame is always sent
            return "blank"
        png = self.capture()
        if not png:
            return "none"
        if self._state == "blank" or self.gate.changed(png):
            from PIL import Image
            img = Image.open(BytesIO(png))
            w, h = img.size
            scale = min(1.0, float(self.max_side) / max(w, h, 1))
            self.last_full_size = (w, h)
            self.last_size = (max(1, int(w * scale)), max(1, int(h * scale)))
            self.post(encode_jpeg(img, self.max_side), "")
            self.sent += 1
            self._state = "real"
            return "sent"
        return "same"

    def _run(self) -> None:
        while not self._stop.is_set():
            t0 = time.monotonic()
            try:
                self.step()
            except Exception:  # noqa: BLE001 - a live screen never breaks the runner
                pass
            self._stop.wait(max(0.0, self.interval - (time.monotonic() - t0)))

    def start(self) -> "LiveScreenSender":
        if self._thread is None:
            self._thread = threading.Thread(target=self._run, daemon=True)
            self._thread.start()
        return self

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=1.0)


def grid_to_pixel(gx: int, gy: int, size: tuple[int, int]) -> tuple[int, int]:
    """A tap on the live picture (0..1000 grid) -> pixel coordinates in the captured picture."""
    w, h = size
    gx, gy = max(0, min(1000, int(gx))), max(0, min(1000, int(gy)))
    return int(round(gx / 1000.0 * (w - 1))), int(round(gy / 1000.0 * (h - 1)))


def screen_png() -> bytes | None:
    """The primary screen as PNG (mss), or None when it cannot be captured."""
    try:
        import mss
        import mss.tools
        with mss.mss() as sct:
            shot = sct.grab(sct.monitors[1])
            return mss.tools.to_png(shot.rgb, shot.size)
    except Exception:  # noqa: BLE001 - no capture: no frame
        return None


def browser_capture(agent):
    """Screenshot of the browser agent's own page over its own raw CDP websocket (canvas-cropped when
    the page is one canvas), safe to call from the frame thread while a task runs."""
    state: dict = {"ws": None, "id": 0}

    def cap() -> bytes | None:
        import base64
        import json as _json
        import urllib.request
        try:
            if state["ws"] is None:
                targets = _json.loads(urllib.request.urlopen(
                    f"http://127.0.0.1:{agent._cdp_port}/json/list", timeout=3).read())
                pages = [t for t in targets if t.get("type") == "page" and t.get("webSocketDebuggerUrl")]
                if not pages:
                    return None
                target = next((t for t in pages if str(t.get("url", "")).startswith(agent.base_url)), pages[0])
                from websockets.sync.client import connect
                state["ws"] = connect(target["webSocketDebuggerUrl"], max_size=50_000_000, legacy=True)
            state["id"] += 1
            want = state["id"]
            state["ws"].send(_json.dumps({"id": want, "method": "Page.captureScreenshot",
                                          "params": {"format": "png"}}))
            png = None
            while True:
                msg = _json.loads(state["ws"].recv(timeout=10))
                if msg.get("id") == want:
                    png = base64.b64decode(msg["result"]["data"])
                    break
            box = getattr(agent, "_canvas_box", None)
            if box and png:
                from PIL import Image
                img = Image.open(BytesIO(png)).crop((box[0], box[1], box[0] + box[2], box[1] + box[3]))
                out = BytesIO()
                img.save(out, format="PNG")
                png = out.getvalue()
            return png
        except Exception:  # noqa: BLE001 - drop the socket and try again on the next tick
            try:
                if state["ws"] is not None:
                    state["ws"].close()
            except Exception:  # noqa: BLE001
                pass
            state["ws"] = None
            return None

    return cap


def capture_for_agent(agent) -> object | None:
    """A capture callable (PNG bytes or None) for the runner's agent, safe to call from another thread."""
    cls = type(agent).__name__
    if cls == "MockDesktop":
        return None
    if cls == "BrowserAgent":
        if getattr(agent, "_cdp_port", None):
            return browser_capture(agent)         # own CDP websocket: never shares the task's live stream
        return None
    if cls == "MacAgent":
        cap = getattr(agent, "screen_capture_png", None)
        if callable(cap):
            def mac_cap():
                try:
                    png = cap()
                except Exception:  # noqa: BLE001
                    png = None
                return png if png else screen_png()      # owned window only; the whole display if it cannot
            return mac_cap
        return screen_png
    if cls == "WindowsAgent":
        def cap():
            # only a window this agent launched: never the whole desktop (other people's windows)
            try:
                from .agents.windows_capture import window_rect
                owned = list(getattr(agent, "owned", {}) or {})
                for hwnd in owned:
                    if not agent.is_allowed(hwnd):
                        continue
                    rect = window_rect(hwnd)
                    if rect:
                        import mss
                        import mss.tools
                        with mss.mss() as sct:
                            shot = sct.grab({"left": rect[0], "top": rect[1], "width": rect[2], "height": rect[3]})
                            return mss.tools.to_png(shot.rgb, shot.size)
            except Exception:  # noqa: BLE001 - no capture: no frame
                pass
            return None
        return cap
    return None            # unknown agent class: no live capture (never fall back to the whole screen)
