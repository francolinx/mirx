"""Live mode on the macOS desktop: while a task runs, changed frames of our own TextEdit window
stream to Nexus continuously (newest frame only, through mirx.agents.frames.LiveStream and
mirx.agents.screenshot.observe_image -> Router `auto`). Text observation stays the observation.

Launches TextEdit itself (the allow-list), types one line, waits for a changed frame, closes it.

    .venv/bin/python scripts/mac/live_desktop_mac.py

Writes runs/live_desktop_mac.json and prints the measured numbers.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from mirx.agents.mac import MacAgent  # noqa: E402
from mirx.commands import parse  # noqa: E402
from mirx.env import load_dotenv  # noqa: E402
from mirx.ledger import Ledger  # noqa: E402
from mirx.router import Router  # noqa: E402


def require_live(live, result: dict) -> bool:
    """Record whether the live stream started. False (and live_error set) when start_live gave None."""
    result["live_started"] = live is not None
    if live is None:
        result["live_error"] = "live stream did not start"
        return False
    return True


def ref(obs: dict, needle: str) -> str:
    for r, label in obs["elements"].items():
        if needle in label:
            return r
    raise RuntimeError(f"no element with {needle!r} in {obs['elements']}")


def main() -> int:
    load_dotenv()
    ledger = ROOT / "runs" / "live_desktop_mac.jsonl"
    if ledger.exists():
        ledger.unlink()
    led = Ledger(ledger, machine="live-desktop-mac")
    router = Router(led)
    agent = MacAgent(router=router)                    # text observation + live frames
    result: dict = {"date": time.strftime("%Y-%m-%d %H:%M:%S"), "machine": "mac-mini"}
    try:
        agent.act(parse('open "TextEdit"'))
        obs = agent.observe()
        box = ref(obs, "Textbox:")
        t0 = time.time()
        live = agent.start_live(task_id="live-desktop-mac")
        if not require_live(live, result):
            print(json.dumps(result, indent=2))
            return 1
        end = time.time() + 25
        while time.time() < end and live.frames_sent < 1:
            time.sleep(0.05)
        result["first_frame_s"] = round(time.time() - t0, 2)
        result["frames_sent_after_open"] = live.frames_sent
        agent.act(parse(f'type {box} "Mirx live frame check on the Mac"'))
        end = time.time() + 25
        while time.time() < end and live.frames_sent < 2:
            time.sleep(0.05)
        result["second_frame_s"] = round(time.time() - t0, 2)
        result["frames_sent_after_type"] = live.frames_sent
        agent.act(parse(f'type {box} "Mirx live frame check on the Mac, second line"'))
        end = time.time() + 25
        while time.time() < end and live.frames_sent < 3:
            time.sleep(0.05)
        result["frames_sent_after_second_type"] = live.frames_sent
        obs2 = agent.observe()
        result["text_observation_has_line"] = any("Mirx live frame check" in l for l in obs2["elements"].values())
        agent.stop_live()
        result["last_live"] = agent.last_live
        result["ledger_rows"] = sum(1 for _ in open(ledger, encoding="utf-8")) if ledger.exists() else 0
    finally:
        agent.close()
    (ROOT / "runs" / "live_desktop_mac.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
