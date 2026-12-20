"""On-screen overlay for the Windows laptop: the strip you watch while Mirx works.

A small always-on-top pill at the top of the screen says what Mirx is doing and carries two buttons:
the microphone (mute / unmute; also Ctrl+Alt+M) and stop (also Ctrl+Alt+S). Notes appear beside the
place the agent is working. The pill can be dragged; a right-click closes it; MIRX_OVERLAY_POS=bottom
starts it at the bottom. Neither the pill nor a note ever takes the keyboard focus, and notes let
mouse clicks through, so they cannot get in the way of the agent's own mouse.

The overlay is its own process (`python -m mirx.overlay --serve`): JSON lines in on stdin, events
out on stdout. `Overlay` is the client the rest of Mirx uses; off Windows, or with no display, it
does nothing.

    in:   {"op": "state", "text": "Working", "detail": "Outlining the head", "mode": "working"}
          {"op": "note", "text": "...", "x": 1500, "y": 640, "ms": 3500}     (screen pixels)
          {"op": "hide"}   {"op": "mute", "on": true}   {"op": "avoid", "x": .., "y": .., "w": .., "h": ..}   {"op": "quit"}
    out:  {"event": "ready"}   {"event": "mute", "on": true}   {"event": "stop"}   {"event": "quit"}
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
        self._geo = threading.Event()
        self.on_event = on_event
        self.proc = None
        self._lock = threading.Lock()
        if not enabled or sys.platform != "win32" or os.environ.get("MIRX_OVERLAY", "1") == "0":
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
                    self.ready.set()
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

    def state(self, text: str, detail: str = "", mode: str = "working") -> None:
        self._send({"op": "state", "text": str(text)[:40], "detail": str(detail)[:80], "mode": mode})

    def note(self, text: str, at: tuple[int, int] | None = None, ms: int = 3500) -> None:
        msg = {"op": "note", "text": str(text)[:220], "ms": int(ms)}
        if at is not None:
            msg["x"], msg["y"] = int(at[0]), int(at[1])
        self._send(msg)

    def hide(self) -> None:
        self._send({"op": "hide"})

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
    u.RegisterHotKey(None, 1, mods, 0x4D)              # M: mute / unmute
    u.RegisterHotKey(None, 2, mods, 0x53)              # S: stop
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
    PW, PH = S(430), S(46)
    px, py = (sw - PW) // 2, S(8)
    if os.environ.get("MIRX_OVERLAY_POS", "top").lower() == "bottom":      # e.g. when another strip owns the top
        py = sh - S(48) - PH - S(10)
    root.geometry(f"{PW}x{PH}+{px}+{py}")
    cv = tk.Canvas(root, width=PW, height=PH, bg=KEY, highlightthickness=0, bd=0)
    cv.pack()
    _round_rect(cv, 1, 1, PW - 1, PH - 1, S(22), fill="#1f1f23", outline="#3f3f46", tags=("body",))
    dot = cv.create_oval(S(16), PH // 2 - S(6), S(28), PH // 2 + S(6), fill=MODES["idle"], outline="")
    t_state = cv.create_text(S(38), PH // 2, anchor="w", text="Mirx", fill="#ffffff", font=f_state, tags=("body",))
    t_detail = cv.create_text(S(38), PH // 2, anchor="w", text="", fill="#a1a1aa", font=f_detail, tags=("body",))
    # microphone button
    mx, my, br = PW - S(74), PH // 2, S(15)
    mic_bg = cv.create_oval(mx - br, my - br, mx + br, my + br, fill="#3f3f46", outline="", tags=("mic",))
    cv.create_oval(mx - S(4), my - S(9), mx + S(4), my + S(3), fill="#ffffff", outline="", tags=("mic",))
    cv.create_arc(mx - S(7), my - S(6), mx + S(7), my + S(7), start=180, extent=180, style="arc",
                  outline="#ffffff", width=max(1, S(2)), tags=("mic",))
    cv.create_line(mx, my + S(7), mx, my + S(11), fill="#ffffff", width=max(1, S(2)), tags=("mic",))
    slash = cv.create_line(mx - S(9), my - S(9), mx + S(9), my + S(9), fill="#ffffff", width=max(2, S(3)),
                           state="hidden", tags=("mic",))
    # stop button
    qx = PW - S(32)
    cv.create_oval(qx - br, my - br, qx + br, my + br, fill="#3f3f46", outline="", tags=("stop",))
    cv.create_rectangle(qx - S(5), my - S(5), qx + S(5), my + S(5), fill="#ffffff", outline="", tags=("stop",))

    st = {"muted": False, "mode": "idle", "drag": None}

    def set_state(text: str, detail: str, mode: str) -> None:
        st["mode"] = mode
        cv.itemconfigure(dot, fill=MODES["muted"] if st["muted"] and mode in ("listening", "idle") else
                         MODES.get(mode, MODES["idle"]))
        cv.itemconfigure(t_state, text=text)
        x2 = cv.bbox(t_state)[2] if text else S(38)
        room = max(0, (PW - S(98)) - (x2 + S(10)))
        shown = detail
        while shown and f_detail.measure(shown) > room:
            shown = shown[:-2]
        cv.coords(t_detail, x2 + S(10), PH // 2 + S(1))
        cv.itemconfigure(t_detail, text=shown if shown == detail else (shown[:-1] + "…" if shown else ""))

    def set_muted(on: bool, tell: bool) -> None:
        st["muted"] = bool(on)
        cv.itemconfigure(mic_bg, fill="#dc2626" if on else "#3f3f46")
        cv.itemconfigure(slash, state="normal" if on else "hidden")
        if st["mode"] in ("listening", "idle", "muted"):
            cv.itemconfigure(dot, fill=MODES["muted"] if on else MODES.get(st["mode"], MODES["idle"]))
        if tell:
            emit({"event": "mute", "on": bool(on)})

    cv.tag_bind("mic", "<Button-1>", lambda e: set_muted(not st["muted"], True))
    cv.tag_bind("stop", "<Button-1>", lambda e: emit({"event": "stop"}))

    def drag_start(e):
        st["drag"] = (e.x_root - root.winfo_x(), e.y_root - root.winfo_y())

    def drag_move(e):
        if st["drag"]:
            root.geometry(f"+{e.x_root - st['drag'][0]}+{e.y_root - st['drag'][1]}")

    cv.tag_bind("body", "<Button-1>", drag_start)
    cv.tag_bind("body", "<B1-Motion>", drag_move)
    cv.bind("<Button-3>", lambda e: emit({"event": "quit"}))     # right-click closes the strip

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
    bcv = tk.Canvas(bub, bg=KEY, highlightthickness=0, bd=0)
    bcv.pack()
    note = {"shown_at": 0.0, "pending": None, "hide_job": None, "styled": False}

    def show_note(text: str, x, y, ms: int) -> None:
        pad, wrap = S(14), S(250)
        bcv.delete("all")
        tid = bcv.create_text(pad, pad, anchor="nw", text=text, fill="#111111", font=f_note, width=wrap)
        x1, y1, x2, y2 = bcv.bbox(tid)
        bw, bh = (x2 - x1) + 2 * pad, (y2 - y1) + 2 * pad
        bcv.configure(width=bw, height=bh)
        box = _round_rect(bcv, 1, 1, bw - 1, bh - 1, S(16), fill="#ffffff", outline="#d4d4d8")
        bcv.tag_lower(box)
        if x is None or y is None:
            gx = root.winfo_x() + (PW - bw) // 2
            gy = root.winfo_y() + PH + S(10) if root.winfo_y() < sh // 2 else root.winfo_y() - bh - S(10)
        else:
            gx, gy = int(x), int(y) - bh // 2
        gx = min(max(S(4), gx), sw - bw - S(4))
        gy = min(max(S(4), gy), sh - bh - S(48))
        bub.geometry(f"{bw}x{bh}+{gx}+{gy}")
        bub.deiconify()
        bub.lift()
        if not note["styled"]:
            bub.update_idletasks()
            _win_style(bub, click_through=True)
            note["styled"] = True
        note["shown_at"] = time.time()
        if note["hide_job"] is not None:
            root.after_cancel(note["hide_job"])
        note["hide_job"] = root.after(max(600, int(ms)), hide_note)

    def hide_note() -> None:
        note["hide_job"] = None
        note["pending"] = None
        bub.withdraw()

    def flush_pending() -> None:
        p, note["pending"] = note["pending"], None
        if p:
            show_note(*p)

    def want_note(text: str, x, y, ms: int) -> None:
        wait = MIN_DWELL_MS - (time.time() - note["shown_at"]) * 1000.0
        if bub.state() != "withdrawn" and wait > 0:
            first = note["pending"] is None
            note["pending"] = (text, x, y, ms)           # only the newest waiting note is kept
            if first:
                root.after(int(wait) + 5, flush_pending)
        else:
            show_note(text, x, y, ms)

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
                    set_state(str(m.get("text") or ""), str(m.get("detail") or ""), str(m.get("mode") or "working"))
                elif op == "note":
                    want_note(str(m.get("text") or ""), m.get("x"), m.get("y"), int(m.get("ms") or 3500))
                elif op == "hide":
                    if note["hide_job"] is not None:
                        root.after_cancel(note["hide_job"])
                    hide_note()
                elif op == "mute":
                    set_muted(bool(m.get("on")), False)
                elif op == "avoid":
                    ax, ay, aw, ah = (int(m.get(k) or 0) for k in ("x", "y", "w", "h"))
                    wx, wy = root.winfo_x(), root.winfo_y()
                    if wx < ax + aw and wx + PW > ax and wy < ay + ah and wy + PH > ay:
                        below, above = ay + ah + S(10), ay - PH - S(10)
                        ny = below if below + PH <= sh - S(48) else (above if above >= 0 else sh - S(48) - PH - S(10))
                        root.geometry(f"+{wx}+{ny}")
                elif op == "where":
                    rx, ry = root.winfo_rootx(), root.winfo_rooty()
                    emit({"event": "geometry", "pill": [rx, ry, PW, PH], "mic": [rx + mx, ry + my, br],
                          "stop": [rx + qx, ry + my, br], "muted": st["muted"]})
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
    emit({"event": "ready"})
    root.after(25, poll)
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(serve() if "--serve" in sys.argv else 0)
