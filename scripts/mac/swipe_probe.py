"""M-P1 proof on a real display: launch our own test window (scripts/mac/click_window.py), send
20 hardware-level swipes (hardware_drag, 60 ms hold, 12 dragged steps) at known window points and
read back what the window received (start, end, distance, duration).

Run: .venv/bin/python scripts/mac/swipe_probe.py [--swipes 20] [--hold 60]
Writes runs/swipe_probe.json and prints a one-line summary.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import statistics
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
RUNS = ROOT / "runs"
sys.path.insert(0, str(ROOT / "src"))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--swipes", type=int, default=20)
    ap.add_argument("--hold", type=int, default=60)
    args = ap.parse_args()
    RUNS.mkdir(exist_ok=True)
    log_path = RUNS / "swipe_probe.jsonl"
    ready_path = RUNS / "swipe_probe_ready.json"
    for p in (log_path, ready_path):
        if p.exists():
            p.unlink()

    from mirx.agents.mac_ax import PyObjCBackend
    backend = PyObjCBackend()
    if not backend.trusted():
        print("FAIL: Accessibility not granted to this Python")
        return 2
    proc = subprocess.Popen([sys.executable, str(ROOT / "scripts/mac/click_window.py"), str(log_path), str(ready_path)])
    try:
        end = time.time() + 15
        while time.time() < end and not ready_path.exists():
            time.sleep(0.05)
        if not ready_path.exists():
            print("FAIL: test window did not become ready")
            return 2
        ready = json.loads(ready_path.read_text())
        pid = int(proc.pid)
        time.sleep(0.4)
        rf = ready["frame_top_left"]
        wins = [w for w in backend.cg_windows(pid) if w["layer"] == 0
                and abs(w["x"] - rf[0]) <= 2 and abs(w["y"] - rf[1]) <= 2 and abs(w["w"] - rf[2]) <= 2]
        frame = (wins[0]["x"], wins[0]["y"], wins[0]["w"], wins[0]["h"]) if wins else tuple(rf)
        w, h = frame[2], frame[3]

        # refusal checks with the real backend (nothing is posted)
        refusals = {}
        for name, kw in (
            ("unowned", dict(owned=False)),
            ("start_outside", dict(owned=True, frame=frame, x1=frame[0] - 20, y1=frame[1] + 40,
                                   x2=frame[0] + w / 2, y2=frame[1] + h / 2)),
            ("end_outside", dict(owned=True, frame=frame, x1=frame[0] + w / 2, y1=frame[1] + h / 2,
                                 x2=frame[0] + w + 50, y2=frame[1] + h / 2)),
        ):
            try:
                backend.hardware_drag(pid, kw.pop("x1", frame[0] + 10), kw.pop("y1", frame[1] + 10),
                                      kw.pop("x2", frame[0] + w / 2), kw.pop("y2", frame[1] + h / 2),
                                      hold_ms=args.hold, **kw)
                refusals[name] = "NOT REFUSED"
            except RuntimeError as exc:
                refusals[name] = str(exc)

        # 20 swipes: alternate finger-up (content moves down) and finger-down (content moves up),
        # at three x positions; each from 72% to 28% of the window height (or the reverse).
        plans = []
        for i in range(args.swipes):
            cx = 60.0 + (i % 3) * (w - 120.0) / 2.0
            up = (i % 2 == 0)
            y_from, y_to = (h * 0.72, h * 0.28) if up else (h * 0.28, h * 0.72)
            plans.append((round(cx, 1), round(y_from, 1), round(cx, 1), round(y_to, 1)))
        t0 = time.time()
        times = []
        for x1, y1, x2, y2 in plans:
            ts = time.perf_counter()
            backend.hardware_drag(pid, frame[0] + x1, frame[1] + y1, frame[0] + x2, frame[1] + y2,
                                  frame=frame, owned=True, hold_ms=args.hold)
            times.append((time.perf_counter() - ts) * 1000.0)
            time.sleep(0.08)
        time.sleep(0.5)
        rows = []
        if log_path.exists():
            rows = [json.loads(line) for line in log_path.read_text().splitlines() if line.strip()]
        drags = [r for r in rows if r.get("kind") == "drag"]
        hits = 0
        distances = []
        for (x1, y1, x2, y2), row in zip(plans, drags):
            want_dy = y2 - y1
            want_dx = x2 - x1
            right_way = (row["dy"] * want_dy > 0) and abs(row["dx"] - want_dx) <= 8.0
            far = abs(abs(row["dy"]) - abs(want_dy)) <= 12.0 and abs(row["dx"]) <= 8.0
            if right_way and far:
                hits += 1
                distances.append(abs(row["dy"]))
        out = {"swipes_sent": len(plans), "drag_rows": len(drags), "hits": hits,
               "median_ms": round(statistics.median(times), 1) if times else None,
               "p90_ms": round(sorted(times)[int(0.9 * (len(times) - 1))], 1) if times else None,
               "median_distance_points": round(statistics.median(distances), 1) if distances else None,
               "requested_distance_points": round(h * 0.44, 1),
               "window_frame_points": list(frame), "display_scale": ready.get("scale"),
               "seconds": round(time.time() - t0, 2), "refusals": refusals}
        (RUNS / "swipe_probe.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
        print(json.dumps(out))
        return 0 if hits == len(plans) and all("refused" in v for v in refusals.values()) else 1
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except Exception:  # noqa: BLE001
            proc.kill()


if __name__ == "__main__":
    raise SystemExit(main())
