"""Dota 2 local bot lobby target for the Linux agent (OFF by default).

Dota 2 has no accessibility tree and is already running (Mirx never starts Steam or Dota 2). When
the LinuxAgent is created with ``allow_dota_local_lobby=True`` or the environment variable
``MIRX_DOTA_LOCAL_LOBBY=1`` is set, it may attach to the one running Dota 2 X11 window (process
executable ``dota2``, WM_CLASS containing ``dota2``), read it as a picture (window capture ->
``screenshot.observe_image`` through the router) and act inside that window only: single keys,
literal text and clicks inside the window bounds.

Rules baked in here:
- local or private bot lobbies only; never matchmaking, never a chat other people can read, never
  the store or account screens;
- the flag is OFF by default: without it attaching to Dota is refused;
- Mirx never launches Dota 2 or Steam;
- every key and click is delivered only after the Dota window is confirmed active (fail closed);
- system-level chords and unsupported characters are refused before anything is sent.
"""

from __future__ import annotations

import ctypes
import os
import re
import subprocess
import time

DOTA_FLAG_ENV = "MIRX_DOTA_LOCAL_LOBBY"
DOTA_EXE = "dota2"


def dota_flag_enabled(env: dict | None = None) -> bool:
    """True only when MIRX_DOTA_LOCAL_LOBBY is explicitly turned on (default off)."""
    e = os.environ if env is None else env
    return str(e.get(DOTA_FLAG_ENV, "0")).strip().lower() in ("1", "true", "yes", "on")


def proc_cmdline(pid: int) -> str:
    try:
        raw = open(f"/proc/{int(pid)}/cmdline", "rb").read()
        return " ".join(part.decode("utf-8", "replace") for part in raw.split(b"\x00") if part)
    except OSError:
        return ""


def is_dota_process(pid: int) -> bool:
    """True when the process is Dota 2: executable dota2, or (under FEX x86 emulation on ARM) a
    command line whose program path ends in /dota2."""
    if _proc_exe(pid) == DOTA_EXE:
        return True
    argv = proc_cmdline(pid).split()
    return any(os.path.basename(a) == DOTA_EXE for a in argv[:1] if a) or any(
        os.path.basename(a) == DOTA_EXE for a in argv if "/" in a)


def pick_dota_window(windows: list[dict]) -> dict | None:
    """The one Dota 2 game window: WM_CLASS containing dota2 and the process is Dota 2 (exe dota2,
    or under FEX a command line naming the dota2 binary). Steam, steamwebhelper, the coach page
    browser and everything else are refused."""
    for w in windows or []:
        cls = str(w.get("wm_class") or "").lower()
        exe = os.path.basename(str(w.get("exe") or ""))
        cmd = str(w.get("cmdline") or "")
        exe_ok = exe == DOTA_EXE or any(
            os.path.basename(a) == DOTA_EXE for a in cmd.split() if "/" in a)
        if "dota2" in cls and exe_ok:
            return w
    return None


# Key codes are evdev + 8, the same table the Linux agent already uses for X11 synthetic keys.
_KEYCODES = {
    "enter": 36, "return": 36, "tab": 23, "esc": 9, "escape": 9, "backspace": 22, "delete": 119,
    "up": 111, "down": 116, "left": 113, "right": 114, "home": 110, "end": 115, "space": 65,
    "`": 49, "grave": 49, "backtick": 49,
    "ctrl": 37, "control": 37, "shift": 50, "alt": 64,
    "f1": 67, "f2": 68, "f3": 69, "f4": 70, "f5": 71, "f6": 72,
    "f7": 73, "f8": 74, "f9": 75, "f10": 76, "f11": 95, "f12": 96,
    **dict(zip("abcdefghijklmnopqrstuvwxyz",
               (38, 56, 54, 40, 26, 41, 42, 43, 31, 44, 45, 46, 58, 57, 32, 33, 24, 27, 39,
                28, 30, 55, 25, 53, 29, 52))),
    **{str(d): 10 + (d - 1 if d else 9) for d in range(10)},
    ",": 59, ".": 60, "/": 61, ";": 47, "'": 48, "-": 20, "=": 21,
    "[": 34, "]": 35, "\\": 51,
}
_SHIFT_KEYCODE = 50
_SHIFT_CHARS = {
    ":": ";", '"': "'", "_": "-", "+": "=", "?": "/", "<": ",", ">": ".", "|": "\\",
    "!": "1", "@": "2", "#": "3", "$": "4", "%": "5", "^": "6", "&": "7", "*": "8",
    "(": "9", ")": "0", "~": "`",
}


