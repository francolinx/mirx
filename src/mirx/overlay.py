"""On-screen overlay for the Windows laptop: the strip you watch while Mirx works.

A small always-on-top pill at the top of the screen says what Mirx is doing and carries three buttons:
the microphone (mute / unmute; also Ctrl+Alt+M), stop (also Ctrl+Alt+S) and close (the X; a right-click
on the pill closes it too). The pill is see-through dark glass and only as wide as its words. Notes
appear beside the place the agent is working; a note with a target also draws a ring on the target and
a pointer towards it. The pill can be dragged; MIRX_OVERLAY_POS=bottom starts it at the bottom.
Neither the pill nor a note ever takes the keyboard focus, and notes and rings let mouse clicks
through, so they cannot get in the way of the agent's own mouse.

The overlay is its own process (`python -m mirx.overlay --serve`): JSON lines in on stdin, events
out on stdout. `Overlay` is the client the rest of Mirx uses; off Windows, or with no display, it
does nothing.

    in:   {"op": "state", "text": "Working", "detail": "Outlining the head", "mode": "working", "detail_ms": 0}
          {"op": "note", "text": "...", "x": 1500, "y": 640, "ms": 3500, "tx": 900, "ty": 600}   (screen pixels;
                                                              tx, ty: the thing the note is about)
          {"op": "hide"}   {"op": "mute", "on": true}   {"op": "avoid", "x": .., "y": .., "w": .., "h": ..}   {"op": "quit"}
          {"op": "where"}
          {"op": "chips", "items": [{"id": "hello", "text": "Say hello"}]}   (buttons under the pill; [] removes them)
          {"op": "show", "on": false}                                        (take the pill off the screen, or put it back)
          {"op": "handover", "ms": 900}                  (leave the screen the moment another Mirx program's pill is on it)
          {"op": "mic", "live": true, "hot": false}      (a ring on the microphone button: listening; bright: hearing you)
    out:  {"event": "ready", "pid": 1234}   {"event": "hotkeys", "mute": true, "stop": true}
          {"event": "mute", "on": true}   {"event": "stop"}   {"event": "quit"}   {"event": "geometry", ...}
          {"event": "chip", "id": "hello"}                                   (a button under the pill was clicked)

What you see: a dark glass pill with the state in a word, and under it a smaller chip with what Mirx is
doing right now; the chip's words change with every step (a note's words go there too). While Mirx works
or thinks, two lights run round the pill's edge and the mark at its left end spins; while it waits the
mark pulses.
"""

from __future__ import annotations

import json
import os
import queue
import subprocess
import sys
import threading
import time
from pathlib import Path

KEY = "#010203"                 # the colour Windows treats as see-through in the overlay's windows
MODES = {"working": "#3b82f6", "thinking": "#a855f7", "listening": "#22c55e", "muted": "#ef4444",
         "paused": "#f59e0b", "done": "#22c55e", "idle": "#9ca3af", "error": "#ef4444"}
MIN_DWELL_MS = 900              # a note stays at least this long before the next one replaces it
OFF_SCREEN = -32000             # where the pill waits while it is hidden: never unmapped, so coming back has no
#                                 window animation (Windows draws the see-through colour as black during one)
PILL_TITLE = "Mirx pill"        # the pill window's name: how one Mirx program sees another's pill


