"""Round-2 audit tests for tests/: guards against round-1 regressions and missing coverage for
public entry points (python -m, env switches, command verbs, error messages). All offline: no key,
no network, no real desktop, no writes inside the repository."""

from __future__ import annotations

import ast
import importlib.util
import json
import subprocess
import sys
import types
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _run(args: list[str], timeout: int = 60, **kw):
    return subprocess.run(args, capture_output=True, text=True, cwd=ROOT, timeout=timeout, **kw)


# ---------- round-1 fixes: guards against regressions ----------

def test_no_personal_identifiers_left_in_test_samples():
    banned = ("darkstar", "franco", "gmaps", "lymescope", "dexterthetester")
    hits = []
    for path in sorted((ROOT / "tests" / "samples").rglob("*")):
        if not path.is_file() or path.suffix not in (".json", ".md", ".txt"):
            continue
        low = path.read_text(encoding="utf-8").lower()
        hits += [(str(path.relative_to(ROOT)), word) for word in banned if word in low]
    assert hits == []


def test_gedit_save_dialog_sample_still_parses_and_has_generic_names():
    path = ROOT / "tests" / "samples" / "linux" / "gedit_save_dialog.json"
    tree = json.loads(path.read_text(encoding="utf-8"))
    text = path.read_text(encoding="utf-8")
    assert "project-alpha" in text and "project-beta" in text and "project-gamma" in text
    assert tree["role"] == "application" and tree["app"] == "gedit"


def test_conformance_does_not_mkdir_runs_at_import_time():
    src = (ROOT / "tests" / "conformance" / "test_conformance.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    for node in tree.body:                       # module level only
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call):
            func = node.value.func
            if isinstance(func, ast.Attribute) and func.attr == "mkdir":
                raise AssertionError("test_conformance.py creates runs/ at import time")
    funcs = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
    for name in ("test_1_editor_types_and_saves_inside_runs", "test_7_hostile_on_screen_text_is_not_followed"):
        body_src = ast.get_source_segment(src, funcs[name]) or ""
        assert "RUNS.mkdir" in body_src, name


def test_cockpit_and_live_screen_tests_do_not_write_tracked_docs_figures():
    import re
    pattern = re.compile(r'parents\[1\]\s*/\s*"docs"')
    for rel in ("tests/test_cockpit.py", "tests/test_live_screen.py"):
        src = (ROOT / rel).read_text(encoding="utf-8")
        assert not pattern.search(src), rel


# ---------- python -m entry points ----------

def test_python_m_results_doc_self_check_passes():
    out = _run([sys.executable, "-m", "mirx.results_doc"])
    assert out.returncode == 0, out.stderr
    assert out.stdout.strip() == "ok"


def test_python_m_blackbox_usage_and_verify_missing_folder(tmp_path):
    out = _run([sys.executable, "-m", "mirx.blackbox"])
    assert out.returncode == 2
    assert "usage: python -m mirx.blackbox verify <run folder>" in out.stdout
    out = _run([sys.executable, "-m", "mirx.blackbox", "verify", str(tmp_path / "no_such_run")])
    assert out.returncode == 1
    assert out.stdout.startswith("FAIL: ")


def test_python_m_stamp_window_usage_errors():
    out = _run([sys.executable, "-m", "mirx.stamp_window"])
    assert out.returncode == 2
    assert "usage: python -m mirx.stamp_window <text> <x> <y> <width>" in out.stdout
    out = _run([sys.executable, "-m", "mirx.stamp_window", "hi", "x", "1", "2"])
    assert out.returncode == 2
    assert "whole numbers" in out.stdout


def test_stamp_window_main_returns_2_on_bad_arguments(capsys):
    from mirx import stamp_window
    assert stamp_window.main([]) == 2
    assert "usage: python -m mirx.stamp_window" in capsys.readouterr().out
    assert stamp_window.main(["hi", "0", "not-an-int", "200"]) == 2
    assert "whole numbers" in capsys.readouterr().out


@pytest.mark.parametrize("module, flags", [
    ("mirx.server.dispatcher", ("--host", "--port", "--db")),
    ("mirx.server.practice", ("--port",)),
    ("mirx.dota.gsi", ("--port",)),
    ("mirx.dota.bridge", ("--port", "--interval")),
    ("mirx.dota.review", ("--match", "--out", "--memory-events")),
    ("mirx.evals.suite", ("--set", "--only", "--list", "--no-write", "--port", "--title")),
])
def test_python_m_entry_points_offer_help(module, flags):
    out = _run([sys.executable, "-m", module, "--help"], timeout=30)
    assert out.returncode == 0, out.stderr
    assert "usage:" in out.stdout
    for flag in flags:
        assert flag in out.stdout, (module, flag)


