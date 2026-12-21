"""Round-4 audit fixes in top-level src/mirx modules. Offline only: no real screen, window or network."""

from __future__ import annotations

import json
import os
import signal
import sys
import threading
import time
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace

import pytest
from PIL import Image

from mirx import agent_runner, blackbox, live_screen, paint_art, sketch, sketch_run, story
from mirx.draw import DrawParser
from mirx.live_screen import BLANK_LABEL, LiveScreenSender, capture_for_agent, front_app, is_forbidden


def _png(color=(255, 255, 255), size=(640, 360)):
    buf = BytesIO()
    Image.new("RGB", size, color).save(buf, format="PNG")
    return buf.getvalue()


# ---------- live_screen: platform front app + capture_for_agent ----------

def test_front_app_dispatches_per_platform(monkeypatch):
    monkeypatch.setattr(live_screen, "front_app_windows", lambda: "win.exe")
    monkeypatch.setattr(live_screen, "front_app_mac", lambda: "1Password")
    monkeypatch.setattr(live_screen, "front_app_linux", lambda: "1password")
    monkeypatch.setattr(sys, "platform", "win32")
    assert front_app() == "win.exe"
    monkeypatch.setattr(sys, "platform", "darwin")
    assert front_app() == "1Password"
    monkeypatch.setattr(sys, "platform", "linux")
    assert front_app() == "1password"
    monkeypatch.setattr(sys, "platform", "freebsd")
    assert front_app() == ""


def test_front_app_mac_reads_the_frontmost_app_name(monkeypatch):
    class FakeApp:
        def localizedName(self):
            return "1Password"

    class FakeWorkspace:
        def frontmostApplication(self):
            return FakeApp()

    class FakeNSWorkspace:
        @staticmethod
        def sharedWorkspace():
            return FakeWorkspace()

    fake_appkit = SimpleNamespace(NSWorkspace=FakeNSWorkspace)
    monkeypatch.setitem(sys.modules, "AppKit", fake_appkit)
    assert live_screen.front_app_mac() == "1Password"
    assert is_forbidden(live_screen.front_app_mac(), ["Keychain Access", "1Password"]) == "1Password"

    class EmptyWorkspace:
        def frontmostApplication(self):
            return None

    monkeypatch.setitem(sys.modules, "AppKit", SimpleNamespace(
        NSWorkspace=SimpleNamespace(sharedWorkspace=lambda: EmptyWorkspace())))
    assert live_screen.front_app_mac() == ""


def test_front_app_linux_reads_the_active_window_process(monkeypatch):
    from mirx.agents import linux_dota
    monkeypatch.setattr(linux_dota, "active_window_pid", lambda: 4242)
    monkeypatch.setattr(live_screen, "_linux_process_name", lambda pid: "1password" if pid == 4242 else "")
    assert live_screen.front_app_linux() == "1password"
    assert is_forbidden(live_screen.front_app_linux(), ["1Password"]) == "1Password"
    monkeypatch.setattr(linux_dota, "active_window_pid", lambda: None)
    assert live_screen.front_app_linux() == ""


def test_sender_blanks_a_forbidden_app_named_by_mac_or_linux_front_app():
    sent = []
    front = {"app": "1Password"}                       # macOS app name, no .exe suffix
    s = LiveScreenSender(lambda: _png(), lambda j, label: sent.append(label), lambda: True,
                         front_app=lambda: front["app"], forbidden=["1Password"])
    assert s.step() == "blank" and sent == [BLANK_LABEL]
    front["app"] = "1password"                         # Linux process name
    s._state = None
    assert s.step() == "blank" and sent == [BLANK_LABEL, BLANK_LABEL]
    front["app"] = "Google Chrome"
    assert s.step() == "sent" and sent[-1] == ""


def test_capture_for_agent_returns_none_for_an_unknown_agent_class():
    class MysteryAgent:
        pass

    class MockDesktop:
        pass

    class BrowserAgent:
        _cdp_port = None

    assert capture_for_agent(MysteryAgent()) is None
    assert capture_for_agent(MockDesktop()) is None
    assert capture_for_agent(BrowserAgent()) is None


# ---------- story: kill_stamp verifies the pid's command line ----------

def _deck_with_pid(tmp_path, pid_text):
    deck = story.CardDeck(tmp_path)
    (tmp_path / "story_stamp.pid").write_text(str(pid_text), encoding="ascii")
    return deck


def test_kill_stamp_kills_only_a_verified_stamp_window(tmp_path, monkeypatch):
    killed = []
    monkeypatch.setattr(os, "kill", lambda pid, sig: killed.append((pid, sig)))
    monkeypatch.setattr(story, "process_command_line",
                        lambda pid: f"python -m mirx.stamp_window 'A card' 10 10 300" if pid == 4242 else "")
    deck = _deck_with_pid(tmp_path, 4242)
    deck.kill_stamp()
    assert killed == [(4242, signal.SIGTERM)]
    assert not (tmp_path / "story_stamp.pid").exists()


