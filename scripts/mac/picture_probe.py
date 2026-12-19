"""Part D1/D3 on the Mac: locate() + hardware-level click, measured on two surfaces.

1. Our own 12-target grid window (scripts/mac/grid_window.py, borderless 640x480, 12 labelled
   targets): for every target, locate(router, png, name) -> point -> hardware_click at the
   owned window's point; hit when the window records the click inside the target.
2. The Practice Phone page (a 360x720 canvas with no text): its Settings screen has 12 toggles;
   for every toggle, locate(router, png, name) -> browser picture click; hit when the toggle's
   state changes.

Run: .venv/bin/python scripts/mac/picture_probe.py [--rounds 3]
Writes runs/picture_probe.json and prints a one-line summary per surface.
Uses the stock `screenshot.locate` (hub fixed its token budget to 900 on main 4d4d97c).
"""

from __future__ import annotations

import argparse
import json
import pathlib
import socket
import statistics
import subprocess
import sys
import threading
import time
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[2]
RUNS = ROOT / "runs"
sys.path.insert(0, str(ROOT / "src"))


def _png_size(png: bytes):
    import struct
    if png[:8] == b"\x89PNG\r\n\x1a\n" and png[12:16] == b"IHDR":
        w, h = struct.unpack(">II", png[16:24])
        return int(w), int(h)
    return None


def grid_surface(router, rounds: int) -> dict:
    from mirx.agents.mac_ax import PyObjCBackend
    from mirx.agents.screenshot import locate, point_px
    backend = PyObjCBackend()
    log_path, ready_path = RUNS / "picture_grid.jsonl", RUNS / "picture_grid_ready.json"
    for p in (log_path, ready_path):
        if p.exists():
            p.unlink()
    proc = subprocess.Popen([sys.executable, str(ROOT / "scripts/mac/grid_window.py"), str(log_path), str(ready_path)])
    try:
        end = time.time() + 15
        while time.time() < end and not ready_path.exists():
            time.sleep(0.05)
        if not ready_path.exists():
            return {"error": "grid window did not become ready"}
        ready = json.loads(ready_path.read_text())
        rf = ready["frame_top_left"]
        time.sleep(0.4)
        wins = [w for w in backend.cg_windows(int(proc.pid)) if w["layer"] == 0
                and abs(w["x"] - rf[0]) <= 2 and abs(w["y"] - rf[1]) <= 2 and abs(w["w"] - rf[2]) <= 2]
        if not wins:
            return {"error": "grid window not found in the CG window list"}
        wid = wins[0]["id"]
        frame = (wins[0]["x"], wins[0]["y"], wins[0]["w"], wins[0]["h"])
        targets = ready["targets"]
        sent = []
        lat = []
        not_found = 0
        for _ in range(rounds):
            for t in targets:
                png = backend.capture_window(wid)
                size = _png_size(png) if png else None
                if not png or not size:
                    return {"error": "grid window capture failed"}
                t0 = time.perf_counter()
                ans = locate(router, png, t["name"])
                pt = point_px(ans, size)
                if pt is None:
                    not_found += 1
                    continue
                sx, sy = frame[2] / float(size[0]), frame[3] / float(size[1])
                backend.hardware_click(int(proc.pid), frame[0] + pt[0] * sx, frame[1] + pt[1] * sy,
                                       frame=frame, owned=True)
                lat.append((time.perf_counter() - t0) * 1000.0)
                sent.append((t["name"], pt[0] * sx, pt[1] * sy))
                time.sleep(0.06)
        time.sleep(0.4)
        rows = [json.loads(line) for line in log_path.read_text().splitlines() if line.strip()] if log_path.exists() else []
        hits = 0
        for i, (name, ex, ey) in enumerate(sent):
            if i >= len(rows):
                continue
            got = rows[i]
            if abs(got["x"] - ex) <= 12 and abs(got["y"] - ey) <= 12:
                # the click must also be inside the target's 120x100 box
                t = next(x for x in targets if x["name"] == name)
                if abs(got["x"] - t["cx"]) <= 60 and abs(got["y"] - t["cy"]) <= 50:
                    hits += 1
        return {"surface": "12-target grid window (640x480, borderless)", "rounds": rounds,
                "taps_sent": len(sent), "not_found": not_found, "clicks_recorded": len(rows), "hits": hits,
                "median_ms": round(statistics.median(lat), 1) if lat else None,
                "p90_ms": round(sorted(lat)[int(0.9 * (len(lat) - 1))], 1) if lat else None,
                "display_scale": ready.get("scale")}
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()


