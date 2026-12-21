"""N13: turn a narration into a story-card cue sheet with one call to `auto`.

    .venv\\Scripts\\python.exe scripts\\story_plan.py docs\\DEMO_SCRIPT.md [--out config\\story_cards.toml]

One `auto` call returns at most 10 cards (id, title of at most 40 characters, though the model is
asked for at most 12; draw: one line saying what the diagram shows, may be empty); the sheet is
written with DRAFT on its first line so a person can edit it before drawing.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from mirx.env import load_dotenv  # noqa: E402
from mirx.story import SheetError, parse_sheet, write_sheet  # noqa: E402

SYSTEM = (
    "You turn a demo narration into story cards: short title cards drawn by a computer agent. "
    "Reply with strict JSON only: {\"cards\": [{\"id\": \"short-lowercase-slug\", \"title\": \"AT MOST 12 CHARACTERS\", "
    "\"draw\": \"one line saying what the diagram shows, may be empty\"}]}. "
    "At most 10 cards, in the order of the narration. Titles are BLOCK CAPITALS of at most 12 characters. "
    "No logos, brand marks or real people.")


def parse_cards(text: str) -> list[dict]:
    text = re.sub(r"```(?:json)?", "", text or "")
    m = re.search(r"\{.*\}", text, re.S)
    data = json.loads(m.group(0) if m else text)
    cards = data.get("cards") if isinstance(data, dict) else data
    out = []
    for i, c in enumerate(cards or []):
        if not isinstance(c, dict):
            continue
        cid = re.sub(r"[^a-z0-9\-]", "-", str(c.get("id") or f"card-{i + 1}").lower()).strip("-")[:20] or f"card-{i + 1}"
        title = re.sub(r"\s+", " ", str(c.get("title") or "")).strip()[:40]
        draw = re.sub(r"\s+", " ", str(c.get("draw") or "")).strip()[:200]
        if title:
            out.append({"id": cid, "title": title, "draw": draw})
        if len(out) >= 10:
            break
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("narration")
    ap.add_argument("--out", default=str(ROOT / "src" / "mirx" / "config" / "story_cards.toml"))
    args = ap.parse_args()
    load_dotenv()
    text = Path(args.narration).read_text(encoding="utf-8", errors="replace")[:12000]
    from mirx.ledger import Ledger
    from mirx.router import Router
    router = Router(Ledger(ROOT / "runs" / "story_plan.jsonl", machine="story-plan"))
    res = router.call("decide", [{"role": "system", "content": SYSTEM},
                                 {"role": "user", "content": text}],
                      label="story cards", max_tokens=4000, reasoning_effort="low")
    if not (res.text or "").strip():
        print(f"auto returned an empty reply (completion tokens {res.completion_tokens}); try again")
        return 1
    cards = parse_cards(res.text)
    if not cards:
        print("auto returned no usable cards")
        return 1
    parse_sheet("".join(f'[[card]]\nid = "{c["id"]}"\ntitle = {json.dumps(c["title"])}\ndraw = {json.dumps(c["draw"])}\n'
                        for c in cards))      # validate against the cue-sheet rules before writing
    write_sheet(args.out, cards, draft=True)
    print(f"wrote {args.out} ({len(cards)} cards, DRAFT) served={res.served_model} tokens={res.prompt_tokens + res.completion_tokens}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
