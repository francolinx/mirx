"""Part F1 proof on a real display: launch our own test window (scripts/mac/click_window.py),
send 20 hardware-level clicks (60 ms hold) at known window points with PyObjCBackend.hardware_click,
and read back what the window received (position, time down, time up).

Run: .venv/bin/python scripts/mac/click_probe.py [--clicks 20] [--hold 60]
Writes runs/click_probe.json and prints a one-line summary.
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
    ap.add_argument("--clicks", type=int, default=20)
    ap.add_argument("--hold", type=int, default=60)
    args = ap.parse_args()
    RUNS.mkdir(exist_ok=True)
    log_path = RUNS / "click_probe.jsonl"
    ready_path = RUNS / "click_probe_ready.json"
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
        for name, kw in (("unowned", dict(owned=False)),
                         ("outside", dict(owned=True, frame=frame))):
            try:
                if name == "outside":
                    backend.hardware_click(pid, frame[0] + w + 50, frame[1] + 10, frame=frame, owned=True)
                else:
                    backend.hardware_click(pid, frame[0] + 10, frame[1] + 10, frame=frame, owned=False)
                refusals[name] = "NOT REFUSED"
            except RuntimeError as exc:
                refusals[name] = str(exc)

        cols, rows = 4, max(1, (args.clicks + 3) // 4)
        targets = []
        for i in range(args.clicks):
            c, r = i % cols, i // cols
            tx = 40.0 + c * (w - 80.0) / max(1, cols - 1)
            ty = 40.0 + r * (h - 80.0) / max(1, rows - 1)
            targets.append((round(tx, 1), round(ty, 1)))
        t0 = time.time()
        for tx, ty in targets:
            backend.hardware_click(pid, frame[0] + tx, frame[1] + ty, frame=frame, owned=True, hold_ms=args.hold)
            time.sleep(0.08)
        time.sleep(0.5)
        rows_read = [json.loads(line) for line in log_path.read_text().splitlines() if line.strip()] if log_path.exists() else []
        hits = 0
        matched = []
        for i, (tx, ty) in enumerate(targets):
            if i < len(rows_read):
                got = rows_read[i]
                if abs(got["x"] - tx) <= 2.0 and abs(got["y"] - ty) <= 2.0:
                    hits += 1
                    matched.append(got)
        holds = [g["hold_ms"] for g in matched]
        result = {
            "clicks_sent": len(targets), "clicks_received": len(rows_read), "hits": hits,
            "median_hold_ms": round(statistics.median(holds), 1) if holds else None,
            "min_hold_ms": round(min(holds), 1) if holds else None,
            "max_hold_ms": round(max(holds), 1) if holds else None,
            "requested_hold_ms": args.hold, "window_frame_points": list(frame),
            "display_scale": ready.get("scale"), "seconds": round(time.time() - t0, 2),
            "refusals": refusals,
            "samples": rows_read[:3],
        }
        (RUNS / "click_probe.json").write_text(json.dumps(result, indent=2))
        print(json.dumps({k: v for k, v in result.items() if k != "samples"}))
        return 0 if (hits == len(targets) and refusals.get("unowned", "").startswith("refused")
                     and refusals.get("outside", "").startswith("refused")) else 1
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()


if __name__ == "__main__":
    raise SystemExit(main())