class Overlay:
    """Client side. Every method is safe to call when the overlay is off or has died."""

    def __init__(self, enabled: bool = True, on_event=None):
        self.muted = False
        self.stop = threading.Event()
        self.quit = threading.Event()          # the strip was closed (right-click on it)
        self.ready = threading.Event()
        self.geometry: dict | None = None      # the last answer to where()
        self.pid: int | None = None            # the overlay's own process (not the venv launcher)
        self.hotkeys: dict = {}                # {"mute": bool, "stop": bool}: which hotkeys Windows gave us
        self._geo = threading.Event()
        self.on_event = on_event
        self.proc = None
        self._lock = threading.Lock()
        if not enabled or os.environ.get("MIRX_OVERLAY", "1") == "0":
            return
        if sys.platform not in ("win32", "darwin") and os.environ.get("MIRX_OVERLAY_ANY", "0") != "1":
            return                                 # on Windows and the Mac the pill is on by default (MIRX_OVERLAY=0 turns it off); elsewhere opt-in (MIRX_OVERLAY_ANY=1)
        # (M-83: on the Mac the pill was never started, so `VoiceBar --listen` saw no pill and left at once.)
        src = str(Path(__file__).resolve().parents[1])
        env = dict(os.environ)
        env["PYTHONPATH"] = src + os.pathsep + env.get("PYTHONPATH", "")
        try:
            self.proc = subprocess.Popen([sys.executable, "-m", "mirx.overlay", "--serve"],
                                         stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                         stderr=subprocess.DEVNULL, text=True, encoding="utf-8", env=env,
                                         creationflags=0x08000000 if sys.platform == "win32" else 0)   # no console window
        except Exception:  # noqa: BLE001 - no overlay is never an error for the task
            self.proc = None
            return
        threading.Thread(target=self._read, daemon=True).start()

    @property
    def alive(self) -> bool:
        return self.proc is not None and self.proc.poll() is None

    def _read(self) -> None:
        try:
            for line in self.proc.stdout:
                try:
                    ev = json.loads(line)
                except Exception:  # noqa: BLE001
                    continue
                kind = ev.get("event")
                if kind == "ready":
                    self.pid = ev.get("pid")
                    self.ready.set()
                elif kind == "hotkeys":
                    self.hotkeys = {"mute": bool(ev.get("mute")), "stop": bool(ev.get("stop"))}
                elif kind == "mute":
                    self.muted = bool(ev.get("on"))
                elif kind == "stop":
                    self.stop.set()
                elif kind == "quit":
                    self.quit.set()
                elif kind == "geometry":
                    self.geometry = ev
                    self._geo.set()
                if self.on_event is not None:
                    try:
                        self.on_event(ev)
                    except Exception:  # noqa: BLE001
                        pass
        except Exception:  # noqa: BLE001
            pass

    def _send(self, obj: dict) -> None:
        if not self.alive:
            return
        try:
            with self._lock:
                self.proc.stdin.write(json.dumps(obj) + "\n")
                self.proc.stdin.flush()
        except Exception:  # noqa: BLE001
            pass

    def state(self, text: str, detail: str = "", mode: str = "working", detail_ms: int = 0) -> None:
        """detail_ms > 0: the detail (a hint) goes away by itself after that long."""
        self._send({"op": "state", "text": str(text)[:40], "detail": str(detail)[:80], "mode": mode,
                    "detail_ms": int(detail_ms)})

    def note(self, text: str, at: tuple[int, int] | None = None, ms: int = 3500,
             target: tuple[int, int] | None = None) -> None:
        """at: where the note goes. target: the thing it is about; a ring is drawn there and the note
        points at it (with no `at`, the note sits beside the ring)."""
        msg = {"op": "note", "text": str(text)[:220], "ms": int(ms)}
        if at is not None:
            msg["x"], msg["y"] = int(at[0]), int(at[1])
        if target is not None:
            msg["tx"], msg["ty"] = int(target[0]), int(target[1])
        self._send(msg)

    def hide(self) -> None:
        self._send({"op": "hide"})

    def chips(self, items: list[dict]) -> None:
        """Buttons under the pill: [{"id": "hello", "text": "Say hello"}]. A click comes back as the event
        {"event": "chip", "id": "hello"}. An empty list takes them away."""
        self._send({"op": "chips", "items": [{"id": str(i.get("id")), "text": str(i.get("text"))[:40]} for i in items][:6]})

    def show(self, on: bool = True) -> None:
        """Take the pill off the screen (another Mirx program is showing its own), or put it back."""
        self._send({"op": "show", "on": bool(on)})

    def mic(self, live: bool, hearing: bool = False) -> None:
        """A ring round the microphone button: dim green while Mirx listens, bright while it hears speech."""
        self._send({"op": "mic", "live": bool(live), "hot": bool(hearing)})

    def handover(self, seconds: float = 0.9) -> None:
        """Leave the screen the moment another Mirx program's pill is on it, so the two never overlap and
        there is no gap between them. Where the system cannot tell, or nothing shows up, after a short wait."""
        self._send({"op": "handover", "ms": int(max(0.1, seconds) * 1000)})

    def where(self, timeout: float = 1.5) -> dict | None:
        """Where the strip and its buttons are on the screen, in screen pixels (for tests and for
        keeping other things out of its way)."""
        self._geo.clear()
        self._send({"op": "where"})
        return self.geometry if self._geo.wait(timeout) else None

    def avoid(self, rect: tuple[int, int, int, int]) -> None:
        """Keep the pill out of this screen rectangle (left, top, width, height): it moves just below it,
        or above, when it is in the way of the agent's own mouse."""
        self._send({"op": "avoid", "x": int(rect[0]), "y": int(rect[1]), "w": int(rect[2]), "h": int(rect[3])})

    def set_muted(self, on: bool) -> None:
        self.muted = bool(on)
        self._send({"op": "mute", "on": bool(on)})

    def close(self, after: float = 0.0) -> None:
        if after > 0:
            time.sleep(after)
        self._send({"op": "quit"})
        if self.proc is not None:
            try:
                self.proc.wait(timeout=2)
            except Exception:  # noqa: BLE001
                try:
                    self.proc.kill()
                except Exception:  # noqa: BLE001
                    pass


# ---------- the overlay process ----------

def _round_rect(cv, x1, y1, x2, y2, r, **kw):
    pts = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2, x2 - r, y2,
           x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
    return cv.create_polygon(pts, smooth=True, splinesteps=24, **kw)


def _win_style(win, click_through: bool) -> None:
    """Never take the focus; optionally let mouse clicks through (notes)."""
    if sys.platform != "win32":
        return
    import ctypes
    from ctypes import wintypes
    u = ctypes.windll.user32
    u.GetAncestor.restype = wintypes.HWND
    u.GetAncestor.argtypes = [wintypes.HWND, ctypes.c_uint]
    u.GetWindowLongW.restype = ctypes.c_long
    u.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
    u.SetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_long]
    hwnd = u.GetAncestor(wintypes.HWND(win.winfo_id()), 2) or win.winfo_id()
    ex = int(u.GetWindowLongW(hwnd, -20))
    ex |= 0x08000000 | 0x00000080                      # WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW
    if click_through:
        ex |= 0x00080000 | 0x00000020                  # WS_EX_LAYERED | WS_EX_TRANSPARENT
    u.SetWindowLongW(hwnd, -20, ex)


