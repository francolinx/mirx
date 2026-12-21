"""Offline tests for Linux live mode: xwd window capture, ownership checks, LiveStream wiring."""

from __future__ import annotations

import io
import struct
import sys
import threading
import time
from types import SimpleNamespace

import pytest

from mirx.agents import linux as linux_mod
from mirx.agents.linux import LinuxAgent, active_xid_for_pid, xwd_to_png

pytestmark = pytest.mark.skipif(not sys.platform.startswith("linux"),
                                reason="LinuxAgent runs only on Linux")


def make_xwd(width: int = 2, height: int = 2, pixels: bytes | None = None) -> bytes:
    """A minimal 32bpp BGRX ZPixmap XWD file with the 100-byte header + 25 fields."""
    bpl = width * 4
    if pixels is None:
        pixels = bytes([0, 0, 255, 0, 0, 255, 0, 0, 255, 0, 0, 0, 255, 255, 255, 0])  # red, green, blue, white
    fields = [100, 7, 2, 24, width, height, 0, 0, 32, 0, 32, 32, bpl, 4,
              0xFF0000, 0xFF00, 0xFF, 8, 0, 0, width, height, 0, 0, 0]
    return struct.pack(">25I", *fields) + pixels


def test_xwd_to_png_decodes_pixels():
    from PIL import Image
    png = xwd_to_png(make_xwd())
    img = Image.open(io.BytesIO(png)).convert("RGB")
    assert img.size == (2, 2)
    assert img.getpixel((0, 0)) == (255, 0, 0)
    assert img.getpixel((1, 0)) == (0, 255, 0)
    assert img.getpixel((0, 1)) == (0, 0, 255)
    assert img.getpixel((1, 1)) == (255, 255, 255)


def test_xwd_to_png_rejects_garbage():
    with pytest.raises(ValueError):
        xwd_to_png(b"short")
    with pytest.raises(ValueError):
        xwd_to_png(b"\x00" * 120)


def test_active_xid_only_for_the_exact_pid(monkeypatch):
    monkeypatch.setattr(linux_mod, "_xprop", lambda args: "# 0x3a00007, window id # 0x3a00007" if args[0] == "-root" else "_NET_WM_PID(CARDINAL) = 4242")
    assert active_xid_for_pid(4242) == "0x3a00007"
    assert active_xid_for_pid(9999) is None                       # another process's window
    monkeypatch.setattr(linux_mod, "_xprop", lambda args: "")      # no window manager / no X
    assert active_xid_for_pid(4242) is None


def test_live_capture_fails_closed_without_an_owned_active_window(monkeypatch):
    agent = LinuxAgent()
    assert agent._live_capture() is None                          # nothing launched
    monkeypatch.setattr(agent, "_active_pid", lambda: 4242)
    monkeypatch.setattr(agent, "is_allowed", lambda pid: False)    # not our owned allow-listed app
    assert agent._live_capture() is None
    monkeypatch.setattr(agent, "is_allowed", lambda pid: True)
    monkeypatch.setattr(linux_mod, "active_xid_for_pid", lambda pid: None)   # pid mismatch in X
    assert agent._live_capture() is None


def test_live_capture_reads_xwd_for_the_owned_window(monkeypatch):
    agent = LinuxAgent()
    monkeypatch.setattr(agent, "_active_pid", lambda: 4242)
    monkeypatch.setattr(agent, "is_allowed", lambda pid: True)
    monkeypatch.setattr(linux_mod, "active_xid_for_pid", lambda pid: "0x3a00007")
    seen = {}

    def fake_run(cmd, **kw):
        seen["cmd"] = cmd
        return SimpleNamespace(returncode=0, stdout=make_xwd())
    monkeypatch.setattr(linux_mod.subprocess, "run", fake_run)
    png = agent._live_capture()
    assert png and png.startswith(b"\x89PNG")
    assert seen["cmd"][:4] == ["xwd", "-id", "0x3a00007", "-silent"]    # one window id, never the root screen


class FakeResult:
    def __init__(self, text):
        self.text, self.served_model = text, "fake-model"
        self.prompt_tokens, self.completion_tokens, self.cost_usd = 80, 10, 0.0001