def test_kill_stamp_refuses_an_unrelated_process(tmp_path, monkeypatch):
    killed = []
    monkeypatch.setattr(os, "kill", lambda pid, sig: killed.append((pid, sig)))
    monkeypatch.setattr(story, "process_command_line", lambda pid: "/usr/bin/python -m mirx.sketch_run")
    deck = _deck_with_pid(tmp_path, 4243)
    deck.kill_stamp()
    assert killed == []
    assert not (tmp_path / "story_stamp.pid").exists()


@pytest.mark.parametrize("pid", [0, 1, -5])
def test_kill_stamp_never_signals_pid_zero_one_or_negative(tmp_path, monkeypatch, pid):
    killed = []
    monkeypatch.setattr(os, "kill", lambda p, sig: killed.append((p, sig)))
    monkeypatch.setattr(story, "process_command_line", lambda p: "python -m mirx.stamp_window")
    deck = _deck_with_pid(tmp_path, pid)
    deck.kill_stamp()
    assert killed == []
    assert not (tmp_path / "story_stamp.pid").exists()


def test_process_command_line_reads_this_process_and_is_not_a_stamp():
    if not sys.platform.startswith("linux"):
        pytest.skip("Linux /proc check")
    assert story.process_command_line(os.getpid()) != ""
    assert story.is_stamp_pid(os.getpid()) is False


# ---------- agent_runner: idle observation at fa_level >= 3 is throttled ----------

class _CountingAgent:
    def __init__(self):
        self.observes = 0
        self.resets = 0

    def observe(self):
        self.observes += 1
        return {"app": "Notes", "elements": {}, "text": "idle"}

    def reset(self):
        self.resets += 1

    def close(self):
        pass


class _IdleClient:
    def __init__(self, stop_file, iterations=25):
        self.stop_file, self.iterations, self.heartbeats = stop_file, iterations, 0

    def register(self, name, kind, info=None, machine_id=None, system=None, commit=None):
        return {"machine_id": "m1", "policy": "[policy]\n"}

    def next_message(self, mid, wait=0.0):
        return {}

    def heartbeat(self, mid, status="idle"):
        self.heartbeats += 1
        if self.heartbeats >= self.iterations:
            self.stop_file.write_text("stop")


def test_idle_observe_at_level_three_is_throttled(tmp_path, monkeypatch):
    stop = tmp_path / "stop"
    agent = _CountingAgent()
    client = _IdleClient(stop, iterations=25)
    monkeypatch.setattr(agent_runner, "fa_level", lambda: 3)
    monkeypatch.setattr(agent_runner, "IDLE_OBSERVE_S", 0.05)
    runner = agent_runner.Runner(client, "mock", "m1", dry_run=True, agent_factory=lambda: agent,
                                 stop_file=str(stop), runs_dir=tmp_path / "runs")
    runner.loop(once=False, poll=0.01, idle_timeout=5.0)
    assert client.heartbeats >= 20
    assert agent.resets >= 1
    # one observation from _prepare_idle plus about one per 0.05 s; far fewer than the poll count
    assert 1 <= agent.observes <= 15
    assert agent.observes < client.heartbeats


# ---------- paint_art: PassPlanner honours stop_check ----------

class _FakeRouter:
    def __init__(self, lines):
        self.lines = lines
        self.calls = 0

    def stream_lines(self, messages, **kw):
        self.calls += 1
        for line in self.lines:
            yield line


def test_pass_planner_stops_within_a_pass_when_stopped():
    stop = {"now": False}
    planner = paint_art.PassPlanner(
        _FakeRouter([f"drag {i},0 {i},10" for i in range(50)]), "a cat", "background",
        paint_art.PASSES[0][1], [], DrawParser(["Black"]), ["Black"], (1000, 600), None,
        stop_check=lambda: stop["now"])
    planner._last_stop_poll = -1.0
    it = iter(planner('draw "a cat"', {}))
    assert next(it) == "drag 0,0 0,10"
    stop["now"] = True
    planner._last_stop_poll = -1.0
    assert next(it) == 'done "cannot: stopped"'
    assert list(it) == []
    assert planner.stopped is True and planner.refused == "stopped"


def test_corrective_planner_accepts_stop_check():
    stop = {"now": True}
    cp = paint_art.CorrectivePlanner(
        _FakeRouter(["drag 0,0 10,10"]), "a cat", "fix the ears", [], DrawParser(["Black"]), ["Black"],
        (1000, 600), None, stop_check=lambda: stop["now"])
    cp._last_stop_poll = -1.0
    assert list(cp('draw "a cat"', {})) == ['done "cannot: stopped"']
    assert cp.stopped and cp.refused == "stopped"


class _PaintAgent:
    def __init__(self):
        self.cmds = []
        self._draw_colours = ["Black"]
        self._last_size = (1000, 600)
        self._draw_hwnd = None
        self.draw_canvas = None

    def observe(self):
        return {"app": "Paint", "elements": {}, "text": "canvas"}

    def act(self, cmd):
        self.cmds.append(cmd.raw)

    def capture_canvas_png(self):
        return None


