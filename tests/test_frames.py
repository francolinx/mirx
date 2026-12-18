"""H07: picture-mode building blocks (capture provider, change gate, settle, newest-only, one call per
changed frame) with synthetic PNG frames."""

from __future__ import annotations

import io
import time
from types import SimpleNamespace

import pytest

from mirx.agents import frames
from mirx.router import RouteResult


def png(color: str, size=(80, 80)) -> bytes:
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", size, color).save(buf, format="PNG")
    return buf.getvalue()


def test_grey_grid_and_distance():
    g1 = frames.grey_grid(png("black"))
    g2 = frames.grey_grid(png("white"))
    assert len(g1) == frames.GRID * frames.GRID
    assert frames.frame_distance(g1, g1) == 0
    assert frames.frame_distance(g1, g2) == pytest.approx(1.0, abs=1e-3)
    assert frames.frame_distance(g1, g1[:10]) == 1.0          # mismatched shapes count as different


def test_change_gate_threshold_and_reset():
    gate = frames.ChangeGate(threshold=0.05)
    black, white = png("black"), png("white")
    assert gate.changed(black) is True               # first frame always sent
    assert gate.changed(black) is False              # identical: send nothing
    assert gate.changed(white) is True               # big change: send
    assert gate.changed(white) is False
    gate.reset()
    assert gate.changed(white) is True               # after reset the next frame is sent again


def test_change_gate_catches_a_small_local_change():
    from PIL import Image, ImageDraw
    def with_box(color):
        img = Image.new("RGB", (200, 200), "black")
        ImageDraw.Draw(img).rectangle([90, 90, 110, 110], fill=color)
        buf = io.BytesIO(); img.save(buf, format="PNG"); return buf.getvalue()
    gate = frames.ChangeGate()                       # default thresholds
    a, b = with_box("black"), with_box("white")
    assert gate.changed(a) is True
    assert gate.changed(a) is False
    assert gate.changed(b) is True                   # mean is tiny, but one cell changed: sent


def test_settle_waits_for_two_matching_frames():
    seq = iter([png("black"), png("white"), png("white"), png("black")])
    calls = []

    def capture():
        calls.append(1)
        return next(seq, None)

    out = frames.settle(capture, max_wait=1.0, poll=0.01)
    assert out == png("white") and len(calls) == 3   # first, different, then the same one again


def test_settle_gives_up_after_max_wait_when_screen_keeps_changing():
    colors = iter(["black", "white", "black", "white", "black", "white"])
    t0 = time.monotonic()
    out = frames.settle(lambda: png(next(colors, "black")), max_wait=0.15, poll=0.02)
    assert out is not None and time.monotonic() - t0 >= 0.14


def test_newest_only_keeps_a_single_slot():
    slot = frames.NewestOnly()
    a, b = png("black"), png("white")
    slot.put(a)
    slot.put(b)
    assert slot.pending and slot.take() == b         # the older unsent frame was dropped
    assert slot.take() is None and not slot.pending
    slot.put(None)
    assert not slot.pending


class FakeRouter:
    def __init__(self):
        self.calls = []

    def call(self, kind, messages, **kw):
        self.calls.append((kind, kw.get("label")))
        return RouteResult('{"app": "Home", "controls": [{"label": "Button: Settings", "x": 110, "y": 170}], '
                           '"text": "Home"}', "m-auto", 100, 10, 0, 50, None)


def test_picture_stream_one_model_call_per_changed_frame():
    router = FakeRouter()
    ps = frames.PictureStream(router, task_id="p1")
    black, white = png("black"), png("white")
    assert ps.observe() is None                      # nothing offered yet: no call
    ps.offer(black)
    obs = ps.observe()
    assert obs["app"] == "Home" and obs["elements"]["#1"].startswith("Button: Settings at (110,170)")
    assert len(router.calls) == 1 and router.calls[0] == ("decide", "image observe")
    ps.offer(black)                                  # same frame again: no call, last observation returned
    assert ps.observe() == obs and len(router.calls) == 1
    ps.offer(black)
    ps.offer(white)                                  # two frames queued: only the newest is read
    ps.observe()
    assert len(router.calls) == 2
    assert ps.model_calls == 2
    ps.reset()
    assert ps.observe() is None and len(router.calls) == 2


def test_parse_screen_coordinates_are_kept():
    from mirx.agents.screenshot import parse_screen
    obs = parse_screen('{"app": "Settings", "controls": [{"label": "Button: Delete", "x": 299, "y": 150}], "text": "x"}')
    assert obs["elements"] == {"#1": "Button: Delete at (299,150)"}


def test_parse_screen_salvages_a_truncated_reply():
    from mirx.agents.screenshot import parse_screen
    cut = ('{"app":"Settings","controls":[{"label":"Button: < Back","x":407,"y":44},'
           '{"label":"Toggle: Wi-Fi (On)","x":664,"y":94},{"label":"Toggle: Blue')
    obs = parse_screen(cut)
    assert obs["app"] == "Settings"
    assert obs["elements"] == {"#1": "Button: < Back at (407,44)", "#2": "Toggle: Wi-Fi (On) at (664,94)"}