def phone_surface(router, rounds: int) -> dict:
    import uvicorn
    from mirx.agents.browser import BrowserAgent
    from mirx.agents.screenshot import locate, point_px
    from mirx.commands import parse
    from mirx.server.practice import create_app

    app = create_app()
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    srv = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error"))
    threading.Thread(target=srv.run, daemon=True).start()
    time.sleep(0.6)
    url = f"http://127.0.0.1:{port}"

    def state():
        with urllib.request.urlopen(url + "/api/page/phone", timeout=3) as r:
            return json.loads(r.read())

    agent = BrowserAgent(base_url=url, observe="image", router=router, live=False)
    try:
        agent.page.goto(url + "/phone", wait_until="domcontentloaded")
        time.sleep(0.5)
        # Open Settings from the home grid; locate can misplace the icon, so retry until the
        # Practice Phone reports the settings screen (the planner's own "if a tap did not change
        # the screen, pick it again" rule).
        opened = False
        for _try in range(3):
            obs = agent.observe()
            ans = locate(router, obs["png"], "Settings")
            pt = point_px(ans, tuple(obs["size"]))
            if pt is None:
                continue
            agent.act(parse(f"click {pt[0]},{pt[1]}"))
            time.sleep(0.6)
            if state().get("screen") == "settings":
                opened = True
                break
        if not opened:
            return {"error": "Settings did not open on the Practice Phone home screen"}
        st = state()
        keys = list(st["settings"].keys())
        taps = 0
        hits = 0
        lat = []
        not_found = 0
        below_fold = set(keys[-2:])        # 12 rows x 64 px: the last two need one wheel scroll
        for _ in range(rounds):
            for key in keys:
                agent.page.mouse.move(640, 360)
                agent.page.mouse.wheel(0, 140 if key in below_fold else -140 * 3)
                time.sleep(0.25)
                obs = agent.observe()
                before = state()["settings"][key]
                t0 = time.perf_counter()
                ans = locate(router, obs["png"], key)
                pt = point_px(ans, tuple(obs["size"]))
                if pt is None:
                    not_found += 1
                    continue
                agent.act(parse(f"click {pt[0]},{pt[1]}"))
                lat.append((time.perf_counter() - t0) * 1000.0)
                taps += 1
                time.sleep(0.15)
                after = state()["settings"][key]
                if after != before:
                    hits += 1
        return {"surface": "Practice Phone Settings canvas (360x720, 12 toggles)", "rounds": rounds,
                "targets": len(keys), "taps_sent": taps, "not_found": not_found, "hits": hits,
                "median_ms": round(statistics.median(lat), 1) if lat else None,
                "p90_ms": round(sorted(lat)[int(0.9 * (len(lat) - 1))], 1) if lat else None}
    finally:
        agent.close()
        srv.should_exit = True


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rounds", type=int, default=3)
    ap.add_argument("--surface", choices=("both", "grid", "phone"), default="both",
                    help="run one surface only (the other is left out of the result and the exit check)")
    args = ap.parse_args()
    from mirx.env import load_dotenv
    load_dotenv()
    from mirx.ledger import Ledger
    from mirx.router import Router
    RUNS.mkdir(exist_ok=True)
    router = Router(Ledger(RUNS / "picture_probe_ledger.jsonl", machine="mac"))
    out = {}
    if args.surface in ("both", "grid"):
        out["grid"] = grid_surface(router, args.rounds)
    if args.surface in ("both", "phone"):
        out["phone"] = phone_surface(router, args.rounds)
    (RUNS / "picture_probe.json").write_text(json.dumps(out, indent=2))
    for v in out.values():
        print(json.dumps(v))
    ok = all(v.get("hits") == v.get("taps_sent") and v.get("taps_sent") for v in out.values())
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
