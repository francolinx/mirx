"""D4: picture capture of ONE owned Windows window with `mss` (MIT License, mss 10.2.0; recorded in
docs/THIRD_PARTY.md). `mss` grabs a rectangle of the screen, so the window's own screen rectangle is
read first and the window is brought to the front if needed. Only a window this agent launched is
ever captured: capture() returns None for any other window id or a window whose process is gone.
Frames stay in memory; nothing is stored."""

from __future__ import annotations

import ctypes
import sys
import time
from ctypes import wintypes

if sys.platform == "win32":
    _user32 = ctypes.windll.user32
    _dwmapi = ctypes.windll.dwmapi
else:  # pragma: no cover - importable off Windows for tests
    _user32 = _dwmapi = None

_DWMWA_EXTENDED_FRAME_BOUNDS = 9


def window_rect(hwnd: int) -> tuple[int, int, int, int] | None:
    """Screen rectangle (left, top, width, height) of a window; prefers the DWM visible frame."""
    if _user32 is None:
        return None
    rect = wintypes.RECT()
    try:
        hr = _dwmapi.DwmGetWindowAttribute(wintypes.HWND(int(hwnd)), wintypes.DWORD(_DWMWA_EXTENDED_FRAME_BOUNDS),
                                           ctypes.byref(rect), ctypes.sizeof(rect))
        if hr != 0:
            raise OSError("dwm")
    except Exception:  # noqa: BLE001 - fall back to the plain window rectangle
        rect = wintypes.RECT()
        if not _user32.GetWindowRect(wintypes.HWND(int(hwnd)), ctypes.byref(rect)):
            return None
    w, h = rect.right - rect.left, rect.bottom - rect.top
    if w < 8 or h < 8:
        return None
    return int(rect.left), int(rect.top), int(w), int(h)


def grab_window_png(hwnd: int) -> bytes | None:
    """PNG of a window's screen rectangle with mss, without touching focus (for frames and canvas looks)."""
    rect = window_rect(hwnd)
    if rect is None:
        return None
    try:
        import mss
        import mss.tools
        with mss.mss() as sct:
            shot = sct.grab({"left": rect[0], "top": rect[1], "width": rect[2], "height": rect[3]})
            return mss.tools.to_png(shot.rgb, shot.size)
    except Exception:  # noqa: BLE001 - no capture: None
        return None


class WindowCapture:
    """frames.CaptureProvider for one owned Windows window. `agent` is a WindowsAgent."""

    def __init__(self, agent, hwnd: int):
        self.agent, self.hwnd = agent, int(hwnd)
        self.calls = 0
        self.refused = 0

    def capture(self) -> bytes | None:
        if not self.agent.is_allowed(self.hwnd):
            self.refused += 1
            return None
        rect = window_rect(self.hwnd)
        if rect is None:
            return None
        try:
            # only our own window is ever brought forward, and only for the capture
            if _user32 is not None and _user32.GetForegroundWindow() != self.hwnd:
                _user32.SetForegroundWindow(wintypes.HWND(self.hwnd))
                time.sleep(0.06)
            import mss
            import mss.tools
            with mss.mss() as sct:
                shot = sct.grab({"left": rect[0], "top": rect[1], "width": rect[2], "height": rect[3]})
                png = mss.tools.to_png(shot.rgb, shot.size)
        except Exception:  # noqa: BLE001 - no capture: the caller treats it as no picture
            return None
        self.calls += 1
        return png
