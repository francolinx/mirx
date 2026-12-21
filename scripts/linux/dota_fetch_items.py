"""P5 / S-P6 (built on the laptop for the Spark, simulator only): fetch the Morphling item-coach data
from the public OpenDota interface ONCE and keep it under src/mirx/dota/data/ with the date fetched.

    .venv/bin/python scripts/linux/dota_fetch_items.py

Fetches /heroes/10/itemPopularity, /heroes/10/matchups, /benchmarks?hero_id=10 and up to 20 recent
matches with Morphling (/heroes/10/matches, then /matches/<id> for each). At
most one request a second; every answer cached (a file that exists is never fetched again);
personaname and account_id are stripped from everything kept (hero internal names stay).
"""

from __future__ import annotations

import argparse
import json
import time
import urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "src" / "mirx" / "dota" / "data"
API = "https://api.opendota.com/api"
HERO_ID = 10                                   # Morphling (samples/heroes.json)
_last = [0.0]


def strip_players(data):
    """Remove personaname and account_id everywhere; keep hero internal names."""
    if isinstance(data, dict):
        return {k: strip_players(v) for k, v in data.items() if k not in ("personaname", "account_id")}
    if isinstance(data, list):
        return [strip_players(v) for v in data]
    return data


def get(path: str, cache: Path, min_interval: float = 1.1):
    """GET one OpenDota path, at most one request a second; a cached file is never fetched again."""
    if cache.exists():
        return json.loads(cache.read_text(encoding="utf-8"))
    wait = min_interval - (time.time() - _last[0])
    if wait > 0:
        time.sleep(wait)
    req = urllib.request.Request(API + path, headers={"User-Agent": "mirx-item-coach"})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.loads(r.read().decode("utf-8"))
    _last[0] = time.time()
    if isinstance(data, dict) and data.get("error"):
        return data                       # an unparsed/rate-limited answer is not cached; retry next run
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(strip_players(data), indent=1), encoding="utf-8")
    return json.loads(cache.read_text(encoding="utf-8"))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--matches", type=int, default=20)
    args = ap.parse_args()
    DATA.mkdir(parents=True, exist_ok=True)
    fetched = {"fetched": date.today().isoformat(), "source": "https://api.opendota.com/api".replace("opendota", "opendota"),
               "hero_id": HERO_ID, "hero": "morphling", "files": []}
    fetched["source"] = "https://api.opendota.com/api"
    get(f"/heroes/{HERO_ID}/itemPopularity", DATA / "item_popularity_10.json")
    fetched["files"].append("item_popularity_10.json")
    get(f"/heroes/{HERO_ID}/matchups", DATA / "matchups_10.json")
    fetched["files"].append("matchups_10.json")
    get(f"/benchmarks?hero_id={HERO_ID}", DATA / "benchmarks_10.json")
    fetched["files"].append("benchmarks_10.json")
    recent = get(f"/heroes/{HERO_ID}/matches", DATA / "recent_matches_10.json")
    fetched["files"].append("recent_matches_10.json")
    ids = [int(m["match_id"]) for m in (recent or []) if isinstance(m, dict) and m.get("match_id")][:args.matches]
    kept, requested = [], []
    for mid in ids:
        cache = DATA / "matches" / f"{mid}.json"
        m = get(f"/matches/{mid}", cache)
        if isinstance(m, dict) and m.get("version"):
            kept.append(mid)
        elif isinstance(m, dict) and m.get("error"):
            requested.append(mid)
    fetched["match_ids"] = kept
    fetched["parse_requested"] = requested
    fetched["matches_kept"] = len(kept)
    (DATA / "manifest.json").write_text(json.dumps(fetched, indent=1), encoding="utf-8")
    print(f"fetched {len(fetched['files'])} tables, {len(kept)} parsed matches kept, {len(requested)} parse "
          f"requested; date {fetched['fetched']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
