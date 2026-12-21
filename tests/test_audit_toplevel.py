"""Open-source readiness audit: fixes and missing tests for the top-level src/mirx modules. Offline only."""

from __future__ import annotations

import json
import os
import platform
import subprocess
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from mirx import blackbox as B
from mirx import commands, env, ledger as ledger_mod, meeting, replay, router as router_mod, story, voice_local
from mirx.agent_runner import DispatcherClient
from mirx.overlay import Overlay
from mirx.picture import PicturePlanner
from mirx.router import DeadlineMissed, Router
from mirx.stamp_window import main as stamp_main

ROOT = Path(__file__).resolve().parents[1]


# ---------- blackbox: machine name, thread-safe chain, verify CLI ----------

def test_blackbox_records_this_machine_not_always_mac(tmp_path):
    want = {"Windows": "windows", "Darwin": "mac", "Linux": "linux"}.get(platform.system(), platform.system().lower())
    bb = B.Blackbox("open Clock", root=tmp_path)
    assert bb.machine == want
    bb.finish(True, "done")
    assert B.Blackbox("x", machine="other", root=tmp_path).machine == "other"


def test_blackbox_concurrent_writes_keep_the_hash_chain(tmp_path):
    bb = B.Blackbox("concurrent", root=tmp_path)

    def writer(tag):
        for i in range(40):
            bb.write("look", tag=tag, i=i)

    threads = [threading.Thread(target=writer, args=(t,)) for t in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    bb.finish(True, "done")
    ok, msg = B.verify(bb.dir)
    assert ok, msg
    lines = [json.loads(l) for l in (bb.dir / "trace.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    assert [l["seq"] for l in lines] == list(range(1, len(lines) + 1))
    assert len(lines) == 1 + 160 + 1


def test_blackbox_verify_cli_exit_codes(tmp_path):
    bb = B.Blackbox("open Clock", root=tmp_path)
    bb.write("act", what="tap")
    bb.finish(True, "done")
    run_env = dict(os.environ, PYTHONPATH=str(ROOT / "src"))
    good = subprocess.run([sys.executable, "-m", "mirx.blackbox", "verify", str(bb.dir)],
                          capture_output=True, text=True, env=run_env, timeout=30)
    assert good.returncode == 0 and "OK:" in good.stdout, good.stdout + good.stderr
    (bb.dir / "trace.jsonl").write_text(
        (bb.dir / "trace.jsonl").read_text(encoding="utf-8").replace("tap", "tampered", 1), encoding="utf-8")
    bad = subprocess.run([sys.executable, "-m", "mirx.blackbox", "verify", str(bb.dir)],
                         capture_output=True, text=True, env=run_env, timeout=30)
    assert bad.returncode == 1 and "FAIL:" in bad.stdout
    usage = subprocess.run([sys.executable, "-m", "mirx.blackbox"], capture_output=True, text=True,
                           env=run_env, timeout=30)
    assert usage.returncode == 2 and "usage" in usage.stdout


# ---------- meeting: an empty transcript line must not match every quote ----------

def test_meeting_quote_is_not_matched_to_an_empty_line():
    lines = [{"speaker": "A", "text": ""}, {"speaker": "B", "text": "I will send the invoice tomorrow"}]
    out = meeting.parse_commitments(
        '[{"quote": "I will send the invoice", "speaker": "B", "task": "Send invoice"}]', lines)
    assert len(out) == 1 and out[0].line_index == 1


# ---------- env: load_dotenv and fleet_token ----------

def test_load_dotenv_reads_pairs_and_does_not_override(tmp_path, monkeypatch):
    path = tmp_path / ".env"
    path.write_text('# comment\nMIRX_TEST_A="quoted value"\nMIRX_TEST_B=plain\n', encoding="utf-8")
    monkeypatch.delenv("MIRX_TEST_A", raising=False)
    monkeypatch.setenv("MIRX_TEST_B", "already")
    env.load_dotenv(path)
    assert os.environ["MIRX_TEST_A"] == "quoted value"
    assert os.environ["MIRX_TEST_B"] == "already"


def test_fleet_token_missing_says_what_to_do(monkeypatch):
    monkeypatch.setattr(env, "load_dotenv", lambda *a, **k: None)
    monkeypatch.delenv("FLEET_TOKEN", raising=False)
    with pytest.raises(RuntimeError, match="first_run.py"):
        env.fleet_token()


# ---------- router: clear errors and logging a failed stream ----------

def test_router_missing_key_says_what_to_do(tmp_path, monkeypatch):
    monkeypatch.delenv("FIREWORKS_API_KEY", raising=False)
    r = Router(ledger_mod.Ledger(tmp_path / "l.jsonl"), prices={})
    with pytest.raises(RuntimeError, match="first_run.py"):
        _ = r.client


def test_router_missing_openai_package_says_what_to_install(tmp_path, monkeypatch):
    monkeypatch.setenv("FIREWORKS_API_KEY", "test-key-not-real")
    monkeypatch.setitem(sys.modules, "openai", None)
    r = Router(ledger_mod.Ledger(tmp_path / "l.jsonl"), prices={})
    with pytest.raises(RuntimeError, match=r"\.\[llm\]"):
        _ = r.client


def test_stream_json_logs_and_closes_on_a_mid_stream_error(tmp_path):
    class BrokenStream:
        def __init__(self):
            self.closed = False

        def __iter__(self):
            yield SimpleNamespace(model="m", usage=None,
                                  choices=[SimpleNamespace(delta=SimpleNamespace(content='{"x": '))])
            raise RuntimeError("connection reset")

        def close(self):
            self.closed = True

    class Client:
        def __init__(self):
            self.stream = BrokenStream()
            self.chat = SimpleNamespace(completions=SimpleNamespace(create=lambda **kw: self.stream))

    client = Client()
    led = ledger_mod.Ledger(tmp_path / "l.jsonl")
    r = Router(led, client=client, prices={})
    with pytest.raises(RuntimeError, match="connection reset"):
        r.stream_json([{"role": "user", "content": "x"}], lambda buf: None, task_id="t", label="locate")
    assert client.stream.closed
    rows = ledger_mod.read(led.path)
    assert len(rows) == 1 and rows[0]["command"] == "locate" and rows[0]["kind"] == "decide"


# ---------- voice_local: helpful errors on other systems / without faster-whisper ----------

def test_local_stt_without_faster_whisper_says_how_to_install(monkeypatch):
    monkeypatch.setitem(sys.modules, "faster_whisper", None)
    monkeypatch.setitem(voice_local._local, "model", None)
    monkeypatch.setitem(voice_local._local, "name", None)
    with pytest.raises(RuntimeError, match="faster-whisper"):
        voice_local.load_local("base.en")


@pytest.mark.skipif(sys.platform == "win32", reason="tests the refusal off Windows")
def test_mic_off_windows_names_the_platform():
    with pytest.raises(RuntimeError, match="Windows only"):
        voice_local.Mic()


# ---------- story: draft header has no personal name; stamp child finds mirx ----------

def test_write_sheet_draft_header_is_generic(tmp_path):
    path = tmp_path / "cards.toml"
    story.write_sheet(path, [{"id": "a", "title": "MIRX", "draw": "a box"}], draft=True)
    first = path.read_text(encoding="utf-8").splitlines()[0]
    assert first.startswith("# DRAFT") and "Franco" not in first


def test_card_deck_stamp_child_gets_src_on_pythonpath(tmp_path, monkeypatch):
    calls = []

    class FakeProc:
        pid = 4242

    def fake_popen(cmd, **kw):
        calls.append((cmd, kw))
        return FakeProc()

    monkeypatch.setattr(subprocess, "Popen", fake_popen)
    deck = story.CardDeck(tmp_path)
    deck._spawn_stamp("live, 3 strokes, 1.0 s", 10, 20, 300)
    cmd, kw = calls[0]
    assert cmd[1:4] == ["-m", "mirx.stamp_window", "live, 3 strokes, 1.0 s"]
    assert str(ROOT / "src") in kw["env"]["PYTHONPATH"].split(os.pathsep)


# ---------- stamp_window: bad arguments give usage, not a traceback ----------

def test_stamp_window_bad_arguments_print_usage(capsys):
    assert stamp_main(["hello"]) == 2
    assert "usage" in capsys.readouterr().out
    assert stamp_main(["hello", "a", "b", "c"]) == 2
    assert "usage" in capsys.readouterr().out


# ---------- commands: every verb in the language is documented ----------

def test_every_command_verb_is_documented_in_the_module_docstring():
    doc = commands.__doc__ or ""
    for verb in commands.VERBS:
        assert f" {verb} " in doc or f"\n    {verb} " in doc, f"verb {verb!r} missing from commands docstring"


# ---------- sketch_win: clear refusal off Windows ----------

@pytest.mark.skipif(sys.platform == "win32", reason="tests the refusal off Windows")
def test_open_paint_off_windows_raises_a_clear_error():
    from mirx.sketch_win import open_paint
    with pytest.raises(RuntimeError, match="Windows only"):
        open_paint(None, "canvas.png", (100, 100))


# ---------- replay: a corrupt skills file says what to do ----------

def test_skill_store_corrupt_file_names_the_file_and_the_fix(tmp_path):
    path = tmp_path / "skills.json"
    path.write_text("{not json", encoding="utf-8")
    with pytest.raises(RuntimeError, match="delete it"):
        replay.SkillStore(path)
    path.write_text("[1, 2]", encoding="utf-8")
    with pytest.raises(RuntimeError, match="delete it"):
        replay.SkillStore(path)


# ---------- overlay: the client is inert when off ----------

def test_overlay_client_is_inert_when_disabled():
    o = Overlay(enabled=False)
    assert o.alive is False
    o.state("Working", "detail", "working")
    o.note("hello", at=(1, 2), target=(3, 4))
    o.hide()
    o.avoid((0, 0, 10, 10))
    o.set_muted(True)
    assert o.where(timeout=0.05) is None
    o.close()


# ---------- agent_runner: wrong token gives a message that says what to check ----------

def test_dispatcher_client_401_says_to_check_the_fleet_token(monkeypatch):
    import urllib.error
    import urllib.request

    def fake_urlopen(req, timeout=None):
        raise urllib.error.HTTPError(req.full_url, 401, "Unauthorized", {}, None)

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    c = DispatcherClient("http://127.0.0.1:8765", "wrong-token")
    with pytest.raises(RuntimeError, match="FLEET_TOKEN"):
        c._call("GET", "/api/machines")

    def fake_500(req, timeout=None):
        raise urllib.error.HTTPError(req.full_url, 500, "Server Error", {}, None)

    monkeypatch.setattr(urllib.request, "urlopen", fake_500)
    with pytest.raises(urllib.error.HTTPError):
        c._call("GET", "/api/machines")


# ---------- picture: a locate timeout is reported as a timeout ----------

def test_picture_named_target_timeout_says_timed_out(monkeypatch):
    import mirx.picture as picture_mod

    def late_locate(*a, **k):
        raise DeadlineMissed("late")

    monkeypatch.setattr(picture_mod, "locate", late_locate)
    obs = {"app": "Screen", "picture": True, "elements": {}, "text": "",
           "size": [400, 800], "png": b"\x89PNG\r\n\x1a\n" + b"0" * 64}
    lines = list(PicturePlanner(object())("tap Settings", obs))
    assert lines == ['done "cannot: timed out locating Settings"']