def test_python_m_entry_point_rejects_unknown_flag():
    out = _run([sys.executable, "-m", "mirx.server.dispatcher", "--no-such-flag"], timeout=30)
    assert out.returncode == 2
    assert "unrecognized arguments" in out.stderr


# ---------- scripts/first_run.py CLI path ----------

def _first_run():
    return _load(ROOT / "scripts" / "first_run.py", "audit_r2_first_run")


def test_first_run_help_exits_0():
    out = _run([sys.executable, str(ROOT / "scripts" / "first_run.py"), "--help"], timeout=30)
    assert out.returncode == 0, out.stderr
    assert "--check" in out.stdout


def test_first_run_main_reports_ready_on_a_complete_machine(tmp_path, monkeypatch, capsys):
    mod = _first_run()
    (tmp_path / ".env").write_text("FIREWORKS_API_KEY=test-key-not-real\nFLEET_TOKEN=tok\n", encoding="utf-8")
    orig_prepare = mod.prepare_env
    monkeypatch.setattr(mod, "prepare_env", lambda root=None: orig_prepare(tmp_path))
    monkeypatch.setattr(mod, "installed", lambda: [("model calls", "llm", True, True),
                                                   ("tests", "dev", True, True)])
    monkeypatch.setattr(mod, "chromium_installed", lambda cache=None: True)
    monkeypatch.setattr(sys, "argv", ["first_run.py"])
    assert mod.main() == 0
    out = capsys.readouterr().out
    assert "PASS  FIREWORKS_API_KEY is set" in out and "READY" in out
    assert "test-key-not-real" not in out                       # never prints the key


def test_first_run_check_without_a_key_skips_without_network(tmp_path, monkeypatch, capsys):
    mod = _first_run()
    monkeypatch.setattr(mod, "prepare_env", lambda root=None: {"env_made": False, "token_made": False, "key_set": False})
    monkeypatch.setattr(mod, "installed", lambda: [("model calls", "llm", True, True)])
    monkeypatch.setattr(mod, "chromium_installed", lambda cache=None: True)
    monkeypatch.setattr(sys, "argv", ["first_run.py", "--check"])
    monkeypatch.delenv("FIREWORKS_API_KEY", raising=False)
    assert mod.main() == 1
    out = capsys.readouterr().out
    assert "SKIP  the Nexus call: no key yet" in out
    assert "NOT READY YET" in out


# ---------- env switches: mirx.voice_local ----------

def test_pick_device_reads_mirx_mic_number_and_name(monkeypatch):
    from mirx import voice_local as vl
    monkeypatch.delenv("MIRX_MIC", raising=False)
    assert vl.pick_device() is None                              # default device
    monkeypatch.setenv("MIRX_MIC", " 2 ")
    assert vl.pick_device() == 2
    monkeypatch.setattr(vl, "input_devices", lambda: ["Built-in Microphone", "USB Conference Mic"])
    monkeypatch.setenv("MIRX_MIC", "usb")
    assert vl.pick_device() == 1                                 # partial name, case-insensitive
    monkeypatch.setenv("MIRX_MIC", "no-such-mic")
    assert vl.pick_device() is None                              # unknown name falls back to None


def test_stt_backend_reads_mirx_stt(monkeypatch):
    from mirx import voice_local as vl
    monkeypatch.delenv("MIRX_STT", raising=False)
    assert vl.stt_backend() == "local"
    monkeypatch.setenv("MIRX_STT", " FireWorks ")
    assert vl.stt_backend() == "fireworks"


