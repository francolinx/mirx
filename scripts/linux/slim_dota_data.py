"""P6 point 1 (partly; run at 07:28 Saturday): keep only the fields the code reads in the fetched
OpenDota match dumps under src/mirx/dota/data/matches/, so the folder is small and holds no player
names, chat, team or league names, word counts, cosmetics or replay URLs.

    .venv\\Scripts\\python.exe scripts\\linux\\slim_dota_data.py

Per player: hero_id, player_slot, isRadiant, lane, lane_role, kills_log, killed_by, purchase_log,
lh_t, gold_t, xp_t, deaths. Per match: match_id, duration, start_time, patch, teamfights.
(The whole dumps remain in Git history; the repository must not be made public from this history as
it is.)
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "src" / "mirx" / "dota" / "data"
PLAYER_FIELDS = ("hero_id", "player_slot", "isRadiant", "lane", "lane_role", "kills_log", "killed_by",
                 "purchase_log", "lh_t", "gold_t", "xp_t", "deaths")
MATCH_FIELDS = ("match_id", "duration", "start_time", "patch", "teamfights")


def slim(m: dict) -> dict:
    out = {k: m.get(k) for k in MATCH_FIELDS}
    players = []
    for p in m.get("players") or []:
        if isinstance(p, dict):
            players.append({k: p.get(k) for k in PLAYER_FIELDS if k in p})
    out["players"] = players
    return out


def main() -> int:
    before = after = 0
    files = sorted((DATA / "matches").glob("*.json"))
    for f in files:
        before += f.stat().st_size
        m = json.loads(f.read_text(encoding="utf-8"))
        if isinstance(m, dict) and m.get("players"):
            f.write_text(json.dumps(slim(m), separators=(",", ":")), encoding="utf-8")
        after += f.stat().st_size
    total = sum(p.stat().st_size for p in DATA.rglob("*") if p.is_file())
    print(f"slimmed {len(files)} matches: {before / 1e6:.1f} MB -> {after / 1e6:.2f} MB; whole data folder now {total / 1e6:.2f} MB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