def _hotkeys(q: "queue.Queue") -> None:
    if sys.platform != "win32":
        return
    import ctypes
    from ctypes import wintypes
    u = ctypes.windll.user32
    mods = 0x0002 | 0x0001 | 0x4000                    # Ctrl + Alt, no auto-repeat
    ok_m = bool(u.RegisterHotKey(None, 1, mods, 0x4D))  # M: mute / unmute
    ok_s = bool(u.RegisterHotKey(None, 2, mods, 0x53))  # S: stop
    q.put({"op": "_hotreg", "mute": ok_m, "stop": ok_s})  # false: another program holds that key
    msg = wintypes.MSG()
    while u.GetMessageW(ctypes.byref(msg), None, 0, 0) != 0:
        if msg.message == 0x0312:
            q.put({"op": "_hot", "id": int(msg.wParam)})


def _other_pill_on_screen() -> bool | None:
    """Is the pill of another Mirx program on the screen? None where this system cannot tell."""
    if sys.platform != "win32":
        return None
    import ctypes
    from ctypes import wintypes
    u = ctypes.windll.user32
    u.FindWindowExW.restype = wintypes.HWND
    u.FindWindowExW.argtypes = [wintypes.HWND, wintypes.HWND, wintypes.LPCWSTR, wintypes.LPCWSTR]
    u.IsWindowVisible.argtypes = [wintypes.HWND]
    u.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    u.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    me, h = os.getpid(), None
    for _ in range(64):
        h = u.FindWindowExW(None, h, None, PILL_TITLE)
        if not h:
            return False
        pid = wintypes.DWORD(0)
        u.GetWindowThreadProcessId(h, ctypes.byref(pid))
        if pid.value != me and u.IsWindowVisible(h):
            rect = wintypes.RECT()
            if u.GetWindowRect(h, ctypes.byref(rect)) and rect.right > 0:      # a parked pill is far off the screen
                return True
    return False


def _pill_points(x1: float, y1: float, x2: float, y2: float, step: float) -> list[tuple[float, float]]:
    """Points along a pill's outline, clockwise from the left end of its top edge, about `step` pixels apart."""
    import math
    r = (y2 - y1) / 2.0
    cy = (y1 + y2) / 2.0
    straight = max(0.0, (x2 - x1) - 2 * r)
    n = max(1, int(straight / step))
    k = max(6, int(math.pi * r / step))
    pts = [(x1 + r + straight * i / n, y1) for i in range(n)]                                  # top, left to right
    pts += [(x2 - r + r * math.cos(-math.pi / 2 + math.pi * i / k),
             cy + r * math.sin(-math.pi / 2 + math.pi * i / k)) for i in range(k)]             # right end
    pts += [(x2 - r - straight * i / n, y2) for i in range(n)]                                  # bottom, right to left
    pts += [(x1 + r + r * math.cos(math.pi / 2 + math.pi * i / k),
             cy + r * math.sin(math.pi / 2 + math.pi * i / k)) for i in range(k)]              # left end
    return pts


def _pill(cv, x1, y1, x2, y2, **kw):
    """A pill (both ends half circles) as one polygon: the same outline the running lights follow."""
    flat = [c for pt in _pill_points(x1, y1, x2, y2, 2.0) for c in pt]
    return cv.create_polygon(flat, **kw)


def _font_family(tkfont) -> str:
    """The interface font of this system, or MIRX_OVERLAY_FONT."""
    want = os.environ.get("MIRX_OVERLAY_FONT", "")
    have = {f.lower(): f for f in tkfont.families()}          # a Tk without modern fonts lists them in lower case
    order = [want] if want else []
    order += {"win32": ["Segoe UI Variable Text", "Segoe UI"], "darwin": ["SF Pro Text", "Helvetica Neue"]}.get(
        sys.platform, ["Inter", "Cantarell", "Ubuntu", "Noto Sans", "DejaVu Sans", "Liberation Sans", "FreeSans",
                       "Helvetica", "Lucida"])
    for name in order:
        if name and name.lower() in have:
            return have[name.lower()]
    return "Segoe UI" if sys.platform == "win32" else "TkDefaultFont"


def _mac_prev_front():
    """On the Mac: the app in front before the pill appears (M-83). None elsewhere or when it cannot be read."""
    try:
        if sys.platform != "darwin":
            return None
        from AppKit import NSWorkspace
        return NSWorkspace.sharedWorkspace().frontmostApplication()
    except Exception:  # noqa: BLE001
        return None


def _mac_give_front_back(prev) -> None:
    """On the Mac a Tk window makes its process the front app when it first appears and when it is clicked.
    The pill must not be the front app: the goal loop sends input only while the app it read is in front
    (see_mac._front_still). Give the front back to the app the person was using."""
    try:
        if prev is None or sys.platform != "darwin":
            return
        if int(prev.processIdentifier()) == os.getpid():
            return
        from AppKit import NSApplicationActivateIgnoringOtherApps
        prev.activateWithOptions_(NSApplicationActivateIgnoringOtherApps)
    except Exception:  # noqa: BLE001 - a pill that cannot give the front back is still a pill
        pass


