"""Window commands by voice: minimize, maximize or restore the window in front, or show the desktop.

    "minimize the screen"    "maximize this window"    "bring it back"    "show me the desktop"

This is the one thing Mirx does to a window it did not open itself, and it is only this: the window's
state is changed through the window manager, the way the buttons in its title bar would. Nothing in
the window is clicked, typed, read or closed, and its title is not logged (only the program's name).
Everything else Mirx does stays inside the windows it launched. Windows only.

The words are matched by a small grammar, with no model call: `request(text)` is that grammar and
`run(op)` does what it found. The window in front is the one with the keyboard, or else the first real
application window from the top; Mirx's own pill, the taskbar, the desktop and other pieces of the
shell are never it.
"""

from __future__ import annotations

import re
import sys
import time

OPS = ("minimize", "maximize", "restore", "desktop")

_LEAD = (r"(?:(?:now|then|and|so|just|please|hey|ok|okay|alright|mirx|you|can you|could you|would you|will you|"
         r"i want you to|i need you to|i would like you to|i'd like you to|go ahead and|go and|try to)\s+)*")
_TAIL = r"(?:\s+(?:please|for me|now|right now|real quick|mirx))*"
_THING = (r"(?:(?:the|this|that|my|your|current|active|front|whole|entire|open|top)\s+)*"
          r"(?:screen|window|windows|app|application|program|page|tab|browser|one|it|this|that)")
_GRAMMAR = [
    ("desktop", rf"(?:show|go to|take me to|get me to|bring up)(?:\s+me)?\s+(?:the\s+|my\s+)?desktop"
                rf"|minimi[sz]e\s+(?:everything|all|all\s+(?:of\s+)?(?:the\s+|my\s+)?windows)"
                rf"|hide\s+(?:everything|all\s+(?:of\s+)?(?:the\s+|my\s+)?windows)"),
    ("minimize", rf"minimi[sz]ed?(?:\s+{_THING})?|hide\s+{_THING}|put\s+{_THING}\s+(?:away|down)|put\s+away\s+{_THING}"),
    ("maximize", rf"maximi[sz]ed?(?:\s+{_THING})?|(?:make|put)\s+{_THING}\s+(?:full\s?screen|bigger|big|larger)"
                 rf"|(?:go\s+)?full\s?screen|(?:expand|enlarge)\s+{_THING}"),
    ("restore", rf"(?:restore|un-?minimi[sz]e)(?:\s+{_THING})?|bring\s+{_THING}\s+back(?:\s+up)?|bring\s+back\s+{_THING}"
                rf"|(?:put|get)\s+{_THING}\s+back(?:\s+up)?|(?:show|open)\s+{_THING}\s+again"),
]
_RULES = [(op, re.compile(rf"^{_LEAD}(?:{body}){_TAIL}$")) for op, body in _GRAMMAR]


def request(text: str) -> str | None:
    """Which window command these words are (one of OPS), or None when they are something else."""
    norm = re.sub(r"[^a-z0-9' -]+", " ", str(text or "").lower())
    norm = re.sub(r"\s+", " ", norm).strip()
    if not norm or len(norm) > 90:
        return None
    for op, rule in _RULES:
        if rule.match(norm):
            return op
    return None


# ---------- which window ----------

_SHELL_CLASSES = {"progman", "workerw", "shell_traywnd", "shell_secondarytraywnd", "windows.ui.core.corewindow",
                  "xamlexplorerhostislandwindow", "toplevelwindowforoverflowxamlisland", "multitaskingviewframe",
                  "tasklistthumbnailwnd", "notifyiconoverflowwindow", "shell_inputswitchtoplevelwindow",
                  "foregroundstaging", "applicationmanager_desktopshellwindow", "edgeuiinputtopwndclass",
                  "dummydwmlistenerwindow", "tooltips_class32", "ime", "msctfime ui", "dwm"}


def is_app_window(w: dict) -> bool:
    """A real application window that is on the screen: not hidden, not minimized, not a piece of the
    shell, not a tool window (Mirx's own pill is one), not another window's dialog."""
    if not w.get("visible") or w.get("iconic") or w.get("cloaked") or w.get("owner"):
        return False
    if w.get("tool") and not w.get("appwindow"):
        return False
    if str(w.get("cls") or "").lower() in _SHELL_CLASSES:
        return False
    x1, y1, x2, y2 = w.get("rect") or (0, 0, 0, 0)
    return (x2 - x1) >= 120 and (y2 - y1) >= 60


