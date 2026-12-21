"""Round-2 audit: regressions and missing error next-steps in the top-level src/mirx modules. Offline only."""

from __future__ import annotations

import sys
import urllib.error
import urllib.request
from types import SimpleNamespace

import pytest

from mirx import ledger as ledger_mod, voice_local
from mirx.agent_runner import DispatcherClient
from mirx.router import Router


def _chunk(text: str):
    return SimpleNamespace(model="m", usage=None,
                           choices=[SimpleNamespace(delta=SimpleNamespace(content=text))])


# ---------- router.stream_lines: close the stream on an error and on an early stop ----------

def test_stream_lines_closes_and_logs_on_a_mid_stream_error(tmp_path):
    class BrokenStream:
        def __init__(self):
            self.closed = False

        def __iter__(self):
            yield _chunk('done "one"\n')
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
    got = []
    with pytest.raises(RuntimeError, match="connection reset"):
        for line in r.stream_lines([{"role": "user", "content": "x"}], task_id="t", label="plan"):
            got.append(line)
    assert got == ['done "one"']
    assert client.stream.closed
    rows = ledger_mod.read(led.path)
    assert len(rows) == 1 and rows[0]["command"] == "plan"


def test_stream_lines_closes_the_stream_when_the_caller_stops_early(tmp_path):
    class EndlessStream:
        def __init__(self):
            self.closed = False

        def __iter__(self):
            yield _chunk('click #1\n')
            yield _chunk('done "x"\n')

        def close(self):
            self.closed = True

    class Client:
        def __init__(self):
            self.stream = EndlessStream()
            self.chat = SimpleNamespace(completions=SimpleNamespace(create=lambda **kw: self.stream))

    client = Client()
    r = Router(ledger_mod.Ledger(tmp_path / "l.jsonl"), client=client, prices={})
    it = r.stream_lines([{"role": "user", "content": "x"}], task_id="t")
    assert next(it) == "click #1"
    it.close()
    assert client.stream.closed


# ---------- agent_runner: an unreachable dispatcher says how to start it ----------

def test_dispatcher_client_unreachable_says_how_to_start_it(monkeypatch):
    def fake_urlopen(req, timeout=None):
        raise urllib.error.URLError(ConnectionRefusedError(111, "Connection refused"))

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    c = DispatcherClient("http://127.0.0.1:8765", "token")
    with pytest.raises(RuntimeError, match="mirx.server.dispatcher"):
        c._call("GET", "/api/machines")


# ---------- voice_local: hosted speech to text errors say what to do ----------

def test_hosted_stt_missing_key_says_to_run_first_run(monkeypatch):
    monkeypatch.setenv("MIRX_STT", "fireworks")
    monkeypatch.delenv("FIREWORKS_API_KEY", raising=False)
    monkeypatch.setattr(voice_local, "_client", None)
    monkeypatch.setattr(voice_local, "_early_offer", {"key": None, "job": None})
    with pytest.raises(RuntimeError, match="first_run.py"):
        voice_local.transcribe(b"\x00\x00")


def test_hosted_stt_missing_openai_says_how_to_install(monkeypatch):
    monkeypatch.setenv("MIRX_STT", "fireworks")
    monkeypatch.setenv("FIREWORKS_API_KEY", "test-key-not-real")
    monkeypatch.setitem(sys.modules, "openai", None)
    monkeypatch.setattr(voice_local, "_client", None)
    monkeypatch.setattr(voice_local, "_early_offer", {"key": None, "job": None})
    with pytest.raises(RuntimeError, match=r"\.\[llm\]"):
        voice_local.transcribe(b"\x00\x00")


def test_blackbox_verify_rejects_a_line_whose_hash_key_was_removed(tmp_path):
    from mirx.blackbox import Blackbox, verify
    box = Blackbox("test", root=tmp_path, machine="test", auto_start=False)
    box.start()
    box.write("wait", a=1)
    box.write("wait", a=2)
    box.finish(True)
    trace = box.dir / "trace.jsonl"
    lines = trace.read_text(encoding="utf-8").splitlines()
    import json
    row = json.loads(lines[-1]); row.pop("hash", None)
    lines[-1] = json.dumps(row)
    trace.write_text("\n".join(lines) + "\n", encoding="utf-8")
    ok, msg = verify(box.dir)
    assert ok is False and "hash is missing" in msg


def test_system_prompt_on_a_browser_surface_names_the_machines_own_desktop_apps():
    from mirx.planner import DESKTOP_APPS, system_prompt
    text = system_prompt({"url": "http://127.0.0.1:8000", "app": "Browser"}, desktop="linux")
    assert DESKTOP_APPS["linux"] in text
    assert "Windows desktop apps" not in text
