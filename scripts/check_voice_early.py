r"""Cross-check of early transcription with the real speech-to-text of this machine, without a microphone.

A spoken sentence from a WAV file (16 kHz, mono, 16 bit) is fed to the same Segmenter the microphone
listener uses, 30 ms a block at real speed, once with early transcription and once without. Printed for
each: when the segment closed and when the words were ready, both counted from the end of the speech.

    .venv\Scripts\python.exe scripts\check_voice_early.py runs\voice_check\sentence.wav

On Windows a test sentence can be made with the built-in voice (this file is for the check only, never
for a video):  powershell -File scripts\make_test_sentence.ps1
"""
import sys
import time
import wave
from array import array
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from mirx import voice_local as vl  # noqa: E402


def blocks_of(path: str) -> tuple[list[bytes], int]:
    with wave.open(path, "rb") as w:
        if (w.getframerate(), w.getnchannels(), w.getsampwidth()) != (vl.RATE, 1, 2):
            raise SystemExit("the WAV must be 16 kHz, mono, 16 bit")
        pcm = w.readframes(w.getnframes())
    samples = array("h", pcm)
    loud = [i for i, v in enumerate(samples) if abs(v) > 900]
    if not loud:
        raise SystemExit("no speech in the file")
    speech = samples[max(0, loud[0] - 800):loud[-1] + 400]            # trim the file's own leading and trailing quiet
    quiet = array("h", [0] * vl.BLOCK)
    data = array("h", [0] * (vl.BLOCK * 14)) + speech
    n_speech = len(data) // vl.BLOCK + 1
    data += array("h", [0] * (vl.BLOCK * 45))
    out = [data[i:i + vl.BLOCK].tobytes() for i in range(0, len(data) - vl.BLOCK + 1, vl.BLOCK)]
    assert len(quiet.tobytes()) == len(out[0])
    return out, n_speech


def run(blocks: list[bytes], n_speech: int, early_on: bool) -> dict:
    seg = vl.Segmenter()
    early = vl.EarlyStt(seg) if early_on else None
    t0 = time.perf_counter()
    t_speech_end = t_close = None
    done = None
    for i, block in enumerate(blocks):
        target = t0 + (i + 1) * vl.BLOCK_S                            # real speed
        while time.perf_counter() < target:
            time.sleep(0.002)
        if i == n_speech:
            t_speech_end = time.perf_counter()
        done = seg.feed(block)
        if early is not None:
            early.after_feed(done)
        if done is not None:
            t_close = time.perf_counter()
            break
    if done is None:
        return {"error": "the segment never closed"}
    res = vl.transcribe(done)
    t_text = time.perf_counter()
    return {"early": early_on, "close_ms": round((t_close - t_speech_end) * 1000), "words_ms": round((t_text - t_speech_end) * 1000),
            "stt_ms": res.get("ms"), "used_early": bool(res.get("early")), "text": res.get("text"), "model": res.get("model")}


def main() -> int:
    path = sys.argv[1] if len(sys.argv) > 1 else "runs/voice_check/sentence.wav"
    blocks, n_speech = blocks_of(path)
    vl.load_local()                                                  # load the model before timing anything
    vl.transcribe(b"".join(blocks[10:40]))                           # and warm it once
    rows = [run(blocks, n_speech, False), run(blocks, n_speech, True), run(blocks, n_speech, False), run(blocks, n_speech, True)]
    for r in rows:
        print("RUN", r)
    off = [r["words_ms"] for r in rows if not r.get("early") and "words_ms" in r]
    on = [r["words_ms"] for r in rows if r.get("early") and "words_ms" in r]
    same = len({(r.get("text") or "").strip().lower().rstrip(".") for r in rows}) == 1
    if off and on:
        print(f"SUMMARY words ready after the end of speech: {min(off)} ms without, {min(on)} ms with early transcription; "
              f"same words every time: {same}; early transcript used: {all(r['used_early'] for r in rows if r.get('early'))}")
    return 0 if same and on and off else 1


if __name__ == "__main__":
    raise SystemExit(main())
