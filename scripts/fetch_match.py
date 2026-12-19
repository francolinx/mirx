"""N11: fetch a public OpenDota match again and strip the players' personal fields.

    .venv\\Scripts\\python.exe scripts\\fetch_match.py [--match 9149377385] [--out samples\\match_9149377385.json]

The saved sample in `samples/` is public OpenDota match JSON with `personaname` and `account_id`
removed from every player (and `radiant_name`/`dire_name` team names cleared). This script fetches
the same match from https://api.opendota.com/api/matches/<id> and writes it in the same stripped
form. Reading documentation or public match data with ordinary tools is fine; nothing is uploaded.
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
URL = "https://api.opendota.com/api/matches/{mid}"


def strip_personal(data: dict) -> dict:
    """Remove personaname and account_id from every player; clear team names."""
    for p in data.get("players") or []:
        if isinstance(p, dict):
            p.pop("personaname", None)
            p.pop("account_id", None)
    for key in ("radiant_name", "dire_name"):
        if key in data:
            data[key] = None
    return data


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--match", default="9149377385")
    ap.add_argument("--out", default=str(ROOT / "samples" / "match_9149377385.json"))
    args = ap.parse_args()
    req = urllib.request.Request(URL.format(mid=args.match), headers={"User-Agent": "mirx-sample-fetch"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    data = strip_personal(data)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, indent=1), encoding="utf-8")
    print(f"wrote {out} (match {args.match}, {len(data.get('players') or [])} players, names and account ids stripped)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