def keycode_for(key: str) -> tuple[int, bool] | None:
    """(X11 keycode, needs shift) for one single key name or character, else None."""
    if key == " ":
        return _KEYCODES["space"], False
    if len(key or "") == 1:
        if key in _SHIFT_CHARS:
            return _KEYCODES[_SHIFT_CHARS[key]], True
        if key.isalpha() and key.isupper():
            return _KEYCODES[key.lower()], True
    k = (key or "").strip().lower()
    if k in _KEYCODES:
        return _KEYCODES[k], False
    return None


def text_plan(text: str) -> list[tuple[int, bool]]:
    """Key plan for literal text. Raises ValueError for anything outside printable ASCII."""
    plan: list[tuple[int, bool]] = []
    for ch in text or "":
        if not (32 <= ord(ch) <= 126):
            raise ValueError(f"unsupported character {ch!r} in Dota text")
        kc = keycode_for(ch)
        if kc is None:
            raise ValueError(f"unsupported character {ch!r} in Dota text")
        plan.append(kc)
    return plan


class _X11:
    """Tiny ctypes X11/XTest handle; opened per call so nothing is left open."""

    def __init__(self):
        self.x11 = ctypes.CDLL("libX11.so.6")
        self.xtst = ctypes.CDLL("libXtst.so.6")
        self.x11.XOpenDisplay.restype = ctypes.c_void_p
        self.x11.XOpenDisplay.argtypes = [ctypes.c_char_p]
        self.x11.XCloseDisplay.argtypes = [ctypes.c_void_p]
        self.x11.XFlush.argtypes = [ctypes.c_void_p]
        self.x11.XSync.argtypes = [ctypes.c_void_p, ctypes.c_int]
        self.xtst.XTestFakeKeyEvent.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_int, ctypes.c_ulong]
        self.xtst.XTestFakeMotionEvent.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int,
                                                   ctypes.c_int, ctypes.c_ulong]
        self.xtst.XTestFakeButtonEvent.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_int, ctypes.c_ulong]
        self.dpy = self.x11.XOpenDisplay(None)
        if not self.dpy:
            raise RuntimeError("refused: no X11 display")

    def close(self):
        if self.dpy:
            self.x11.XCloseDisplay(self.dpy)
            self.dpy = None

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()


def _proc_exe(pid: int) -> str:
    try:
        return os.path.basename(os.readlink(f"/proc/{int(pid)}/exe"))
    except OSError:
        return ""


