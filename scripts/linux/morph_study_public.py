"""S-32: find 5 high-rank public Morphling games with replays from /api/publicMatches.

Pages /api/publicMatches?min_rank=75&less_than_match_id=<id> (one request a second, back off on
429, cache every response under runs/dota/replays/cache/), keeps matches with hero 10, fetches
/api/matches/<id> for lane_role 2 (mid) when parsed (unparsed taken too; mid confirmed later from
the replay) and duration >= 1500 s with a replay URL. Writes study_candidates.json.
"""
from __future__ import annotations
import json, time, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REP = ROOT / "runs" / "dota" / "replays"
CACHE = REP / "cache"
OUT = REP / "study_candidates.json"


def get(url: str):
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "mirx-dota-study/1.0"})
            with urllib.request.urlopen(req, timeout=30) as r:
                data = r.read()
            key = CACHE / (url.split("/api/")[-1].replace("/", "_").replace("?", "_").replace("&", "_").replace("=", "-")[:180] + ".json")
            key.write_bytes(data)
            return json.loads(data)
        except Exception as exc:  # noqa: BLE001
            wait = 5 * (attempt + 1)
            print("retry", type(exc).__name__, str(exc)[:60], "wait", wait, flush=True)
            time.sleep(wait)
    return None


def main():
    CACHE.mkdir(parents=True, exist_ok=True)
    out = []
    less = None
    for page in range(12):
        url = "https://api.opendota.com/api/publicMatches?min_rank=75" + (f"&less_than_match_id={less}" if less else "")
        pm = get(url)
        if not pm:
            break
        print("page", page, "matches", len(pm), flush=True)
        for m in pm:
            if len(out) >= 5:
                break
            heroes = (m.get("radiant_team") or []) + (m.get("dire_team") or [])
            if 10 not in heroes or (m.get("duration") or 0) < 1500:
                continue
            mid = m["match_id"]
            d = get(f"https://api.opendota.com/api/matches/{mid}")
            time.sleep(1.0)
            if not d:
                continue
            for pl in d.get("players") or []:
                if pl.get("hero_id") == 10:
                    lr = pl.get("lane_role")
                    if lr == 2 or lr is None:
                        out.append({"match_id": mid, "duration_s": d.get("duration"), "lane_role": lr,
                                    "win": bool(pl.get("win")), "replay_url": d.get("replay_url"),
                                    "replay": bool(d.get("replay_url"))})
                        print(json.dumps(out[-1]), flush=True)
                    break
        if len(out) >= 5:
            break
        less = pm[-1].get("match_id")
        time.sleep(1.0)
    REP.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, indent=1))
    print("public candidates", len(out), "/5", flush=True)


if __name__ == "__main__":
    main()