def serve() -> int:
    import math
    import tkinter as tk
    import tkinter.font as tkfont
    prev_front = _mac_prev_front()
    if sys.platform == "win32":
        import ctypes
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except Exception:  # noqa: BLE001
            pass
    root = tk.Tk()
    root.title(PILL_TITLE)
    scale = max(1.0, root.winfo_fpixels("1i") / 96.0)
    S = lambda v: int(round(v * scale))                # noqa: E731 - logical to screen pixels
    sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
    root.overrideredirect(True)
    root.attributes("-topmost", True)
    root.configure(bg=KEY)
    try:
        root.attributes("-transparentcolor", KEY)
    except tk.TclError:
        pass
    family = _font_family(tkfont)
    f_state = tkfont.Font(family=family, size=-S(16), weight="bold")
    f_detail = tkfont.Font(family=family, size=-S(13))
    f_chip = tkfont.Font(family=family, size=-S(13), weight="bold")
    f_note = tkfont.Font(family=family, size=-S(15), weight="bold")

    def emit(obj: dict) -> None:
        try:
            sys.stdout.write(json.dumps(obj) + "\n")
            sys.stdout.flush()
        except Exception:  # noqa: BLE001
            pass

    # ----- the pill, the chip under it and the buttons -----
    GLASS, GLASS2, EDGE, BTN, ACCENT = "#1b1c21", "#26272e", "#4b4e5a", "#33353d", "#60a5fa"
    HOVER = "#2563eb"
    LIGHTS = {"working": ("#1d4ed8", "#3b82f6", "#dbeafe"),          # tail, body and head of the running light
              "thinking": ("#6d28d9", "#8b5cf6", "#ede9fe")}
    PWMAX, PWMIN, PH = S(560), S(190), S(46)
    br, BSTEP, BAREA = S(13), S(34), S(116)            # button radius, spacing, room for the three
    GAP, CHH, BH, M = S(8), S(30), S(34), S(4)         # gap between rows, chip height, button height, margin
    my = PH // 2
    py = S(8)
    if os.environ.get("MIRX_OVERLAY_POS", "top").lower() == "bottom":      # e.g. when another strip owns the top
        py = sh - S(48) - PH - 2 * (GAP + BH) - S(10)
    st = {"muted": False, "mode": "idle", "drag": None, "w": PWMIN, "cx": sw // 2, "text": "Mirx", "detail": "",
          "wmode": None, "clear_job": None, "hot": {"mute": False, "stop": False},
          "W": PWMIN + 2 * M, "H": PH, "px0": M, "chips": [], "note_text": "", "note_until": 0.0,
          "sub": "", "sub_n": 0, "phase": 0, "path": [], "shown": True, "handover": None,
          "mic_live": False, "mic_hot": False}
    root.geometry(f"{PWMIN + 2 * M}x{PH}+{sw // 2 - PWMIN // 2 - M}+{py}")
    try:
        root.attributes("-alpha", float(os.environ.get("MIRX_OVERLAY_ALPHA", "0.85")))   # see-through glass
    except (tk.TclError, ValueError):
        pass
    cv = tk.Canvas(root, width=PWMAX + 2 * M + S(40), height=PH + 2 * (GAP + BH) + S(12), bg=KEY,
                   highlightthickness=0, bd=0)
    cv.pack()

    def bx(name: str) -> int:
        return st["px0"] + st["w"] - S(24) - BSTEP * {"close": 0, "stop": 1, "mic": 2}[name]

    def sub_text() -> str:
        """What the chip under the pill says: the newest note while it is up, otherwise the state's detail.
        When Mirx is idle the detail is a quiet hint inside the pill instead."""
        if st["note_text"] and time.time() < st["note_until"]:
            return st["note_text"]
        return "" if st["mode"] == "idle" else st["detail"]

    def fit(text: str, font, room: int) -> str:
        shown = text
        while shown and font.measure(shown) > room:
            shown = shown[:-2]
        return shown if shown == text else ((shown[:-1] + "…") if shown else "")

    def on_screen_x(W: int) -> int:
        return min(max(0, st["cx"] - W // 2), max(0, sw - W))

    def set_shown(on: bool) -> None:
        """Hidden means parked far off the screen, drawn and ready; shown means back in its place."""
        st["shown"] = bool(on)
        if on:
            draw()
            root.geometry(f"+{on_screen_x(st['W'])}+{root.winfo_y()}")
            root.lift()
        else:
            root.geometry(f"+{OFF_SCREEN}+{root.winfo_y()}")

    def draw() -> None:
        """Lay everything out again: the pill only as wide as its word, the chip and the buttons centred under it."""
        text, mode = st["text"], st["mode"]
        ws = f_state.measure(text)
        hint = " ".join(st["detail"].split()) if mode == "idle" else ""
        wh = (S(12) + f_detail.measure(hint)) if hint else 0
        pw = min(PWMAX, max(PWMIN, S(46) + ws + wh + S(14) + BAREA))
        if st["wmode"] == (mode, text) and pw < st["w"]:
            pw = st["w"]                                 # same state: never shrink under changing words
        st["wmode"] = (mode, text)
        sub = fit(" ".join(sub_text().split()), f_detail, PWMAX - S(48))
        if sub != st["sub"]:
            st["sub"], st["sub_n"] = sub, 0              # new words appear letter by letter
        dw = (f_detail.measure(sub) + S(48)) if sub else 0
        widths = [f_chip.measure(c["text"]) + S(32) for c in st["chips"]]
        cw = (sum(widths) + GAP * (len(widths) - 1)) if widths else 0
        W = max(pw, dw, cw) + 2 * M
        H = PH + ((GAP + CHH) if sub else 0) + ((GAP + BH) if widths else 0) + (M if (sub or widths) else 0)
        st["w"], st["px0"] = pw, (W - pw) // 2
        if (W, H) != (st["W"], st["H"]):
            st["W"], st["H"] = W, H
            root.geometry(f"{W}x{H}+{on_screen_x(W) if st['shown'] else OFF_SCREEN}+{root.winfo_y()}")
        x0, x1 = st["px0"], st["px0"] + pw
        cv.delete("all")
        _pill(cv, x0 + 2, 2, x1 - 2, PH - 2, fill=GLASS, outline=EDGE, tags=("body",))
        cv.create_line(x0 + PH // 2, 3, x1 - PH // 2, 3, fill="#6b7280", tags=("body",))         # the light top edge
        st["path"] = _pill_points(x0 + 2, 2, x1 - 2, PH - 2, max(2.0, S(3)))
        for tag, col, wd in (("l1a", 0, 2), ("l1b", 1, 3), ("l1c", 2, 3), ("l2a", 0, 2), ("l2b", 1, 3), ("l2c", 2, 3)):
            cv.create_line(0, 0, 0, 0, fill=LIGHTS["working"][col], width=max(2, S(wd)), capstyle="round",
                           joinstyle="round", smooth=False, state="hidden", tags=(tag, "body"))
        ox = x0 + S(25)
        R = S(9)
        cv.create_oval(ox - R, my - R, ox + R, my + R, outline="#3a3d48", width=max(2, S(2)), state="hidden",
                       tags=("orb_ring", "body"))
        cv.create_arc(ox - R, my - R, ox + R, my + R, start=0, extent=110, style="arc", outline=ACCENT,
                      width=max(2, S(3)), state="hidden", tags=("orb_arc", "body"))
        cv.create_oval(ox - S(5), my - S(5), ox + S(5), my + S(5), fill=MODES["idle"], outline="", tags=("orb_dot", "body"))
        # at rest the mark is the logo in small: a silver octagon mirror, and in it two uneven eyes and a crooked smile
        k = R * 0.4142
        cv.create_polygon(ox - k, my - R, ox + k, my - R, ox + R, my - k, ox + R, my + k, ox + k, my + R, ox - k, my + R,
                          ox - R, my + k, ox - R, my - k, fill="#bccbf1", outline="#e3e8f0", width=max(2, S(2)),
                          state="hidden", tags=("orb_logo", "body"))
        cv.create_line(ox - S(3), my - S(3), ox - S(3), my - S(1), fill="#121a36", width=max(2, S(2)),
                       capstyle="round", state="hidden", tags=("orb_logo", "body"))
        cv.create_line(ox + S(3), my - S(4), ox + S(3), my - S(1), fill="#121a36", width=max(2, S(2)),
                       capstyle="round", state="hidden", tags=("orb_logo", "body"))
        cv.create_line(ox - S(4), my + S(3), ox - S(1), my + S(5), ox + S(2), my + S(4), ox + S(4), my + S(2),
                       fill="#121a36", width=max(2, S(2)), capstyle="round", joinstyle="round", smooth=True,
                       state="hidden", tags=("orb_logo", "body"))
        cv.create_line(ox - S(4), my, ox - S(1), my + S(3), ox + S(4), my - S(3), fill="#ffffff", width=max(2, S(2)),
                       capstyle="round", joinstyle="round", state="hidden", tags=("orb_ok", "body"))
        cv.create_text(x0 + S(46), my, anchor="w", text=fit(text, f_state, pw - S(46) - S(10) - BAREA), fill="#ffffff",
                       font=f_state, tags=("body",))
        if hint:
            cv.create_text(x0 + S(46) + ws + S(12), my + S(1), anchor="w", fill="#9ca3af", font=f_detail, tags=("body",),
                           text=fit(hint, f_detail, max(0, pw - S(46) - ws - S(12) - S(10) - BAREA)))
        lw = max(1, S(2))
        mx = bx("mic")
        cv.create_oval(mx - br, my - br, mx + br, my + br, fill="#dc2626" if st["muted"] else BTN, outline="", tags=("mic",))
        if st["mic_live"] and not st["muted"]:           # listening: a dim green ring; hearing speech: a bright one
            g = S(2)
            cv.create_oval(mx - br - g, my - br - g, mx + br + g, my + br + g, tags=("mic",),
                           outline="#4ade80" if st["mic_hot"] else "#16a34a", width=max(1, S(2) if st["mic_hot"] else S(1)))
        _round_rect(cv, mx - S(3), my - S(8), mx + S(3), my + S(2), S(3), fill="#ffffff", outline="", tags=("mic",))
        cv.create_arc(mx - S(6), my - S(6), mx + S(6), my + S(5), start=180, extent=180, style="arc",
                      outline="#ffffff", width=lw, tags=("mic",))
        cv.create_line(mx, my + S(5), mx, my + S(8), fill="#ffffff", width=lw, tags=("mic",))
        if st["muted"]:
            cv.create_line(mx - S(7), my - S(7), mx + S(7), my + S(7), fill="#ffffff", width=max(2, S(2)), tags=("mic",))
        qx = bx("stop")
        cv.create_oval(qx - br, my - br, qx + br, my + br, fill=BTN, outline="", tags=("stop",))
        _round_rect(cv, qx - S(4), my - S(4), qx + S(4), my + S(4), S(2), fill="#ffffff", outline="", tags=("stop",))
        cx = bx("close")
        cv.create_oval(cx - br, my - br, cx + br, my + br, fill=BTN, outline="", tags=("close",))
        cv.create_line(cx - S(4), my - S(4), cx + S(4), my + S(4), fill="#ffffff", width=lw, capstyle="round", tags=("close",))
        cv.create_line(cx - S(4), my + S(4), cx + S(4), my - S(4), fill="#ffffff", width=lw, capstyle="round", tags=("close",))
        y = PH + GAP
        if sub:                                          # the chip: what Mirx is doing right now
            sx0 = (W - dw) // 2
            _pill(cv, sx0 + 1, y, sx0 + dw - 1, y + CHH, fill=GLASS2, outline=EDGE, tags=("sub",))
            cv.create_text(sx0 + S(16), y + CHH // 2, anchor="w", text="", fill="#e5e7eb", font=f_detail,
                           tags=("subtext", "sub"))
            y += CHH + GAP
        if widths:                                       # the buttons
            bx0 = (W - cw) // 2
            for i, (c, wd) in enumerate(zip(st["chips"], widths)):
                tag = f"chip{i}"
                _pill(cv, bx0 + 1, y, bx0 + wd - 1, y + BH, fill=GLASS2, outline=EDGE, tags=(tag, tag + "bg"))
                cv.create_text(bx0 + wd // 2, y + BH // 2, text=c["text"], fill="#ffffff", font=f_chip, tags=(tag,))
                cv.tag_bind(tag, "<Enter>", lambda e, t=tag: cv.itemconfigure(t + "bg", fill=HOVER, outline=HOVER))
                cv.tag_bind(tag, "<Leave>", lambda e, t=tag: cv.itemconfigure(t + "bg", fill=GLASS2, outline=EDGE))
                cv.tag_bind(tag, "<Button-1>", lambda e, cid=c["id"]: (emit({"event": "chip", "id": cid}),
                                                                     root.after(40, hand_back)))
                bx0 += wd + GAP
        animate()

    def animate() -> None:
        """One frame: the lights round the edge, the mark at the left end, the chip's words."""
        ph, mode = st["phase"], st["mode"]
        pts = st["path"]
        n = len(pts)
        lit = mode in LIGHTS and n > 8
        for group, offset in (("l1", 0), ("l2", n // 2)):
            for part, frac in (("a", 1.0), ("b", 0.55), ("c", 0.18)):
                tag = group + part
                if not lit:
                    cv.itemconfigure(tag, state="hidden")
                    continue
                head = (ph * 2 + offset) % n
                length = max(3, int(n * 0.17 * frac))
                flat: list[float] = []
                for j in range(length, -1, -1):
                    x, y = pts[(head - j) % n]
                    flat += [x, y]
                cv.coords(tag, *flat)
                cv.itemconfigure(tag, state="normal", fill=LIGHTS[mode]["abc".index(part)])
        colour = MODES["muted"] if st["muted"] and mode in ("listening", "idle", "muted") else MODES.get(mode, MODES["idle"])
        spin = mode in LIGHTS
        logo = mode == "idle" and not st["muted"]
        cv.itemconfigure("orb_logo", state="normal" if logo else "hidden")
        cv.itemconfigure("orb_ring", state="normal" if spin else "hidden")
        cv.itemconfigure("orb_arc", state="normal" if spin else "hidden")
        cv.itemconfigure("orb_ok", state="normal" if mode == "done" else "hidden")
        if spin:
            cv.itemconfigure("orb_arc", start=(-ph * 14) % 360, outline=LIGHTS[mode][1])
            cv.itemconfigure("orb_dot", state="hidden")
        else:
            ox = st["px0"] + S(25)
            beat = 0.5 + 0.5 * math.sin(ph / 5.0)
            rad = S(8) if mode == "done" else (S(4) + S(3) * beat if mode in ("paused", "listening") and not st["muted"] else S(5))
            cv.coords("orb_dot", ox - rad, my - rad, ox + rad, my + rad)
            cv.itemconfigure("orb_dot", state="hidden" if logo else "normal", fill=colour)
        if st["sub"]:
            if st["sub_n"] < len(st["sub"]):
                st["sub_n"] = min(len(st["sub"]), st["sub_n"] + max(2, len(st["sub"]) // 9))
            dots = "." * ((ph // 9) % 4) if spin and st["sub_n"] >= len(st["sub"]) else ""
            cv.itemconfigure("subtext", text=st["sub"][:st["sub_n"]] + dots)

    def tick() -> None:
        st["phase"] += 1
        if st["handover"] and st["shown"]:               # step aside for another program's pill
            t0, t1 = st["handover"]
            seen, now = _other_pill_on_screen(), time.time()
            if seen and t1 > now + 0.10:
                st["handover"] = (t0, now + 0.10)        # the other pill is up: stay until it has painted
            elif now >= t1 or (seen is None and now >= t0 + 0.35):
                st["handover"] = None
                set_shown(False)
        if st["note_text"] and time.time() >= st["note_until"]:
            st["note_text"] = ""
            draw()                                       # the note is over: back to the state's own detail
        elif st["shown"]:
            animate()
        root.after(33, tick)

    def clear_detail() -> None:
        st["clear_job"] = None
        st["detail"] = ""
        st["wmode"] = None
        draw()

    def set_state(text: str, detail: str, mode: str, detail_ms: int = 0) -> None:
        if st["clear_job"] is not None:
            root.after_cancel(st["clear_job"])
            st["clear_job"] = None
        st["text"], st["detail"], st["mode"] = text, detail, mode
        draw()
        if detail and detail_ms > 0:
            st["clear_job"] = root.after(int(detail_ms), clear_detail)

    def set_muted(on: bool, tell: bool) -> None:
        st["muted"] = bool(on)
        draw()
        if tell:
            emit({"event": "mute", "on": bool(on)})

    cv.tag_bind("mic", "<Button-1>", lambda e: (set_muted(not st["muted"], True), root.after(40, hand_back)))
    cv.tag_bind("stop", "<Button-1>", lambda e: (emit({"event": "stop"}), root.after(40, hand_back)))
    cv.tag_bind("close", "<Button-1>", lambda e: emit({"event": "quit"}))

    def drag_start(e):
        st["drag"] = (e.x_root - root.winfo_x(), e.y_root - root.winfo_y())

    def drag_move(e):
        if st["drag"]:
            nx = e.x_root - st["drag"][0]
            root.geometry(f"+{nx}+{e.y_root - st['drag'][1]}")
            st["cx"] = nx + st["W"] // 2

    cv.tag_bind("body", "<Button-1>", drag_start)
    cv.tag_bind("body", "<B1-Motion>", drag_move)
    cv.bind("<Button-3>", lambda e: emit({"event": "quit"}))     # right-click closes the strip too

    # ----- the note bubble -----
    bub = tk.Toplevel(root)
    bub.withdraw()
    bub.overrideredirect(True)
    bub.attributes("-topmost", True)
    bub.configure(bg=KEY)
    try:
        bub.attributes("-transparentcolor", KEY)
    except tk.TclError:
        pass
    try:
        bub.attributes("-alpha", 0.94)
    except tk.TclError:
        pass
    bcv = tk.Canvas(bub, bg=KEY, highlightthickness=0, bd=0)
    bcv.pack()
    RR = S(24)                                          # the ring's radius
    ring = tk.Toplevel(root)
    ring.withdraw()
    ring.overrideredirect(True)
    ring.attributes("-topmost", True)
    ring.configure(bg=KEY)
    try:
        ring.attributes("-transparentcolor", KEY)
    except tk.TclError:
        pass
    rcv = tk.Canvas(ring, width=2 * RR + S(8), height=2 * RR + S(8), bg=KEY, highlightthickness=0, bd=0)
    rcv.pack()
    rcv.create_oval(S(4), S(4), 2 * RR + S(4), 2 * RR + S(4), outline=ACCENT, width=max(2, S(3)))
    rcv.create_oval(RR + S(1), RR + S(1), RR + S(7), RR + S(7), fill=ACCENT, outline="")
    note = {"shown_at": 0.0, "pending": None, "hide_job": None, "styled": False, "ring_styled": False}

    def show_note(text: str, x, y, ms: int, tx=None, ty=None) -> None:
        pad, wrap, tail = S(12), S(250), S(10)
        aimed = tx is not None and ty is not None
        st["note_text"], st["note_until"] = text, time.time() + max(600, int(ms)) / 1000.0
        draw()                                          # the chip under the pill says it too
        if (x is None or y is None) and not aimed:      # no place of its own: the chip carries it, not a second box
            bub.withdraw()
            ring.withdraw()
            note["shown_at"] = time.time()
            if note["hide_job"] is not None:
                root.after_cancel(note["hide_job"])
            note["hide_job"] = root.after(max(600, int(ms)), hide_note)
            return
        bcv.delete("all")
        tid = bcv.create_text(0, 0, anchor="nw", text=text, fill="#ffffff", font=f_note, width=wrap)
        x1, y1, x2, y2 = bcv.bbox(tid)
        bw, bh = (x2 - x1) + 2 * pad, (y2 - y1) + 2 * pad
        if x is None or y is None:
            if aimed:                                   # beside the ring: right of it, or left when there is no room
                gx = int(tx) + RR + S(8)
                if gx + bw + tail > sw - S(4):
                    gx = int(tx) - RR - S(8) - bw - tail
                gy = int(ty) - bh // 2
            else:
                gx = root.winfo_x() + (st["W"] - bw) // 2
                gy = root.winfo_y() + st["H"] + S(10) if root.winfo_y() < sh // 2 else root.winfo_y() - bh - S(10)
        else:
            gx, gy = int(x), int(y) - bh // 2
        side = None
        if aimed:
            side = "left" if int(tx) < gx + bw // 2 else "right"
        tw = bw + (tail if side else 0)
        gx = min(max(S(4), gx), sw - tw - S(4))
        gy = min(max(S(4), gy), sh - bh - S(48))
        ox = tail if side == "left" else 0
        bcv.configure(width=tw, height=bh)
        bcv.coords(tid, ox + pad, pad)
        box = _round_rect(bcv, ox + 1, 1, ox + bw - 1, bh - 1, S(14), fill=GLASS, outline=EDGE)
        bcv.tag_lower(box)
        if side:                                        # the pointer, at the target's height
            ay = min(max(S(16), int(ty) - gy), bh - S(16))
            if side == "left":
                bcv.create_polygon(ox + 2, ay - S(7), 0, ay, ox + 2, ay + S(7), fill=GLASS, outline=EDGE)
            else:
                bcv.create_polygon(bw - 2, ay - S(7), bw + tail, ay, bw - 2, ay + S(7), fill=GLASS, outline=EDGE)
        bub.geometry(f"{tw}x{bh}+{gx}+{gy}")
        bub.deiconify()
        bub.lift()
        if not note["styled"]:
            bub.update_idletasks()
            _win_style(bub, click_through=True)
            note["styled"] = True
        if aimed:
            ring.geometry(f"+{int(tx) - RR - S(4)}+{int(ty) - RR - S(4)}")
            ring.deiconify()
            ring.lift()
            if not note["ring_styled"]:
                ring.update_idletasks()
                _win_style(ring, click_through=True)
                note["ring_styled"] = True
        else:
            ring.withdraw()
        note["shown_at"] = time.time()
        if note["hide_job"] is not None:
            root.after_cancel(note["hide_job"])
        note["hide_job"] = root.after(max(600, int(ms)), hide_note)

    def hide_note() -> None:
        note["hide_job"] = None
        note["pending"] = None
        bub.withdraw()
        ring.withdraw()

    def flush_pending() -> None:
        p, note["pending"] = note["pending"], None
        if p:
            show_note(*p)

    def want_note(text: str, x, y, ms: int, tx=None, ty=None) -> None:
        wait = MIN_DWELL_MS - (time.time() - note["shown_at"]) * 1000.0
        if bub.state() != "withdrawn" and wait > 0:
            first = note["pending"] is None
            note["pending"] = (text, x, y, ms, tx, ty)   # only the newest waiting note is kept
            if first:
                root.after(int(wait) + 5, flush_pending)
        else:
            show_note(text, x, y, ms, tx, ty)

    # ----- input -----
    q: "queue.Queue" = queue.Queue()

    def reader() -> None:
        try:
            for line in sys.stdin:
                line = line.strip()
                if not line:
                    continue
                try:
                    q.put(json.loads(line))
                except Exception:  # noqa: BLE001
                    continue
        finally:
            q.put({"op": "quit"})                       # the parent went away: so do we

    threading.Thread(target=reader, daemon=True).start()
    threading.Thread(target=_hotkeys, args=(q,), daemon=True).start()

    def poll() -> None:
        try:
            while True:
                m = q.get_nowait()
                op = m.get("op")
                if op == "state":
                    set_state(str(m.get("text") or ""), str(m.get("detail") or ""), str(m.get("mode") or "working"),
                              int(m.get("detail_ms") or 0))
                elif op == "note":
                    want_note(str(m.get("text") or ""), m.get("x"), m.get("y"), int(m.get("ms") or 3500),
                              m.get("tx"), m.get("ty"))
                elif op == "hide":
                    if note["hide_job"] is not None:
                        root.after_cancel(note["hide_job"])
                    hide_note()
                    if st["note_text"]:
                        st["note_text"] = ""
                        draw()
                elif op == "mute":
                    set_muted(bool(m.get("on")), False)
                elif op == "chips":
                    items = m.get("items") if isinstance(m.get("items"), list) else []
                    st["chips"] = [{"id": str(i.get("id")), "text": str(i.get("text") or "")[:40]}
                                   for i in items if isinstance(i, dict) and i.get("text")][:6]
                    draw()
                elif op == "mic":
                    live, hot = bool(m.get("live")), bool(m.get("hot"))
                    if (live, hot) != (st["mic_live"], st["mic_hot"]):
                        st["mic_live"], st["mic_hot"] = live, hot
                        draw()
                elif op == "handover":
                    now = time.time()
                    st["handover"] = (now, now + max(100, int(m.get("ms") or 900)) / 1000.0)
                elif op == "show":
                    st["handover"] = None
                    set_shown(bool(m.get("on", True)))
                elif op == "avoid":
                    ax, ay, aw, ah = (int(m.get(k) or 0) for k in ("x", "y", "w", "h"))
                    wx, wy = root.winfo_x(), root.winfo_y()
                    full = PH + 2 * GAP + CHH                    # room for the chip under the pill as well
                    if wx < ax + aw and wx + st["W"] > ax and wy < ay + ah and wy + full > ay:
                        below, above = ay + ah + S(10), ay - full - S(10)
                        ny = below if below + full <= sh - S(48) else (above if above >= 0 else sh - S(48) - full - S(10))
                        root.geometry(f"+{wx}+{ny}")
                elif op == "where":
                    rx, ry = root.winfo_rootx(), root.winfo_rooty()
                    emit({"event": "geometry", "pill": [rx + st["px0"], ry, st["w"], PH],
                          "mic": [rx + bx("mic"), ry + my, br],
                          "stop": [rx + bx("stop"), ry + my, br], "close": [rx + bx("close"), ry + my, br],
                          "muted": st["muted"], "hotkeys": st["hot"], "pid": os.getpid(),
                          "window": [rx, ry, st["W"], st["H"]], "chip": st["sub"], "buttons": [c["id"] for c in st["chips"]],
                          "note": None if bub.state() == "withdrawn" else
                          [bub.winfo_rootx(), bub.winfo_rooty(), bub.winfo_width(), bub.winfo_height()],
                          "ring": None if ring.state() == "withdrawn" else
                          [ring.winfo_rootx() + RR + S(4), ring.winfo_rooty() + RR + S(4), RR]})
                elif op == "_hotreg":
                    st["hot"] = {"mute": bool(m.get("mute")), "stop": bool(m.get("stop"))}
                    emit({"event": "hotkeys", **st["hot"]})
                elif op == "_hot":
                    if m.get("id") == 1:
                        set_muted(not st["muted"], True)
                    elif m.get("id") == 2:
                        emit({"event": "stop"})
                elif op == "quit":
                    root.destroy()
                    return
        except queue.Empty:
            pass
        root.after(25, poll)

    root.update_idletasks()
    _win_style(root, click_through=False)
    set_state("Mirx", "", "idle")
    emit({"event": "ready", "pid": os.getpid()})
    last_other = {"app": prev_front}

    def remember_front() -> None:
        try:
            if sys.platform == "darwin":
                from AppKit import NSWorkspace
                f = NSWorkspace.sharedWorkspace().frontmostApplication()
                if f is not None and int(f.processIdentifier()) != os.getpid():
                    last_other["app"] = f
        except Exception:  # noqa: BLE001
            pass
        root.after(250, remember_front)

    def hand_back() -> None:
        _mac_give_front_back(last_other["app"])

    root.after(60, hand_back)                            # the pill has just appeared: the person's app stays front
    root.after(250, remember_front)
    root.after(25, poll)
    root.after(33, tick)
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(serve() if "--serve" in sys.argv else 0)