def pick_front(wins: list[dict], foreground: int | None = None) -> dict | None:
    """The window in front: the one that has the keyboard when it is an application window, otherwise
    the first application window from the top (the list is in front-to-back order)."""
    good = [w for w in wins if is_app_window(w)]
    for w in good:
        if foreground and w.get("hwnd") == foreground:
            return w
    return good[0] if good else None


_NAMES = {"chrome": "Chrome", "msedge": "Edge", "firefox": "Firefox", "explorer": "File Explorer", "code": "VS Code",
          "notepad": "Notepad", "mspaint": "Paint", "calculatorapp": "Calculator", "winword": "Word", "excel": "Excel",
          "powerpnt": "PowerPoint", "outlook": "Outlook", "windowsterminal": "Terminal", "claude": "Claude",
          "obs64": "OBS", "applicationframehost": ""}


def app_name(exe: str) -> str:
    """A name to say for the program behind a window: "Chrome" for chrome.exe; empty when there is none worth saying."""
    base = re.sub(r"\.exe$", "", str(exe or "").replace("\\", "/").rsplit("/", 1)[-1].strip().lower())
    if base in _NAMES:
        return _NAMES[base]
    return base[:1].upper() + base[1:] if re.fullmatch(r"[a-z][a-z0-9 _.-]{1,24}", base) else ""


# ---------- doing it ----------

SW_MAXIMIZE, SW_MINIMIZE, SW_RESTORE = 3, 6, 9
SC_MINIMIZE, SC_MAXIMIZE, SC_RESTORE = 0xF020, 0xF030, 0xF120
TRAY_MINIMIZE_ALL, TRAY_UNDO_MINIMIZE_ALL = 419, 416
_memory: dict = {"minimized": [], "desktop": False}       # what Mirx put away, so "bring it back" knows which


