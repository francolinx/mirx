"""Open-source readiness audit, round 4: remaining small fixes in src/mirx/agents/."""

from __future__ import annotations

import importlib.util
import pathlib
import struct
from types import SimpleNamespace

import pytest

AGENTS_DIR = pathlib.Path(__file__).resolve().parents[1] / "src" / "mirx" / "agents"


def _png_header(width: int, height: int) -> bytes:
    return (b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR"
            + struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))


def _png_bytes(width: int, height: int) -> bytes:
    import io
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (width, height), "white").save(buf, format="PNG")
    return buf.getvalue()


# ---------- screenshot: locate timeout is reported as a timeout ----------

class _TimeoutRouter:
    def __init__(self):
        self.calls = 0

    def stream_json(self, messages, parse, **kw):
        self.calls += 1
        from mirx.router import DeadlineMissed
        raise DeadlineMissed("late")


class _ListRouter:
    def __init__(self, replies):
        self.replies = list(replies)
        self.calls = 0

    def stream_json(self, messages, parse, **kw):
        self.calls += 1
        from mirx.router import DeadlineMissed
        out = self.replies.pop(0) if self.replies else "miss"
        if out == "miss":
            raise DeadlineMissed("late")
        return parse(out)


def test_locate_with_status_reports_timeout_while_locate_keeps_not_found_contract():
    from mirx.agents.screenshot import locate, locate_with_status
    from mirx.picture import PicturePlanner

    png = _png_header(400, 800)
    assert locate_with_status(_TimeoutRouter(), png, "Settings") == {"timeout": True}
    assert locate(_TimeoutRouter(), png, "Settings") == {"not_found": True}

    router = _ListRouter(['{"x": 500, "y": 500}'])
    assert locate_with_status(router, png, "Settings") == {"x": 500, "y": 500}

    valid = _png_bytes(400, 800)
    router = _ListRouter(['{"not_found": true}'] * 3)
    assert locate_with_status(router, valid, "Ghost") == {"not_found": True}
    assert router.calls == 3

    obs = {"app": "Screen", "picture": True, "elements": {}, "text": "",
           "size": [400, 800], "png": png}
    assert list(PicturePlanner(_TimeoutRouter())("tap Settings", obs)) == [
        'done "cannot: timed out locating Settings"']


def test_picture_risky_second_locate_timeout_is_reported_as_timeout():
    from mirx.agents.screenshot import locate_with_status
    from mirx.picture import PicturePlanner

    class RiskyTimeoutRouter(_ListRouter):
        pass

    router = RiskyTimeoutRouter(['{"x": 500, "y": 500}'])
    obs = {"app": "Screen", "picture": True, "elements": {}, "text": "",
           "size": [400, 800], "png": _png_header(400, 800)}
    assert list(PicturePlanner(router, always_ask=True)("tap Settings", obs)) == [
        'done "cannot: timed out locating Settings"']
    assert router.calls == 2
    assert locate_with_status(_TimeoutRouter(), obs["png"], "Settings") == {"timeout": True}


def test_screenshot_prompt_matches_image_bounds_and_text_limit():
    from mirx.agents import screenshot as S

    assert "y < 720" not in S.SYSTEM
    assert "max 400 chars" in S.SYSTEM and "max 60 chars" not in S.SYSTEM
    parsed = S.parse_screen('{"app": "A", "controls": [], "text": "' + "x" * 500 + '"}')
    assert len(parsed["text"]) == 400


# ---------- guards: SAFE_DIALOG_KEYS consistent with chord_allowed ----------

def test_safe_dialog_keys_are_all_allowed_by_chord_allowed():
    from mirx.agents import linux, mac, windows
    from mirx.agents.guards import chord_allowed

    for system, module in (("linux", linux), ("mac", mac), ("windows", windows)):
        for key in module.SAFE_DIALOG_KEYS:
            assert chord_allowed(key, system), (system, key)
    # shift+tab is refused by chord_allowed on mac and linux, so it is not a safe dialog key there
    assert chord_allowed("shift+tab", "mac") is False
    assert chord_allowed("shift+tab", "linux") is False
    assert "shift+tab" not in mac.SAFE_DIALOG_KEYS
    assert "shift+tab" not in linux.SAFE_DIALOG_KEYS
    # policy is not weakened: system chords stay refused and safe in-app keys stay allowed
    assert chord_allowed("alt+tab", "linux") is False
    assert chord_allowed("cmd+tab", "mac") is False
    assert chord_allowed("ctrl+l", "linux") is True and "ctrl+l" in linux.SAFE_DIALOG_KEYS


