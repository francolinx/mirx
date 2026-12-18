"""Record REAL macOS accessibility trees from windows this agent launched itself (TextEdit main,
TextEdit save sheet, Calculator showing 42) into tests/samples/mac/ as `real_*.json`.

Only windows launched by MacAgent on this Mac are read; nothing else is touched.

    .venv/bin/python scripts/mac/record_samples.py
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

OUT = ROOT / "tests" / "samples" / "mac"
STAMP = "recorded on Mac Mini M4, macOS 27.3, 2026-12-18 from a window MacAgent launched itself"


def strip(node):
    """The dumped tree without live element handles (JSON-safe)."""
    if not isinstance(node, dict):
        return node
    out = {k: v for k, v in node.items() if not k.startswith("_")}
    if "children" in out:
        out["children"] = [strip(c) for c in out["children"]]
    return out


def save(name: str, tree: dict) -> None:
    tree = strip(tree)
    tree["source"] = STAMP
    path = OUT / name
    path.write_text(json.dumps(tree, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("wrote", path.relative_to(ROOT), "children:", len(tree.get("children") or []))


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    agent = MacAgent()
    try:
        agent.act(parse('open "TextEdit"'))
        time.sleep(0.6)
        obs = agent.observe()
        wid = next(iter(agent.owned))
        save("real_textedit_main.json", agent._dump(agent._win_els[wid], 0, 10, 120))
        box = next(r for r, l in obs["elements"].items() if l.startswith("Textbox:"))
        agent.act(parse(f'type {box} "sample note"'))
        agent.act(parse("press cmd+s"))
        time.sleep(1.0)
        sheet = agent._find_sheet(wid)
        if sheet is not None:
            save("real_textedit_save_sheet.json", agent._dump(sheet, 0, 8, 80))
        agent.close()

        agent = MacAgent()
        agent.act(parse('open "Calculator"'))
        time.sleep(0.5)
        obs = agent.observe()
        btn = next(r for r, l in obs["elements"].items() if l.startswith("Button:"))
        agent.act(parse(f'type {btn} "17+25="'))
        time.sleep(0.5)
        obs = agent.observe()
        wid = next(iter(agent.owned))
        save("real_calculator_42.json", agent._dump(agent._win_els[wid], 0, 10, 120))
        print("display:", obs["text"].split("Display is ")[-1][:10])
        agent.close()
    finally:
        try:
            agent.close()
        except Exception:  # noqa: BLE001
            pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