def list_top_windows() -> list[dict]:
    """Top-level and nested X11 windows (up to 3 levels, e.g. a mutter frame around the Dota
    window) with pid, exe, cmdline, WM_CLASS and geometry (best effort, read-only)."""
    try:
        with _X11() as x:
            x11 = x.x11
            x11.XDefaultRootWindow.restype = ctypes.c_ulong
            x11.XDefaultRootWindow.argtypes = [ctypes.c_void_p]
            x11.XInternAtom.restype = ctypes.c_ulong
            x11.XInternAtom.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int]
            x11.XQueryTree.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER(ctypes.c_ulong),
                                       ctypes.POINTER(ctypes.c_ulong), ctypes.POINTER(ctypes.POINTER(ctypes.c_ulong)),
                                       ctypes.POINTER(ctypes.c_uint)]
            x11.XGetWindowProperty.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_long,
                                               ctypes.c_long, ctypes.c_int, ctypes.c_ulong,
                                               ctypes.POINTER(ctypes.c_ulong), ctypes.POINTER(ctypes.c_int),
                                               ctypes.POINTER(ctypes.c_ulong), ctypes.POINTER(ctypes.c_ulong),
                                               ctypes.POINTER(ctypes.POINTER(ctypes.c_ubyte))]
            x11.XFree.argtypes = [ctypes.c_void_p]
            root = x11.XDefaultRootWindow(x.dpy)
            pid_atom = x11.XInternAtom(x.dpy, b"_NET_WM_PID", 0)
            card = x11.XInternAtom(x.dpy, b"CARDINAL", 0)
            wmclass_atom = x11.XInternAtom(x.dpy, b"WM_CLASS", 0)
            string_atom = x11.XInternAtom(x.dpy, b"STRING", 0)
            out: list[dict] = []

            def children_of(win) -> list[int]:
                r_ret, p_ret = ctypes.c_ulong(), ctypes.c_ulong()
                ch = ctypes.POINTER(ctypes.c_ulong)()
                n = ctypes.c_uint(0)
                if not x11.XQueryTree(x.dpy, win, ctypes.byref(r_ret), ctypes.byref(p_ret),
                                      ctypes.byref(ch), ctypes.byref(n)):
                    return []
                try:
                    return [int(ch[i]) for i in range(n.value)]
                finally:
                    if ch:
                        x11.XFree(ch)

            def walk(win, depth: int) -> None:
                pid = _get_card(x11, x.dpy, win, pid_atom, card)
                if pid:
                    wm_class = _get_string(x11, x.dpy, win, wmclass_atom, string_atom)
                    geo = _get_geometry(x11, x.dpy, win, root)
                    if geo is not None:
                        out.append({"xid": int(win), "pid": int(pid), "exe": _proc_exe(int(pid)),
                                    "cmdline": proc_cmdline(int(pid)), "wm_class": wm_class, **geo})
                if depth < 3:
                    for c in children_of(win):
                        walk(c, depth + 1)

            walk(root, 0)
            return out
    except Exception:  # noqa: BLE001 - no X11 or XTest: caller fails closed
        return []


def _get_card(x11, dpy, win, atom, card_type) -> int | None:
    atype, afmt = ctypes.c_ulong(), ctypes.c_int()
    nitems, after = ctypes.c_ulong(), ctypes.c_ulong()
    prop = ctypes.POINTER(ctypes.c_ubyte)()
    ok = x11.XGetWindowProperty(dpy, win, atom, 0, 1, 0, card_type, ctypes.byref(atype), ctypes.byref(afmt),
                                ctypes.byref(nitems), ctypes.byref(after), ctypes.byref(prop))
    if ok != 0 or not prop:
        return None
    try:
        if nitems.value < 1:
            return None
        return int(ctypes.cast(prop, ctypes.POINTER(ctypes.c_ulong))[0])
    finally:
        x11.XFree(prop)


def _get_string(x11, dpy, win, atom, string_type) -> str:
    atype, afmt = ctypes.c_ulong(), ctypes.c_int()
    nitems, after = ctypes.c_ulong(), ctypes.c_ulong()
    prop = ctypes.POINTER(ctypes.c_ubyte)()
    ok = x11.XGetWindowProperty(dpy, win, atom, 0, 256, 0, string_type, ctypes.byref(atype),
                                ctypes.byref(afmt), ctypes.byref(nitems), ctypes.byref(after),
                                ctypes.byref(prop))
    if ok != 0 or not prop:
        return ""
    try:
        raw = bytes(ctypes.cast(prop, ctypes.POINTER(ctypes.c_ubyte))[: max(0, int(nitems.value))])
        return raw.replace(b"\x00", b" ").decode("utf-8", "replace").strip()
    finally:
        x11.XFree(prop)


