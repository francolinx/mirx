"""S-31: find 5 public Morphling MID games (hero 10, lane_role 2) with replay URLs via OpenDota.

Explorer query for Morphling matches (matches x player_matches), then match details to check
lane_role == 2 and replay_url. Writes runs/dota/replays/study_candidates.json; prints a table
(match id, duration, league, win, replay).
"""
from __future__ import annotations
import json, time, urllib.parse, urllib.request
from pathlib import Path

OUT = Path(__file__).resolve().parents[2] / "runs" / "dota" / "replays" / "study_candidates.json"

def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "mirx-dota-study/1.0"})
    return json.load(urllib.request.urlopen(req, timeout=30))

def main():
    sql = ("SELECT m.match_id, m.duration, m.leagueid FROM matches m JOIN player_matches pm "
           "ON pm.match_id = m.match_id WHERE pm.hero_id = 10 AND m.duration >= 1500 "
           "ORDER BY m.start_time DESC LIMIT 250")
    rows = get("https://api.opendota.com/api/explorer?sql=" + urllib.parse.quote(sql)).get("rows", []) if False else \
        get("https://api.opendota.com/api/explorer?sql=" + urllib.parse.quote(sql)).get("rows", [])
    print("morphling matches", len(rows), flush=True)
    out = []
    for r in rows:
        if len(out) >= 5:
            break
        mid = r["match_id"]
        try:
            d = get(f"https://api.opendota.com/api/matches/{mid}")
        except Exception:
            continue
        for pl in d.get("players") or []:
            if pl.get("hero_id") == 10 and pl.get("lane_role") == 2 and d.get("replay_url"):
                out.append({"match_id": mid, "duration_s": d.get("duration"), "leagueid": d.get("leagueid"),
                            "win": bool(pl.get("win")), "replay_url": d["replay_url"], "replay": True})
                print(json.dumps(out[-1]), flush=True)
                break
        time.sleep(0.35)
    OUT.write_text(json.dumps(out, indent=1))
    print("mid candidates", len(out), "/5", flush=True)

if __name__ == "__main__":
    main()
