"""Mirx's ears: Parakeet v3 when it is on the machine, Whisper otherwise."""
import struct
import sys
import types

import pytest

from mirx import stt_parakeet as P
from mirx import voice_local as V


def whole_model(root):
    here = P.folder(root)
    here.mkdir(parents=True)
    for name in P.FILES.values():
        with open(here / name, "wb") as f:
            f.truncate(P.MIN_BYTES[name])            # a sparse file of the right size: no real megabytes
    return here


class FakeStream:
    def __init__(self): self.fed = None; self.result = types.SimpleNamespace(text="")
    def accept_waveform(self, rate, audio): self.fed = (rate, len(audio))


class FakeRecognizer:
    made = []

    @classmethod
    def from_transducer(cls, **kw):
        rec = cls(); rec.kw = kw; cls.made.append(rec); return rec

    def create_stream(self): return FakeStream()
    def decode_stream(self, stream): stream.result.text = " Open the calculator. "


@pytest.fixture
def machine(tmp_path, monkeypatch):
    """A machine with its own model folder, a stand-in for sherpa-onnx, and nothing loaded yet."""
    monkeypatch.setenv("MIRX_MODELS", str(tmp_path))
    monkeypatch.delenv("MIRX_STT", raising=False)
    monkeypatch.setitem(sys.modules, "sherpa_onnx", types.SimpleNamespace(OfflineRecognizer=FakeRecognizer))
    monkeypatch.setattr(P, "runtime", lambda: True)
    monkeypatch.setitem(P._state, "rec", None)
    monkeypatch.setitem(P._state, "path", None)
    monkeypatch.setitem(V._parakeet_off, "why", None)
    monkeypatch.setitem(V._local, "model", None)
    monkeypatch.setitem(V._local, "name", None)
    FakeRecognizer.made.clear()
    return tmp_path


def pcm(seconds=1.0):
    return struct.pack("<%dh" % int(16000 * seconds), *([1000] * int(16000 * seconds)))


def test_whisper_is_the_ears_of_a_machine_without_the_model(machine):
    assert P.on_disk() is None and not P.ready()
    assert V.local_engine() == "whisper"
    assert "not in" in P.missing()


def test_a_download_that_broke_off_is_not_a_model(machine):
    here = whole_model(machine)
    (here / "encoder.int8.onnx").write_bytes(b"half")
    assert P.on_disk() is None and V.local_engine() == "whisper"


def test_parakeet_is_used_by_itself_once_it_is_on_the_machine(machine):
    here = whole_model(machine)
    assert P.ready() and V.local_engine() == "parakeet"
    res = V.transcribe(pcm())
    assert res["text"] == "Open the calculator." and res["model"] == "parakeet-tdt-0.6b-v3 (local)"
    kw = FakeRecognizer.made[0].kw
    assert kw["encoder"] == str(here / "encoder.int8.onnx") and kw["model_type"] == "nemo_transducer"
    assert kw["provider"] == "cpu"                                  # the audio never leaves this machine
    V.load_local()
    assert V._local["name"] == P.NAME and V._local["path"] == str(here)
    assert len(FakeRecognizer.made) == 1                            # loaded once


def test_whisper_can_be_asked_for_by_name(machine, monkeypatch):
    whole_model(machine)
    monkeypatch.setenv("MIRX_STT", "whisper")
    assert V.local_engine() == "whisper"


def test_whisper_takes_over_when_parakeet_will_not_load(machine, monkeypatch):
    whole_model(machine)

    def broken(**kw): raise RuntimeError("bad model file")
    monkeypatch.setattr(FakeRecognizer, "from_transducer", staticmethod(broken))
    heard = {}
    monkeypatch.setattr(V, "load_local", lambda name=None: heard.setdefault("whisper", True) and types.SimpleNamespace(
        transcribe=lambda *a, **k: ([types.SimpleNamespace(text="hello")], None)))
    monkeypatch.setitem(V._local, "name", "base.en")
    res = V.transcribe(pcm())
    assert res["text"] == "hello" and res["model"].startswith("whisper")
    assert "bad model file" in V._parakeet_off["why"] and V.local_engine() == "whisper"


def test_asked_for_by_name_it_fails_in_words_and_does_not_fall_back(machine, monkeypatch):
    monkeypatch.setenv("MIRX_STT", "parakeet")
    assert V.local_engine() == "parakeet"
    with pytest.raises(RuntimeError, match="Parakeet v3"):
        V.load_local()


def test_nothing_shorter_than_a_tenth_of_a_second_is_decoded(machine):
    whole_model(machine)
    assert P.transcribe(pcm(0.05)) == ""