# ---------- MockDesktop: unknown verbs raise ----------

def test_mock_desktop_raises_on_unknown_verb_and_keeps_supported_ones():
    from mirx.agents.mock import MockDesktop
    from mirx.commands import parse

    desk = MockDesktop()
    with pytest.raises(ValueError, match="press"):
        desk.act(parse("press enter"))
    with pytest.raises(ValueError, match="goto"):
        desk.act(parse('goto "https://example.com/"'))
    desk.log.clear()
    desk.act(parse("scroll down"))
    desk.act(parse("click #2"))
    desk.act(parse('type #1 "hi"'))
    desk.act(parse("delete #3"))
    assert desk.note == "hi" and desk.deleted is True
    assert desk.log == ["scroll down", "click #2", 'type #1 "hi"', "delete #3"]


# ---------- linux_dota burst: keys must be a non-empty list/tuple ----------

class _FakeX11:
    calls: list = []

    def __init__(self):
        self.x11 = SimpleNamespace(XFlush=lambda d: None, XCloseDisplay=lambda d: None)
        self.xtst = SimpleNamespace(
            XTestFakeKeyEvent=lambda d, code, down, delay: _FakeX11.calls.append(("key", code, down)),
            XTestFakeButtonEvent=lambda d, b, down, delay: _FakeX11.calls.append(("button", b, down)),
            XTestFakeMotionEvent=lambda d, scr, x, y, delay: _FakeX11.calls.append(("move", x, y)))
        self.dpy = 1

    def __enter__(self):
        return self

    def __exit__(self, *a):
        pass


def test_dota_burst_refuses_non_list_or_empty_keys(monkeypatch):
    from mirx.agents import linux_dota as D

    _FakeX11.calls = []
    monkeypatch.setattr(D, "_X11", _FakeX11)
    t = D.DotaTarget(xid=1, pid=2, x=0, y=0, w=800, h=600)
    monkeypatch.setattr(t, "_require_active", lambda: None)
    for bad in ("alt+tab", [], None, {"ctrl": 1}):
        with pytest.raises(RuntimeError, match="non-empty list"):
            t.burst([{"keys": bad}], gap_ms=0)
    assert _FakeX11.calls == []
    # the same rule as press_key: only chords chord_allowed accepts (ctrl+c, not ctrl+q or alt+f7)
    for bad in (("ctrl", "q"), ("alt", "f7"), ("alt", "space")):
        with pytest.raises(RuntimeError, match="outside the Dota window"):
            t.burst([{"keys": bad}], gap_ms=0)
    n = t.burst([{"keys": ("ctrl", "c")}], gap_ms=0)
    assert n == 1 and ("key", D._KEYCODES["ctrl"], 1) in _FakeX11.calls
    # a bad later event sends nothing at all
    _FakeX11.calls = []
    with pytest.raises(RuntimeError, match="outside the Dota window"):
        t.burst([{"key": "q"}, {"keys": ("alt", "tab")}], gap_ms=0)
    assert _FakeX11.calls == []


# ---------- mac_iphone rescue: swipe range check and app allow-list ----------

def _phone_session(backend, rescue_fn, monkeypatch):
    from mirx.agents import mac_iphone as I
    monkeypatch.setattr(I.time, "sleep", lambda _s: None)
    s = I.IPhoneMirrorSession(backend, allow_iphone_mirror=True, confirmed=True,
                              ocr_fn=lambda png: [], rescue_fn=rescue_fn)
    s.owned = {1: {"pid": 777, "x": 100.0, "y": 200.0, "w": 200.0, "h": 400.0, "label": "iPhone"}}
    s.last_window = 1
    return s


class _PhoneBackend:
    def __init__(self, png: bytes):
        self.png = png
        self.hw_clicks: list[tuple] = []

    def capture_window(self, window_id):
        return self.png

    def hardware_click(self, pid, x, y, **kw):
        self.hw_clicks.append((pid, x, y))


