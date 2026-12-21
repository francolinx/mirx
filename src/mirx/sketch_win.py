"""The Paint side of sketch mode on Windows.

Finds the canvas, the Pencil and Fill tools and the colour swatches of a Paint window THIS agent
launched (accessibility tree, read once), reads each swatch's real colour from the agent's own
capture, and carries out strokes and pours with real mouse input. Nothing here acts on a window the
agent did not launch; the person taking the mouse pauses the picture; stop ends it.
"""

from __future__ import annotations

import ctypes
import os
import re
import sys
import time
from ctypes import wintypes
from io import BytesIO

if sys.platform == "win32":
    _user32 = ctypes.windll.user32
else:  # pragma: no cover - importable off Windows for the tests
    _user32 = None

_SKIP_SWATCH = re.compile(r"custom|edit|add|more|none|colou?r\s*\d", re.I)
_TOOL_TYPES = ("Button", "RadioButton", "ToggleButton", "SplitButton", "MenuItem", "CheckBox")


def scan_paint(agent, hwnd: int) -> dict:
    """One pass over the Paint window's accessibility tree: canvas rectangle, Pencil, Fill and Brushes
    buttons, and the colour swatches by name. `seen` lists tool-like names for the run log."""
    canvas, pencil, fill, brush, swatches, seen = None, None, None, None, {}, []
    for c in agent._wrapper(hwnd).descendants():
        try:
            ct = c.element_info.control_type
            name = (c.window_text() or "").strip()
            low = name.lower()
            if ct == "Group":
                aid = c.automation_id() or ""
                if aid == "image" or "canvas" in low:
                    r = c.rectangle()
                    if r.right - r.left > 50 and r.bottom - r.top > 50:
                        canvas = (int(r.left), int(r.top), int(r.right - r.left), int(r.bottom - r.top))
            elif ct == "ListItem" and name and len(name) <= 24 and not _SKIP_SWATCH.search(name):
                r = c.rectangle()
                if r.right - r.left >= 8 and r.bottom - r.top >= 8:
                    swatches[name] = ((r.left + r.right) // 2, (r.top + r.bottom) // 2, int(r.left), int(r.top))
            elif ct in _TOOL_TYPES and name:
                r = c.rectangle()
                pt = ((r.left + r.right) // 2, (r.top + r.bottom) // 2)
                if len(seen) < 80:
                    seen.append(f"{ct}:{name}")
                if low.startswith("pencil") and pencil is None:
                    pencil = pt
                elif low in ("fill", "fill with color", "fill with colour") and fill is None:
                    fill = pt
                elif low == "brushes" and brush is None:
                    brush = pt
        except Exception:  # noqa: BLE001 - skip an unreadable control
            continue
    return {"canvas": canvas, "pencil": pencil, "fill": fill, "brush": brush, "swatches": swatches, "seen": seen}


def _swatch_colours(agent, hwnd: int, swatches: dict) -> dict:
    """The real colour of each swatch, read from the agent's own capture of its Paint window. A list
    item only counts as a colour when its middle is one flat colour that differs from the toolbar
    around it (the corner of its rectangle): Paint's shape gallery is made of list items too."""
    from PIL import Image
    from .agents.windows_capture import grab_window_png, window_rect
    rect, png = window_rect(hwnd), grab_window_png(hwnd)
    if not rect or not png:
        return {}
    img = Image.open(BytesIO(png)).convert("RGB")
    far = lambda p, q: max(abs(u - v) for u, v in zip(p, q))     # noqa: E731
    out = {}
    for name, (sx, sy, left, top) in swatches.items():
        x, y = sx - rect[0], sy - rect[1]
        cx, cy = left + 1 - rect[0], top + 1 - rect[1]
        if not (3 <= x < img.width - 3 and 3 <= y < img.height - 3 and 0 <= cx < img.width and 0 <= cy < img.height):
            continue
        a, b, c = img.getpixel((x, y)), img.getpixel((x - 3, y)), img.getpixel((x, y + 3))
        if far(a, b) <= 6 and far(a, c) <= 6 and far(a, img.getpixel((cx, cy))) > 8:
            out[name] = tuple(int(v) for v in a)
    return out


def window_picture(hwnd: int):
    """(picture, (left, top)) of a window rendered by the window itself (PrintWindow), so nothing lying
    on top of it (the overlay strip, a note, another window) is in the picture. None when it cannot."""
    from PIL import Image
    u, g = ctypes.windll.user32, ctypes.windll.gdi32
    for fn, res in ((u.GetWindowDC, ctypes.c_void_p), (g.CreateCompatibleDC, ctypes.c_void_p),
                    (g.CreateCompatibleBitmap, ctypes.c_void_p), (g.SelectObject, ctypes.c_void_p)):
        fn.restype = res
    u.GetWindowDC.argtypes = [wintypes.HWND]
    u.ReleaseDC.argtypes = [wintypes.HWND, ctypes.c_void_p]
    u.PrintWindow.argtypes = [wintypes.HWND, ctypes.c_void_p, wintypes.UINT]
    g.CreateCompatibleDC.argtypes = [ctypes.c_void_p]
    g.CreateCompatibleBitmap.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int]
    g.SelectObject.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    g.DeleteObject.argtypes = [ctypes.c_void_p]
    g.DeleteDC.argtypes = [ctypes.c_void_p]

    class _Bih(ctypes.Structure):
        _fields_ = [("biSize", wintypes.DWORD), ("biWidth", wintypes.LONG), ("biHeight", wintypes.LONG),
                    ("biPlanes", wintypes.WORD), ("biBitCount", wintypes.WORD), ("biCompression", wintypes.DWORD),
                    ("biSizeImage", wintypes.DWORD), ("biXPelsPerMeter", wintypes.LONG),
                    ("biYPelsPerMeter", wintypes.LONG), ("biClrUsed", wintypes.DWORD), ("biClrImportant", wintypes.DWORD)]

    g.GetDIBits.argtypes = [ctypes.c_void_p, ctypes.c_void_p, wintypes.UINT, wintypes.UINT, ctypes.c_void_p,
                            ctypes.POINTER(_Bih), wintypes.UINT]
    rect = wintypes.RECT()
    if not u.GetWindowRect(wintypes.HWND(int(hwnd)), ctypes.byref(rect)):
        return None
    w, h = rect.right - rect.left, rect.bottom - rect.top
    if w < 8 or h < 8:
        return None
    wdc = u.GetWindowDC(wintypes.HWND(int(hwnd)))
    if not wdc:
        return None
    mdc = g.CreateCompatibleDC(wdc)
    bmp = g.CreateCompatibleBitmap(wdc, w, h)
    old = g.SelectObject(mdc, bmp)
    try:
        ok = u.PrintWindow(wintypes.HWND(int(hwnd)), mdc, 2)          # 2: render the full content
        bih = _Bih(ctypes.sizeof(_Bih), w, -h, 1, 32, 0, 0, 0, 0, 0, 0)
        buf = ctypes.create_string_buffer(w * h * 4)
        rows = g.GetDIBits(mdc, bmp, 0, h, buf, ctypes.byref(bih), 0)
    finally:
        g.SelectObject(mdc, old)
        g.DeleteObject(bmp)
        g.DeleteDC(mdc)
        u.ReleaseDC(wintypes.HWND(int(hwnd)), wdc)
    if not ok or rows != h:
        return None
    return Image.frombuffer("RGB", (w, h), buf.raw, "raw", "BGRX", 0, 1), (int(rect.left), int(rect.top))


class WindowsPaint:
    """The driver `sketch.Sketcher` talks to. Coordinates are canvas pixels."""

    def __init__(self, agent, hwnd: int, canvas: tuple[int, int, int, int], size: tuple[int, int],
                 tools: dict, swatches: dict, colours: dict, stop=None, point_delay: float = 0.002,
                 takeover=None):
        self.agent, self.hwnd, self.canvas = agent, int(hwnd), canvas
        self.size = (int(size[0]), int(size[1]))
        self.tools, self.swatches, self.colours = tools, swatches, colours
        self.stop = stop                       # a threading.Event set by the overlay's stop button
        self.takeover = takeover               # guards.TakeoverWatch: a real key or mouse event pauses the picture
        self.point_delay = float(point_delay)
        self.before_capture = None             # optional hook: hide the overlay's notes for a screen capture
        self.on_covered = None                 # optional hook(sx, sy): something of ours is over that point
        self.own_capture = False               # True once the window's own rendering was checked at start
        self.covered = 0                       # clicks and strokes not made because something covered the point
        self.click_lead, self.click_hold = 0.015, 0.025
        self.points = 0
        self._mark_pos = None
        _user32.WindowFromPoint.argtypes = [wintypes.POINT]
        _user32.WindowFromPoint.restype = wintypes.HWND
        _user32.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
        _user32.GetAncestor.restype = wintypes.HWND

    # ----- helpers -----

    def _screen(self, x: float, y: float) -> tuple[int, int]:
        left, top, cw, ch = self.canvas
        w, h = self.size
        sx = left + (int(round(x)) if cw == w else int(round(x * cw / w)))
        sy = top + (int(round(y)) if ch == h else int(round(y * ch / h)))
        if not (left + 2 <= sx < left + cw - 2 and top + 2 <= sy < top + ch - 2):
            raise RuntimeError(f"refused: ({x},{y}) maps outside the Paint canvas")
        return sx, sy

    def _owned(self) -> None:
        a = self.agent
        if self.hwnd not in a.owned or a.owned.get(self.hwnd) != "paint" or not a.is_allowed(self.hwnd):
            raise RuntimeError("refused: drawing is only allowed in a Paint window this agent launched")

    def _focus(self) -> None:
        self._owned()
        if int(_user32.GetForegroundWindow()) != self.hwnd:
            self.agent._wrapper(self.hwnd).set_focus()
            time.sleep(0.12)

    def _cursor(self) -> tuple[int, int]:
        pt = wintypes.POINT()
        _user32.GetCursorPos(ctypes.byref(pt))
        return int(pt.x), int(pt.y)

    def _mark(self) -> None:
        self._mark_pos = self._cursor()

    def _is_ours(self, sx: int, sy: int) -> bool:
        """True when the window under this screen point is the Paint window this agent launched."""
        top = _user32.WindowFromPoint(wintypes.POINT(int(sx), int(sy)))
        root = _user32.GetAncestor(top, 2) if top else None
        return int(root or top or 0) == self.hwnd

    def _clear_at(self, sx: int, sy: int) -> bool:
        """Never click through something else: when another window covers the point, ask the overlay to
        move aside once; if it is still covered the click is not made."""
        if self._is_ours(sx, sy):
            return True
        if self.on_covered is not None:
            try:
                self.on_covered(int(sx), int(sy))
            except Exception:  # noqa: BLE001
                pass
            time.sleep(0.15)
            if self._is_ours(sx, sy):
                return True
        self.covered += 1
        return False

    def _click(self, sx: int, sy: int, settle: float = 0.03) -> bool:
        self._focus()
        if not self._clear_at(sx, sy):
            return False
        self.agent._abs_move(int(sx), int(sy))
        time.sleep(self.click_lead)
        _user32.mouse_event(0x0002, 0, 0, 0, 0)
        time.sleep(self.click_hold)
        _user32.mouse_event(0x0004, 0, 0, 0, 0)
        time.sleep(settle)
        self._mark()
        return True

    # ----- the driver interface -----

    def tool(self, name: str) -> None:
        pt = self.tools.get(name)
        if pt is None:
            raise RuntimeError(f"refused: Paint has no {name!r} tool here")
        if not self._click(pt[0], pt[1], settle=0.06):
            raise RuntimeError(f"another window covers Paint's {name} tool")

    def colour(self, name: str) -> None:
        pt = self.swatches.get(name)
        if pt is None:
            raise RuntimeError(f"refused: no Paint toolbar colour named {name!r}")
        if not self._click(pt[0], pt[1], settle=0.06):
            raise RuntimeError("another window covers Paint's colours")

    def stroke(self, pts, slow: bool = False) -> None:
        if not pts:
            return
        self._focus()
        scr = [self._screen(x, y) for x, y in pts]
        delay = self.point_delay * (3.0 if slow else 1.0)
        if slow:                                   # short steps so no corner is skipped
            dense = [scr[0]]
            for (x1, y1), (x2, y2) in zip(scr, scr[1:]):
                n = max(1, max(abs(x2 - x1), abs(y2 - y1)) // 6)
                dense += [(x1 + (x2 - x1) * i // n, y1 + (y2 - y1) * i // n) for i in range(1, n + 1)]
            scr = dense
        if not self._clear_at(*scr[0]):
            return False                               # the stroke would start on another window
        move = self.agent._abs_move
        move(*scr[0])
        time.sleep(0.012)
        _user32.mouse_event(0x0002, 0, 0, 0, 0)        # left button down
        try:
            time.sleep(0.005)
            for p in scr[1:]:
                move(*p)
                time.sleep(delay)
        finally:
            time.sleep(0.008)
            _user32.mouse_event(0x0004, 0, 0, 0, 0)    # left button up
        self.points += len(scr)
        time.sleep(0.005)
        self._mark()
        return True

    def pour(self, x: int, y: int) -> bool:
        return self._click(*self._screen(x, y), settle=0.03)

    def _own_picture(self):
        """The canvas as the Paint window renders it itself: overlays and other windows cannot be in it."""
        got = window_picture(self.hwnd)
        if got is None:
            return None
        img, (wx, wy) = got
        left, top, cw, ch = self.canvas
        box = (left - wx, top - wy, left - wx + cw, top - wy + ch)
        if box[0] < 0 or box[1] < 0 or box[2] > img.width or box[3] > img.height:
            return None
        return img.crop(box)

    def capture(self):
        from PIL import Image
        if self.own_capture:
            img = self._own_picture()
            if img is not None:
                return img
        if self.before_capture is not None:
            try:
                self.before_capture()
            except Exception:  # noqa: BLE001
                pass
        png = self.agent.capture_canvas_png()
        if not png:
            return None
        return Image.open(BytesIO(png)).convert("RGB")

    def interrupted(self):
        if self.stop is not None and self.stop.is_set():
            return "stop"
        if self.takeover is not None and self.takeover.touched():
            return "user"
        if self._mark_pos is not None:
            x, y = self._cursor()
            if abs(x - self._mark_pos[0]) > 6 or abs(y - self._mark_pos[1]) > 6:
                return "user"
        return None

    def wait_still(self, quiet: float = 5.0, limit: float = 6 * 3600.0):
        """Blocks until the person has left the mouse and keyboard alone for `quiet` seconds (or stop is
        asked). The person has the machine for as long as they want it: there is no short time-out
        after which the agent takes it back (docs/HUMAN_TAKEOVER.md)."""
        end = time.time() + limit
        last, since = self._cursor(), time.time()
        while time.time() < end:
            if self.stop is not None and self.stop.is_set():
                return "stop"
            time.sleep(0.2)
            now = self._cursor()
            touched = self.takeover is not None and self.takeover.touched()
            if touched:
                self.takeover.clear()
            if now != last or touched:
                last, since = now, time.time()
            elif time.time() - since >= quiet:
                break
        if self.takeover is not None:
            self.takeover.clear()
        self._focus()
        self._mark()
        return None


def open_paint(agent, canvas_file, size: tuple[int, int], stop=None, point_delay: float = 0.002,
               takeover=None) -> tuple:
    """Launches Paint on a blank canvas file inside runs/, maximises it and returns (driver, info).
    Raises RuntimeError when the canvas, the Pencil, the Fill tool or the colours cannot be found."""
    hwnd = agent.launch("Paint", str(canvas_file))
    _user32.ShowWindow(wintypes.HWND(int(hwnd)), 3)        # maximise: the whole canvas must be on screen
    time.sleep(0.5)
    agent._wrapper(hwnd).set_focus()
    time.sleep(0.8)
    found = scan_paint(agent, hwnd)
    if found["canvas"] is None:
        time.sleep(1.0)
        found = scan_paint(agent, hwnd)
    if found["canvas"] is None:
        raise RuntimeError("the Paint canvas was not found")
    if found["pencil"] is None or found["fill"] is None:
        raise RuntimeError(f"Paint tools not found (pencil={found['pencil']}, fill={found['fill']}); "
                           f"saw: {', '.join(found['seen'][:40])}")
    colours = _swatch_colours(agent, hwnd, found["swatches"])
    if len(colours) < 4:
        raise RuntimeError(f"only {len(colours)} toolbar colours could be read")
    agent.draw_canvas, agent._draw_hwnd = found["canvas"], hwnd
    swatches = {n: found["swatches"][n][:2] for n in colours}
    driver = WindowsPaint(agent, hwnd, found["canvas"], size,
                          {"pencil": found["pencil"], "fill": found["fill"]}, swatches, colours,
                          stop=stop, point_delay=point_delay, takeover=takeover)
    # the blank canvas, as the window renders it itself, must come back white: then captures use the
    # window's own rendering, and nothing on top of Paint can get into a check
    try:
        probe = driver._own_picture()
        if probe is not None and probe.size == (found["canvas"][2], found["canvas"][3]):
            lo = probe.convert("L").resize((50, 30)).getextrema()[0]
            driver.own_capture = lo >= 232
    except Exception:  # noqa: BLE001 - fall back to the screen capture
        driver.own_capture = False
    if takeover is not None:
        takeover.clear()                       # opening Paint is not the person taking over
    return driver, found


def _window_pid(hwnd: int) -> int:
    pid = wintypes.DWORD(0)
    _user32.GetWindowThreadProcessId(wintypes.HWND(int(hwnd)), ctypes.byref(pid))
    return int(pid.value)


def _only_window_of(pid: int, hwnd: int) -> bool:
    """True when the process shows no other titled window of its own than `hwnd`, so ending it loses nothing else."""
    u = ctypes.WinDLL("user32")                 # its own prototypes: the shared ones are left as they are
    u.IsWindowVisible.argtypes = [wintypes.HWND]
    u.GetWindowTextLengthW.argtypes = [wintypes.HWND]
    u.GetWindow.argtypes = [wintypes.HWND, ctypes.c_uint]
    u.GetWindow.restype = wintypes.HWND
    u.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    others: list[int] = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def each(h, _l):
        if h and int(h) != int(hwnd) and u.IsWindowVisible(h) and u.GetWindowTextLengthW(h) > 0 and not u.GetWindow(h, 4):
            owner = wintypes.DWORD(0)
            u.GetWindowThreadProcessId(h, ctypes.byref(owner))
            if int(owner.value) == int(pid):
                others.append(int(h))
        return True

    u.EnumWindows(each, 0)
    return not others


def _end_process(pid: int) -> None:
    k32 = ctypes.windll.kernel32
    k32.OpenProcess.restype = wintypes.HANDLE
    handle = k32.OpenProcess(0x0001, False, pid)               # PROCESS_TERMINATE
    if handle:
        k32.TerminateProcess(wintypes.HANDLE(handle), 0)
        k32.CloseHandle(wintypes.HANDLE(handle))


def close_paint(agent, hwnd: int | None, patience: float = 2.5) -> str:
    """Close the Paint window this agent launched, without saving, and make sure it is gone.
    `agent.close()` answers Paint's save prompt; when the window is still there afterwards the prompt
    is looked for inside the window (newer Paint shows it in-app), and as a last step the process this
    agent started is ended. Returns how it went: "closed", "closed after prompt" or "ended".

    With MIRX_PAINT_QUICK_CLOSE=1 (the `--quick-close` option of the drawing scripts) the process this
    agent started is ended at once, so Paint's "Do you want to save your work?" never comes on screen;
    only when that process shows no other window of its own."""
    pid = _window_pid(hwnd) if (hwnd and _user32 is not None and _user32.IsWindow(wintypes.HWND(int(hwnd)))) else 0
    mine = bool(hwnd) and hwnd in agent.owned and agent.owned.get(hwnd) == "paint"

    def gone(wait: float) -> bool:
        end = time.time() + wait
        while time.time() < end:
            if not _user32.IsWindow(wintypes.HWND(int(hwnd))):
                return True
            time.sleep(0.1)
        return not _user32.IsWindow(wintypes.HWND(int(hwnd)))

    quick = os.environ.get("MIRX_PAINT_QUICK_CLOSE", "0") == "1"
    if quick and mine and pid and _user32 is not None:
        try:
            alone = _only_window_of(pid, int(hwnd))
        except Exception:  # noqa: BLE001 - then the usual close
            alone = False
        if alone:
            _end_process(pid)
            if gone(1.5):
                try:
                    agent.close()                  # anything else this agent opened
                except Exception:  # noqa: BLE001
                    pass
                return "ended"
    try:
        agent.close()
    except Exception:  # noqa: BLE001 - checked below
        pass
    if not mine or _user32 is None:
        return "closed"

    if gone(patience):
        return "closed"
    try:                                   # the save prompt inside the window: never save
        from pywinauto import Desktop
        win = Desktop(backend="uia").window(handle=int(hwnd))
        for title in ("Don't save", "Don\u2019t save", "No"):
            btn = win.child_window(title=title, control_type="Button")
            if btn.exists(timeout=0.3):
                btn.invoke()
                break
    except Exception:  # noqa: BLE001
        pass
    if gone(1.5):
        return "closed after prompt"
    if pid and _window_pid(hwnd) == pid:   # still the window of the process this agent started
        _end_process(pid)
    return "ended"
