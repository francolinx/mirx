"""Dota 2 local bot lobby target in the Linux agent: OFF by default, refused without the flag.

Offline: no game, no X server, no network. The X11/XTest calls are guarded by bounds/flag checks
that run before any display is touched.
"""

from __future__ import annotations

import pathlib
import sys
from types import SimpleNamespace

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from mirx.agents import linux as L  # noqa: E402
from mirx.agents import linux_dota as D  # noqa: E402
from mirx.commands import parse  # noqa: E402

pytestmark = pytest.mark.skipif(not sys.platform.startswith("linux"),
                                reason="LinuxAgent runs only on Linux")


def _agent(**kw):
    return L.LinuxAgent(**kw)


class FakeTarget:
    def __init__(self, pid=4242, xid=0x123, x=10, y=20, w=1600, h=900, active=True):
        self.pid, self.xid, self.x, self.y, self.w, self.h = pid, xid, x, y, w, h
        self._active = active
        self.calls = []

    def is_active(self):
        return self._active

    def focus(self):
        return self._active

    def press_key(self, key):
        self.calls.append(("press", key))

    def type_text(self, text):
        self.calls.append(("type", text))

    def click(self, x, y, button=1):
        if not (0 <= x < self.w and 0 <= y < self.h):
            raise RuntimeError("refused: outside the Dota window")
        self.calls.append(("click", x, y))

    def capture_png(self):
        return b"png"


class FakeRouter:
    def __init__(self, text):
        self.text = text
        self.calls = 0

    def call(self, kind, messages, **kw):
        self.calls += 1
        return SimpleNamespace(text=self.text, prompt_tokens=10, completion_tokens=5, cost_usd=0.0001,
                               served_model="fake-auto")


def test_dota_target_is_off_by_default(monkeypatch):
    monkeypatch.delenv(D.DOTA_FLAG_ENV, raising=False)
    a = _agent()
    assert a.allow_dota_local_lobby is False
    with pytest.raises(RuntimeError, match="refused"):
        a.attach_dota_local_lobby()
    # explicit False wins even when the environment says on
    monkeypatch.setenv(D.DOTA_FLAG_ENV, "1")
    assert _agent(allow_dota_local_lobby=False).allow_dota_local_lobby is False
    assert _agent().allow_dota_local_lobby is True
    monkeypatch.setenv(D.DOTA_FLAG_ENV, "0")
    assert _agent().allow_dota_local_lobby is False


def test_mirx_never_starts_dota_even_with_the_flag_on(monkeypatch):
    monkeypatch.setenv(D.DOTA_FLAG_ENV, "1")
    a = _agent()
    for name in ("dota", "Dota 2", "dota2"):
        with pytest.raises(RuntimeError, match="never starts Dota"):
            a.launch(name)


def test_pick_dota_window_takes_only_the_dota_game_window():
    windows = [
        {"xid": 1, "pid": 10, "exe": "/usr/bin/steamwebhelper", "wm_class": "steamwebhelper Steam",
         "x": 0, "y": 0, "w": 1280, "h": 800},
        {"xid": 2, "pid": 11, "exe": "/opt/google-chrome/chrome", "wm_class": "google-chrome Google-chrome",
         "x": 0, "y": 0, "w": 1800, "h": 1000},
        {"xid": 3, "pid": 12, "exe": "/home/u/dota2", "cmdline": "/home/u/dota2",
         "wm_class": "dota2 dota2", "x": 14, "y": 49, "w": 1600, "h": 900},
        {"xid": 4, "pid": 13, "exe": "FEX", "cmdline": "/home/u/game/bin/linuxsteamrt64/dota2 +flag",
         "wm_class": "dota2 dota2", "x": 14, "y": 49, "w": 1600, "h": 900},
    ]
    w = D.pick_dota_window(windows)
    assert w and w["xid"] == 3
    # under FEX (x86 emulation on the ARM Spark) the exe is FEX but the cmdline names dota2
    assert D.pick_dota_window(windows[3:])["xid"] == 4
    assert D.pick_dota_window(windows[:2]) is None
    # a window that merely has dota2 in its class but another process is refused
    assert D.pick_dota_window([{"pid": 1, "exe": "steamwebhelper", "cmdline": "steamwebhelper",
                                "wm_class": "dota2 dota2"}]) is None


def test_attached_dota_is_allowed_only_with_flag_and_dota2_executable(monkeypatch):
    monkeypatch.setenv(D.DOTA_FLAG_ENV, "1")
    a = _agent()
    a._dota = FakeTarget(pid=4242)
    monkeypatch.setattr(D, "is_dota_process", lambda pid: True)
    assert a.is_allowed(4242) is True
    monkeypatch.setattr(D, "is_dota_process", lambda pid: False)
    assert a.is_allowed(4242) is False
    a.allow_dota_local_lobby = False
    monkeypatch.setattr(D, "is_dota_process", lambda pid: True)
    assert a.is_allowed(4242) is False
    assert a.is_allowed(9999) is False


def test_key_and_text_guards_refuse_chords_and_unsupported_characters():
    assert D.keycode_for("enter") and D.keycode_for("w") and D.keycode_for("1")
    assert D.keycode_for("W") == (D._KEYCODES["w"], True)
    assert D.keycode_for(":") == (D._KEYCODES[";"], True)
    assert D.keycode_for("alt+tab") is None
    plan = D.text_plan("Mirx 2: go")
    assert len(plan) == len("Mirx 2: go")
    for bad in ("a\nb", "caf\u00e9", "x\x00y"):
        with pytest.raises(ValueError):
            D.text_plan(bad)


