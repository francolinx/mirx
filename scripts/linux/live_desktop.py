"""Live mode on the Linux desktop: while a task runs, changed frames of our own gedit window stream
to Nexus continuously (newest frame only, through mirx.agents.frames.LiveStream and
mirx.agents.screenshot.observe_image -> Router `auto`). Text observation stays the observation.

Launches gedit itself (the allow-list), types one line, waits for a changed frame, closes it.

    .venv/bin/python scripts/linux/live_desktop.py

Writes runs/live_desktop.json and prints the measured numbers.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from mirx.agents.linux import LinuxAgent  # noqa: E402
from mirx.commands import parse  # noqa: E402
from mirx.env import load_dotenv  # noqa: E402
from mirx.ledger import Ledger, read  # noqa: E402
from mirx.router import Router  # noqa: E402


def ref(obs: dict, needle: str) -> str:
    for r, label in obs["elements"].items():
        if needle in label:
            return r
    raise RuntimeError(f"no element with {needle!r} in {obs['elements']}")


def main() -> int:
    load_dotenv()
    ledger = ROOT / "runs" / "live_desktop.jsonl"
    if ledger.exists():
        ledger.unlink()
    led = Ledger(ledger, machine="live-desktop")
    router = Router(led)
    agent = LinuxAgent(router=router)
    result: dict = {"date": time.strftime("%Y-%m-%d %H:%M:%S"), "machine": __import__("socket").gethostname()}
    try:
        agent.act(parse('open "gedit"'))
        obs = agent.observe()
        box = ref(obs, "Textbox:")
        t0 = time.time()
        live = agent.start_live(task_id="live-desktop")
        result["live_started"] = live is not None
        end = time.time() + 25
        while time.time() < end and live.frames_sent < 1:
            time.sleep(0.05)
        first_frame_s = round(time.time() - t0, 2)
        agent.act(parse(f'type {box} "Mirx live frame check on the Spark"'))
        end = time.time() + 25
        while time.time() < end and live.frames_sent < 2:
            time.sleep(0.05)
        second_frame_s = round(time.time() - t0, 2)
        obs2 = agent.observe()                           # text observation is still what observe() returns
        agent.stop_live()
        wall = round(time.time() - t0, 2)
        rows = [r for r in (read(ledger) if ledger.exists() else []) if r.get("command") == "live frame"]
        cost = round(sum((r.get("cost_usd") or 0.0) for r in rows), 6) if rows else None
        result.update({
            "frames_captured": agent.last_live["frames_captured"], "frames_sent": agent.last_live["frames_sent"],
            "tokens": agent.last_live["tokens"], "cost_usd": agent.last_live["cost_usd"],
            "errors": agent.last_live["errors"], "first_frame_s": first_frame_s, "second_frame_s": second_frame_s,
            "wall_s": wall, "cost_per_min_usd": round(agent.last_live["cost_usd"] / (wall / 60), 6) if wall > 0 else None,
            "cost_per_frame_usd": round(agent.last_live["cost_usd"] / agent.last_live["frames_sent"], 6)
            if agent.last_live["frames_sent"] else None,
            "ledger_rows": len(rows), "served_models": sorted({r.get("served_model") for r in rows if r.get("served_model")}),
            "observation_has_typed_text": "Mirx live frame check" in obs2.get("text", "") or
                                          any("Mirx live frame check" in v for v in obs2.get("elements", {}).values()),
            "pass": agent.last_live["frames_sent"] >= 2 and agent.last_live["tokens"] > 0 and len(rows) >= 2,
        })
    finally:
        agent.close()
    (ROOT / "runs" / "live_desktop.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))
    print("LIVE DESKTOP:", "PASS" if result.get("pass") else "FAIL")
    return 0 if result.get("pass") else 1


if __name__ == "__main__":
    raise SystemExit(main())
