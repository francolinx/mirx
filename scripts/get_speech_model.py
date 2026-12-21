"""Fetch Mirx's ears: the Parakeet v3 speech model (about 670 MB), into Mirx's own model folder.

    python scripts/get_speech_model.py            fetch what is missing, then load it once and say how long that took
    python scripts/get_speech_model.py --check    only say what is here

It needs the sherpa-onnx package (`pip install sherpa-onnx`). With the model in place Mirx uses it by
itself; `MIRX_STT=whisper` goes back to Whisper. Nothing is sent anywhere: the files come from Hugging Face
(csukuangfj/sherpa-onnx-nemo-parakeet-tdt-0.6b-v3-int8) and the speech stays on this machine.
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from mirx import stt_parakeet as P  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--check", action="store_true", help="only say what is here")
    args = ap.parse_args()
    print(f"folder: {P.folder()}")
    print(f"sherpa-onnx installed: {'yes' if P.runtime() else 'no (pip install sherpa-onnx)'}")
    print(f"model on disk: {'yes' if P.on_disk() else 'no'}")
    if args.check:
        return 0 if P.ready() else 1
    try:
        P.download()
    except Exception as exc:  # noqa: BLE001
        print(f"ERROR the speech model could not be fetched: {type(exc).__name__}: {str(exc)[:200]}")
        return 1
    if not P.runtime():
        print("The model is here. Install the runtime to use it: pip install sherpa-onnx")
        return 1
    t0 = time.perf_counter()
    P.load()
    print(f"loaded in {time.perf_counter() - t0:.1f} s. Mirx now hears with {P.NAME}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
