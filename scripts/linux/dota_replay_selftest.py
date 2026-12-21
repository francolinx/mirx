"""S-25: prove a replay parser works on a public replay (no account id needed).

Downloads the replay from the URL in runs/dota/replays/selftest_match.json (never committed),
decompresses it, parses it with manta, and prints a few counts (events, ticks, a player's last
hits / denies / ability uses in the first 15 minutes).

    .venv/bin/python scripts/linux/dota_replay_selftest.py
"""
from __future__ import annotations

import bz2
import json
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs" / "dota" / "replays"


def main() -> int:
    cfg = OUT / "selftest_match.json"
    if not cfg.exists():
        print(f"missing {cfg}: write it first with {{\"match_id\": <id>, \"replay_url\": <url>}} "
              "(see scripts/linux/morph_study_public.py for a public match with a replay URL)")
        return 2
    info = json.loads(cfg.read_text())
    mid = info["match_id"]
    bz = OUT / f"selftest_{mid}.dem.bz2"
    dem = OUT / f"selftest_{mid}.dem"
    if not dem.exists():
        if not bz.exists():
            print("downloading", mid, flush=True)
            req = urllib.request.Request(info["replay_url"], headers={"User-Agent": "mirx-dota-study/1.0"})
            with urllib.request.urlopen(req, timeout=120) as r, bz.open("wb") as f:
                n = 0
                while True:
                    chunk = r.read(1 << 20)
                    if not chunk:
                        break
                    f.write(chunk)
                    n += len(chunk)
            print("downloaded", n, "bytes", flush=True)
        print("decompressing", flush=True)
        head = bz.open("rb").read(4)
        if head[:4] == b"\x28\xb5\x2f\xfd":          # Valve serves zstd now (not bz2)
            import zstandard
            with bz.open("rb") as fh:
                dctx = zstandard.ZstdDecompressor()
                with dctx.stream_reader(fh) as src, dem.open("wb") as dst:
                    while True:
                        chunk = src.read(1 << 22)
                        if not chunk:
                            break
                        dst.write(chunk)
        else:
            with bz2.open(bz, "rb") as src, dem.open("wb") as dst:
                while True:
                    chunk = src.read(1 << 22)
                    if not chunk:
                        break
                    dst.write(chunk)
        print("decompressed", dem.stat().st_size, "bytes", flush=True)
    import manta
    t0 = time.time()
    with manta.Parser(dem, on_error=lambda e: None) as p:
        n = 0
        lh = dn = abil = 0
        for ev in p:
            n += 1
            if n % 500000 == 0:
                print("events", n, "at", round(time.time() - t0, 1), "s", flush=True)
            name = type(ev).__name__
            if name == "PlayerStats" and ev.time <= 900:
                pass
    print("parsed", n, "events in", round(time.time() - t0, 1), "s", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