def test_dota_target_refuses_out_of_bounds_clicks_and_system_chords():
    t = D.DotaTarget(xid=1, pid=2, x=0, y=0, w=800, h=600)
    with pytest.raises(RuntimeError, match="outside"):
        t.click(800, 10)
    with pytest.raises(RuntimeError, match="outside"):
        t.click(-1, 10)
    with pytest.raises(RuntimeError, match="only mouse buttons"):
        t.click(10, 10, button=9)
    with pytest.raises(RuntimeError, match="refused"):
        t.press_key("alt+tab")
    with pytest.raises(RuntimeError, match="refused"):
        t.press_key("super")
    with pytest.raises(RuntimeError, match="refused"):
        t.press_key("unknownkey")
    with pytest.raises(ValueError):
        t.type_text("bad\nchar")
    # never reaches X11 when it is refused: no display is needed for the checks above


def test_act_routes_to_dota_picture_refs_and_coordinates(monkeypatch):
    monkeypatch.setenv(D.DOTA_FLAG_ENV, "1")
    a = _agent()
    a._dota = FakeTarget(active=True)
    a._dota_refs = {"#1": (120, 340)}
    a.act(parse('click #1'))
    a.act(parse('click 100,200'))
    a.act(parse('type #1 "hello"'))
    a.act(parse("press enter"))
    assert a._dota.calls == [("click", 120, 340), ("click", 100, 200), ("type", "hello"),
                             ("press", "enter")]
    with pytest.raises(RuntimeError, match="refused"):
        a.act(parse('click #9'))
    with pytest.raises(RuntimeError, match="refused"):
        a.act(parse('click 5000,10'))
    with pytest.raises(RuntimeError, match="refused"):
        a.act(parse('press alt+tab'))


def test_act_dota_refused_when_flag_is_off(monkeypatch):
    monkeypatch.delenv(D.DOTA_FLAG_ENV, raising=False)
    a = _agent()
    a._dota = FakeTarget(active=True)
    with pytest.raises(RuntimeError, match="refused"):
        a._act_dota(parse("press enter"))
    with pytest.raises(RuntimeError, match="refused"):
        a._act_dota(parse('type #1 "hello"'))


def test_observe_uses_the_picture_lane_and_keeps_coordinates(monkeypatch):
    monkeypatch.setenv(D.DOTA_FLAG_ENV, "1")
    a = _agent()
    a._dota = FakeTarget(active=True)
    a.router = FakeRouter('{"app":"Dota 2","controls":[{"label":"Button: Play","x":100,"y":200},'
                          '{"label":"Button: Cancel","x":50,"y":60}],"text":"Main menu"}')
    obs = a.observe()
    assert obs["app"] == "Dota 2" and obs.get("picture") is True
    assert obs["elements"]["#1"].startswith("Button: Play") and "at (100,200)" in obs["elements"]["#1"]
    assert a._dota_refs["#1"] == (100, 200) and a._dota_refs["#2"] == (50, 60)
    assert a.router.calls == 1
    # clicking the picture element uses the coordinates from the picture call
    a.act(parse("click #2"))
    assert ("click", 50, 60) in a._dota.calls


def test_close_detaches_dota_without_killing_it(monkeypatch):
    monkeypatch.setenv(D.DOTA_FLAG_ENV, "1")
    a = _agent()
    a._dota = FakeTarget()
    a.close()
    assert a._dota is None and a._procs == []


class _FakeX11:
    """Records XTest calls instead of touching a display."""
    calls = []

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


def test_burst_uses_one_handle_and_sends_keys_and_clicks(monkeypatch):
    _FakeX11.calls = []
    monkeypatch.setattr(D, "_X11", _FakeX11)
    t = D.DotaTarget(xid=1, pid=2, x=100, y=50, w=800, h=600)
    checks = []
    monkeypatch.setattr(t, "_require_active", lambda: checks.append(1))
    n = t.burst([{"key": "q"}, {"keys": ["ctrl", "w"]}, {"click": [10, 20], "button": 3}], gap_ms=0)
    assert n == 3 and len(checks) == 1                   # one active-window check for the whole burst
    assert ("key", D._KEYCODES["q"], 1) in _FakeX11.calls and ("key", D._KEYCODES["q"], 0) in _FakeX11.calls
    # combo: ctrl down, w down, w up, ctrl up
    ctrl, w = D._KEYCODES["ctrl"], D._KEYCODES["w"]
    i = _FakeX11.calls.index(("key", ctrl, 1))
    assert _FakeX11.calls[i:i + 4] == [("key", ctrl, 1), ("key", w, 1), ("key", w, 0), ("key", ctrl, 0)]
    assert ("move", 110, 70) in _FakeX11.calls and ("button", 3, 1) in _FakeX11.calls
    # refused events never reach X11
    _FakeX11.calls = []
    with pytest.raises(RuntimeError, match="outside"):
        t.burst([{"click": [900, 10]}], gap_ms=0)
    with pytest.raises(RuntimeError, match="bad burst event"):
        t.burst([{"nope": 1}], gap_ms=0)
    with pytest.raises(RuntimeError, match="gap_ms"):
        t.burst([{"key": "q"}], gap_ms=5000)
    assert _FakeX11.calls == []
    # not the active window: nothing is sent
    def _not_active():
        raise RuntimeError("refused: the Dota 2 window is not active")
    monkeypatch.setattr(t, "_require_active", _not_active)
    with pytest.raises(RuntimeError, match="not active"):
        t.burst([{"key": "q"}], gap_ms=0)
    assert _FakeX11.calls == []


def test_control_and_function_keys_are_known_and_super_stays_refused():
    assert D.keycode_for("ctrl") == (D._KEYCODES["ctrl"], False)
    assert D.keycode_for("f1") and D.keycode_for("f12")
    assert D.keycode_for("super") is None