class WinApi:
    """The few window-manager calls this needs, through ctypes. Nothing here reads a window's content."""

    def __init__(self):
        if sys.platform != "win32":
            raise RuntimeError("window commands are Windows only")
        import ctypes
        from ctypes import wintypes
        self.ct, self.wt = ctypes, wintypes
        self.u = ctypes.WinDLL("user32", use_last_error=True)
        self.k = ctypes.WinDLL("kernel32", use_last_error=True)
        u, H = self.u, wintypes.HWND
        self.ENUM = ctypes.WINFUNCTYPE(wintypes.BOOL, H, wintypes.LPARAM)
        u.EnumWindows.argtypes = [self.ENUM, wintypes.LPARAM]
        for fn in ("IsWindowVisible", "IsIconic", "IsZoomed", "IsWindow", "SetForegroundWindow"):
            getattr(u, fn).argtypes, getattr(u, fn).restype = [H], wintypes.BOOL
        u.GetForegroundWindow.restype = H
        u.GetWindow.argtypes, u.GetWindow.restype = [H, ctypes.c_uint], H
        u.GetWindowLongW.argtypes, u.GetWindowLongW.restype = [H, ctypes.c_int], ctypes.c_long
        u.GetClassNameW.argtypes = [H, wintypes.LPWSTR, ctypes.c_int]
        u.GetWindowTextLengthW.argtypes = [H]
        u.GetWindowRect.argtypes = [H, ctypes.POINTER(wintypes.RECT)]
        u.GetWindowThreadProcessId.argtypes = [H, ctypes.POINTER(wintypes.DWORD)]
        u.ShowWindowAsync.argtypes = [H, ctypes.c_int]
        u.PostMessageW.argtypes = [H, ctypes.c_uint, wintypes.WPARAM, wintypes.LPARAM]
        u.FindWindowW.argtypes, u.FindWindowW.restype = [wintypes.LPCWSTR, wintypes.LPCWSTR], H
        self.k.OpenProcess.argtypes, self.k.OpenProcess.restype = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD], wintypes.HANDLE
        self.k.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR,
                                                      ctypes.POINTER(wintypes.DWORD)]
        self.k.CloseHandle.argtypes = [wintypes.HANDLE]
        try:
            self.dwm = ctypes.WinDLL("dwmapi")
            self.dwm.DwmGetWindowAttribute.argtypes = [H, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD]
        except OSError:
            self.dwm = None

    def _exe(self, pid: int) -> str:
        ct, wt = self.ct, self.wt
        h = self.k.OpenProcess(0x1000, False, pid)                      # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return ""
        try:
            buf, n = ct.create_unicode_buffer(520), wt.DWORD(520)
            return buf.value if self.k.QueryFullProcessImageNameW(h, 0, buf, ct.byref(n)) else ""
        finally:
            self.k.CloseHandle(h)

    def describe(self, hwnd: int) -> dict:
        ct, wt, u = self.ct, self.wt, self.u
        cls = ct.create_unicode_buffer(128)
        u.GetClassNameW(hwnd, cls, 128)
        rect = wt.RECT()
        u.GetWindowRect(hwnd, ct.byref(rect))
        ex = int(u.GetWindowLongW(hwnd, -20))
        pid = wt.DWORD(0)
        u.GetWindowThreadProcessId(hwnd, ct.byref(pid))
        cloaked = ct.c_int(0)
        if self.dwm is not None:
            self.dwm.DwmGetWindowAttribute(hwnd, 14, ct.byref(cloaked), ct.sizeof(cloaked))      # DWMWA_CLOAKED
        return {"hwnd": int(hwnd or 0), "cls": cls.value, "visible": bool(u.IsWindowVisible(hwnd)),
                "iconic": bool(u.IsIconic(hwnd)), "zoomed": bool(u.IsZoomed(hwnd)), "cloaked": bool(cloaked.value),
                "tool": bool(ex & 0x80), "appwindow": bool(ex & 0x40000), "owner": int(u.GetWindow(hwnd, 4) or 0),
                "titled": u.GetWindowTextLengthW(hwnd) > 0, "pid": int(pid.value),
                "rect": (rect.left, rect.top, rect.right, rect.bottom)}

    def windows(self) -> list[dict]:
        """The top-level windows, front to back. The program's name is looked up only for the one chosen."""
        found: list[int] = []
        cb = self.ENUM(lambda hwnd, _l: found.append(int(hwnd)) or True)
        self.u.EnumWindows(cb, 0)
        return [self.describe(h) for h in found]

    def foreground(self) -> int:
        return int(self.u.GetForegroundWindow() or 0)

    def title_of(self, hwnd: int) -> str:
        ct = self.ct
        self.u.GetWindowTextW.argtypes = [self.wt.HWND, self.wt.LPWSTR, ct.c_int]
        buf = ct.create_unicode_buffer(260)
        self.u.GetWindowTextW(hwnd, buf, 260)
        return buf.value

    def label(self, w: dict | None) -> str:
        """A name to say for the program behind a window. A Store app's window belongs to a shared host, so
        its own name is the last part of the frame's title ("Calculator", "Settings"): only that part is
        used, never a document's name in front of it. "" when there is nothing worth saying."""
        if not w:
            return ""
        name = app_name(self.exe_of(w))
        if not name and str(w.get("cls") or "") == "ApplicationFrameWindow":
            name = re.split(r"\s[-\u2013\u2014]\s|\u200e", self.title_of(w["hwnd"]))[-1].strip(" -\u200e")[:40]
        return name

    def exe_of(self, w: dict) -> str:
        return self._exe(int(w.get("pid") or 0))

    def state(self, hwnd: int) -> dict:
        u = self.u
        return {"exists": bool(u.IsWindow(hwnd)), "iconic": bool(u.IsIconic(hwnd)), "zoomed": bool(u.IsZoomed(hwnd))}

    def show(self, hwnd: int, how: int) -> None:
        self.u.ShowWindowAsync(hwnd, how)

    def syscommand(self, hwnd: int, what: int) -> None:
        self.u.PostMessageW(hwnd, 0x0112, what, 0)                       # WM_SYSCOMMAND: the title bar's own way

    def to_front(self, hwnd: int) -> None:
        self.u.SetForegroundWindow(hwnd)

    def tray(self, what: int) -> bool:
        tray = self.u.FindWindowW("Shell_TrayWnd", None)
        return bool(tray and self.u.PostMessageW(tray, 0x0111, what, 0))  # WM_COMMAND: minimize all / undo


