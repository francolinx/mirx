"""Look at and act in the running Dota 2 window through the Mirx Linux agent.

LOCAL OR PRIVATE BOT LOBBIES ONLY. The Dota target is OFF in the agent by default; this script sets
MIRX_DOTA_LOCAL_LOBBY=1 for itself only. Mirx never starts Dota 2 or Steam, never joins
matchmaking, never opens the store or account screens and never types in a chat other people can
read.

    .venv/bin/python scripts/linux/dota_desktop.py info
    .venv/bin/python scripts/linux/dota_desktop.py shot [--picture]
    .venv/bin/python scripts/linux/dota_desktop.py press escape
    .venv/bin/python scripts/linux/dota_desktop.py type "hello"
    .venv/bin/python scripts/linux/dota_desktop.py click 800 450
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

OUT_DIR = ROOT / "runs" / "dota_desktop"


def make_agent(router=None):
    os.environ["MIRX_DOTA_LOCAL_LOBBY"] = "1"
    from mirx.agents.linux import LinuxAgent
    agent = LinuxAgent(router=router, allow_dota_local_lobby=True)
    info = agent.attach_dota_local_lobby()
    return agent, info


def main() -> int:
    ap = argparse.ArgumentParser(description="Look at / act in the running Dota 2 window (local bot lobby)")
    ap.add_argument("cmd", choices=["info", "shot", "press", "type", "click"])
    ap.add_argument("args", nargs="*")
    ap.add_argument("--picture", action="store_true", help="also send the window picture through auto")
    args = ap.parse_args()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    router = None
    if args.cmd == "shot" and args.picture:
        from mirx.env import load_dotenv
        from mirx.ledger import Ledger
        from mirx.router import Router
        load_dotenv()
        router = Router(Ledger(ROOT / "runs" / "dota_desktop.jsonl", machine="dota-desktop"))
    agent, info = make_agent(router)
    try:
        if args.cmd == "info":
            print(json.dumps(info))
        elif args.cmd == "shot":
            png = agent._dota.capture_png()
            path = OUT_DIR / f"shot_{time.strftime('%Y%m%d_%H%M%S')}.png"
            path.write_bytes(png)
            (OUT_DIR / "latest.png").write_bytes(png)
            print(json.dumps({"png": str(path), "w": agent._dota.w, "h": agent._dota.h}))
            if args.picture:
                obs = agent.observe()
                print(json.dumps(obs, indent=1))
        elif args.cmd == "press":
            from mirx.commands import parse
            agent.act(parse(f"press {args.args[0]}"))
            print("ok press", args.args[0])
        elif args.cmd == "type":
            from mirx.commands import parse
            text = " ".join(args.args).replace('"', '\\"')
            agent.act(parse(f'type #1 "{text}"'))
            print("ok type", len(text), "chars")
        elif args.cmd == "click":
            from mirx.commands import parse
            x, y = int(args.args[0]), int(args.args[1])
            button = int(args.args[2]) if len(args.args) > 2 else 1
            if button == 1:
                agent.act(parse(f"click {x},{y}"))
            else:
                if not agent.allow_dota_local_lobby or agent._dota is None:
                    raise RuntimeError("refused: Dota 2 target is off")
                agent._dota.click(x, y, button=button)
            print("ok click", x, y, "button", button)
    finally:
        agent.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
