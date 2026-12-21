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
    monkeypatch.setenv("MIRX_OVERLAY", "0")    # never spawn a real tkinter window, on any platform
    ov = Overlay(enabled=True)
    try:
        t0 = time.monotonic()
        assert ov.where(timeout=1.5) is None
        assert time.monotonic() - t0 < 0.3
        assert ov.proc is None
    finally:
        ov.close()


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

def test_spawn_stamp_sets_pythonpath_like_overlay(tmp_path, monkeypatch, capsys):
    import subprocess as sp
    from mirx import story
    seen = {}

    def fake_popen(argv, **kw):
        seen["argv"], seen["env"] = argv, kw.get("env") or {}
        return SimpleNamespace(pid=4242, poll=lambda: None)       # still running: no warning

    monkeypatch.setattr(sp, "Popen", fake_popen)
    deck = story.CardDeck(tmp_path)
    deck._spawn_stamp("live, 3 strokes", 10, 20, 200)
    assert seen["argv"][1:3] == ["-m", "mirx.stamp_window"]
    assert str(ROOT / "src") in seen["env"].get("PYTHONPATH", "").split(os.pathsep)
    assert deck.stamp_proc.pid == 4242
    assert capsys.readouterr().err == ""


def test_spawn_stamp_warns_when_the_child_dies_at_once(tmp_path, monkeypatch, capsys):
    import subprocess as sp
    from mirx import story
    monkeypatch.setattr(sp, "Popen", lambda argv, **kw: SimpleNamespace(pid=4243, poll=lambda: 1))
    story.CardDeck(tmp_path)._spawn_stamp("live, 3 strokes", 10, 20, 200)
    err = capsys.readouterr().err
    assert "stamp window exited at once" in err and "code 1" in err


def test_policy_from_text_agrees_with_policy_from_text_class():
    from mirx import agent_runner
    from mirx.policy import Policy
    good = '[policy]\nforbidden_apps = ["Bank"]\nconfirm_verbs = ["send", "pay"]\n'
    assert agent_runner.policy_from_text(good) == Policy.from_text(good)
    for bad in ("[policy]\nunknown_key = 1\n", "not toml at all = =", "forbidden_apps = ['x']\n",
                '[policy]\nforbidden_text = ["("]\n'):
        with pytest.raises(ValueError):
            Policy.from_text(bad)
        with pytest.raises(ValueError):
            agent_runner.policy_from_text(bad)


def test_mac_agent_capture_never_falls_back_to_the_whole_display(monkeypatch):
    import mirx.live_screen as ls
    monkeypatch.setattr(ls, "screen_png", lambda: (_ for _ in ()).throw(AssertionError("whole display captured")))

    class MacAgent:
        def screen_capture_png(self):
            return None

    class BrokenMacAgent:
        def screen_capture_png(self):
            raise RuntimeError("capture failed")

    class NoCaptureMacAgent:
        pass

    for a in (MacAgent(), BrokenMacAgent(), NoCaptureMacAgent()):
        cap = ls.capture_for_agent(a)
        if cap is None:
            continue
        assert cap() is None