def _get_geometry(x11, dpy, win, root) -> dict | None:
    try:
        x11.XGetGeometry.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER(ctypes.c_ulong),
                                     ctypes.POINTER(ctypes.c_int), ctypes.POINTER(ctypes.c_int),
                                     ctypes.POINTER(ctypes.c_uint), ctypes.POINTER(ctypes.c_uint),
                                     ctypes.POINTER(ctypes.c_uint), ctypes.POINTER(ctypes.c_uint)]
        x11.XTranslateCoordinates.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_int,
                                              ctypes.c_int, ctypes.POINTER(ctypes.c_int),
                                              ctypes.POINTER(ctypes.c_int), ctypes.POINTER(ctypes.c_ulong)]
        r = ctypes.c_ulong()
        gx, gy = ctypes.c_int(), ctypes.c_int()
        w, h, bw, depth = ctypes.c_uint(), ctypes.c_uint(), ctypes.c_uint(), ctypes.c_uint()
        if not x11.XGetGeometry(dpy, win, ctypes.byref(r), ctypes.byref(gx), ctypes.byref(gy),
                                ctypes.byref(w), ctypes.byref(h), ctypes.byref(bw), ctypes.byref(depth)):
            return None
        if w.value < 64 or h.value < 64:
            return None
        ax, ay = ctypes.c_int(), ctypes.c_int()
        child = ctypes.c_ulong()
        x11.XTranslateCoordinates(dpy, win, root, 0, 0, ctypes.byref(ax), ctypes.byref(ay), ctypes.byref(child))
        return {"x": int(ax.value), "y": int(ay.value), "w": int(w.value), "h": int(h.value)}
    except Exception:  # noqa: BLE001
        return None


def find_dota_window() -> dict | None:
    return pick_dota_window(list_top_windows())


def active_window_pid() -> int | None:
    """_NET_WM_PID of the active top-level window, or None."""
    try:
        out = subprocess.run(["xprop", "-root", "_NET_ACTIVE_WINDOW"], capture_output=True, text=True,
                             timeout=2).stdout
        m = re.search(r"#\s*(0x[0-9a-fA-F]+)", out)
        if not m:
            return None
        owner = subprocess.run(["xprop", "-id", m.group(1), "_NET_WM_PID"], capture_output=True, text=True,
                               timeout=2).stdout
        pm = re.search(r"=\s*(\d+)", owner)
        return int(pm.group(1)) if pm else None
    except Exception:  # noqa: BLE001
        return None


def activate_window(xid: int) -> bool:
    """Ask the X11 window manager to activate this exact window (EWMH _NET_ACTIVE_WINDOW)."""
    try:
        from ctypes import (POINTER, Structure, Union, byref, c_char_p, c_int, c_long, c_ubyte,
                            c_uint, c_ulong, c_void_p)

        class _ClientMessage(Structure):
            _fields_ = [("type", c_int), ("serial", c_ulong), ("send_event", c_int),
                        ("display", c_void_p), ("window", c_ulong), ("message_type", c_ulong),
                        ("format", c_int), ("data", c_long * 5)]

        class _Event(Union):
            _fields_ = [("xclient", _ClientMessage), ("pad", c_long * 24)]

        x11 = ctypes.CDLL("libX11.so.6")
        x11.XOpenDisplay.restype = c_void_p
        x11.XOpenDisplay.argtypes = [c_char_p]
        x11.XDefaultRootWindow.restype = c_ulong
        x11.XDefaultRootWindow.argtypes = [c_void_p]
        x11.XInternAtom.restype = c_ulong
        x11.XInternAtom.argtypes = [c_void_p, c_char_p, c_int]
        x11.XSendEvent.argtypes = [c_void_p, c_ulong, c_int, c_long, POINTER(_Event)]
        x11.XFlush.argtypes = [c_void_p]
        x11.XSync.argtypes = [c_void_p, c_int]
        x11.XRaiseWindow.argtypes = [c_void_p, c_ulong]
        x11.XCloseDisplay.argtypes = [c_void_p]
        dpy = x11.XOpenDisplay(None)
        if not dpy:
            return False
        try:
            root = x11.XDefaultRootWindow(dpy)
            atom = x11.XInternAtom(dpy, b"_NET_ACTIVE_WINDOW", 0)
            ev = _Event()
            ev.xclient.type = 33
            ev.xclient.window = int(xid)
            ev.xclient.message_type = atom
            ev.xclient.format = 32
            ev.xclient.data[0] = 2
            ev.xclient.data[1] = 0
            x11.XSendEvent(dpy, root, 0, 0x180000, byref(ev))
            x11.XRaiseWindow(dpy, int(xid))
            x11.XSync(dpy, 0)
            x11.XFlush(dpy)
            return True
        finally:
            x11.XCloseDisplay(dpy)
    except Exception:  # noqa: BLE001
        return False


