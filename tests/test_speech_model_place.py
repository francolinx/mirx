"""Where the speech model is looked for: a copy on this machine is used wherever the Hugging Face cache is
said to be, so a cache on a drive that is not plugged in cannot stop Mirx from hearing."""
import sys
import types
from pathlib import Path

import pytest

from mirx import voice_local


def _snapshot(cache: Path, name: str = "base.en", files=voice_local._NEEDED, rev: str = "abc123") -> Path:
    snap = cache / f"models--Systran--faster-whisper-{name}" / "snapshots" / rev
    snap.mkdir(parents=True)
    for f in files:
        (snap / f).write_bytes(b"x")
    return snap


@pytest.fixture
def clean_env(monkeypatch, tmp_path):
    for k in ("HF_HUB_CACHE", "HUGGINGFACE_HUB_CACHE", "HF_HOME", "XDG_CACHE_HOME", "MIRX_MODELS", "MIRX_STT_MODEL"):
        monkeypatch.delenv(k, raising=False)
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: home))
    monkeypatch.setitem(voice_local._local, "model", None)
    monkeypatch.setitem(voice_local._local, "name", None)
    return home


def test_a_cache_on_a_drive_that_is_not_there_is_passed_over(clean_env, monkeypatch, tmp_path):
    """The case on the laptop: HF_HOME names an external disk that is unplugged, the model is in the home folder."""
    gone = tmp_path / "not_a_folder.txt"
    gone.write_text("a file, so nothing can be made under it")
    monkeypatch.setenv("HF_HOME", str(gone / "hf_cache"))
    snap = _snapshot(clean_env / ".cache" / "huggingface" / "hub")
    assert voice_local.model_on_disk("base.en") == str(snap)
    assert voice_local.download_root() == str(clean_env / ".cache" / "huggingface" / "hub")


def test_the_cache_the_environment_names_comes_first_when_it_has_the_model(clean_env, monkeypatch, tmp_path):
    named = _snapshot(tmp_path / "ssd" / "hub", rev="named")
    _snapshot(clean_env / ".cache" / "huggingface" / "hub", rev="home")
    monkeypatch.setenv("HF_HOME", str(tmp_path / "ssd"))
    assert voice_local.model_on_disk("base.en") == str(named)
    assert voice_local.hub_caches()[0] == tmp_path / "ssd" / "hub"
    assert voice_local.hub_caches()[-1] == clean_env / ".cache" / "mirx" / "models"


def test_half_a_download_is_not_a_model_and_a_folder_can_be_named_outright(clean_env, tmp_path):
    hub = clean_env / ".cache" / "huggingface" / "hub"
    _snapshot(hub, files=("config.json",), rev="half")
    assert voice_local.model_on_disk("base.en") is None
    whole = _snapshot(hub, rev="whole")
    assert voice_local.model_on_disk("base.en") == str(whole)
    assert voice_local.model_on_disk(str(whole)) == str(whole)
    assert voice_local.model_on_disk("tiny.en") is None            # another model: not on this machine


def test_nothing_writable_named_first_the_download_goes_to_mirx_own_folder(clean_env, monkeypatch, tmp_path):
    blocker = tmp_path / "blocker"
    blocker.write_text("x")
    monkeypatch.setenv("HF_HUB_CACHE", str(blocker / "hub"))
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: blocker))     # the default cache cannot be made either
    monkeypatch.setenv("MIRX_MODELS", str(tmp_path / "mine"))
    assert voice_local.download_root() == str(tmp_path / "mine") and (tmp_path / "mine").is_dir()


def _fake_whisper(monkeypatch, fail_for=()):
    made: list[dict] = []

    class WhisperModel:
        def __init__(self, name, **kw):
            made.append({"name": name, **kw})
            if name in fail_for:
                raise OSError("no such drive")

    mod = types.ModuleType("faster_whisper")
    mod.WhisperModel = WhisperModel
    utils = types.ModuleType("faster_whisper.utils")
    utils._MODELS = {"base.en": "Systran/faster-whisper-base.en"}
    monkeypatch.setitem(sys.modules, "faster_whisper", mod)
    monkeypatch.setitem(sys.modules, "faster_whisper.utils", utils)
    return made


def test_load_uses_the_copy_on_this_machine_and_asks_for_no_download(clean_env, monkeypatch, tmp_path):
    made = _fake_whisper(monkeypatch)
    monkeypatch.setenv("HF_HOME", str(tmp_path / "unplugged" / "hf_cache"))
    snap = _snapshot(clean_env / ".cache" / "huggingface" / "hub")
    voice_local.load_local()
    assert made[0]["name"] == str(snap) and "download_root" not in made[0]
    assert voice_local._local["path"] == str(snap)
    voice_local.load_local()
    assert len(made) == 1                                           # loaded once


def test_with_no_copy_it_downloads_into_a_folder_that_exists(clean_env, monkeypatch, tmp_path):
    made = _fake_whisper(monkeypatch)
    blocker = tmp_path / "blocker"
    blocker.write_text("x")
    monkeypatch.setenv("HF_HOME", str(blocker / "hf_cache"))       # cannot be made: like a missing drive
    voice_local.load_local()
    assert made[0]["name"] == "base.en"
    assert made[0]["download_root"] == str(clean_env / ".cache" / "huggingface" / "hub")


def test_a_model_that_cannot_be_had_is_said_in_words(clean_env, monkeypatch):
    _fake_whisper(monkeypatch, fail_for=("base.en",))
    with pytest.raises(RuntimeError) as err:
        voice_local.load_local()
    said = str(err.value)
    assert "speech model" in said and "could not be downloaded" in said and "looked in" in said