class FakeRouter:
    def __init__(self):
        self.calls = []

    def call(self, kind, messages, **kw):
        self.calls.append((kind, kw.get("label")))
        return FakeResult('{"app": "gedit", "controls": [{"label": "Button: Save", "x": 10, "y": 10}], "text": "note"}')


def test_start_live_needs_router_and_can_be_disabled(monkeypatch):
    assert LinuxAgent(live=False).start_live("t") is None
    assert LinuxAgent().start_live("t") is None                   # no router bound
    monkeypatch.setenv("MIRX_LIVE", "0")
    assert LinuxAgent(router=FakeRouter()).start_live("t") is None


def test_live_mode_streams_owned_window_frames_through_the_router(monkeypatch):
    router = FakeRouter()
    agent = LinuxAgent(router=router)
    monkeypatch.setattr(agent, "_live_capture", lambda: xwd_to_png(make_xwd()))
    live = agent.start_live(task_id="t-live")
    assert live is not None
    end = time.time() + 10
    while time.time() < end and live.frames_sent < 1:
        time.sleep(0.05)
    agent.stop_live()
    assert live.gate.size == 64                     # desktop grid: one typed line counts as a change
    assert live.frames_sent >= 1 and live.tokens > 0
    assert router.calls and router.calls[0] == ("decide", "live frame")
    assert agent.last_live["frames_sent"] >= 1 and agent.last_live["tokens"] > 0


def test_close_stops_the_live_thread():
    agent = LinuxAgent(router=FakeRouter())
    live = agent.start_live(task_id="t")
    assert live is not None and live.running
    agent.close()
    assert not live.running and agent._live is None


def test_stop_live_waits_for_an_in_flight_frame_to_finish():
    agent = LinuxAgent(router=FakeRouter())

    class SlowLive:
        def __init__(self):
            self.running = True
            self.frames_captured, self.frames_sent, self.tokens, self.cost_usd, self.errors = 1, 0, 0, 0.0, 0

        def stop(self):
            def finish():
                time.sleep(0.2)
                self.frames_sent, self.tokens, self.cost_usd = 1, 90, 0.0001
                self.running = False
            threading.Thread(target=finish, daemon=True).start()

    slow = SlowLive()
    agent._live = slow
    agent.stop_live()
    assert slow.frames_sent == 1
    assert agent.last_live["frames_sent"] == 1 and agent.last_live["tokens"] == 90


def test_live_frames_use_the_hub_decision_deadline_and_survive_a_missed_deadline():
    """LiveStream image calls go through router.call with deadline_s (part C1); a miss is counted
    as an error and the stream keeps running."""
    from mirx.agents.frames import LiveStream
    from mirx.router import DeadlineMissed

    calls = []
    class DeadlineRouter:
        def call(self, kind, messages, **kw):
            calls.append({"kind": kind, "label": kw.get("label"), "deadline_s": kw.get("deadline_s")})
            if kw.get("deadline_s") is not None:
                raise DeadlineMissed("live frame: no answer within 6.0 s")
            raise AssertionError("live frame call had no deadline_s")

    proxy = linux_mod._LiveDeadlineRouter(DeadlineRouter(), 6.0)
    png = make_xwd(2, 2)                     # not a PNG: use a real tiny PNG below
    from PIL import Image
    import io
    buf = io.BytesIO()
    Image.new("RGB", (8, 8), (255, 0, 0)).save(buf, format="PNG")
    frames = iter([buf.getvalue(), buf.getvalue(), None])
    stream = LiveStream(proxy, lambda: next(frames, None), interval=0.01).start()
    time.sleep(0.3)
    stream.stop()
    assert calls and all(c["kind"] == "decide" and c["label"] == "live frame" for c in calls)
    assert all(c["deadline_s"] == 6.0 for c in calls)
    assert stream.errors >= 1 and stream.frames_sent == 0


def test_linux_agent_start_live_wraps_its_router_with_the_live_deadline(monkeypatch):
    from mirx.agents.frames import LiveStream

    class R:
        def call(self, *a, **k):
            return None
    agent = LinuxAgent(router=R(), live=True)
    monkeypatch.setattr(agent, "_live_capture", lambda: None)
    live = agent.start_live(task_id="t")
    try:
        assert isinstance(live, LiveStream)
        assert isinstance(live.router, linux_mod._LiveDeadlineRouter)
        assert live.router.deadline_s == agent.live_deadline_s == 6.0
    finally:
        agent.stop_live()
