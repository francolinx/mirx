"""M-N05 end-to-end on the Mac: MacAgent(observe="image", picture_mode="one_call") + the hub's
PicturePlanner + locate() + the hardware-level click, on a real Calculator window the agent
launched itself.

Each round: one-call picture observation (PNG + size) -> PicturePlanner("tap 7") -> locate("7") ->
`click X,Y` -> MacAgent clicks the owned window at those pixels with hardware_click -> the
Calculator display is read back from its accessibility tree (expected "7"); then "tap All Clear"
resets it. Run: .venv/bin/python scripts/mac/picture_lane_probe.py [--rounds 3]
"""

from __future__ import annotations

import argparse
import base64
import json
import pathlib
import statistics
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
RUNS = ROOT / "runs"
sys.path.insert(0, str(ROOT / "src"))


def _patch_locate_budget() -> None:
    """screenshot._ask on main still sends max_tokens=120, which the served model spends on
    reasoning (empty content, not_found). This probe shims only the budget to 900 and calls
    locate() unchanged (REQUESTS item 8)."""
    from mirx.agents import screenshot as S
    if getattr(S, "_probe_patched", False):
        return

    def ask(router, png, target, task_id, deadline_s):
        b64 = base64.b64encode(png).decode()
        messages = [{"role": "system", "content": S.LOCATE_SYSTEM},
                    {"role": "user", "content": [
                        {"type": "text", "text": f"Find: {target}"},
                        {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}}]}]
        out = router.stream_json(messages, S._candidate, task_id=task_id, label="locate", deadline_s=deadline_s,
                                 max_tokens=900, reasoning_effort="low")
        return out if out is not None else {"not_found": True}

    S._ask = ask
    S._probe_patched = True


def _display(agent) -> str | None:
    from mirx.agents.mac import _calculator_display
    wid = agent._picture_window()
    if wid is None:
        return None
    tree = agent._dump(agent._win_els[wid])
    return _calculator_display(tree) if tree is not None else None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rounds", type=int, default=3)
    args = ap.parse_args()
    from mirx.env import load_dotenv
    load_dotenv()
    _patch_locate_budget()
    from mirx.agents.mac import MacAgent
    from mirx.commands import parse
    from mirx.ledger import Ledger
    from mirx.picture import PicturePlanner
    from mirx.router import Router

    RUNS.mkdir(exist_ok=True)
    router = Router(Ledger(RUNS / "picture_lane_ledger.jsonl", machine="mac"))
    planner = PicturePlanner(router, task_id="mac_picture_lane")
    agent = MacAgent(router=router, observe="image", picture_mode="one_call")
    rounds = []
    try:
        agent.act(parse('open "Calculator"'))
        for i in range(args.rounds):
            t0 = time.perf_counter()
            obs = agent.observe()
            lines = list(planner("tap 7", obs))
            cmd = parse(lines[0]) if lines else None
            if cmd is None or cmd.verb != "click":
                rounds.append({"round": i, "ok": False, "lines": lines, "display": _display(agent)})
                continue
            agent.act(cmd)
            ms = (time.perf_counter() - t0) * 1000
            shown = _display(agent)
            ok = shown == "7"
            rounds.append({"round": i, "ok": ok, "lines": lines, "display": shown, "ms": round(ms, 1)})
            # reset with All Clear through the same picture lane
            obs = agent.observe()
            lines = list(planner("tap All Clear", obs))
            if lines and lines[0].startswith("click "):
                agent.act(parse(lines[0]))
        times = [r["ms"] for r in rounds if r.get("ok")]
        out = {"rounds": len(rounds), "hits": sum(1 for r in rounds if r.get("ok")),
               "median_ms": round(statistics.median(times), 1) if times else None,
               "detail": rounds}
    finally:
        agent.close()
    (RUNS / "picture_lane_probe.json").write_text(json.dumps(out, indent=2))
    print(json.dumps({k: v for k, v in out.items() if k != "detail"}))
    return 0 if out["hits"] == out["rounds"] and out["rounds"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