def test_blackbox_finish_snapshots_under_the_lock_while_writers_run(tmp_path):
    from mirx import blackbox as B
    bb = B.Blackbox("race", root=tmp_path)
    errors = []

    def writer():
        try:
            for _ in range(2000):                           # bounded, so the queue drains after finish()
                bb.write("act", what="tap", sent=1)
        except Exception as exc:  # noqa: BLE001
            errors.append(exc)

    t = threading.Thread(target=writer)
    t.start()
    time.sleep(0.005)
    summary = bb.finish(True, "done")
    t.join()
    assert not errors
    assert summary["acts"] >= 1
    assert bb.finish(True, "again") == {}                  # second finish is a no-op
    ok, msg = B.verify(bb.dir)
    assert ok, msg
    lines = [json.loads(l) for l in (bb.dir / "trace.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    result = [l for l in lines if l["kind"] == "result"]
    assert len(result) == 1 and result[0]["ok"] is True
    assert summary["acts"] == result[0]["acts"]            # the summary and the result line agree
    assert [l["seq"] for l in lines] == list(range(1, len(lines) + 1))


def test_fixed_grammar_entries_per_system_are_pinned(monkeypatch):
    from mirx import grammar
    monkeypatch.setenv("MIRX_INSTANT_PLUS", "1")
    scroll = {"windows": True, "mac": True, "linux": True, "iphone": True}
    page = {"windows": True, "mac": True, "linux": True, "iphone": False}
    in_app = {"windows": True, "mac": True, "linux": True, "iphone": False}
    # new tab / tab switching / back-forward: not in the mac or linux in-app chord lists
    app_open = {"windows": True, "mac": False, "linux": False, "iphone": False}
    expected = {
        "scroll down": scroll, "scroll up": scroll, "page down": page, "page up": page,
        "new tab": app_open, "next tab": app_open, "previous tab": app_open,
        "close tab": in_app, "go back": app_open, "go forward": app_open,
        "copy": in_app, "paste": in_app, "undo": in_app, "save": in_app, "select all": in_app,
    }
    assert set(expected) == set(grammar._FIXED)
    for text, per in expected.items():
        for system, instant in per.items():
            got = grammar.instant(text, system=system)
            assert (got is not None) == instant, (text, system, got)
            if instant:
                assert got == grammar._FIXED[text]
    # the wider set's fixed key commands obey the same chord rule per system
    zoom = {"windows": True, "mac": False, "linux": False, "iphone": False}
    in_app_plus = {"windows": True, "mac": True, "linux": True, "iphone": False}
    expected_plus = {
        "zoom in": zoom, "zoom out": zoom, "find": in_app_plus, "open the find bar": in_app_plus,
        "search this page": in_app_plus, "redo": in_app_plus, "new document": in_app_plus,
    }
    assert set(expected_plus) == set(grammar._PLUS_FIXED)
    for text, per in expected_plus.items():
        for system, instant in per.items():
            got = grammar.instant(text, system=system)
            assert (got is not None) == instant, (text, system, got)
            if instant:
                assert got == grammar._PLUS_FIXED[text]


def test_executor_again_repeats_the_last_commands_through_the_gate(tmp_path):
    from mirx.agents.mock import MockDesktop
    from mirx.executor import run_task
    from mirx.ledger import Ledger
    from mirx.policy import Policy

    class NoPlanner:
        stepwise = True

        def __call__(self, intent, obs):
            raise AssertionError("planner must not be called for 'again' with a last command list")

    class DonePlanner:
        stepwise = True

        def __call__(self, intent, obs):
            yield 'done "nothing to repeat"'

    agent = MockDesktop()
    led = Ledger(tmp_path / "l.jsonl")
    out = run_task("again", agent, NoPlanner(), Policy.load(), led, dry_run=False,
                   last=["scroll down"], max_rounds=1)
    assert out["source"] == "instant" and out["success"] is True and out["executed"] == ["scroll down"]
    out2 = run_task("again", agent, DonePlanner(), Policy.load(), led, dry_run=True, last=None, max_rounds=1)
    assert out2["source"] == "planner"
    # "again" still goes through the policy gate: a forbidden verb from last is blocked, not run
    desk = MockDesktop()
    blocked = run_task("again", desk, NoPlanner(), Policy.load(), led, dry_run=False,
                       last=["pay #1"], max_rounds=1)
    assert blocked["success"] is False and blocked["executed"] == [] and desk.log == []


def test_system_of_tells_the_phone_apart_and_prepare_skips_instant_again(monkeypatch):
    from mirx import grammar
    from mirx.agent_runner import Runner
    from mirx.executor import _system_of

    class IPhoneMirrorSession:
        __module__ = "mirx.agents.mac_iphone"

    assert _system_of(IPhoneMirrorSession()) == "iphone"
    assert grammar.instant("close tab", system="iphone") is None
    assert grammar.instant("scroll down", system="iphone") == ["scroll down"]

    # handle_prepare must not call the planner for "again" when the runner has a last command list
    seen = []

    class Agent:
        def observe(self):
            seen.append("observe")
            return {"app": "Board", "text": "", "elements": {}}

    r = Runner.__new__(Runner)
    r.agent, r.router, r.policy, r._prepared = Agent(), object(), object(), None
    r._last_commands = ["scroll down"]
    r.handle_prepare("again")
    assert seen == [] and r._prepared is None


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

def _sketch_ok(kind, n, width=None, colour="Black"):
    from mirx import sketch
    pts = " ".join(f"{10 + (i % 30) * 2},{(10 + i // 30) * 2}" for i in range(n))
    if kind in ("curve", "line"):
        line = f"{kind} {pts}"                             # thin lines take no colour
    elif width is not None:
        line = f"{kind} {pts} w={width} {colour}"
    else:
        line = f"{kind} {pts} {colour}"
    return sketch.SketchParser({"Black": (0, 0, 0)}, (1000, 600)).parse_line(line) is not None


def test_sketch_prompt_point_limits_match_the_parser():
    from mirx import sketch
    prompt = sketch.system_prompt((1000, 600), ["Black"])
    assert "4 to 40 points" in prompt and "3 to 40 points" in prompt      # blob / poly
    assert "2 to 24 points" in prompt and "3 to 24 points" in prompt      # tube; curve; line
    assert prompt.count("2 to 24 points") == 2                            # tube and line
    assert "width 3 to 400" in prompt and "12 points" not in prompt
    # each boundary against the real parser, matching the numbers the prompt states
    assert _sketch_ok("blob", 4) and _sketch_ok("blob", 40) and not _sketch_ok("blob", 3) and not _sketch_ok("blob", 41)
    assert _sketch_ok("poly", 3) and _sketch_ok("poly", 40) and not _sketch_ok("poly", 2) and not _sketch_ok("poly", 41)
    assert _sketch_ok("tube", 2, 50) and _sketch_ok("tube", 24, 50) and not _sketch_ok("tube", 1, 50) \
        and not _sketch_ok("tube", 25, 50)
    assert _sketch_ok("tube", 4, 3) and _sketch_ok("tube", 4, 400) and not _sketch_ok("tube", 4, 2) \
        and not _sketch_ok("tube", 4, 401)
    assert _sketch_ok("curve", 3) and _sketch_ok("curve", 24) and not _sketch_ok("curve", 2) \
        and not _sketch_ok("curve", 25)
    assert _sketch_ok("line", 2) and _sketch_ok("line", 24) and not _sketch_ok("line", 1) \
        and not _sketch_ok("line", 25)


def test_voice_pick_device_warns_on_unknown_name(monkeypatch, capsys):
    from mirx import voice_local
    monkeypatch.setattr(voice_local, "input_devices", lambda: ["Microphone (Realtek)", "USB Mic"])
    monkeypatch.setenv("MIRX_MIC", "No Such Mic")
    assert voice_local.pick_device() is None
    err = capsys.readouterr().err
    assert "MIRX_MIC" in err and "No Such Mic" in err and "USB Mic" in err
    monkeypatch.setenv("MIRX_MIC", "usb")
    assert voice_local.pick_device() == 1
