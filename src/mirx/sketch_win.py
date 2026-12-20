"""The Paint side of sketch mode on Windows.

Finds the canvas, the Pencil and Fill tools and the colour swatches of a Paint window THIS agent
launched (accessibility tree, read once), reads each swatch's real colour from the agent's own
capture, and carries out strokes and pours with real mouse input. Nothing here acts on a window the
agent did not launch; the person taking the mouse pauses the picture; stop ends it.
"""

from __future__ import annotations

import ctypes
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
        self.before_capture = None             # optional hook: hide the overlay's notes for the capture
        self.click_lead, self.click_hold = 0.015, 0.025
        self.points = 0
        self._mark_pos = None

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

    def _click(self, sx: int, sy: int, settle: float = 0.03) -> None:
        self._focus()
        self.agent._abs_move(int(sx), int(sy))
        time.sleep(self.click_lead)
        _user32.mouse_event(0x0002, 0, 0, 0, 0)
        time.sleep(self.click_hold)
        _user32.mouse_event(0x0004, 0, 0, 0, 0)
        time.sleep(settle)
        self._mark()

    # ----- the driver interface -----

    def tool(self, name: str) -> None:
        pt = self.tools.get(name)
        if pt is None:
            raise RuntimeError(f"refused: Paint has no {name!r} tool here")
        self._click(pt[0], pt[1], settle=0.06)

    def colour(self, name: str) -> None:
        pt = self.swatches.get(name)
        if pt is None:
            raise RuntimeError(f"refused: no Paint toolbar colour named {name!r}")
        self._click(pt[0], pt[1], settle=0.06)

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

    def pour(self, x: int, y: int) -> None:
        self._click(*self._screen(x, y), settle=0.03)

    def capture(self):
        from PIL import Image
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

    def wait_still(self, quiet: float = 1.5, limit: float = 120.0):
        """Blocks until the mouse has not moved for `quiet` seconds (or stop is asked)."""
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
    if takeover is not None:
        takeover.clear()                       # opening Paint is not the person taking over
    return driver, found


def _window_pid(hwnd: int) -> int:
    pid = wintypes.DWORD(0)
    _user32.GetWindowThreadProcessId(wintypes.HWND(int(hwnd)), ctypes.byref(pid))
    return int(pid.value)


def close_paint(agent, hwnd: int | None, patience: float = 2.5) -> str:
    """Close the Paint window this agent launched, without saving, and make sure it is gone.
    `agent.close()` answers Paint's save prompt; when the window is still there afterwards the prompt
    is looked for inside the window (newer Paint shows it in-app), and as a last step the process this
    agent started is ended. Returns how it went: "closed", "closed after prompt" or "ended"."""
    pid = _window_pid(hwnd) if (hwnd and _user32 is not None and _user32.IsWindow(wintypes.HWND(int(hwnd)))) else 0
    mine = bool(hwnd) and hwnd in agent.owned and agent.owned.get(hwnd) == "paint"
    try:
        agent.close()
    except Exception:  # noqa: BLE001 - checked below
        pass
    if not mine or _user32 is None:
        return "closed"

    def gone(wait: float) -> bool:
        end = time.time() + wait
        while time.time() < end:
            if not _user32.IsWindow(wintypes.HWND(int(hwnd))):
                return True
            time.sleep(0.1)
        return not _user32.IsWindow(wintypes.HWND(int(hwnd)))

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
        k32 = ctypes.windll.kernel32
        k32.OpenProcess.restype = wintypes.HANDLE
        handle = k32.OpenProcess(0x0001, False, pid)           # PROCESS_TERMINATE
        if handle:
            k32.TerminateProcess(wintypes.HANDLE(handle), 0)
            k32.CloseHandle(wintypes.HANDLE(handle))
    return "ended"
