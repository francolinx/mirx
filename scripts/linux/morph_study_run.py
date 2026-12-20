"""S-34: download, decompress and parse the 5 public Morphling games (background job).

Reads runs/dota/replays/study_candidates.json; for each match: download the replay .bz2 (cached),
decompress (zstd or bz2), run runs/dota/tools/mirxdump_bin <dem> 900 into
runs/dota/replays/<match>.dump.jsonl. Logs one line per step; pid and log in NOW.md.
"""
from __future__ import annotations
import bz2, json, subprocess, time, urllib.request
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
REP = ROOT / "runs" / "dota" / "replays"
BIN = ROOT / "runs" / "dota" / "tools" / "mirxdump_bin"

def main():
    cands = json.loads((REP / "study_candidates.json").read_text())
    print("candidates", len(cands), flush=True)
    for c in cands:
        mid = c["match_id"]
        bz = REP / f"{mid}.dem.bz2"; dem = REP / f"{mid}.dem"; dump = REP / f"{mid}.dump.jsonl"
        if not dump.exists():
            if not dem.exists():
                if not bz.exists():
                    print("download", mid, flush=True)
                    req = urllib.request.Request(c["replay_url"], headers={"User-Agent": "mirx-dota-study/1.0"})
                    try:
                        with urllib.request.urlopen(req, timeout=180) as r, bz.open("wb") as f:
                            n = 0
                            while True:
                                ch = r.read(1 << 20)
                                if not ch: break
                                f.write(ch); n += len(ch)
                        print("downloaded", mid, n, "bytes", flush=True)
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
            print("parsed", mid, dump.stat().st_size, "bytes", flush=True)
        time.sleep(1)
    print("DONE", flush=True)

if __name__ == "__main__":
    main()
