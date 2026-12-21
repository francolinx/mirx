"""Open-source readiness audit, round 2 (20 December 2026): break round 1 and fill its gaps in
src/mirx/agents/."""

from __future__ import annotations

import struct
from types import SimpleNamespace

import pytest


def _png_header(width: int, height: int) -> bytes:
    """Enough of a PNG for `_png_size` (IHDR width/height); never decoded as an image here."""
    return (b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR"
            + struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))


class _PhoneBackend:
    def __init__(self, png: bytes):
        self.png = png
        self.hw_clicks: list[tuple] = []

    def capture_window(self, window_id):
        return self.png

    def hardware_click(self, pid, x, y, **kw):
        self.hw_clicks.append((pid, x, y))


def _phone_session(backend, rescue_fn, monkeypatch):
    from mirx.agents import mac_iphone as I
    monkeypatch.setattr(I.time, "sleep", lambda _s: None)
    s = I.IPhoneMirrorSession(backend, allow_iphone_mirror=True, confirmed=True,
                              ocr_fn=lambda png: [], rescue_fn=rescue_fn)
    s.owned = {1: {"pid": 777, "x": 100.0, "y": 200.0, "w": 200.0, "h": 400.0, "label": "iPhone"}}
    s.last_window = 1
    return s


def test_rescue_open_stops_on_a_non_dict_answer_without_crashing(monkeypatch):
    s = _phone_session(_PhoneBackend(_png_header(200, 400)),
                       lambda png, goal, seen: "tap", monkeypatch)
    assert s._rescue_open("Weather", s.owned[1]) is False
    assert s.last_rescue["ok"] is False


def test_rescue_tap_uses_window_points_when_the_png_is_2x_retina(monkeypatch):
    # capture_window does not ask for nominal resolution: on a Retina Mac the PNG is 2x points.
    # The 0..1000 grid is a fraction of the picture, so it must map onto the window (w), not the PNG.
    backend = _PhoneBackend(_png_header(400, 800))
    answers = iter([{"action": "tap", "x": 900, "y": 500}, {"action": "fail"}])
    s = _phone_session(backend, lambda png, goal, seen: next(answers), monkeypatch)
    assert s._rescue_open("Weather", s.owned[1]) is False
    assert backend.hw_clicks == [(777, 100.0 + 0.9 * 200.0, 200.0 + 0.5 * 400.0)]


def test_system_chord_refuses_linux_virtual_terminal_and_x_kill_chords(monkeypatch):
    from mirx.agents import linux_dota as D
    from mirx.agents.guards import chord_allowed, system_chord
    for combo in ("ctrl+alt+f1", "ctrl+alt+f7", "ctrl+alt+f12", "ctrl+alt+backspace"):
        assert system_chord(combo, "linux") is True, combo
        assert chord_allowed(combo, "linux") is False, combo
    # no weakening of the in-app table
    assert chord_allowed("ctrl+s", "linux") and chord_allowed("ctrl+w", "linux")
    assert system_chord("ctrl+q", "linux") is False

    calls: list = []

    class _FakeX11:
        def __init__(self):
            self.x11 = SimpleNamespace(XFlush=lambda d: None, XCloseDisplay=lambda d: None)
            self.xtst = SimpleNamespace(
                XTestFakeKeyEvent=lambda d, code, down, delay: calls.append(("key", code, down)),
                XTestFakeButtonEvent=lambda d, b, down, delay: calls.append(("button", b, down)),
                XTestFakeMotionEvent=lambda d, scr, x, y, delay: calls.append(("move", x, y)))
            self.dpy = 1

        def __enter__(self):
            return self

        def __exit__(self, *a):
            pass

    monkeypatch.setattr(D, "_X11", _FakeX11)
    t = D.DotaTarget(xid=1, pid=2, x=0, y=0, w=800, h=600)
    monkeypatch.setattr(t, "_require_active", lambda: None)
    for combo in (["ctrl", "alt", "f1"], ["ctrl", "alt", "backspace"]):
        with pytest.raises(RuntimeError, match="refused"):
            t.burst([{"keys": combo}], gap_ms=0)
    assert calls == []


def test_settle_accepts_no_capture_callable():
    from mirx.agents import frames
    assert frames.settle(None) is None