def test_phone_rescue_refuses_swipe_coordinates_outside_the_grid(monkeypatch):
    for bad in ({"action": "swipe", "from": [-1, 500], "to": [500, 500]},
                {"action": "swipe", "from": [0, 1001], "to": [500, 500]},
                {"action": "swipe", "from": [0, 0], "to": ["x", 500]},
                {"action": "swipe", "from": [float("nan"), 0], "to": [500, 500]}):
        calls = []
        backend = _PhoneBackend(_png_header(200, 400))
        s = _phone_session(backend, lambda png, goal, seen, bad=bad: bad, monkeypatch)
        monkeypatch.setattr(s, "swipe", lambda *a, _calls=calls: _calls.append(a))
        assert s._rescue_open("Weather", s.owned[1]) is False
        assert calls == [], bad


def test_phone_rescue_scales_a_valid_swipe_and_uses_the_module_allow_list(monkeypatch):
    calls = []
    backend = _PhoneBackend(_png_header(200, 400))
    answers = iter([{"action": "swipe", "from": [100, 200], "to": [900, 800]}, {"action": "fail"}])
    s = _phone_session(backend, lambda png, goal, seen: next(answers), monkeypatch)
    monkeypatch.setattr(s, "swipe", lambda *a: calls.append(a))
    assert s._rescue_open("Weather", s.owned[1]) is False
    assert calls == [(0.1 * 200.0, 0.2 * 400.0, 0.9 * 200.0, 0.8 * 400.0)]

    from mirx.agents import mac_iphone as I
    s2 = I.IPhoneMirrorSession(_PhoneBackend(b"x"), allow_iphone_mirror=True, confirmed=True,
                               ocr_fn=lambda png: [])
    assert s2.allowed_apps == I.PHONE_SESSION_APPS
    s3 = I.IPhoneMirrorSession(_PhoneBackend(b"x"), allow_iphone_mirror=True, confirmed=True,
                               ocr_fn=lambda png: [], allowed_apps=("Clock",))
    assert s3.allowed_apps == ("Clock",)


# ---------- windows allow-list text is derived, not hardcoded ----------

def test_windows_allowed_apps_text_comes_from_the_allow_lists():
    from mirx.agents import windows as W

    assert W.ALLOWED_APPS_TEXT == "Notepad, Calculator, Paint"
    assert W.allowed_apps_text({"notepad", "calculator", "paint"}) == "Notepad, Calculator, Paint"
    assert W.allowed_apps_text({"notepad", "word"}) == "Notepad, Word"
    assert W.allowed_apps_text(set()) == ""


# ---------- browser: find_spec check narrows the ImportError catch ----------

def test_browser_agent_checks_find_spec_before_import(monkeypatch):
    from mirx.agents import browser as B

    monkeypatch.setattr(importlib.util, "find_spec", lambda name: None)
    with pytest.raises(RuntimeError, match="playwright install chromium"):
        B.BrowserAgent()

    monkeypatch.setattr(importlib.util, "find_spec", lambda name: object())
    real_import = __builtins__["__import__"] if isinstance(__builtins__, dict) else __builtins__.__import__

    def fake_import(name, *a, **k):
        if name == "playwright.sync_api" or name.startswith("playwright."):
            raise ImportError("broken playwright install")
        return real_import(name, *a, **k)

    monkeypatch.setattr("builtins.__import__", fake_import)
    with pytest.raises(RuntimeError, match="installed but could not be imported"):
        B.BrowserAgent()


# ---------- no internal ticket ids or unsourced measurements left in agents ----------

def test_agents_have_no_internal_ticket_ids_or_unsourced_measurements():
    needles = ("WP01", "M-43", "M-44", "M-24", "M-P1", "M-P2", "M-13", "Part F1", "Part F2",
               "Part I1", "Part E1", "S-04", "request #16", "HLOOP29", "measured")
    offenders = []
    for path in sorted(AGENTS_DIR.glob("*.py")):
        text = path.read_text(encoding="utf-8")
        for needle in needles:
            if needle in text:
                offenders.append(f"{path.name}: {needle}")
    assert offenders == []
