"""Open-source readiness fixes in src/mirx top-level: entry points, env switches, thread safety, wording."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]


# ---------- blackbox ----------

def test_blackbox_concurrent_writes_keep_one_valid_chain(tmp_path):
    from mirx import blackbox as B
    bb = B.Blackbox("concurrent", root=tmp_path)
    errors = []

    def worker(n):
        try:
            for i in range(25):
                bb.write("act", what=f"w{n}-{i}", where=[n, i], sent=1)
        except Exception as exc:  # noqa: BLE001
            errors.append(exc)

    threads = [threading.Thread(target=worker, args=(n,)) for n in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert not errors
    bb.finish(True, "done")
    ok, msg = B.verify(bb.dir)
    assert ok, msg
    lines = [json.loads(l) for l in (bb.dir / "trace.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    seqs = [l["seq"] for l in lines]
    assert seqs == list(range(1, len(lines) + 1))
    assert len([l for l in lines if l["kind"] == "act"]) == 200
    assert bb._counts["acts"] == 200


def test_blackbox_typed_allowed_is_configurable_by_env(monkeypatch):
    from mirx import blackbox as B
    monkeypatch.delenv("MIRX_BLACKBOX_TYPED", raising=False)
    assert B.safe_typed("Weather") == "Weather"
    assert B.safe_typed("Atlanta airport") == "<15 chars>"
    monkeypatch.setenv("MIRX_BLACKBOX_TYPED", "atlanta airport; my street")
    assert B.safe_typed("Atlanta airport") == "Atlanta airport"
    assert B.safe_typed("My Street") == "My Street"
    assert B.safe_typed("Weather") == "<7 chars>"
    monkeypatch.setenv("MIRX_BLACKBOX_TYPED", "")
    assert B.safe_typed("Weather") == "<7 chars>"


def _blackbox_cli(*args):
    env = dict(os.environ)
    env["PYTHONPATH"] = str(ROOT / "src") + os.pathsep + env.get("PYTHONPATH", "")
    return subprocess.run([sys.executable, "-m", "mirx.blackbox", *args], capture_output=True, text=True,
                          env=env, timeout=30)


def test_blackbox_verify_cli(tmp_path):
    from mirx import blackbox as B
    bb = B.Blackbox("open Clock", root=tmp_path)
    bb.write("plan", steps=["click #4"])
    bb.finish(True, "done")
    ok = _blackbox_cli("verify", str(bb.dir))
    assert ok.returncode == 0 and ok.stdout.startswith("OK:") and "chain holds" in ok.stdout
    bad = _blackbox_cli("verify", str(tmp_path / "missing"))
    assert bad.returncode == 1 and bad.stdout.startswith("FAIL:")
    usage = _blackbox_cli()
    assert usage.returncode == 2 and "usage:" in usage.stdout


# ---------- overlay ----------

def test_overlay_where_returns_at_once_when_disabled(monkeypatch):
    from mirx.overlay import Overlay
    monkeypatch.delenv("MIRX_OVERLAY", raising=False)
    ov = Overlay(enabled=True)                 # off Windows (or off) no process is started
    t0 = time.monotonic()
    assert ov.where(timeout=1.5) is None
    assert time.monotonic() - t0 < 0.3
    assert ov.proc is None


@pytest.mark.parametrize("value", ["0", "off", "false", "no", "OFF"])
def test_overlay_switch_accepts_off_values(monkeypatch, value):
    import mirx.overlay as overlay
    monkeypatch.setattr(overlay.sys, "platform", "win32")
    monkeypatch.setenv("MIRX_OVERLAY", value)
    called = []
    monkeypatch.setattr(overlay.subprocess, "Popen", lambda *a, **k: called.append(a))
    ov = overlay.Overlay(enabled=True)
    assert ov.proc is None and called == []
    assert ov.where(timeout=1.5) is None


# ---------- stamp_window ----------

def test_stamp_window_refuses_bad_arguments_with_usage(capsys):
    from mirx import stamp_window
    assert stamp_window.main(["hello", "x", "10", "200"]) == 2
    out = capsys.readouterr().out
    assert "whole numbers" in out and "usage: python -m mirx.stamp_window" in out
    assert stamp_window.main(["hello"]) == 2
    assert "usage:" in capsys.readouterr().out


# ---------- story stamp spawn ----------

def test_spawn_stamp_sets_pythonpath_like_overlay(tmp_path, monkeypatch):
    import subprocess as sp
    from mirx import story
    seen = {}

    def fake_popen(argv, **kw):
        seen["argv"], seen["env"] = argv, kw.get("env") or {}
        return SimpleNamespace(pid=4242)

    monkeypatch.setattr(sp, "Popen", fake_popen)
    deck = story.CardDeck(tmp_path)
    deck._spawn_stamp("live, 3 strokes", 10, 20, 200)
    assert seen["argv"][1:3] == ["-m", "mirx.stamp_window"]
    assert str(ROOT / "src") in seen["env"].get("PYTHONPATH", "").split(os.pathsep)
    assert deck.stamp_proc.pid == 4242


# ---------- decide ----------

class _Router:
    def __init__(self, answer):
        self.answer, self.calls = answer, []

    def call(self, kind, messages, **kw):
        self.calls.append((kind, messages, kw))
        return SimpleNamespace(text=json.dumps({"answer": self.answer, "why": "test"}))


def test_is_risky_and_is_stale_parse_the_answer_and_fail_safe():
    from mirx import decide
    r = _Router("risky")
    assert decide.is_risky(r, "send the file") is True
    assert "external party" in r.calls[0][1][1]["content"]
    assert decide.is_risky(_Router("safe"), "scroll down") is False
    assert decide.is_stale(_Router("stale"), "task", "screen") is True
    assert decide.is_stale(_Router("fresh"), "task", "screen") is False
    bad = _Router("maybe")
    assert decide.is_stale(bad, "task", "screen") is True      # fail-safe is "stale"
    assert decide.is_risky(_Router("maybe"), "scroll down") is True    # fail-safe is "risky"


# ---------- grammar ----------

def test_close_tab_is_instant_only_where_the_chord_is_allowed(monkeypatch):
    from mirx import grammar
    monkeypatch.setenv("MIRX_INSTANT_PLUS", "1")
    assert grammar.instant("close tab") == ["press mod+w"]
    assert grammar.instant("close tab", system="mac") == ["press mod+w"]
    assert grammar.instant("close tab", system="linux") == ["press mod+w"]
    assert grammar.instant("close tab", system="iphone") is None
    assert grammar.instant("new tab") == ["press mod+t"]
    assert grammar.instant("page down") == ["press pagedown"]


# ---------- agent_runner ----------

def test_office_port_parses_urls_with_and_without_a_port():
    from mirx.agent_runner import office_port
    assert office_port("http://127.0.0.1:8770") == "8770"
    assert office_port("https://office.example") == "443"
    assert office_port("http://office.example") == "80"
    assert office_port("http://127.0.0.1:8770/") == "8770"


def test_runner_main_without_fleet_token_says_what_to_do(monkeypatch, capsys):
    from mirx import agent_runner
    monkeypatch.setattr(agent_runner, "load_dotenv", lambda *a, **k: None)
    monkeypatch.setattr(sys, "argv", ["agent_runner", "--agent", "mock"])
    monkeypatch.delenv("FLEET_TOKEN", raising=False)
    monkeypatch.setattr(agent_runner, "fleet_token", lambda: (_ for _ in ()).throw(
        RuntimeError("FLEET_TOKEN is not set. Put it in .env (never commit it).")))
    with pytest.raises(SystemExit) as exc:
        agent_runner.main()
    assert exc.value.code == 2
    out = capsys.readouterr().out
    assert "FLEET_TOKEN is not set" in out and "scripts/first_run.py" in out


# ---------- prompts / docstrings that changed with the code ----------

def test_sketch_prompt_point_limits_match_the_parser():
    from mirx import sketch
    prompt = sketch.system_prompt((1000, 600), ["Black"])
    assert "4 to 40 points" in prompt and "3 to 40 points" in prompt
    assert "2 to 24 points" in prompt and "3 to 24 points" in prompt and "2 to 24 points" in prompt
    assert "12 points" not in prompt
    colours = {"Black": (0, 0, 0)}
    p = sketch.SketchParser(colours, (1000, 600))
    pts = " ".join(f"{10 + i},10" for i in range(30))
    assert p.parse_line(f"poly {pts} Black") is not None          # 30 points: inside the prompt's limit
    p2 = sketch.SketchParser(colours, (1000, 600))
    assert p2.parse_line("poly " + " ".join(f"{10 + i},10" for i in range(41)) + " Black") is None


def test_voice_pick_device_warns_on_unknown_name(monkeypatch, capsys):
    from mirx import voice_local
    monkeypatch.setattr(voice_local, "input_devices", lambda: ["Microphone (Realtek)", "USB Mic"])
    monkeypatch.setenv("MIRX_MIC", "No Such Mic")
    assert voice_local.pick_device() is None
    err = capsys.readouterr().err
    assert "MIRX_MIC" in err and "No Such Mic" in err and "USB Mic" in err
    monkeypatch.setenv("MIRX_MIC", "usb")
    assert voice_local.pick_device() == 1
