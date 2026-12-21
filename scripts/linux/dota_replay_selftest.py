"""S-25: prove a replay parser works on a public replay (no account id needed).

Downloads the replay from the URL in runs/dota/replays/selftest_match.json (never committed),
decompresses it, parses it with manta (not on PyPI: install it from its repository first), and prints
the number of events parsed. Exits 1 when nothing was parsed.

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
            import os
            req = urllib.request.Request(info["replay_url"], headers={"User-Agent": "mirx-dota-study/1.0"})
            part = bz.with_suffix(bz.suffix + ".part")
            try:
                with urllib.request.urlopen(req, timeout=120) as r, part.open("wb") as f:
                    n = 0
                    while True:
                        chunk = r.read(1 << 20)
                        if not chunk:
                            break
                        f.write(chunk)
                        n += len(chunk)
                os.replace(part, bz)          # only a complete download is kept
            except Exception as exc:  # noqa: BLE001
                part.unlink(missing_ok=True)
                print(f"download failed ({exc}); Valve replay URLs expire after a few days: put a fresh one in {cfg}")
                return 1
            print("downloaded", n, "bytes", flush=True)
        print("decompressing", flush=True)
        head = bz.open("rb").read(4)
        if head[:4] == b"\x28\xb5\x2f\xfd":          # Valve serves zstd now (not bz2)
            try:
                import zstandard
            except ImportError:
                print("zstandard is not installed: pip install zstandard, then rerun")
                return 2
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
    try:
        import manta
    except ImportError:
        print("manta is not installed: install it from its repository (see docs/CODE_REVIEW.md) and rerun")
        return 2
    t0 = time.time()
    errs = []
    with manta.Parser(dem, on_error=errs.append) as p:
        n = 0
        for ev in p:
            n += 1
            if n % 500000 == 0:
                print("events", n, "at", round(time.time() - t0, 1), "s", flush=True)
    print("parsed", n, "events in", round(time.time() - t0, 1), "s,", len(errs), "parse errors", flush=True)
    if errs:
        print("first parse error:", errs[0], file=sys.stderr)
        return 1
    if n == 0:
        print("no events parsed: the parser or the replay file is wrong", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