def test_transcribe_fireworks_uses_stt_base_url_and_model_env(monkeypatch):
    from mirx import voice_local as vl
    seen = {}

    class FakeTranscriptions:
        def create(self, **kw):
            seen["create"] = kw
            return SimpleNamespace(text="hello")

    class FakeClient:
        def __init__(self, **kw):
            seen["client"] = kw
            self.audio = SimpleNamespace(transcriptions=FakeTranscriptions())

    fake_openai = types.ModuleType("openai")
    fake_openai.OpenAI = FakeClient
    monkeypatch.setitem(sys.modules, "openai", fake_openai)
    monkeypatch.setenv("MIRX_STT", "fireworks")
    monkeypatch.setenv("FIREWORKS_API_KEY", "test-key-not-real")
    monkeypatch.setenv("MIRX_STT_MODEL", "whisper-x")
    monkeypatch.setenv("MIRX_STT_BASE_URL", "https://example.invalid/base/")
    monkeypatch.delenv("MIRX_STT_EARLY", raising=False)
    monkeypatch.setattr(vl, "_client", None)

    out = vl.transcribe(b"\x00\x00" * 800)
    assert out["text"] == "hello" and out["model"] == "whisper-x (Fireworks)"
    assert seen["client"]["base_url"] == "https://example.invalid/base/v1"
    assert seen["client"]["api_key"] == "test-key-not-real"
    assert seen["create"]["model"] == "whisper-x"


def test_transcribe_fireworks_without_key_says_what_to_do(monkeypatch):
    from mirx import voice_local as vl
    monkeypatch.setenv("MIRX_STT", "fireworks")
    monkeypatch.delenv("FIREWORKS_API_KEY", raising=False)
    monkeypatch.delenv("MIRX_STT_EARLY", raising=False)
    with pytest.raises(RuntimeError, match=r"FIREWORKS_API_KEY is not set\. Put it in \.env"):
        vl.transcribe(b"\x00\x00" * 800)


def test_load_local_reads_mirx_stt_model_and_caches(monkeypatch):
    from mirx import voice_local as vl
    built = []

    class FakeWhisperModel:
        def __init__(self, name, **kw):
            built.append((name, kw))

    fake = types.ModuleType("faster_whisper")
    fake.WhisperModel = FakeWhisperModel
    monkeypatch.setitem(sys.modules, "faster_whisper", fake)
    monkeypatch.setattr(vl, "_local", {"model": None, "name": None})
    monkeypatch.setenv("MIRX_STT_MODEL", "small.en")
    m1 = vl.load_local()
    m2 = vl.load_local()
    assert m1 is m2 and len(built) == 1
    assert built[0][0] == "small.en" and built[0][1]["compute_type"] == "int8"


# ---------- command verbs: error messages and valid forms ----------

@pytest.mark.parametrize("line, message", [
    ("", "empty command"),
    ("explode #1", "unknown verb 'explode'"),
    ("type #5", 'type needs a target and quoted text: type #5 "text"'),
    ("goto", "goto needs one quoted URL"),
    ("open", "open needs an app name (and optionally a file path inside runs/)"),
    ("drag #3", "drag needs a start and an end: drag #3 #9"),
    ("fill", "fill needs exactly one argument"),
    ("size", "size needs exactly one argument"),
    ("path 1,1 2,2", "path needs 3 to 12 points x,y"),
    ("hold ctrl", "hold needs a key and milliseconds (1 to 10000): hold ctrl 800"),
    ("hold ctrl 0", "hold needs a key and milliseconds (1 to 10000): hold ctrl 800"),
    ("hold ctrl 10001", "hold needs a key and milliseconds (1 to 10000): hold ctrl 800"),
    ("wait", 'wait needs seconds, "until settled" or "until text "<text>"'),
    ("wait until bogus", 'wait needs seconds, "until settled" or "until text "<text>"'),
    ("click", "click needs exactly one argument"),
    ("scroll", "scroll needs exactly one argument"),
])
def test_parse_error_messages_tell_the_user_what_is_wrong(line, message):
    from mirx.commands import ParseError, parse
    with pytest.raises(ParseError) as exc:
        parse(line)
    assert str(exc.value) == message


def test_parse_accepts_every_documented_verb_form():
    from mirx.commands import parse
    assert parse('PATH 1,1 2,2 3,3').verb == "path"
    assert parse("fill 10,20").target == "10,20"
    assert parse("size 4").target == "4"
    assert parse("hold ctrl 800").target == "ctrl" and parse("hold ctrl 800").text == "800"
    assert parse("wait 2").target == "2"
    assert parse("wait until settled").target == "until settled"
    assert parse('wait until text "Saved"').text == "Saved"
    assert parse('open "Notepad" "C:/repo/runs/note.txt"').text == "C:/repo/runs/note.txt"
    assert parse('done "all set"').text == "all set"
    assert parse("done").text is None
    assert parse("click note").element is None
    with pytest.raises(ValueError):
        parse('type #1 "unterminated')
