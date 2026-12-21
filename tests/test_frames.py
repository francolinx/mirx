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
    gate = frames.ChangeGate()                       # default grid and thresholds
    a, b = with_box("black"), with_box("white")
    assert gate.changed(a) is True
    assert gate.changed(a) is False
    assert gate.changed(b) is True                   # mean is tiny, but one cell changed: sent
    # a small typed line in a large window (spark S37): a few cells change, the mean barely moves
    big_a, big_b = png("black", (952, 799)), None
    from PIL import Image, ImageDraw
    img = Image.new("RGB", (952, 799), "black")
    ImageDraw.Draw(img).text((60, 40), "Mirx note 42", fill="white")
    buf = io.BytesIO(); img.save(buf, format="PNG"); big_b = buf.getvalue()
    g = frames.ChangeGate()
    assert g.changed(big_a) is True and g.changed(big_b) is True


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
    assert out is not None and time.monotonic() - t0 >= 0.10      # gave up near max_wait=0.15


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


def test_live_stream_streams_changed_frames_newest_only_and_counts_cost():
    from mirx.router import RouteResult

    calls = []

    class SlowRouter:
        def call(self, kind, messages, **kw):
            calls.append(kw.get("label"))
            time.sleep(0.05)
            return RouteResult('{"app": "Home", "controls": [{"label": "Button: Settings", "x": 110, "y": 170}], "text": "Home"}',
                               "m-auto", 100, 20, 0, 50, 0.0002)

    seq = iter([png("black"), png("black"), png("white"), png("white"), png("black")] * 10)
    live = frames.LiveStream(SlowRouter(), lambda: next(seq, None), task_id="t", interval=0.01)
    live.start()
    end = time.time() + 10
    while time.time() < end and live.frames_sent < 2:
        time.sleep(0.02)
    live.stop()
    assert calls and calls[0] == "live frame" and calls.count("live frame") == live.frames_sent
    assert live.frames_sent >= 2 and live.frames_captured >= live.frames_sent
    assert live.tokens == 120 * live.frames_sent and live.cost_usd == pytest.approx(0.0002 * live.frames_sent)
    obs = live.fresh()
    assert obs["picture"] is True and "Settings" in obs["elements"]["#1"]
    assert live.fresh(after=time.time() + 10) is None          # nothing newer than a future time
    assert not live.running


def test_newest_only_drops_an_older_unsent_frame():
    slot = frames.NewestOnly()
    a, b, c = png("black"), png("white"), png("gray")
    slot.put(a)
    slot.put(b)
    slot.put(c)
    assert slot.take() == c and slot.take() is None


def test_live_stream_ignores_an_unreadable_frame_and_resends():
    from mirx.router import RouteResult
    replies = iter(["", '{"app": "Home", "controls": [{"label": "Button: Settings", "x": 1, "y": 2}], "text": "Home"}'])
    calls = []

    class FlakyRouter:
        def call(self, kind, messages, **kw):
            calls.append(kw.get("label"))
            return RouteResult(next(replies), "m-auto", 50, 5, 0, 20, 0.0001)

    seq = iter([png("black")] * 40)
    live = frames.LiveStream(FlakyRouter(), lambda: next(seq, None), task_id="t", interval=0.01)
    live.start()
    end = time.time() + 10
    while time.time() < end and live.frames_sent < 1:
        time.sleep(0.02)
    live.stop()
    assert live.frames_sent == 1 and live.errors >= 1 and len(calls) >= 2      # unreadable reply not kept; frame resent
    assert live.fresh()["elements"]["#1"].startswith("Button: Settings")
