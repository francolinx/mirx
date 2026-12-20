"""Bench for the strip's buttons and hotkeys: real mouse clicks and real key presses, many times.

    .venv\\Scripts\\python.exe scripts\\overlay_bench.py --loops 50

Each loop clicks the microphone button (or presses Ctrl+Alt+M) and waits for the strip to say it
toggled. A toggle must arrive exactly once per input and flip the state each time. Prints one RESULT
line of JSON: inputs, toggles seen, misses, doubles, wrong state, and the time from the input to the
strip's event (median, 95th percentile, worst). Also the stop button, the stop hotkey and, when the
strip has one, the close button. Nothing listens to the microphone here: only the strip runs.
Run it with no other strip open (a second strip cannot take the same hotkeys).
"""

from __future__ import annotations

import argparse
import ctypes
import json
import statistics
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from mirx.overlay import Overlay  # noqa: E402

u = ctypes.windll.user32 if sys.platform == "win32" else None


STRIP_PID = [0]


def on_strip(x: int, y: int) -> bool:
    """True when the window under this point belongs to the strip: a click is never sent anywhere else."""
    from ctypes import wintypes
    u.WindowFromPoint.restype = wintypes.HWND
    u.WindowFromPoint.argtypes = [wintypes.POINT]
    hwnd = u.WindowFromPoint(wintypes.POINT(int(x), int(y)))
    pid = wintypes.DWORD(0)
    u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return bool(STRIP_PID[0]) and pid.value == STRIP_PID[0]


def click(x: int, y: int) -> float:
    if not on_strip(x, y):
        raise RuntimeError("the strip is not under the click point")
    u.SetCursorPos(int(x), int(y))
    time.sleep(0.03)
    t = time.perf_counter()
    u.mouse_event(0x0002, 0, 0, 0, 0)
    time.sleep(0.02)
    u.mouse_event(0x0004, 0, 0, 0, 0)
    return t


def chord(vk: int) -> float:
    for k in (0x11, 0x12):                       # Ctrl, Alt down
        u.keybd_event(k, 0, 0, 0)
    time.sleep(0.01)
    t = time.perf_counter()
    u.keybd_event(vk, 0, 0, 0)
    time.sleep(0.02)
    u.keybd_event(vk, 0, 2, 0)
    for k in (0x12, 0x11):
        u.keybd_event(k, 0, 2, 0)
    return t