def test_paint_layered_passes_the_stop_check_to_each_pass(tmp_path):
    from mirx.ledger import Ledger
    from mirx.policy import Policy
    agent = _PaintAgent()
    router = _FakeRouter(['drag 0,0 10,10', 'drag 10,10 20,20', "done"])
    stats = paint_art.paint_layered(router, agent, Policy(), Ledger(tmp_path / "l.jsonl"),
                                    "a cat", "", task_id="p1", stop_check=lambda: True)
    assert agent.cmds == []
    assert stats["blocked"] == "stopped"
    assert stats["passes"] and stats["passes"][0]["blocked"]
    assert router.calls == 1                 # stopped in the first pass; no later passes start


# ---------- sketch_run: the early plan thread is cancelled and joined in finally ----------

def test_early_plan_thread_is_cancelled_and_joined_when_open_paint_raises(tmp_path, monkeypatch):
    import mirx.sketch_win as sketch_win

    seen = {"thread": None, "cancelled": False}

    def fake_plan_sketch(router, what, colours, size, **kw):
        seen["thread"] = threading.current_thread()
        cancel = kw.get("cancel")
        deadline = time.time() + 5
        while time.time() < deadline and (cancel is None or not cancel.is_set()):
            time.sleep(0.005)
        seen["cancelled"] = bool(cancel is not None and cancel.is_set())
        raise sketch.SketchRefused("cancelled")

    def boom(*a, **k):
        raise RuntimeError("no Paint window")

    monkeypatch.setattr(sketch_run, "_load_palette",
                        lambda: {"Black": (0, 0, 0), "Red": (255, 0, 0), "White": (255, 255, 255),
                                 "Blue": (0, 0, 255)})
    monkeypatch.setattr(sketch, "plan_sketch", fake_plan_sketch)
    monkeypatch.setattr(sketch_win, "open_paint", boom)
    agent = SimpleNamespace(draw_canvas=None)
    res = sketch_run.draw_in_paint(object(), agent, "a cat", tmp_path / "out", size=(100, 60))
    assert seen["thread"] is not None
    assert seen["cancelled"] is True
    assert not seen["thread"].is_alive()
    assert "no Paint window" in (res.get("error") or "")
    assert json.loads((tmp_path / "out" / "result.json").read_text(encoding="utf-8"))["error"] == res["error"]


def test_plan_sketch_stops_reading_when_cancelled():
    class SlowRouter:
        def __init__(self):
            self.consumed = 0

        def stream_lines(self, messages, **kw):
            for i in range(10):
                self.consumed += 1
                yield "ellipse 380,170 55,60 Brown"
                if i == 0:
                    cancel.set()

    cancel = threading.Event()
    router = SlowRouter()
    plan = sketch.plan_sketch(router, "a cat", {"Brown": (120, 80, 40)}, (1000, 600), cancel=cancel)
    assert router.consumed < 10
    assert len(plan.shapes) == 1


# ---------- blackbox: typed-text allowlist lives in config ----------

def test_typed_allowlist_is_config_driven_and_unknown_text_stays_hidden(tmp_path, monkeypatch):
    cfg = tmp_path / "blackbox.toml"
    cfg.write_text('allowed = ["Boardroom", "My Place"]\n', encoding="utf-8")
    monkeypatch.setenv("MIRX_TYPED_ALLOWED_FILE", str(cfg))
    monkeypatch.delenv("MIRX_TYPED_ALLOWED", raising=False)
    assert blackbox.safe_typed("boardroom") == "boardroom"
    assert blackbox.safe_typed("my place") == "my place"
    secret = "hunter2"
    assert blackbox.safe_typed(secret) == f"<{len(secret)} chars>"
    # a demo place removed from the config is hidden again
    place = "Sanford Stadium, Athens GA"
    assert blackbox.safe_typed(place) == f"<{len(place)} chars>"


def test_typed_allowlist_env_extends_and_still_restricts(monkeypatch):
    monkeypatch.setenv("MIRX_TYPED_ALLOWED", "Boardroom, 42")
    assert blackbox.safe_typed("boardroom") == "boardroom"
    assert blackbox.safe_typed("42") == "42"
    assert blackbox.safe_typed("correct horse battery") == "<21 chars>"


def test_bundled_typed_allowlist_is_a_toml_file_and_no_demo_place_is_in_code():
    assert blackbox.TYPED_ALLOWED_FILE.is_file()
    text = blackbox.TYPED_ALLOWED_FILE.read_text(encoding="utf-8")
    assert "sanford stadium, athens ga" in text.lower()
    code = Path(blackbox.__file__).read_text(encoding="utf-8").lower()
    assert "sanford" not in code
    assert "golden gate" not in code
    monkeypatch_env = {k: os.environ.get(k) for k in ("MIRX_TYPED_ALLOWED_FILE", "MIRX_TYPED_ALLOWED")}
    try:
        os.environ.pop("MIRX_TYPED_ALLOWED_FILE", None)
        os.environ.pop("MIRX_TYPED_ALLOWED", None)
        assert blackbox.safe_typed("Subway Surfers") == "Subway Surfers"
        assert blackbox.safe_typed("Sanford Stadium, Athens GA") == "Sanford Stadium, Athens GA"
        assert blackbox.safe_typed("hunter2") == "<7 chars>"
    finally:
        for k, v in monkeypatch_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