def _wait(api, hwnd: int, key: str, want: bool, seconds: float = 0.7) -> bool:
    end = time.time() + seconds
    while True:
        if bool(api.state(hwnd).get(key)) == want:
            return True
        if time.time() >= end:
            return False
        time.sleep(0.03)


def run(op: str, api=None, memory: dict | None = None) -> dict:
    """Do one window command. Returns ok, op, app (the program's name, or ""), said (a line for the
    pill) and, when it could not be done, why."""
    mem = _memory if memory is None else memory
    if op not in OPS:
        return {"ok": False, "op": op, "app": "", "why": "not a window command", "said": "I do not know that window command."}
    try:
        api = api or WinApi()
    except Exception as exc:  # noqa: BLE001 - not Windows, or the window manager cannot be reached
        return {"ok": False, "op": op, "app": "", "why": str(exc)[:120], "said": "I can only move windows on Windows."}

    def done(ok: bool, said: str, app: str = "", why: str = "") -> dict:
        return {"ok": ok, "op": op, "app": app, "said": said, **({"why": why} if why else {})}

    if op == "desktop":
        if not api.tray(TRAY_MINIMIZE_ALL):
            return done(False, "I could not reach the taskbar to show the desktop.", why="no taskbar window")
        mem["desktop"] = True
        return done(True, 'Showing the desktop. Say "bring it back" for the windows.')

    if op == "restore":
        if mem.get("desktop"):
            mem["desktop"] = False
            if api.tray(TRAY_UNDO_MINIMIZE_ALL):
                return done(True, "The windows are back.")
        while mem.get("minimized"):
            hwnd, app = mem["minimized"].pop()
            st = api.state(hwnd)
            if st.get("exists") and st.get("iconic"):
                api.show(hwnd, SW_RESTORE)
                if not _wait(api, hwnd, "iconic", False):
                    api.syscommand(hwnd, SC_RESTORE)
                    if not _wait(api, hwnd, "iconic", False):
                        return done(False, f"{app or 'That window'} would not come back.", app, "the window stayed minimized")
                api.to_front(hwnd)
                return done(True, f"{app or 'The window'} is back.", app)
        w = pick_front(api.windows(), api.foreground())
        if w is not None and w.get("zoomed"):
            app = app_name(api.exe_of(w))
            api.show(w["hwnd"], SW_RESTORE)
            ok = _wait(api, w["hwnd"], "zoomed", False)
            return done(ok, f"{app or 'The window'} is back to its normal size." if ok
                        else f"{app or 'That window'} did not change.", app, "" if ok else "the window stayed maximized")
        return done(False, "Nothing to bring back: I have not put a window away.", why="nothing was minimized by Mirx")

    w = pick_front(api.windows(), api.foreground())
    if w is None:
        return done(False, f"There is no window to {op}: only the desktop is in front.", why="no application window")
    app = app_name(api.exe_of(w))
    hwnd = w["hwnd"]
    if op == "minimize":
        api.show(hwnd, SW_MINIMIZE)
        if not _wait(api, hwnd, "iconic", True):
            api.syscommand(hwnd, SC_MINIMIZE)
            if not _wait(api, hwnd, "iconic", True):
                return done(False, f"{app or 'That window'} did not minimize. A window run as administrator "
                                   f"cannot be moved by Mirx.", app, "the window did not minimize")
        mem.setdefault("minimized", []).append((hwnd, app))
        del mem["minimized"][:-8]                                      # the last few are enough
        return done(True, f"Minimized {app or 'the window'}.", app)
    api.show(hwnd, SW_MAXIMIZE)
    if not _wait(api, hwnd, "zoomed", True):
        api.syscommand(hwnd, SC_MAXIMIZE)
        if not _wait(api, hwnd, "zoomed", True):
            return done(False, f"{app or 'That window'} did not maximize: it may have a fixed size.", app,
                        "the window did not maximize")
    return done(True, f"Maximized {app or 'the window'}.", app)
