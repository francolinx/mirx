"""M-P1 on the Practice Phone: open a list (Settings), scroll to an item that starts off screen,
and tap it. Ten runs; successes and seconds.

The Practice Phone canvas on 127.0.0.1 (Practice Office) is driven through the picture lane: stock
`screenshot.locate` on a fresh capture of the canvas, `scroll down` (wheel over the canvas, the
page's own swipe handler) and a tap at the located pixel. Each run toggles the off-screen row and
checks the Practice Phone state changed.

Run: .venv/bin/python scripts/mac/phone_scroll_tap_probe.py [--runs 10]
Writes runs/phone_scroll_tap.json and prints one line.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import socket
import statistics
import sys
import threading
import time
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[2]
RUNS = ROOT / "runs"
sys.path.insert(0, str(ROOT / "src"))

OFF_SCREEN = ("Battery saver", "Auto-rotate")       # the last two rows of the Settings list


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=10)
    args = ap.parse_args()
    from mirx.env import load_dotenv
    load_dotenv()
    from mirx.agents.browser import BrowserAgent
    from mirx.agents.screenshot import locate, point_px
    from mirx.commands import parse
    from mirx.ledger import Ledger
    from mirx.router import Router
    from mirx.server.practice import create_app
    import uvicorn

    RUNS.mkdir(exist_ok=True)
    router = Router(Ledger(RUNS / "phone_scroll_tap.jsonl", machine="mac"))
    app = create_app()
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    srv = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error"))
    threading.Thread(target=srv.run, daemon=True).start()
    time.sleep(0.6)
    url = f"http://127.0.0.1:{port}"

    def state() -> dict:
        with urllib.request.urlopen(url + "/api/page/phone", timeout=3) as r:
            return json.loads(r.read())

    agent = BrowserAgent(base_url=url, observe="image", router=router, live=False)
    rows = []
    try:
        for i in range(args.runs):
            target = OFF_SCREEN[i % len(OFF_SCREEN)]
            t0 = time.perf_counter()
            ok, detail = False, ""
            try:
                agent.page.goto(url + "/phone", wait_until="domcontentloaded")
                time.sleep(0.35)
                opened = False
                for _try in range(3):
                    obs = agent.observe()
                    ans = locate(router, obs["png"], "Settings")
                    pt = point_px(ans, tuple(obs["size"]))
                    if pt is None:
                        continue
                    agent.act(parse(f"click {pt[0]},{pt[1]}"))
                    time.sleep(0.4)
                    if state().get("screen") == "settings":
                        opened = True
                        break
                if not opened:
                    detail = "Settings did not open"
                else:
                    agent.page.mouse.move(640, 360)
                    agent.act(parse("scroll down"))          # the page's wheel handler scrolls the list
                    time.sleep(0.3)
                    obs = agent.observe()                    # fresh picture after the scroll
                    ans = locate(router, obs["png"], target)
                    pt = point_px(ans, tuple(obs["size"]))
                    if pt is None:
                        detail = f"{target} not found after scroll"
                    else:
                        before = state()["settings"].get(target)
                        agent.act(parse(f"click {pt[0]},{pt[1]}"))
                        time.sleep(0.25)
                        after = state()["settings"].get(target)
                        ok = before is not None and after is not None and after != before
                        detail = f"{target}: {before} -> {after}"
            except Exception as exc:  # noqa: BLE001
                detail = f"{type(exc).__name__}: {exc}"
            secs = time.perf_counter() - t0
            rows.append({"run": i + 1, "target": target, "ok": ok, "seconds": round(secs, 2), "detail": detail})
            print(f"{i + 1}/{args.runs} ok={ok} {secs:.2f}s {detail}", flush=True)
    finally:
        agent.close()
        srv.should_exit = True
    good = [r["seconds"] for r in rows if r["ok"]]
    out = {"runs": len(rows), "successes": len(good),
           "median_seconds": round(statistics.median(good), 2) if good else None,
           "max_seconds": round(max(good), 2) if good else None, "rows": rows}
    (RUNS / "phone_scroll_tap.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps({k: out[k] for k in ("runs", "successes", "median_seconds", "max_seconds")}))
    return 0 if len(good) == len(rows) else 1


if __name__ == "__main__":
    raise SystemExit(main())
