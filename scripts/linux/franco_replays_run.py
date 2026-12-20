"""S-43: download, decompress and parse Franco's 10 Morphling replays (background job).

Reads runs/dota/replays/franco_matches_detail.json; per match: download .bz2, decompress
(zstd/bz2), run mirxdump <dem> 900 into runs/dota/replays/franco_<match>.dump.jsonl.
"""
from __future__ import annotations
import bz2, json, subprocess, time, urllib.request
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
REP = ROOT / "runs" / "dota" / "replays"
BIN = ROOT / "runs" / "dota" / "tools" / "mirxdump_bin"

def main():
    det = json.loads((REP / "franco_matches_detail.json").read_text())
    print("games", len(det), flush=True)
    for c in det:
        if not c.get("replay_url"):
            print("no replay", c["match_id"], flush=True); continue
        mid = c["match_id"]
        bz = REP / f"franco_{mid}.dem.bz2"; dem = REP / f"franco_{mid}.dem"; dump = REP / f"franco_{mid}.dump.jsonl"
        if dump.exists():
            print("already", mid, flush=True); continue
        if not dem.exists():
            if not bz.exists():
                print("download", mid, flush=True)
                try:
                    req = urllib.request.Request(c["replay_url"], headers={"User-Agent": "mirx-dota-study/1.0"})
                    with urllib.request.urlopen(req, timeout=180) as r, bz.open("wb") as f:
                        n = 0
                        while True:
                            ch = r.read(1 << 20)
                            if not ch: break
                            f.write(ch); n += len(ch)
                    print("downloaded", mid, n, flush=True)
                except Exception as e:
                    print("download FAIL", mid, type(e).__name__, str(e)[:80], flush=True); continue
            head = bz.open("rb").read(4)
            try:
                if head == b"\x28\xb5\x2f\xfd":
                    import zstandard
                    with bz.open("rb") as fh, zstandard.ZstdDecompressor().stream_reader(fh) as src, dem.open("wb") as dst:
                        while True:
                            ch = src.read(1 << 22)
                            if not ch: break
                            dst.write(ch)
                else:
                    with bz2.open(bz, "rb") as src, dem.open("wb") as dst:
                        while True:
                            ch = src.read(1 << 22)
                            if not ch: break
                            dst.write(ch)
                print("decompressed", mid, dem.stat().st_size, flush=True)
            except Exception as e:
                print("decompress FAIL", mid, type(e).__name__, str(e)[:80], flush=True); continue
        print("parse", mid, flush=True)
        with dump.open("w") as out:
            subprocess.run([str(BIN), str(dem), "900"], stdout=out, stderr=subprocess.DEVNULL, timeout=300)
        print("parsed", mid, dump.stat().st_size, flush=True)
        try: bz.unlink()
        except Exception: pass
    print("DONE", flush=True)

if __name__ == "__main__":
    main()