def stats(ms: list[float]) -> dict:
    if not ms:
        return {"n": 0}
    s = sorted(ms)
    return {"n": len(s), "median_ms": round(statistics.median(s), 1), "p95_ms": round(s[int(0.95 * (len(s) - 1))], 1),
            "worst_ms": round(s[-1], 1)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--loops", type=int, default=50)
    ap.add_argument("--gap-ms", type=int, default=350, help="pause between inputs")
    ap.add_argument("--shot", default="", help="save a picture of the strip's part of the screen here (PNG)")
    args = ap.parse_args()
    if u is None:
        print("RESULT " + json.dumps({"error": "Windows only"}))
        return 1
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:  # noqa: BLE001
        pass
    events: list[tuple[float, dict]] = []
    got = threading.Event()

    def on_event(ev: dict) -> None:
        events.append((time.perf_counter(), ev))
        if ev.get("event") in ("mute", "stop", "quit"):
            got.set()

    ov = Overlay(on_event=on_event)
    if not ov.alive or not ov.ready.wait(6.0):
        print("RESULT " + json.dumps({"error": "the strip did not start"}))
        return 1
    ov.state("Bench", "", "idle")
    time.sleep(0.4)
    geo = ov.where()
    if not geo:
        print("RESULT " + json.dumps({"error": "the strip did not say where it is"}))
        ov.close()
        return 1
    STRIP_PID[0] = int(geo.get("pid") or 0)
    hot = geo.get("hotkeys") or {}
    out: dict = {"geometry": {k: geo.get(k) for k in ("pill", "mic", "stop", "close")}, "hotkeys": hot}
    if not all(on_strip(geo[k][0], geo[k][1]) for k in ("mic", "stop", "close") if geo.get(k)):
        print("RESULT " + json.dumps({**out, "error": "the strip is not the top window at its own buttons"}))
        ov.close()
        return 1
    saved_cursor = None
    try:
        from ctypes import wintypes
        saved_cursor = wintypes.POINT()
        u.GetCursorPos(ctypes.byref(saved_cursor))
    except Exception:  # noqa: BLE001
        saved_cursor = None

    def run(kind: str, fire, expect: str) -> dict:
        lat, miss, double, wrong = [], 0, 0, 0
        state = bool(ov.muted)
        for _ in range(args.loops):
            n0 = len(events)
            got.clear()
            t0 = fire()
            ok = got.wait(1.5)
            time.sleep(args.gap_ms / 1000.0)
            new = [(t, e) for t, e in events[n0:] if e.get("event") == expect]
            if not ok or not new:
                miss += 1
                continue
            if len(new) > 1:
                double += 1
            lat.append((new[0][0] - t0) * 1000.0)
            if expect == "mute":
                state = not state
                if bool(new[-1][1].get("on")) != state:
                    wrong += 1
                    state = bool(new[-1][1].get("on"))
        return {"kind": kind, "inputs": args.loops, "seen": len(lat), "missed": miss, "double": double,
                "wrong_state": wrong, **stats(lat)}

    rows = []
    mx, my, _r = geo["mic"]
    rows.append(run("click microphone", lambda: click(mx, my), "mute"))
    if hot.get("mute"):                        # a chord is only pressed when the strip holds that hotkey
        rows.append(run("Ctrl+Alt+M", lambda: chord(0x4D), "mute"))
    sx, sy, _r = geo["stop"]
    rows.append(run("click stop", lambda: click(sx, sy), "stop"))
    if hot.get("stop"):
        rows.append(run("Ctrl+Alt+S", lambda: chord(0x53), "stop"))
    # the hint goes away by itself and the strip gets shorter
    ov.set_muted(True)
    ov.state("Muted", "Ctrl+Alt+M to unmute", "muted", detail_ms=1200)
    time.sleep(0.3)
    w_hint = (ov.where() or {}).get("pill", [0, 0, 0, 0])[2]
    time.sleep(1.4)
    w_short = (ov.where() or {}).get("pill", [0, 0, 0, 0])[2]
    out["muted_width_px"] = {"with_hint": w_hint, "after_hint": w_short}
    geo = ov.where() or geo
    mx, my, _r = geo["mic"]
    # a note that points at a thing: ring on the target, note beside it
    px, py, pw, ph = geo["pill"]
    ov.note("This is where I am working.", None, 2500, target=(px + pw // 2, py - 300))
    time.sleep(0.5)
    g2 = ov.where() or {}
    out["pointer_note"] = {"note": g2.get("note"), "ring": g2.get("ring"), "target": [px + pw // 2, py - 300]}
    # two clicks 70 ms apart: a double click must not leave the microphone in the wrong state
    before = bool(ov.muted)
    n0 = len(events)
    click(mx, my)
    time.sleep(0.07)
    click(mx, my)
    time.sleep(0.8)
    toggles = [e for _t, e in events[n0:] if e.get("event") == "mute"]
    out["double_click"] = {"toggles": len(toggles), "state_before": before, "state_after": bool(ov.muted)}
    if args.shot:
        try:
            import mss
            import mss.tools
            x, y, w, h = geo["pill"]
            with mss.mss() as sct:
                img = sct.grab({"left": max(0, x - 200), "top": max(0, y - 380), "width": w + 400, "height": h + 420})
                Path(args.shot).parent.mkdir(parents=True, exist_ok=True)
                mss.tools.to_png(img.rgb, img.size, output=args.shot)
            out["shot"] = args.shot
        except Exception as exc:  # noqa: BLE001
            out["shot_error"] = f"{type(exc).__name__}: {exc}"[:160]
    geo = ov.where() or geo
    if geo.get("close"):
        cx, cy, _r = geo["close"]
        n0 = len(events)
        got.clear()
        t0 = click(cx, cy)
        ok = got.wait(1.5)
        q = [(t, e) for t, e in events[n0:] if e.get("event") == "quit"]
        out["close_button"] = {"closed": bool(ok and q), "ms": round((q[0][0] - t0) * 1000.0, 1) if q else None}
    if saved_cursor is not None:
        u.SetCursorPos(saved_cursor.x, saved_cursor.y)
    out["rows"] = rows
    out["ok"] = all(r["missed"] == 0 and r["double"] == 0 and r["wrong_state"] == 0 for r in rows)
    ov.close()
    print("RESULT " + json.dumps(out), flush=True)
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
