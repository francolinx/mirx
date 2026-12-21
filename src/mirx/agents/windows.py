"""Windows desktop agent: UI Automation on windows it launched itself.

Allow-list: the agent only acts on windows it launched (tracked by window handle) from Notepad,
Calculator or Paint, and only after the window is identified by the executable behind it. Any other
window is refused, even if it is visible. File dialogs may only confirm a path inside runs/.
"""

from __future__ import annotations

import ctypes
import os
import re
import sys
import pathlib
import subprocess
import time
from ctypes import wintypes
from pathlib import Path

from ..commands import Command

ALLOWED_APPS = {
    "notepad": ("notepad.exe", "Notepad"),
    "calculator": ("calc.exe", "Calculator"),
    "paint": ("mspaint.exe", "Paint"),
}
# The executable that must own the window (Calculator is a UWP app: its frame belongs to the shared
# ApplicationFrameHost, so it is identified by the CalculatorApp.exe core window hosted inside it).
APP_EXE = {"notepad": "notepad.exe", "calculator": "calculatorapp.exe", "paint": "mspaint.exe"}
# Real-app mode (--real, a person at the keyboard, typed confirmation): a small allow-list of everyday
# real apps on top of the sandbox three. An already-open window of one of these is adopted (and left
# open when the agent resets or closes: closing it could lose the person's unsaved work).
REAL_APPS = {"word": ("winword.exe", "Word"), "excel": ("excel.exe", "Excel"), "outlook": ("outlook.exe", "Outlook")}
RUNS_DIR = pathlib.Path(__file__).resolve().parents[3] / "runs"
_FILE_FIELD_IDS = ("1001", "1148")


from . import guards as _guards
from .guards import literal_keys  # noqa: E402  (shared guards; old names kept for tests and callers)

# Allow-list labels for the empty-screen text, derived from the allow-lists above (no hardcoded prose).
ALLOWED_APPS_TEXT = ", ".join(label for _, label in ALLOWED_APPS.values())


def allowed_apps_text(apps) -> str:
    """Human-readable names of an allow-list of app keys (unknown keys are shown as given)."""
    keys = set(apps or ())
    names = [label for key, (_, label) in ALLOWED_APPS.items() if key in keys]
    names += [label for key, (_, label) in REAL_APPS.items() if key in keys and key not in ALLOWED_APPS]
    names += sorted(k for k in keys if k not in ALLOWED_APPS and k not in REAL_APPS)
    return ", ".join(names)

# Pure navigation in a file dialog: never confirms. Kept consistent with chord_allowed.
_DIALOG_NAV_KEYS = {"esc", "escape", "tab", "shift+tab", "up", "down", "left", "right", "home", "end"}
SAFE_DIALOG_KEYS = {k for k in _DIALOG_NAV_KEYS if _guards.chord_allowed(k, "windows")}


def save_path_allowed(text: str, root: pathlib.Path = RUNS_DIR) -> bool:
    """A file dialog may confirm only an absolute path that resolves inside root (runs/)."""
    return _guards.save_path_allowed(text, root)
ROLE = {
    "Button": "Button", "SplitButton": "Button", "Edit": "Textbox", "Document": "Textbox", "Text": "Text",
    "MenuItem": "MenuItem", "CheckBox": "CheckBox", "RadioButton": "RadioButton",
    "ComboBox": "ComboBox", "TabItem": "TabItem", "ListItem": "ListItem", "Hyperlink": "Link",
    "Spinner": "Spinner", "Slider": "Slider", "DataItem": "DataItem", "TreeItem": "TreeItem",
}

_user32 = ctypes.windll.user32 if sys.platform == "win32" else None   # importable on every system (tests skip)
_GW_OWNER = 4
_WM_CLOSE = 0x0010


def _enum_visible() -> list[dict]:
    out = []

    @ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)
    def cb(h, _l):
        if _user32.IsWindowVisible(h):
            pid = wintypes.DWORD()
            _user32.GetWindowThreadProcessId(h, ctypes.byref(pid))
            title = ctypes.create_unicode_buffer(256)
            _user32.GetWindowTextW(h, title, 256)
            cls = ctypes.create_unicode_buffer(128)
            _user32.GetClassNameW(h, cls, 128)
            out.append({"hwnd": int(h), "pid": pid.value, "title": title.value, "class": cls.value,
                        "owner": int(_user32.GetWindow(h, _GW_OWNER) or 0)})
        return True

    _user32.EnumWindows(cb, 0)
    return out


def name_ok(c) -> bool:
    return (c.window_text() or "").strip() in ("Save", "Cancel", "Open", "Don't save", "Yes", "No", "OK")


def hwnd_owner(hwnd: int) -> int:
    return int(_user32.GetWindow(hwnd, _GW_OWNER) or 0)


def _exe_name(pid: int) -> str:
    """Executable file name of a process (lower case), '' if it cannot be read."""
    k32 = ctypes.windll.kernel32
    h = k32.OpenProcess(0x1000, False, pid)          # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return ""
    try:
        buf = ctypes.create_unicode_buffer(520)
        size = wintypes.DWORD(520)
        if not k32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
            return ""
        return os.path.basename(buf.value).lower()
    finally:
        k32.CloseHandle(h)


def _child_pids(hwnd: int) -> set[int]:
    pids: set[int] = set()

    @ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)
    def cb(h, _l):
        pid = wintypes.DWORD()
        _user32.GetWindowThreadProcessId(h, ctypes.byref(pid))
        pids.add(pid.value)
        return True

    _user32.EnumChildWindows(hwnd, cb, 0)
    return pids


def identify(w: dict, app: str, exe_of=_exe_name, child_pids=_child_pids) -> bool:
    """True only if window w really is the allowed app: its own process, or (Calculator) the
    process of the core window it hosts, is that app's executable. The shared frame host alone
    is never enough."""
    want = APP_EXE.get(app) or (REAL_APPS.get(app) or (None,))[0]
    if not want:
        return False
    if exe_of(w["pid"]) == want:
        return True
    if app == "calculator" and w["title"].strip() == "Calculator":
        return any(exe_of(p) == want for p in child_pids(w["hwnd"]) if p != w["pid"])
    return False


