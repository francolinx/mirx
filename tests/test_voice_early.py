"""Early transcription and the end-of-speech wait that follows the words (part of the build; MIRX_STT_EARLY=0 turns it off).
Design after Echo / Freefall (docs/THIRD_PARTY.md)."""
from array import array

from mirx import voice_local as vl

LOUD = array("h", [3000, -3000] * (vl.BLOCK // 2)).tobytes()
QUIET = array("h", [0] * vl.BLOCK).tobytes()


def speak(seg, early, loud_blocks):
    for _ in range(12):
        early.after_feed(seg.feed(QUIET))
    for _ in range(loud_blocks):
        early.after_feed(seg.feed(LOUD))
    assert seg.speaking


def quiet_until_close(seg, early, limit=60):
    for n in range(1, limit + 1):
        done = seg.feed(QUIET)
        early.after_feed(done)
        if done is not None:
            return n, done
    raise AssertionError("the segment never closed")


def fake(text, calls):
    def fn(pcm):
        calls.append(len(pcm))
        return {"text": text, "ms": 5, "model": "fake", "seconds": 1.0}
    return fn


def test_on_for_local_speech_to_text_and_zero_turns_it_off(monkeypatch):
    monkeypatch.delenv("MIRX_STT_EARLY", raising=False)
    monkeypatch.delenv("MIRX_STT", raising=False)
    assert vl.early_enabled()                                     # Whisper on this machine: on
    monkeypatch.setenv("MIRX_STT", "fireworks")
    assert not vl.early_enabled()                                 # a hosted model: not unless asked for
    monkeypatch.setenv("MIRX_STT_EARLY", "1")
    assert vl.early_enabled()
    monkeypatch.setenv("MIRX_STT_EARLY", "0")
    monkeypatch.delenv("MIRX_STT", raising=False)
    assert not vl.early_enabled()
    seg = vl.Segmenter()
    assert seg.end_override is None and seg.end_n == 20          # 600 ms unless the words say otherwise


def test_wait_follows_the_words():
    assert vl.end_ms_for("draw a red fire truck", 1500) == vl.FAST_END_MS
    assert vl.end_ms_for("open notepad and", 1500) == vl.HOLD_END_MS
    assert vl.end_ms_for("type hello world in the", 1500) == vl.HOLD_END_MS
    assert vl.end_ms_for("Open Notepad.", 700) == 600              # short: room to add "and type ..."
    assert vl.end_ms_for("draw a red fire truck", 500) == 600      # said too fast to be sure
    assert vl.end_ms_for("stop", 300) == vl.FAST_END_MS and vl.end_ms_for("", 900) == 600


def test_a_finished_request_closes_sooner_and_is_transcribed_once():
    calls = []
    seg = vl.Segmenter()
    early = vl.EarlyStt(seg, fake("draw a red fire truck", calls), threaded=False)
    speak(seg, early, 40)                                           # 1.2 s of speech
    n, done = quiet_until_close(seg, early)
    assert n == 12 and len(calls) == 1                              # 360 ms of quiet, not 600
    res = vl.transcribe(done)                                       # the early words are the answer
    assert res["text"] == "draw a red fire truck" and res["early"] is True and len(calls) == 1


def test_a_sentence_that_stops_on_and_is_given_longer():
    calls = []
    seg = vl.Segmenter()
    early = vl.EarlyStt(seg, fake("open notepad and", calls), threaded=False)
    speak(seg, early, 40)
    n, _done = quiet_until_close(seg, early)
    assert n == 28                                                  # 850 ms


def test_when_the_speaker_goes_on_the_early_words_are_dropped(monkeypatch):
    calls = []
    seg = vl.Segmenter()
    early = vl.EarlyStt(seg, fake("draw a red fire truck", calls), threaded=False)
    speak(seg, early, 40)
    for _ in range(9):                                              # a 270 ms pause: the early run starts
        early.after_feed(seg.feed(QUIET))
    assert early.started == 1 and seg.end_override == 12
    for _ in range(20):                                             # ... and the speaker goes on
        early.after_feed(seg.feed(LOUD))
    assert early.dropped == 1 and seg.end_override is None and early.job is None
    early.fn = fake("draw a red fire truck with a ladder", calls)
    n, done = quiet_until_close(seg, early)
    assert early.started == 2 and n == 12
    assert vl.transcribe(done)["text"] == "draw a red fire truck with a ladder"


def test_a_segment_with_no_early_run_is_not_claimed():
    assert vl._claim_early(b"\x00\x01" * 200) is None