class DotaTarget:
    """One running Dota 2 window. Every action re-checks that the window is the active one."""

    def __init__(self, xid: int, pid: int, x: int, y: int, w: int, h: int, wm_class: str = "", **kw):
        self.xid, self.pid = int(xid), int(pid)
        self.x, self.y, self.w, self.h = int(x), int(y), int(w), int(h)
        self.wm_class = wm_class

    @property
    def hex_id(self) -> str:
        return hex(self.xid)

    def is_active(self) -> bool:
        return active_window_pid() == self.pid

    def focus(self, tries: int = 12) -> bool:
        """Raise the attached Dota window via EWMH _NET_ACTIVE_WINDOW and confirm it is active."""
        import shutil
        if shutil.which("xprop") is None:
            raise RuntimeError("xprop is missing (install x11-utils): the active window cannot be checked")
        if self.is_active():
            return True
        for _ in range(tries):
            activate_window(self.xid)
            for _ in range(5):
                if self.is_active():
                    return True
                time.sleep(0.1)
        return False

    def capture_png(self) -> bytes:
        from .linux import xwd_to_png
        try:
            r = subprocess.run(["xwd", "-id", self.hex_id, "-silent"], capture_output=True, timeout=5)
        except FileNotFoundError:
            raise RuntimeError("cannot capture the Dota 2 window: xwd is missing (install x11-apps)")
        if r.returncode != 0 or not r.stdout:
            raise RuntimeError("cannot capture the Dota 2 window")
        return xwd_to_png(r.stdout)

    def _require_active(self) -> None:
        if not self.focus():
            raise RuntimeError("refused: the Dota 2 window is not active")

    def press_key(self, key: str) -> None:
        from .guards import chord_allowed
        k = (key or "").strip()
        if not chord_allowed(k, "linux"):
            raise RuntimeError(f"refused: {k!r} would act outside the Dota window")
        kc = keycode_for(k)
        if kc is None:
            raise RuntimeError(f"refused: unsupported key {k!r} for Dota")
        self._require_active()
        with _X11() as x:
            code, shift = kc
            if shift:
                x.xtst.XTestFakeKeyEvent(x.dpy, _SHIFT_KEYCODE, 1, 0)
            x.xtst.XTestFakeKeyEvent(x.dpy, code, 1, 0)
            x.x11.XFlush(x.dpy)
            time.sleep(0.06)
            x.xtst.XTestFakeKeyEvent(x.dpy, code, 0, 0)
            if shift:
                x.xtst.XTestFakeKeyEvent(x.dpy, _SHIFT_KEYCODE, 0, 0)
            x.x11.XFlush(x.dpy)

    def type_text(self, text: str, delay_s: float = 0.02) -> None:
        plan = text_plan(text)
        self._require_active()
        with _X11() as x:
            for code, shift in plan:
                if shift:
                    x.xtst.XTestFakeKeyEvent(x.dpy, _SHIFT_KEYCODE, 1, 0)
                x.xtst.XTestFakeKeyEvent(x.dpy, code, 1, 0)
                x.x11.XFlush(x.dpy)
                time.sleep(0.04)
                x.xtst.XTestFakeKeyEvent(x.dpy, code, 0, 0)
                if shift:
                    x.xtst.XTestFakeKeyEvent(x.dpy, _SHIFT_KEYCODE, 0, 0)
                x.x11.XFlush(x.dpy)
                if delay_s:
                    time.sleep(delay_s)

    def pointer_pos(self) -> tuple[int, int] | None:
        """Current root pointer position (saved before a mouse burst in assist mode)."""
        try:
            with _X11() as x:
                x11 = x.x11
                x11.XDefaultRootWindow.restype = ctypes.c_ulong
                x11.XDefaultRootWindow.argtypes = [ctypes.c_void_p]
                x11.XQueryPointer.argtypes = [ctypes.c_void_p, ctypes.c_ulong,
                                              ctypes.POINTER(ctypes.c_ulong), ctypes.POINTER(ctypes.c_ulong),
                                              ctypes.POINTER(ctypes.c_int), ctypes.POINTER(ctypes.c_int),
                                              ctypes.POINTER(ctypes.c_int), ctypes.POINTER(ctypes.c_int),
                                              ctypes.POINTER(ctypes.c_uint)]
                root = x11.XDefaultRootWindow(x.dpy)
                r, c = ctypes.c_ulong(), ctypes.c_ulong()
                rx, ry, wx, wy = (ctypes.c_int(), ctypes.c_int(), ctypes.c_int(), ctypes.c_int())
                m = ctypes.c_uint()
                if not x11.XQueryPointer(x.dpy, root, ctypes.byref(r), ctypes.byref(c), ctypes.byref(rx),
                                         ctypes.byref(ry), ctypes.byref(wx), ctypes.byref(wy), ctypes.byref(m)):
                    return None
                return int(rx.value), int(ry.value)
        except Exception:  # noqa: BLE001
            return None

    def move_pointer(self, root_x: int, root_y: int) -> None:
        with _X11() as x:
            x.xtst.XTestFakeMotionEvent(x.dpy, -1, int(root_x), int(root_y), 0)
            x.x11.XFlush(x.dpy)

    def burst(self, events: list[dict], gap_ms: float = 20.0, restore_pointer: bool = False) -> int:
        """Send a list of events through ONE open X11 handle with ONE active-window check at the
        start. Events:
          {"key": "q"}                    one key (shift applied when the character needs it)
          {"keys": ["ctrl", "q"]}         keys held together, released in reverse
          {"click": [x, y], "button": 1}  pointer move + button press/release inside the window
          {"move": [x, y]}                pointer move only (e.g. onto the minimap before a click)
          {"wait_ms": 50}                 pause
        gap_ms is the gap after each event. Returns the number of events sent."""
        if not events:
            return 0
        if not (0 <= gap_ms <= 2000):
            raise RuntimeError("refused: gap_ms out of range")
        from .guards import chord_allowed, system_chord
        # validate every event before anything is sent, so a bad later event leaves nothing pressed
        for ev in events:
            if not isinstance(ev, dict):
                raise RuntimeError("refused: bad burst event")
            if "keys" in ev:
                if not isinstance(ev["keys"], (list, tuple)) or not ev["keys"]:
                    raise RuntimeError("refused: keys must be a non-empty list of key names")
                combo = "+".join(str(k) for k in ev["keys"])
                if system_chord(combo, "linux"):
                    raise RuntimeError(f"refused: {combo!r} would act outside the Dota window")
                for k in ev["keys"]:
                    if keycode_for(str(k)) is None:
                        raise RuntimeError(f"refused: unsupported key {str(k)!r} for Dota")
            elif "key" in ev:
                k = str(ev["key"])
                if system_chord(k, "linux"):
                    raise RuntimeError(f"refused: {k!r} would act outside the Dota window")
                if keycode_for(k) is None:
                    raise RuntimeError(f"refused: unsupported key {k!r} for Dota")
            elif "move" in ev:
                mx, my = int(ev["move"][0]), int(ev["move"][1])
                if not (0 <= mx < self.w and 0 <= my < self.h):
                    raise RuntimeError(f"refused: ({mx},{my}) is outside the Dota window ({self.w}x{self.h})")
        self._require_active()
        saved = self.pointer_pos() if restore_pointer else None
        gap = float(gap_ms) / 1000.0
        sent = 0
        try:
            with _X11() as x:
                for ev in events:
                    if not isinstance(ev, dict):
                        raise RuntimeError("refused: bad burst event")
                    if "wait_ms" in ev:
                        time.sleep(max(0.0, float(ev["wait_ms"]) / 1000.0))
                        continue
                    if "move" in ev:
                        mx, my = int(ev["move"][0]), int(ev["move"][1])
                        if not (0 <= mx < self.w and 0 <= my < self.h):
                            raise RuntimeError(f"refused: ({mx},{my}) is outside the Dota window ({self.w}x{self.h})")
                        x.xtst.XTestFakeMotionEvent(x.dpy, -1, self.x + mx, self.y + my, 0)
                        x.x11.XFlush(x.dpy)
                        sent += 1
                        if gap:
                            time.sleep(gap)
                        continue
                    if "keys" in ev:
                        ks = [str(k) for k in ev["keys"]]
                        kcs = [keycode_for(k) for k in ks]
                        if any(kc[1] for kc in kcs):
                            x.xtst.XTestFakeKeyEvent(x.dpy, _SHIFT_KEYCODE, 1, 0)
                        for kc in kcs:
                            x.xtst.XTestFakeKeyEvent(x.dpy, kc[0], 1, 0)
                        x.x11.XFlush(x.dpy)
                        time.sleep(0.03)
                        for kc in reversed(kcs):
                            x.xtst.XTestFakeKeyEvent(x.dpy, kc[0], 0, 0)
                        if any(kc[1] for kc in kcs):
                            x.xtst.XTestFakeKeyEvent(x.dpy, _SHIFT_KEYCODE, 0, 0)
                        x.x11.XFlush(x.dpy)
                    elif "key" in ev:
                        kc = keycode_for(str(ev["key"]))
                        if kc is None:
                            raise RuntimeError(f"refused: unsupported key {ev['key']!r} for Dota")
                        code, shift = kc
                        if shift:
                            x.xtst.XTestFakeKeyEvent(x.dpy, _SHIFT_KEYCODE, 1, 0)
                        x.xtst.XTestFakeKeyEvent(x.dpy, code, 1, 0)
                        x.x11.XFlush(x.dpy)
                        time.sleep(0.03)
                        x.xtst.XTestFakeKeyEvent(x.dpy, code, 0, 0)
                        if shift:
                            x.xtst.XTestFakeKeyEvent(x.dpy, _SHIFT_KEYCODE, 0, 0)
                        x.x11.XFlush(x.dpy)
                    elif "click" in ev:
                        cx, cy = int(ev["click"][0]), int(ev["click"][1])
                        if not (0 <= cx < self.w and 0 <= cy < self.h):
                            raise RuntimeError(f"refused: ({cx},{cy}) is outside the Dota window ({self.w}x{self.h})")
                        button = int(ev.get("button", 1))
                        if button not in (1, 2, 3):
                            raise RuntimeError("refused: only mouse buttons 1-3 are used in Dota")
                        x.xtst.XTestFakeMotionEvent(x.dpy, -1, self.x + cx, self.y + cy, 0)
                        x.x11.XFlush(x.dpy)
                        time.sleep(0.02)
                        x.xtst.XTestFakeButtonEvent(x.dpy, button, 1, 0)
                        x.x11.XFlush(x.dpy)
                        time.sleep(0.03)
                        x.xtst.XTestFakeButtonEvent(x.dpy, button, 0, 0)
                        x.x11.XFlush(x.dpy)
                    else:
                        raise RuntimeError("refused: bad burst event")
                    sent += 1
                    if gap:
                        time.sleep(gap)
        finally:
            if saved is not None:
                try:
                    self.move_pointer(*saved)
                except Exception:  # noqa: BLE001
                    pass
        return sent

    def click(self, x: int, y: int, button: int = 1) -> None:
        if not (0 <= x < self.w and 0 <= y < self.h):
            raise RuntimeError(f"refused: ({x},{y}) is outside the Dota window ({self.w}x{self.h})")
        if button not in (1, 2, 3):
            raise RuntimeError("refused: only mouse buttons 1-3 are used in Dota")
        self._require_active()
        with _X11() as x11:
            x11.xtst.XTestFakeMotionEvent(x11.dpy, -1, self.x + x, self.y + y, 0)
            x11.x11.XFlush(x11.dpy)
            time.sleep(0.05)
            x11.xtst.XTestFakeButtonEvent(x11.dpy, button, 1, 0)
            x11.x11.XFlush(x11.dpy)
            time.sleep(0.06)
            x11.xtst.XTestFakeButtonEvent(x11.dpy, button, 0, 0)
            x11.x11.XFlush(x11.dpy)


def parse_point(text: str) -> tuple[int, int] | None:
    """'x,y' or 'x y' -> (x, y), else None."""
    m = re.fullmatch(r"\s*(-?\d+)\s*[, ]\s*(-?\d+)\s*", text or "")
    return (int(m.group(1)), int(m.group(2))) if m else None
