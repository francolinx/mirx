"""Open-source readiness audit (20 December 2026): fixes in src/mirx/agents/."""

from __future__ import annotations

import pathlib
from types import SimpleNamespace

import pytest

AGENTS_DIR = pathlib.Path(__file__).resolve().parents[1] / "src" / "mirx" / "agents"


def test_no_personal_names_or_internal_machine_names_in_agents():
    offenders = []
    for path in sorted(AGENTS_DIR.glob("*.py")):
        text = path.read_text(encoding="utf-8")
        for word in ("Franco", "dexterthetester", "darkstar"):
            if word in text:
                offenders.append(f"{path.name}: {word}")
    assert offenders == []


def test_chord_allowed_documents_the_iphone_system():
    from mirx.agents import guards
    assert "iphone" in (guards.chord_allowed.__doc__ or "")
    assert guards.chord_allowed("cmd+1", "iphone") is True
    assert guards.chord_allowed("cmd+4", "iphone") is False


def test_system_chord_separates_system_chords_from_in_app_combos():
    from mirx.agents.guards import system_chord
    assert system_chord("alt+tab", "linux") is True
    assert system_chord("super+e", "linux") is True
    assert system_chord("ctrl+alt+delete", "linux") is True
    assert system_chord("ctrl+q", "linux") is False
    assert system_chord("ctrl+w", "linux") is False
    assert system_chord("cmd+tab", "mac") is True
    assert system_chord("cmd+s", "mac") is False
    assert system_chord("alt+tab", "windows") is True
    assert system_chord("cmd+2", "iphone") is False
    assert system_chord("cmd+4", "iphone") is True


class _FakeX11:
    calls: list = []

    def __init__(self):
        self.x11 = SimpleNamespace(XFlush=lambda d: None, XCloseDisplay=lambda d: None)
        self.xtst = SimpleNamespace(
            XTestFakeKeyEvent=lambda d, code, down, delay: _FakeX11.calls.append(("key", code, down)),
            XTestFakeButtonEvent=lambda d, b, down, delay: _FakeX11.calls.append(("button", b, down)),
            XTestFakeMotionEvent=lambda d, scr, x, y, delay: _FakeX11.calls.append(("move", x, y)))
        self.dpy = 1

    def close(self):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()


def test_dota_burst_refuses_system_chord_combos(monkeypatch):
    from mirx.agents import linux_dota as D
    _FakeX11.calls = []
    monkeypatch.setattr(D, "_X11", _FakeX11)
    t = D.DotaTarget(xid=1, pid=2, x=0, y=0, w=800, h=600)
    monkeypatch.setattr(t, "_require_active", lambda: None)
    for combo in (["alt", "tab"], ["ctrl", "alt", "delete"], ["super", "e"], ["alt", "f4"]):
        with pytest.raises(RuntimeError, match="refused"):
            t.burst([{"keys": combo}], gap_ms=0)
    assert _FakeX11.calls == []
    # in-game combos such as Ctrl+Q are not system-level and still go through
    n = t.burst([{"keys": ["ctrl", "q"]}], gap_ms=0)
    assert n == 1 and ("key", D._KEYCODES["ctrl"], 1) in _FakeX11.calls


def test_linux_launch_reports_a_missing_app_and_a_handed_off_instance(monkeypatch):
    from mirx.agents import linux as L
    agent = L.LinuxAgent()
    monkeypatch.setattr(L.subprocess, "Popen", lambda *a, **k: (_ for _ in ()).throw(FileNotFoundError("gedit")))
    with pytest.raises(RuntimeError, match="not installed"):
        agent.launch("gedit")

    class _HandedOff:
        pid = 424242

        def poll(self):
            return 0

    monkeypatch.setattr(L.subprocess, "Popen", lambda *a, **k: _HandedOff())
    monkeypatch.setattr(agent, "_kill_proc", lambda proc: None)
    with pytest.raises(RuntimeError, match="another instance"):
        agent.launch("gedit")


def test_windows_launch_reports_a_missing_app(monkeypatch):
    from mirx.agents import windows as W
    agent = W.WindowsAgent(allowed_apps=("notepad",))
    monkeypatch.setattr(W, "_enum_visible", lambda: [])
    monkeypatch.setattr(W.subprocess, "Popen", lambda *a, **k: (_ for _ in ()).throw(FileNotFoundError("notepad.exe")))
    with pytest.raises(RuntimeError, match="not installed"):
        agent.launch("notepad")


def test_browser_agent_says_what_to_do_without_playwright(monkeypatch):
    from mirx.agents import browser as B
    real_import = __builtins__["__import__"] if isinstance(__builtins__, dict) else __builtins__.__import__

    def fake_import(name, *a, **k):
        if name == "playwright.sync_api" or name.startswith("playwright."):
            raise ImportError("No module named 'playwright'")
        return real_import(name, *a, **k)

    monkeypatch.setattr("builtins.__import__", fake_import)
    with pytest.raises(RuntimeError, match="playwright install chromium"):
        B.BrowserAgent()


def test_mac_agent_docstrings_and_live_env_default(monkeypatch):
    from mirx.agents.mac import MacAgent
    assert MacAgent.reset.__doc__ and "Start each task clean" in MacAgent.reset.__doc__
    assert MacAgent.close.__doc__ and "Close everything this agent launched" in MacAgent.close.__doc__
    monkeypatch.setenv("MIRX_LIVE", "0")
    assert MacAgent(backend=object()).live_enabled is False
    assert MacAgent(backend=object(), live_enabled=True).live_enabled is True
    monkeypatch.delenv("MIRX_LIVE", raising=False)
    assert MacAgent(backend=object()).live_enabled is True


def test_phone_rescue_survives_a_malformed_swipe_answer():
    from mirx.agents import mac_iphone as I

    class _Backend:
        def capture_window(self, wid):
            return b"not-a-real-png"

    calls = []

    def rescue_fn(png, goal, seen):
        calls.append(goal)
        return {"action": "swipe", "from": 5, "to": [10, 20]}

    s = I.IPhoneMirrorSession(_Backend(), allow_iphone_mirror=True, confirmed=True,
                              ocr_fn=lambda png: [], rescue_fn=rescue_fn)
    s.owned = {1: {"pid": 9, "x": 0, "y": 0, "w": 400, "h": 800, "label": "iPhone"}}
    s.last_window = 1
    assert s._rescue_open("Weather", s.owned[1]) is False
    assert len(calls) == 1                       # malformed answer stops the loop, never crashes


def test_voice_keys_sender_docstring_matches_pyatspi_implementation():
    from mirx.agents.linux_keys import X11TestWindowSender
    assert "pyatspi" in (X11TestWindowSender.__doc__ or "")
    assert "through XTest" not in (X11TestWindowSender.__doc__ or "")
