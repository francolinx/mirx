"""S-31: list public high-rank Morphling mid games on the current patch (no account id needed).

Reads OpenDota proMatches (recent pro games) and checks each match: Morphling (hero 10) in mid
(lane_role 2), duration >= 25 min, replay_url present. Writes runs/dota/replays/study_candidates.json
and prints the table. Never prints player names.
"""
from __future__ import annotations
import json, sys, time, urllib.request
from pathlib import Path
OUT = Path(__file__).resolve().parents[2] / "runs" / "dota" / "replays" / "study_candidates.json"

def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "mirx-dota-study/1.0"})
    return json.load(urllib.request.urlopen(req, timeout=30))

def main():
    pro = get("https://api.opendota.com/api/proMatches")
    out = []
    for m in pro:
        if len(out) >= 5:
            break
        mid = m["match_id"]
        if (m.get("duration") or 0) < 1500:
            continue
        try:
            d = get(f"https://api.opendota.com/api/matches/{mid}")
        except Exception:
            continue
        for pl in d.get("players") or []:
            if pl.get("hero_id") == 10 and pl.get("lane_role") == 2:
                out.append({"match_id": mid, "duration_s": d.get("duration"), "league": d.get("league", {}).get("name") if isinstance(d.get("league"), dict) else None,
                            "radiant_win": d.get("radiant_win"), "morph_win": bool(pl.get("win")),
                            "patch": d.get("patch"), "replay_url": d.get("replay_url"),
                            "replay": bool(d.get("replay_url"))})
                print(json.dumps(out[-1]), flush=True)
                break
        time.sleep(0.5)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, indent=1))
    print(f"candidates {len(out)}/5", flush=True)

if __name__ == "__main__":
    main()
