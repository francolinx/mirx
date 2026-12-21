"""Parakeet v3 as Mirx's ears: NVIDIA's speech model on this machine's CPU, through sherpa-onnx.

Whisper base (the first ears) is small and quick but kept missing Franco's words. Parakeet TDT 0.6B v3 is the
model the open voice agents use for local speech on a plain CPU (Echo runs it on Windows): about 670 MB on
disk, much better at ordinary fast speech, and it does not make up "thank you" out of silence the way
Whisper does. The audio still never leaves the machine.

Three files and a word list, from the sherpa-onnx export of the model:

    encoder.int8.onnx  decoder.int8.onnx  joiner.int8.onnx  tokens.txt

They live in Mirx's own model folder (`~/.cache/mirx/models/parakeet-tdt-0.6b-v3-int8`, or MIRX_MODELS), never
in a cache that an environment variable may point at a drive that is not there. `scripts/get_speech_model.py`
fetches them. When the files or the `sherpa-onnx` package are missing, Mirx keeps listening with Whisper.

Model: nvidia/parakeet-tdt-0.6b-v3 (CC-BY-4.0). Export: csukuangfj/sherpa-onnx-nemo-parakeet-tdt-0.6b-v3-int8.
Runtime: sherpa-onnx (Apache-2.0). See docs/THIRD_PARTY.md.
"""
from __future__ import annotations

import importlib.util
import os
import threading
from pathlib import Path

NAME = "parakeet-tdt-0.6b-v3"
REPO = "csukuangfj/sherpa-onnx-nemo-parakeet-tdt-0.6b-v3-int8"
FOLDER = "parakeet-tdt-0.6b-v3-int8"
FILES = {"encoder": "encoder.int8.onnx", "decoder": "decoder.int8.onnx", "joiner": "joiner.int8.onnx",
         "tokens": "tokens.txt"}
# a file smaller than this is a download that broke off, not the model
MIN_BYTES = {"encoder.int8.onnx": 500_000_000, "decoder.int8.onnx": 5_000_000, "joiner.int8.onnx": 2_000_000,
             "tokens.txt": 10_000}

_state: dict = {"rec": None, "path": None}
_lock = threading.Lock()


def models_dir() -> Path:
    return Path(os.environ.get("MIRX_MODELS") or (Path.home() / ".cache" / "mirx" / "models"))


def folder(root: Path | None = None) -> Path:
    return (root or models_dir()) / FOLDER


def on_disk(root: Path | None = None) -> Path | None:
    """The model's folder when all four files are there whole, else None. Nothing is downloaded."""
    here = folder(root)
    try:
        for name in FILES.values():
            f = here / name
            if not f.is_file() or f.stat().st_size < MIN_BYTES[name]:
                return None
    except OSError:
        return None
    return here


def runtime() -> bool:
    """True when the sherpa-onnx package is installed (it is not imported for the question)."""
    try:
        return importlib.util.find_spec("sherpa_onnx") is not None
    except (ImportError, ValueError):
        return False


def ready(root: Path | None = None) -> bool:
    return runtime() and on_disk(root) is not None


def missing(root: Path | None = None) -> str:
    """In words, what stands between this machine and Parakeet. Empty when nothing does."""
    parts = []
    if not runtime():
        parts.append("the sherpa-onnx package is not installed")
    if on_disk(root) is None:
        parts.append(f"the model is not in {folder(root)}")
    return "; ".join(parts)


def load(root: Path | None = None):
    """The recognizer, loaded once."""
    with _lock:
        if _state["rec"] is None:
            here = on_disk(root)
            if here is None:
                raise RuntimeError(f"the speech model Parakeet v3 is not in {folder(root)} "
                                   "(scripts/get_speech_model.py fetches it)")
            import sherpa_onnx
            _state["rec"] = sherpa_onnx.OfflineRecognizer.from_transducer(
                encoder=str(here / FILES["encoder"]), decoder=str(here / FILES["decoder"]),
                joiner=str(here / FILES["joiner"]), tokens=str(here / FILES["tokens"]),
                num_threads=max(2, min(8, os.cpu_count() or 4)), sample_rate=16000, feature_dim=80,
                decoding_method="greedy_search", model_type="nemo_transducer", provider="cpu")
            _state["path"] = str(here)
        return _state["rec"]


def loaded_from() -> str | None:
    return _state["path"]


def transcribe(pcm: bytes, rate: int = 16000) -> str:
    """The words in one stretch of 16-bit mono speech."""
    import numpy as np
    rec = load()
    audio = np.frombuffer(pcm[:len(pcm) // 2 * 2], dtype=np.int16).astype(np.float32) / 32768.0
    if audio.size < rate // 10:                      # under a tenth of a second: nothing to hear
        return ""
    with _lock:                                      # one decode at a time (the early pass runs on its own thread)
        stream = rec.create_stream()
        stream.accept_waveform(rate, audio)
        rec.decode_stream(stream)
        return (stream.result.text or "").strip()


def download(root: Path | None = None, say=print) -> Path:
    """Fetch the four files into Mirx's own model folder. Files already there whole are kept."""
    from huggingface_hub import hf_hub_download
    here = folder(root)
    here.mkdir(parents=True, exist_ok=True)
    for name in FILES.values():
        f = here / name
        if f.is_file() and f.stat().st_size >= MIN_BYTES[name]:
            say(f"have {name} ({f.stat().st_size / 1e6:.0f} MB)")
            continue
        say(f"fetching {name} ...")
        hf_hub_download(repo_id=REPO, filename=name, local_dir=str(here))
        say(f"got {name} ({(here / name).stat().st_size / 1e6:.0f} MB)")
    if on_disk(root) is None:
        raise RuntimeError(f"the download did not leave a whole model in {here}")
    return here
