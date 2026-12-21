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
    out:  {"event": "ready", "pid": 1234}   {"event": "hotkeys", "mute": true, "stop": true}
          {"event": "mute", "on": true}   {"event": "stop"}   {"event": "quit"}   {"event": "geometry", ...}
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
        if not enabled or sys.platform != "win32" or os.environ.get("MIRX_OVERLAY", "1").strip().lower() in (
                "0", "off", "false", "no"):
            return
        src = str(Path(__file__).resolve().parents[1])
        env = dict(os.environ)
        env["PYTHONPATH"] = src + os.pathsep + env.get("PYTHONPATH", "")
        try:
            self.proc = subprocess.Popen([sys.executable, "-m", "mirx.overlay", "--serve"],
                                         stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                         stderr=subprocess.DEVNULL, text=True, encoding="utf-8", env=env,
                                         creationflags=0x08000000)       # no console window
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

    def where(self, timeout: float = 1.5) -> dict | None:
        """Where the strip and its buttons are on the screen, in screen pixels (for tests and for
        keeping other things out of its way). Returns None at once when the overlay is off."""
        if self.proc is None:
            return None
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


def serve() -> int:
    import tkinter as tk
    import tkinter.font as tkfont
    if sys.platform == "win32":
        import ctypes
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except Exception:  # noqa: BLE001
            pass
    root = tk.Tk()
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
    f_state = tkfont.Font(family="Segoe UI", size=-S(15), weight="bold")
    f_detail = tkfont.Font(family="Segoe UI", size=-S(12))
    f_note = tkfont.Font(family="Segoe UI", size=-S(15), weight="bold")

    def emit(obj: dict) -> None:
        try:
            sys.stdout.write(json.dumps(obj) + "\n")
            sys.stdout.flush()
        except Exception:  # noqa: BLE001
            pass

    # ----- the pill -----
    GLASS, EDGE, BTN, ACCENT = "#17181c", "#6b7280", "#34363d", "#60a5fa"
    PWMAX, PWMIN, PH = S(430), S(150), S(40)
    br, BSTEP, BAREA = S(12), S(31), S(104)            # button radius, spacing, room for the three
    my = PH // 2
    py = S(8)
    if os.environ.get("MIRX_OVERLAY_POS", "top").lower() == "bottom":      # e.g. when another strip owns the top
        py = sh - S(48) - PH - S(10)
    st = {"muted": False, "mode": "idle", "drag": None, "w": PWMIN, "cx": sw // 2, "text": "Mirx", "detail": "",
          "wmode": None, "clear_job": None, "hot": {"mute": False, "stop": False}}
    root.geometry(f"{PWMIN}x{PH}+{sw // 2 - PWMIN // 2}+{py}")
    try:
        root.attributes("-alpha", float(os.environ.get("MIRX_OVERLAY_ALPHA", "0.86")))   # see-through glass
    except (tk.TclError, ValueError):
        pass
    cv = tk.Canvas(root, width=PWMAX, height=PH, bg=KEY, highlightthickness=0, bd=0)
    cv.pack()

    def bx(name: str) -> int:
        return st["w"] - S(22) - BSTEP * {"close": 0, "stop": 1, "mic": 2}[name]

    def draw() -> None:
        """Lay the pill out again: only as wide as its words, buttons at the right end."""
        text, detail, mode = st["text"], st["detail"], st["mode"]
        ws = f_state.measure(text)
        need = S(34) + ws + ((S(10) + f_detail.measure(detail)) if detail else 0) + S(10) + BAREA
        w = min(PWMAX, max(PWMIN, need))
        if st["wmode"] == (mode, text) and w < st["w"]:
            w = st["w"]                                  # same state: never shrink under changing words
        st["wmode"] = (mode, text)
        if w != st["w"]:
            st["w"] = w
            root.geometry(f"{w}x{PH}+{min(max(0, st['cx'] - w // 2), sw - w)}+{root.winfo_y()}")
        cv.delete("all")
        _round_rect(cv, 1, 1, w - 1, PH - 1, PH // 2, fill=GLASS, outline=EDGE, tags=("body",))
        cv.create_line(PH // 2, 2, w - PH // 2, 2, fill="#9ca3af", tags=("body",))       # the light top edge
        colour = MODES["muted"] if st["muted"] and mode in ("listening", "idle", "muted") else MODES.get(mode, MODES["idle"])
        cv.create_oval(S(14), my - S(5), S(24), my + S(5), fill=colour, outline="", tags=("body",))
        cv.create_text(S(34), my, anchor="w", text=text, fill="#ffffff", font=f_state, tags=("body",))
        room = max(0, (w - BAREA - S(10)) - (S(34) + ws + S(10)))
        shown = detail
        while shown and f_detail.measure(shown) > room:
            shown = shown[:-2]
        if shown != detail:
            shown = shown[:-1] + "…" if shown else ""
        cv.create_text(S(34) + ws + S(10), my + S(1), anchor="w", text=shown, fill="#c4c4cc", font=f_detail,
                       tags=("body",))
        lw = max(1, S(2))
        mx = bx("mic")
        cv.create_oval(mx - br, my - br, mx + br, my + br, fill="#dc2626" if st["muted"] else BTN, outline="", tags=("mic",))
        cv.create_oval(mx - S(3), my - S(7), mx + S(3), my + S(2), fill="#ffffff", outline="", tags=("mic",))
        cv.create_arc(mx - S(6), my - S(5), mx + S(6), my + S(5), start=180, extent=180, style="arc",
                      outline="#ffffff", width=lw, tags=("mic",))
        cv.create_line(mx, my + S(5), mx, my + S(8), fill="#ffffff", width=lw, tags=("mic",))
        if st["muted"]:
            cv.create_line(mx - S(7), my - S(7), mx + S(7), my + S(7), fill="#ffffff", width=max(2, S(2)), tags=("mic",))
        qx = bx("stop")
        cv.create_oval(qx - br, my - br, qx + br, my + br, fill=BTN, outline="", tags=("stop",))
        cv.create_rectangle(qx - S(4), my - S(4), qx + S(4), my + S(4), fill="#ffffff", outline="", tags=("stop",))
        cx = bx("close")
        cv.create_oval(cx - br, my - br, cx + br, my + br, fill=BTN, outline="", tags=("close",))
        cv.create_line(cx - S(4), my - S(4), cx + S(4), my + S(4), fill="#ffffff", width=lw, tags=("close",))
        cv.create_line(cx - S(4), my + S(4), cx + S(4), my - S(4), fill="#ffffff", width=lw, tags=("close",))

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

    cv.tag_bind("mic", "<Button-1>", lambda e: set_muted(not st["muted"], True))
    cv.tag_bind("stop", "<Button-1>", lambda e: emit({"event": "stop"}))
    cv.tag_bind("close", "<Button-1>", lambda e: emit({"event": "quit"}))

    def drag_start(e):
        st["drag"] = (e.x_root - root.winfo_x(), e.y_root - root.winfo_y())

    def drag_move(e):
        if st["drag"]:
            nx = e.x_root - st["drag"][0]
            root.geometry(f"+{nx}+{e.y_root - st['drag'][1]}")
            st["cx"] = nx + st["w"] // 2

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
                gx = root.winfo_x() + (st["w"] - bw) // 2
                gy = root.winfo_y() + PH + S(10) if root.winfo_y() < sh // 2 else root.winfo_y() - bh - S(10)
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
                elif op == "mute":
                    set_muted(bool(m.get("on")), False)
                elif op == "avoid":
                    ax, ay, aw, ah = (int(m.get(k) or 0) for k in ("x", "y", "w", "h"))
                    wx, wy = root.winfo_x(), root.winfo_y()
                    if wx < ax + aw and wx + st["w"] > ax and wy < ay + ah and wy + PH > ay:
                        below, above = ay + ah + S(10), ay - PH - S(10)
                        ny = below if below + PH <= sh - S(48) else (above if above >= 0 else sh - S(48) - PH - S(10))
                        root.geometry(f"+{wx}+{ny}")
                elif op == "where":
                    rx, ry = root.winfo_rootx(), root.winfo_rooty()
                    emit({"event": "geometry", "pill": [rx, ry, st["w"], PH], "mic": [rx + bx("mic"), ry + my, br],
                          "stop": [rx + bx("stop"), ry + my, br], "close": [rx + bx("close"), ry + my, br],
                          "muted": st["muted"], "hotkeys": st["hot"], "pid": os.getpid(),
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
    root.after(25, poll)
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(serve() if "--serve" in sys.argv else 0)