class WindowsAgent:
    name = "windows"

    def __init__(self, allowed_apps: tuple[str, ...] | None = None, real: bool = False,
                 router=None, observe: str = "text", live: bool | None = None):
        if observe not in ("text", "image"):
            raise ValueError("observe must be 'text' or 'image'")
        self.real = real
        self.observe_mode = observe            # "image": picture mode / live stream
        self.picture_mode = "one_call"         # picture.PicturePlanner reads the picture
        self.router = router
        self.live_enabled = (os.environ.get("MIRX_LIVE", "1") != "0") if live is None else live
        self._live = None
        self.last_live: dict | None = None
        self._last_png: bytes | None = None
        self._last_size: tuple[int, int] = (0, 0)
        self._picture_rect: tuple[int, int, int, int] = (0, 0, 0, 0)
        if allowed_apps is None:
            allowed_apps = tuple(ALLOWED_APPS) + (tuple(REAL_APPS) if real else ())
        self.allowed_apps = set(allowed_apps)
        self.owned: dict[int, str] = {}          # hwnd -> app name, windows we launched or adopted
        self.adopted: set[int] = set()           # real-mode windows that were already open (never closed by us)
        self.allowed_pids: set[int] = set()
        self._procs: list[subprocess.Popen] = []
        self._refs: dict[str, tuple[int, object, str]] = {}
        self._active: int | None = None
        self.draw_canvas: tuple[int, int, int, int] | None = None   # (left, top, w, h) of the Paint canvas
        self._draw_hwnd: int | None = None
        self._draw_swatches: dict[str, tuple[int, int]] = {}        # colour name -> screen point

    # ---------- launch and ownership ----------

    def _adopt_open(self, key: str, exe: str) -> int | None:
        """Real mode: adopt an already-open window of a real app (same executable behind the window)."""
        for w in _enum_visible():
            if w["hwnd"] in self.owned or not (w.get("title") or "").strip():
                continue
            if w["class"] in ("SysShadow", "tooltips_class32", "Progman", "Shell_TrayWnd"):
                continue
            if identify(w, key):
                self.owned[w["hwnd"]] = key
                self.adopted.add(w["hwnd"])
                self.allowed_pids.add(w["pid"])
                self._active = w["hwnd"]
                return w["hwnd"]
        return None

    def adopt_front(self, hwnd: int, name: str, pid: int = 0) -> str:
        """Real desktop in voice mode: take the window that is in front as the one to work in, whatever
        program it belongs to. Only the caller knows that the person at this computer turned real desktop
        on (the typed word, real_gate.py); nothing here checks it, so nothing else may call this. The
        window is "adopted": read and acted on like one of the agent's own, and never closed by it."""
        key = " ".join(str(name or "window").split()).lower() or "window"
        self.allowed_apps.add(key)
        self.owned[int(hwnd)] = key
        self.adopted.add(int(hwnd))
        if pid:
            self.allowed_pids.add(int(pid))
        self._active = int(hwnd)
        return key

    def release_adopted(self) -> None:
        """Give back every window taken with adopt_front (real desktop was turned off, or the task is over)."""
        for hwnd in list(self.adopted):
            self.owned.pop(hwnd, None)
        self.adopted.clear()
        self._refs.clear()
        self._active = None
        self.allowed_apps = {a for a in self.allowed_apps if a in ALLOWED_APPS or (self.real and a in REAL_APPS)}

    def open_target(self, app: str, path: str | None = None) -> tuple[str, str | None]:
        """Resolve `open "<App>" [path]`: the app must be allow-listed and a path must be an absolute
        path inside runs/ (the same guard as file dialogs)."""
        key = app.strip().lower()
        table = ALLOWED_APPS if key in ALLOWED_APPS else (REAL_APPS if self.real else {})
        if key not in self.allowed_apps or key not in table:
            raise RuntimeError(f"refused: app not on the allow-list: {app!r}")
        if path and not save_path_allowed(path):
            raise RuntimeError(f"refused: can only open a file inside runs/: {path!r}")
        return table[key][0], path

    def launch(self, app: str, path: str | None = None) -> int:
        key = app.strip().lower()
        table = ALLOWED_APPS if key in ALLOWED_APPS else (REAL_APPS if self.real else {})
        self.open_target(app, path)             # allow-list + runs/-only path guard
        exe, token = table[key]
        if self.real and key in REAL_APPS and not path:
            existing = self._adopt_open(key, exe)
            if existing is not None:
                time.sleep(0.3)
                return existing
        if key in REAL_APPS:
            before = {w["hwnd"] for w in _enum_visible()}
            try:
                proc = subprocess.Popen([exe] + ([path] if path else []))
            except OSError as exc:
                raise RuntimeError(f"{token} is not installed or did not start ({type(exc).__name__})") from exc
            self._procs.append(proc)
            end = time.time() + 25
            while time.time() < end:
                for w in _enum_visible():
                    if w["hwnd"] not in before and identify(w, key) and (w.get("title") or "").strip():
                        time.sleep(1.2)
                        if any(x["hwnd"] == w["hwnd"] for x in _enum_visible()):
                            self.owned[w["hwnd"]] = key
                            self.allowed_pids.add(w["pid"])
                            self._active = w["hwnd"]
                            return w["hwnd"]
                time.sleep(0.3)
            raise RuntimeError(f"launched {exe} but no {token} window appeared")
        before = {w["hwnd"] for w in _enum_visible()}
        try:
            proc = subprocess.Popen([exe] + ([path] if path else []))
        except OSError as exc:
            raise RuntimeError(f"{token} is not installed or did not start ({type(exc).__name__})") from exc
        self._procs.append(proc)
        end = time.time() + 15
        found: list[dict] = []
        while time.time() < end:
            for w in _enum_visible():
                if (w["hwnd"] not in before and token.lower() in w["title"].lower()
                        and w["class"] not in ("SysShadow", "tooltips_class32")):
                    if all(f["hwnd"] != w["hwnd"] for f in found):
                        found.append(w)
            if found:
                time.sleep(1.2)          # let splash/launcher windows settle
                alive = [w for w in _enum_visible()
                         if any(f["hwnd"] == w["hwnd"] for f in found) and identify(w, key)]
                if alive:
                    for w in alive:
                        self.owned[w["hwnd"]] = key
                        if _exe_name(w["pid"]) == APP_EXE[key]:
                            self.allowed_pids.add(w["pid"])     # never the shared frame host
                    self._active = alive[-1]["hwnd"]
                    time.sleep(0.4)
                    return self._active
                found = []
            time.sleep(0.25)
        raise RuntimeError(f"launched {exe} but no {token} window appeared")

    def _owned_dialogs(self) -> list[dict]:
        wins = _enum_visible()
        out = []
        for w in wins:
            if w["class"] != "#32770":
                continue
            owner, hops = w["owner"], 0
            while owner and hops < 5:
                if owner in self.owned:
                    out.append(w)
                    break
                owner = next((x["owner"] for x in wins if x["hwnd"] == owner), 0)
                hops += 1
        return out

    def is_allowed(self, hwnd: int) -> bool:
        """A window may be acted on only if this agent launched it (or it is its own dialog)."""
        if hwnd in self.owned:
            app = self.owned[hwnd]
            return app in self.allowed_apps
        return any(d["hwnd"] == hwnd for d in self._owned_dialogs())

    def _active_hwnd(self) -> int:
        dialogs = self._owned_dialogs()
        if dialogs:
            return dialogs[0]["hwnd"]        # EnumWindows is in z-order: the top-most dialog is active
        alive = [h for h in self.owned if any(w["hwnd"] == h for w in _enum_visible())]
        if not alive:
            raise RuntimeError("no window launched by this agent is open; use: open \"Notepad\"")
        return self._active if self._active in alive else alive[-1]

    def _wrapper(self, hwnd: int):
        if not self.is_allowed(hwnd):
            raise RuntimeError(f"refused: window {hwnd} was not launched by this agent")
        from pywinauto import Desktop
        return Desktop(backend="uia").window(handle=hwnd)

    # ---------- observe / act ----------

    # ---------- picture mode and live mode (observe="image") ----------

    def _capture_picture(self) -> bytes | None:
        try:
            hwnd = self._active_hwnd()
        except RuntimeError:
            return None
        from .windows_capture import WindowCapture, window_rect
        png = WindowCapture(self, hwnd).capture()
        if png:
            self._picture_rect = window_rect(hwnd) or (0, 0, 0, 0)
        return png

    def _observe_picture(self) -> dict:
        """A picture of the owned window (no model call): the picture planner makes one call per step."""
        png = self._capture_picture()
        if not png:
            return {"app": "Screen", "picture": True, "elements": {}, "text": "", "size": [0, 0], "png": None}
        from io import BytesIO
        from PIL import Image
        w, h = Image.open(BytesIO(png)).size
        self._last_png, self._last_size = png, (w, h)
        try:
            hwnd = self._active_hwnd()
            title = next((x["title"] for x in _enum_visible() if x["hwnd"] == hwnd), "") or "Screen"
        except RuntimeError:
            title = "Screen"
        return {"app": title[:40], "picture": True, "elements": {}, "text": "", "size": [w, h], "png": png}

    def start_live(self, task_id: str | None = None):
        """Live mode for desktop apps: stream changed frames of the owned window to Nexus while a task runs."""
        if not self.live_enabled or self.router is None:
            return None
        if self._live is not None and self._live.running:
            return self._live
        from .frames import LiveStream
        self._live = LiveStream(self.router, self._capture_picture, task_id=task_id).start()
        return self._live

    def stop_live(self) -> None:
        live = self._live
        if live is not None:
            live.stop()
            self.last_live = {"frames_captured": live.frames_captured, "frames_sent": live.frames_sent,
                              "tokens": live.tokens, "cost_usd": round(live.cost_usd, 8), "errors": live.errors}
            self._live = None

    _PAIR = __import__("re").compile(r"^\s*(-?\d+)\s*,\s*(-?\d+)\s*$")

    def _picture_point(self, token: str) -> tuple[int, int]:
        """A picture-space point "x,y" as screen coordinates, refused outside the picture."""
        m = self._PAIR.match(token or "")
        if not m:
            raise RuntimeError(f"{token!r} is not a coordinate pair x,y")
        x, y = int(m.group(1)), int(m.group(2))
        w, h = self._last_size
        if not w or not h:
            raise RuntimeError("no picture of the window yet")
        if not (0 <= x < w and 0 <= y < h):
            raise RuntimeError(f"coordinates ({x},{y}) are outside the picture; pick a control from the current picture")
        left, top = self._picture_rect[0], self._picture_rect[1]
        return left + x, top + y

    _PHYSICAL_SCREEN: tuple[int, int] | None = None

    @classmethod
    def _physical_screen(cls) -> tuple[int, int]:
        """Physical screen size (this process is DPI-unaware: GetSystemMetrics is scaled, UIA and mouse_event are not)."""
        if cls._PHYSICAL_SCREEN is None:
            size = None
            try:
                from ctypes import wintypes

                class _DM(ctypes.Structure):
                    _fields_ = [("dmDeviceName", wintypes.WCHAR * 32), ("dmSpecVersion", wintypes.WORD),
                                ("dmDriverVersion", wintypes.WORD), ("dmSize", wintypes.WORD),
                                ("dmDriverExtra", wintypes.WORD), ("dmFields", wintypes.DWORD),
                                ("dmPositionX", wintypes.LONG), ("dmPositionY", wintypes.LONG),
                                ("dmDisplayOrientation", wintypes.DWORD), ("dmDisplayFixedOutput", wintypes.DWORD),
                                ("dmColor", wintypes.SHORT), ("dmDuplex", wintypes.SHORT),
                                ("dmYResolution", wintypes.SHORT), ("dmTTOption", wintypes.SHORT),
                                ("dmCollate", wintypes.SHORT), ("dmFormName", wintypes.WCHAR * 32),
                                ("dmLogPixels", wintypes.WORD), ("dmBitsPerPel", wintypes.DWORD),
                                ("dmPelsWidth", wintypes.DWORD), ("dmPelsHeight", wintypes.DWORD),
                                ("dmDisplayFlags", wintypes.DWORD), ("dmDisplayFrequency", wintypes.DWORD),
                                ("dmICMMethod", wintypes.DWORD), ("dmICMIntent", wintypes.DWORD),
                                ("dmMediaType", wintypes.DWORD), ("dmDitherType", wintypes.DWORD),
                                ("dmReserved1", wintypes.DWORD), ("dmReserved2", wintypes.DWORD),
                                ("dmPanningWidth", wintypes.DWORD), ("dmPanningHeight", wintypes.DWORD)]
                dm = _DM()
                dm.dmSize = ctypes.sizeof(_DM)
                if _user32.EnumDisplaySettingsW(None, -1, ctypes.byref(dm)) and dm.dmPelsWidth and dm.dmPelsHeight:
                    size = (int(dm.dmPelsWidth), int(dm.dmPelsHeight))
            except Exception:  # noqa: BLE001 - fall back to GetSystemMetrics
                size = None
            if size is None:
                size = (int(_user32.GetSystemMetrics(0)), int(_user32.GetSystemMetrics(1)))
            cls._PHYSICAL_SCREEN = size
        return cls._PHYSICAL_SCREEN

    def _abs_move(self, x: int, y: int) -> None:
        """Move the cursor with an absolute mouse input event (physical screen pixels)."""
        sw, sh = self._physical_screen()
        _user32.mouse_event(0x0001 | 0x8000, int(x * 65535 / max(1, sw - 1)), int(y * 65535 / max(1, sh - 1)), 0, 0)

    def _click_at(self, x: int, y: int) -> None:
        """A quick left click at screen coordinates (pywinauto's mouse helpers take ~150 ms per call)."""
        if _user32 is not None:
            self._abs_move(int(x), int(y))
            time.sleep(0.03)
            _user32.mouse_event(0x0002, 0, 0, 0, 0)       # LEFTDOWN
            time.sleep(0.05)
            _user32.mouse_event(0x0004, 0, 0, 0, 0)       # LEFTUP
            return
        from pywinauto import mouse
        mouse.click(button="left", coords=(int(x), int(y)))

    def _mouse_drag(self, x1: int, y1: int, x2: int, y2: int, steps: int = 10, pause: float = 0.012) -> None:
        if _user32 is not None:
            # direct input: SetCursorPos + mouse_event (fast enough for strokes a second)
            _user32.SetCursorPos(int(x1), int(y1))
            _user32.mouse_event(0x0002, 0, 0, 0, 0)       # LEFTDOWN
            try:
                for i in range(1, steps + 1):
                    _user32.SetCursorPos(int(x1 + (x2 - x1) * i / steps), int(y1 + (y2 - y1) * i / steps))
                    if pause:
                        time.sleep(pause)
            finally:
                _user32.SetCursorPos(int(x2), int(y2))
                _user32.mouse_event(0x0004, 0, 0, 0, 0)   # LEFTUP
            return
        from pywinauto import mouse
        mouse.press(button="left", coords=(x1, y1))
        try:
            for i in range(1, steps + 1):
                mouse.move(coords=(int(x1 + (x2 - x1) * i / steps), int(y1 + (y2 - y1) * i / steps)))
                time.sleep(pause)
        finally:
            mouse.release(button="left", coords=(x2, y2))

    # ---------- drawing in a Paint window this agent launched ----------

    def adopt_story_window(self, marker: str | Path) -> int | None:
        """Adopt the Paint window that scripts/story_window.ps1 opened for Mirx (recorded by pid in
        runs/story/window.json, executable mspaint.exe, title showing the blank canvas file's name).
        Only that window can be adopted; anything else stays foreign."""
        import json
        try:
            data = json.loads(Path(marker).read_text(encoding="utf-8"))
            pid, canvas = int(data["pid"]), Path(str(data["canvas"]))
        except Exception:  # noqa: BLE001 - no marker: nothing to adopt
            return None
        stem = canvas.stem
        for w in _enum_visible():
            if w["pid"] == pid and (w["title"] or "").lower().startswith(stem.lower()) and _exe_name(pid) == "mspaint.exe":
                self.owned[w["hwnd"]] = "paint"
                self.adopted.add(w["hwnd"])          # left open when a task ends
                self.allowed_pids.add(pid)
                self._active = w["hwnd"]
                return w["hwnd"]
        return None

    def draw_setup(self) -> dict | None:
        """The Paint canvas rectangle (found from the accessibility tree) and the toolbar colour names,
        or None unless the FRONT window is a Paint window this agent launched."""
        if _user32 is None:
            return None
        try:
            fg = int(_user32.GetForegroundWindow())
        except Exception:  # noqa: BLE001
            return None
        if fg not in self.owned or self.owned.get(fg) != "paint":
            return None
        canvas, colours, swatches, brush, fill_pt, size_pt = None, [], {}, None, None, None
        try:
            for c in self._wrapper(fg).descendants():
                try:
                    ct = c.element_info.control_type
                    aid = c.automation_id() or ""
                    name = (c.window_text() or "").strip()
                    if ct == "Group" and (aid == "image" or "canvas" in name.lower()):
                        r = c.rectangle()
                        if r.right - r.left > 50 and r.bottom - r.top > 50:
                            canvas = (int(r.left), int(r.top), int(r.right - r.left), int(r.bottom - r.top))
                    elif ct == "ListItem" and name and len(name) <= 24:
                        colours.append(name)
                        r = c.rectangle()
                        swatches[name.lower()] = ((r.left + r.right) // 2, (r.top + r.bottom) // 2)
                    elif name.lower() == "brushes" and ct in ("Button", "RadioButton", "SplitButton"):
                        r = c.rectangle()
                        brush = ((r.left + r.right) // 2, (r.top + r.bottom) // 2)
                    elif name.lower() == "fill" and ct == "Button":
                        r = c.rectangle()
                        fill_pt = ((r.left + r.right) // 2, (r.top + r.bottom) // 2)
                    elif ct == "Slider" and name.lower() == "size":
                        r = c.rectangle()
                        size_pt = ((r.left + r.right) // 2, (r.top + r.bottom) // 2)
                except Exception:  # noqa: BLE001 - skip an unreadable control
                    continue
        except Exception:  # noqa: BLE001
            return None
        if canvas is None:
            return None
        self._draw_swatches = swatches           # colour name -> screen point (no UIA call per colour click)
        self._draw_colours = list(dict.fromkeys(colours))
        self._draw_brush = brush                 # the Brushes tool button (switched back to after a clear)
        self._draw_fill = fill_pt                # the Fill (bucket) tool button
        self._draw_size = size_pt                # the brush Size slider
        return {"hwnd": fg, "canvas": canvas, "colours": list(dict.fromkeys(colours))}

    def _draw_point(self, token: str) -> tuple[int, int]:
        """A 0..1000 canvas-grid point as screen pixels, refused outside the canvas rectangle."""
        m = self._PAIR.match(token or "")
        if not m:
            raise RuntimeError(f"{token!r} is not a canvas point x,y")
        gx, gy = int(m.group(1)), int(m.group(2))
        if not (0 <= gx <= 1000 and 0 <= gy <= 1000):
            raise RuntimeError(f"refused: ({gx},{gy}) is outside the 0..1000 canvas grid")
        left, top, w, h = self.draw_canvas
        # inset a little from the canvas edge: the resize handles sit on the edge and a stroke that
        # grabbed one would resize the canvas instead of drawing
        inset = min(14, w // 10, h // 10)
        x = left + inset + int(round(gx / 1000.0 * max(0, w - 1 - 2 * inset)))
        y = top + inset + int(round(gy / 1000.0 * max(0, h - 1 - 2 * inset)))
        if not (left <= x < left + w and top <= y < top + h):
            raise RuntimeError(f"refused: ({gx},{gy}) maps outside the Paint canvas")
        return x, y

    def clear_canvas(self) -> None:
        """Clear the Paint canvas (select all, Delete, deselect) — only in an owned Paint window."""
        if self.draw_canvas is None:
            raise RuntimeError("refused: no Paint canvas is set up")
        hwnd = self._draw_hwnd or self._active_hwnd()
        if hwnd not in self.owned or self.owned.get(hwnd) != "paint" or not self.is_allowed(hwnd):
            raise RuntimeError("refused: clearing is only allowed in a Paint window this agent launched")
        self._wrapper(hwnd).set_focus()
        from pywinauto.keyboard import send_keys
        send_keys("^a", pause=0.02)
        time.sleep(0.15)
        send_keys("{DELETE}", pause=0.02)
        time.sleep(0.15)
        send_keys("^d", pause=0.02)
        time.sleep(0.12)
        # selecting with ^a switches to the Selection tool: go back to the brush so strokes draw
        brush = getattr(self, "_draw_brush", None)
        if brush is not None:
            self._click_at(*brush)
            time.sleep(0.1)

    def capture_canvas_png(self) -> bytes | None:
        """PNG of just the Paint canvas (the window capture cropped to the canvas rectangle), for the
        look after each pass and the word read-back."""
        if self.draw_canvas is None:
            return None
        from .windows_capture import grab_window_png, window_rect
        hwnd = self._draw_hwnd or self._active_hwnd()
        rect = window_rect(hwnd)
        png = grab_window_png(hwnd)
        if not rect or not png:
            return None
        from io import BytesIO
        from PIL import Image
        left, top, w, h = self.draw_canvas
        img = Image.open(BytesIO(png))
        x0, y0 = max(0, left - rect[0]), max(0, top - rect[1])
        x1, y1 = min(img.width, x0 + w), min(img.height, y0 + h)
        if x1 - x0 < 8 or y1 - y0 < 8:
            return None
        out = BytesIO()
        img.crop((x0, y0, x1, y1)).save(out, format="PNG")
        return out.getvalue()

    def _mouse_path(self, pts: list[tuple[int, int]]) -> None:
        """One continuous stroke through `pts` (screen pixels): press, move along every segment, release."""
        if _user32 is None:
            from pywinauto import mouse
            mouse.press(button="left", coords=pts[0])
            for p in pts[1:]:
                mouse.move(coords=p)
            mouse.release(button="left", coords=pts[-1])
            return
        self._abs_move(int(pts[0][0]), int(pts[0][1]))
        time.sleep(0.03)
        _user32.mouse_event(0x0002, 0, 0, 0, 0)
        try:
            for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
                dist = max(abs(x2 - x1), abs(y2 - y1))
                steps = max(2, min(60, dist // 6))
                for i in range(1, steps + 1):
                    self._abs_move(int(x1 + (x2 - x1) * i / steps), int(y1 + (y2 - y1) * i / steps))
                    time.sleep(0.008)
        finally:
            self._abs_move(int(pts[-1][0]), int(pts[-1][1]))
            time.sleep(0.02)
            _user32.mouse_event(0x0004, 0, 0, 0, 0)

    def _draw_act(self, cmd: Command) -> None:
        v = cmd.verb
        if v == "done":
            return
        hwnd = self._draw_hwnd or self._active_hwnd()
        if hwnd not in self.owned or self.owned.get(hwnd) != "paint" or not self.is_allowed(hwnd):
            raise RuntimeError("refused: drawing is only allowed in a Paint window this agent launched")
        if v == "drag":
            x1, y1 = self._draw_point(cmd.target or "")
            x2, y2 = self._draw_point(cmd.text or "")
            if _user32 is not None and int(_user32.GetForegroundWindow()) != hwnd:
                self._wrapper(hwnd).set_focus()      # only when focus was lost: no UIA call per stroke
            self._mouse_drag(x1, y1, x2, y2, steps=6, pause=0.004)
            return
        if v == "path":
            pts = [self._draw_point(f"{a},{b}") for a, b in re.findall(r"(\d+),(\d+)", cmd.target or "")]
            if not 3 <= len(pts) <= 12:
                raise RuntimeError("refused: path needs 3 to 12 points")
            if _user32 is not None and int(_user32.GetForegroundWindow()) != hwnd:
                self._wrapper(hwnd).set_focus()
            self._mouse_path(pts)
            return
        if v == "fill":
            if not getattr(self, "_draw_fill", None):
                raise RuntimeError("refused: the Fill tool is not available")
            x, y = self._draw_point(cmd.target or "")
            self._click_at(*self._draw_fill)         # bucket tool
            time.sleep(0.04)
            self._click_at(x, y)
            time.sleep(0.08)
            if getattr(self, "_draw_brush", None):
                self._click_at(*self._draw_brush)    # back to the brush
                time.sleep(0.04)
            return
        if v == "size":
            n = int(cmd.target or "0")
            if n not in (1, 2, 3, 4) or not getattr(self, "_draw_size", None):
                raise RuntimeError(f"refused: brush size {cmd.target!r} is not 1 to 4")
            from pywinauto.keyboard import send_keys
            self._click_at(*self._draw_size)
            time.sleep(0.05)
            send_keys("{HOME}" + "{RIGHT}" * (4 - n), pause=0.03)   # HOME = thickest (4), each RIGHT thinner
            time.sleep(0.05)
            return
        if v == "click":
            name = (cmd.target or "").strip().lower()
            if not name:
                raise RuntimeError("refused: click needs a colour name")
            point = (getattr(self, "_draw_swatches", None) or {}).get(name)
            if point is not None:
                self._click_at(*point)
                time.sleep(0.05)
                return
            win = self._wrapper(hwnd)
            for c in win.descendants():
                try:
                    if c.element_info.control_type in ("ListItem", "RadioButton", "Button") and \
                            (c.window_text() or "").strip().lower() == name:
                        r = c.rectangle()
                        self._click_at((r.left + r.right) // 2, (r.top + r.bottom) // 2)
                        time.sleep(0.05)
                        return
                except Exception:  # noqa: BLE001 - keep looking
                    continue
            raise RuntimeError(f"refused: no Paint toolbar colour named {cmd.target!r}")
        raise RuntimeError(f"refused: {v!r} is not allowed while drawing")

    _VK = {"ctrl": 0x11, "control": 0x11, "shift": 0x10, "alt": 0x12, "enter": 0x0D, "return": 0x0D,
           "tab": 0x09, "esc": 0x1B, "escape": 0x1B, "space": 0x20, "backspace": 0x08, "delete": 0x2E,
           "up": 0x26, "down": 0x28, "left": 0x25, "right": 0x27, "home": 0x24, "end": 0x23}

    def _hold(self, key: str, ms: int) -> None:
        key = (key or "").strip().lower()
        if not key or "+" in key or not chord_allowed(key):
            raise RuntimeError(f"refused: hold key {key!r} is not allowed")
        vk = self._VK.get(key) or (ord(key.upper()) if len(key) == 1 and key.isalnum() else None)
        if vk is None:
            raise RuntimeError(f"hold key {key!r} is not known")
        self._wrapper(self._active_hwnd()).set_focus()
        _user32.keybd_event(vk, 0, 0, 0)
        try:
            time.sleep(max(0, int(ms)) / 1000.0)
        finally:
            _user32.keybd_event(vk, 0, 2, 0)          # KEYEVENTF_KEYUP

    def _drag_point(self, token: str, hwnd: int) -> tuple[int, int]:
        if self.observe_mode == "image":
            return self._picture_point(token)
        if self._PAIR.match(token or ""):
            raise RuntimeError(f"{token!r}: drag by coordinates works only on a picture screen; use #N here")
        _, c, _ = self._ref(token, hwnd)
        r = c.rectangle()
        return int((r.left + r.right) / 2), int((r.top + r.bottom) / 2)

    def frame_hash(self) -> str:
        """Hash of the owned window's picture (wait until settled)."""
        import hashlib
        png = self._capture_picture()
        if png:
            return hashlib.sha1(png).hexdigest()
        obs = self.observe()
        return hashlib.sha1(repr((obs.get("app"), obs.get("elements"), obs.get("text"))).encode()).hexdigest()

    def observe(self) -> dict:
        if self.draw_canvas is not None:
            return {"app": "Paint", "elements": {}, "text": "Paint canvas (drawing)"}   # no capture per stroke
        if self.observe_mode == "image":
            return self._observe_picture()
        try:
            hwnd = self._active_hwnd()
        except RuntimeError:
            return {"app": "Desktop", "elements": {},
                    "text": f"No app open. Allowed apps: {allowed_apps_text(self.allowed_apps)}."}
        win = self._wrapper(hwnd)
        is_dialog = hwnd not in self.owned
        self._refs, elements, texts = {}, {}, []
        controls = []
        for _ in range(3):              # a window mid-render can make pywinauto raise (KeyError: None)
            try:
                controls = win.descendants()
                break
            except Exception:
                time.sleep(0.3)
        foreign = hwnd in self.adopted           # a window of the person's own (real desktop): it can be huge
        for seen, c in enumerate(controls):
            if foreign and seen >= 2500:
                break                            # a web page has thousands of parts: the first ones are enough
            try:
                ct = c.element_info.control_type
                role = ROLE.get(ct)
                if not role:
                    continue
                if ct == "Edit":
                    try:                         # a password field is never offered: nothing can be typed into it
                        if c.element_info.element.CurrentIsPassword:
                            continue
                    except Exception:  # noqa: BLE001 - not known: a plain field
                        pass
                if foreign and _window_chrome(c, ct):
                    continue                     # the title bar is not part of a task (seen live: the planner
                                                 # opened the system menu, and the next click only closed it)
                if is_dialog:
                    # Dialogs: only the real fields and decision buttons matter (the file picker
                    # also exposes dozens of list properties and toolbar buttons).
                    aid = ""
                    try:
                        aid = c.automation_id() or ""
                    except Exception:
                        pass
                    cls_name = c.class_name() or ""
                    keep = (aid in ("1001", "1148", "1", "2", "1136", "6", "7") and ct in ("Edit", "Button", "SplitButton")
                            or (ct == "Edit" and cls_name == "Edit")
                            or (ct == "Button" and name_ok(c) and not aid.startswith("DropDown")))
                    if not keep:
                        continue
                try:
                    if not c.is_visible():
                        continue
                except Exception:
                    pass
                name = (c.window_text() or "").replace("\n", " ").strip()
                if role == "Text":
                    if name:
                        texts.append(name)
                    continue
                if not name and role != "Textbox":
                    continue
                ref = f"#{len(elements) + 1}"
                label = f"{role}: {name[:60]}"
                if ct == "Edit":
                    try:
                        value = str(c.iface_value.CurrentValue or "")
                    except Exception:
                        value = name
                    if value:
                        label += f" = {value[:60]}"
                elements[ref] = label
                self._refs[ref] = (hwnd, c, ct)
                if len(elements) >= 120:
                    break
            except Exception:
                continue
        title = win.window_text()
        if is_dialog:
            owner_app = next((self.owned.get(w["hwnd"]) for w in _enum_visible() if w["hwnd"] == hwnd_owner(hwnd)), "")
            app = f"{(owner_app or 'App').title()} dialog"
        else:
            app = (self.owned.get(hwnd) or ("notepad" if "notepad" in title.lower() else
                                            "calculator" if "calculator" in title.lower() else "paint")).title()
        text = title + "\n" + "\n".join(dict.fromkeys(texts))[:1500]
        return {"app": app, "elements": elements, "text": text}

    def act(self, cmd: Command) -> None:
        v = cmd.verb
        if self.draw_canvas is not None and v in ("drag", "click", "done", "path", "fill", "size"):
            self._draw_act(cmd)
            return
        if v in ("path", "fill", "size"):
            raise RuntimeError(f"refused: {v!r} works only while drawing in a Paint window")
        if v == "open":
            if self.adopted and self._active in self.adopted:
                raise RuntimeError("refused: this task works in the window in front only; it opens no app")
            self.launch(cmd.target or "")
            return
        if v == "wait":
            time.sleep(float(cmd.target or 1))
            return
        if v == "done":
            return
        if v == "goto":
            raise RuntimeError("refused: the Windows agent has no browser; use the browser agent")
        if self.observe_mode == "image" and v in ("click", "send", "delete"):
            x, y = self._picture_point(cmd.target or "")
            self._wrapper(self._active_hwnd()).set_focus()
            from pywinauto import mouse
            mouse.click(button="left", coords=(x, y))
            time.sleep(0.35)
            return
        if self.observe_mode == "image" and v == "drag":
            x1, y1 = self._picture_point(cmd.target or "")
            x2, y2 = self._picture_point(cmd.text or "")
            self._wrapper(self._active_hwnd()).set_focus()
            self._mouse_drag(x1, y1, x2, y2)
            time.sleep(0.35)
            return
        hwnd = self._active_hwnd()
        win = self._wrapper(hwnd)
        if hwnd not in self.owned:
            self._guard_file_dialog(win, cmd, hwnd)
        if v in ("click", "send", "delete"):
            _, c, ct = self._ref(cmd.target or "", hwnd)
            if ct == "MenuItem":
                try:
                    c.expand()
                except Exception:
                    c.invoke()
            elif ct in ("Button", "SplitButton", "CheckBox", "RadioButton", "TabItem", "ListItem", "Hyperlink"):
                try:
                    c.invoke()
                except Exception:
                    c.click_input()
            else:
                c.click_input()
        elif v == "type":
            _, c, ct = self._ref(cmd.target or "", hwnd)
            text = cmd.text or ""
            if self.owned.get(hwnd) == "calculator":
                # Calculator takes the keyboard: `type #N "17+25="` enters the whole expression
                if not all(ch in "0123456789+-*/=.()% " for ch in text):
                    raise RuntimeError("Calculator only accepts digits and + - * / = . ( ) %")
                win.set_focus()
                from pywinauto.keyboard import send_keys
                send_keys("".join("{" + ch + "}" if ch in "+%()" else ch for ch in text.replace(" ", "")),
                          pause=0.03)
            elif ct == "Edit" and (c.class_name() or "") == "Edit":
                # Dialog fields (Save as): UIA SetValue is ignored by the shell dialog; type keys.
                c.click_input()
                time.sleep(0.15)
                c.type_keys("^a")
                c.type_keys(literal_keys(text), with_spaces=True, pause=0.005)
            else:
                try:
                    c.iface_value.SetValue(text)        # Notepad's document control
                except Exception:
                    c.click_input()
                    c.type_keys(literal_keys(text), with_spaces=True, pause=0.01)
        elif v == "press":
            if not chord_allowed(cmd.target or ""):
                raise RuntimeError(f"refused: {cmd.target!r} would act outside the launched window")
            win.set_focus()
            from pywinauto.keyboard import send_keys
            send_keys(_chord(cmd.target or ""))
        elif v == "scroll":
            return
        elif v == "drag":
            x1, y1 = self._drag_point(cmd.target or "", hwnd)
            x2, y2 = self._drag_point(cmd.text or "", hwnd)
            self._mouse_drag(x1, y1, x2, y2)
        elif v == "hold":
            self._hold(cmd.target or "", int(cmd.text or "0"))
        else:
            raise RuntimeError(f"windows agent cannot do {v}")
        # menus and dialogs render asynchronously; give them a moment before the next observation
        time.sleep(0.8 if v == "press" or (v == "click" and ct == "MenuItem") else 0.35)

    @staticmethod
    def _file_field(win):
        """The file-name box of a Save/Open dialog, or None if this dialog has none."""
        edits, err = None, None
        for _ in range(3):                # the shell dialog is sometimes mid-render (pywinauto KeyError)
            try:
                edits = [c for c in win.descendants() if c.element_info.control_type == "Edit"]
                break
            except Exception as exc:
                err = exc
                time.sleep(0.3)
        if edits is None:                 # fail closed: an unreadable dialog is never confirmed
            raise RuntimeError(f"refused: cannot read this dialog ({type(err).__name__})") from err
        for c in edits:
            try:
                if (c.automation_id() or "") in _FILE_FIELD_IDS:
                    return c
            except Exception:
                continue
        return None

    def _guard_file_dialog(self, win, cmd: Command, hwnd: int) -> None:
        """Save-path guard: a file dialog may only be confirmed with a path inside runs/."""
        field = self._file_field(win)
        if field is None:
            return
        v = cmd.verb
        if v == "type":
            _, c, _ct = self._ref(cmd.target or "", hwnd)
            if c is field or (c.automation_id() or "") in _FILE_FIELD_IDS:
                if not save_path_allowed(cmd.text or ""):
                    raise RuntimeError(f"refused: file dialogs may only use a full path inside {RUNS_DIR}")
            return
        # fail closed: any key except pure navigation (Enter, Alt+S, Alt+O, ...) may confirm the dialog
        confirming = v == "press" and (cmd.target or "").strip().lower() not in SAFE_DIALOG_KEYS
        if v in ("click", "send", "delete"):
            _, c, ct = self._ref(cmd.target or "", hwnd)
            name = (c.window_text() or "").strip().lower()
            # fail closed: any clicked control other than a text field or Cancel/No counts as confirming
            confirming = ct != "Edit" and name not in ("cancel", "no") and (c.automation_id() or "") != "2"
        if confirming:
            try:
                value = str(field.iface_value.CurrentValue or "")
            except Exception:
                value = field.window_text() or ""
            if not save_path_allowed(value):
                raise RuntimeError(f"refused: file dialog path {value!r} is outside {RUNS_DIR}")

    def _ref(self, ref: str, hwnd: int):
        if ref not in self._refs:
            raise RuntimeError(f"no element {ref} on screen")
        h, c, ct = self._refs[ref]
        if h != hwnd or not self.is_allowed(h):
            raise RuntimeError(f"refused: {ref} belongs to a window this agent did not launch")
        return h, c, ct

    def reset(self) -> None:
        """Start each task clean: close what the previous task opened."""
        self.close()

    def close(self) -> None:
        """Close every window this agent opened; dismiss its own save prompts without saving.
        Real-mode windows that were already open (adopted) are left exactly as they are."""
        for _ in range(3):
            wins = [w for w in _enum_visible() if w["hwnd"] in self.owned and w["hwnd"] not in self.adopted]
            dialogs = self._owned_dialogs()
            if not wins and not dialogs:
                break
            for d in dialogs:              # never confirm: Don't save, else No, else Cancel, else close
                answered = False
                for title in ("Don't save", "No", "Cancel"):
                    try:
                        btn = self._wrapper(d["hwnd"]).child_window(title=title, control_type="Button")
                        if btn.exists(timeout=0.2):
                            btn.invoke()
                            answered = True
                            break
                    except Exception:
                        continue
                if not answered:
                    _user32.PostMessageW(d["hwnd"], _WM_CLOSE, 0, 0)
            if not dialogs:
                for w in wins:
                    _user32.PostMessageW(w["hwnd"], _WM_CLOSE, 0, 0)
            time.sleep(0.8)
        # Note: Windows 11 Notepad may keep a windowless process (and its session tabs) after close;
        # it is left alone - killing it makes Notepad restore those tabs on the next launch.
        self.stop_live()
        self.allowed_pids.clear()
        self.owned.clear()
        self.adopted.clear()
        self._refs.clear()


_CHROME_NAMES = re.compile(r"^(?:minimi[sz]e|maximi[sz]e|restore|close)(?:\s.*)?$", re.I)


def _window_chrome(c, ct: str) -> bool:
    """The window's own frame: its system menu and the minimize / maximize / close buttons of the title bar."""
    try:
        name = (c.window_text() or "").strip()
        if ct == "MenuItem" and name.lower() == "system":
            return True
        if ct == "Button" and _CHROME_NAMES.match(name):
            aid = ""
            try:
                aid = c.automation_id() or ""
            except Exception:  # noqa: BLE001
                pass
            return aid in ("Minimize", "Maximize", "Close", "Restore") or name.lower().split()[0] in ("minimize", "maximize", "restore") \
                or bool(re.match(r"(?i)^close\s+\S", name)) and aid in ("", "Close")
    except Exception:  # noqa: BLE001 - cannot tell: keep it
        return False
    return False


def chord_allowed(keys: str) -> bool:
    """Keys go only to the window we launched: no Windows key, task switching, Start menu or
    Ctrl+Alt+Del / Task Manager chords, which act on the desktop instead. Table lives in guards.py."""
    return _guards.chord_allowed(keys, "windows")


def _chord(keys: str) -> str:
    names = {"enter": "{ENTER}", "tab": "{TAB}", "esc": "{ESC}", "escape": "{ESC}", "backspace": "{BACKSPACE}",
             "delete": "{DELETE}", "up": "{UP}", "down": "{DOWN}", "left": "{LEFT}", "right": "{RIGHT}",
             "home": "{HOME}", "end": "{END}", "space": " "}
    mods = {"ctrl": "^", "control": "^", "mod": "^", "alt": "%", "shift": "+"}
    out = ""
    for part in [p.strip().lower() for p in keys.split("+") if p.strip()]:
        if part in mods:
            out += mods[part]
        elif part in names:
            out += names[part]
        elif len(part) == 1:
            out += part
        else:
            out += "{" + part.upper() + "}"
    return out
