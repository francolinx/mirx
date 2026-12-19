"""Offline tests for voice-to-keys (part F3): word lists, partial transcript, taps, refusal, idle."""

from __future__ import annotations

import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from mirx.agents import linux_keys as lk  # noqa: E402


class FakeSender:
    def __init__(self, pid=4242, focused=4242, exe_ok=True):
        self.pid, self.focused, self.exe_ok = pid, focused, exe_ok
        self.presses = []
        self.launched = []
        self.closed = False

    def launch(self, app):
        self.launched.append(app)
        return self.pid

    def focused_pid(self):
        return self.focused

    def owned_exe_ok(self, pid):
        return self.exe_ok and pid == self.pid

    def press(self, pid, key, hold_ms=30):
        self.presses.append({"pid": pid, "key": key, "hold_ms": hold_ms})

    def close(self):
        self.closed = True


class FakeClock:
    def __init__(self, t=1000.0):
        self.t = t

    def __call__(self):
        return self.t

    def advance(self, dt):
        self.t += dt


def make(sender=None, clock=None, app="gedit", **kw):
    lists = lk.load_word_lists()
    return lk.VoiceKeys(lists, app=app, sender=sender or FakeSender(), now=clock or FakeClock(),
                        tap_ms=30, idle_timeout_s=600.0, **kw)


def test_config_lists_only_test_window_apps_and_never_dota():
    lists = lk.load_word_lists()
    assert "gedit" in lists and lists["gedit"]["up"] == "up" and lists["gedit"]["hello"] == "h"
    assert not any("dota" in app or "steam" in app for app in lists)
    for app in ("dota", "Dota 2", "dota2", "steam", "Steam"):
        assert lk.app_is_forbidden(app)
    assert not lk.app_is_forbidden("gedit")


def test_voice_keys_refuses_dota_even_if_config_lists_it(tmp_path):
    cfg = tmp_path / "keys.toml"
    cfg.write_text('[apps.dota]\nup = "up"\n[apps.gedit]\nup = "up"\n', encoding="utf-8")
    lists = lk.load_word_lists(cfg)
    assert "dota" in lists
    with pytest.raises(RuntimeError, match="refused"):
        lk.VoiceKeys(lists, app="dota", sender=FakeSender())
    with pytest.raises(RuntimeError, match="not a test window app"):
        lk.VoiceKeys({"terminal": {"up": "up"}}, app="terminal", sender=FakeSender())
    with pytest.raises(RuntimeError, match="no word list"):
        lk.VoiceKeys({"gedit": {"up": "up"}}, app="gnome-calculator", sender=FakeSender())


def test_unsafe_keys_are_ignored_and_validate_key_refuses_chords():
    with pytest.raises(ValueError):
        lk.validate_key("ctrl+a")
    with pytest.raises(ValueError):
        lk.validate_key("super+e")
    with pytest.raises(ValueError):
        lk.validate_key("")
    assert lk.validate_key("a") == "a" and lk.validate_key("up") == "up" and lk.validate_key("5") == "5"
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        p = pathlib.Path(td) / "k.toml"
        p.write_text('[apps.gedit]\nbad = "ctrl+a"\nok = "h"\n', encoding="utf-8")
        lists = lk.load_word_lists(p)
        assert "bad" not in lists["gedit"] and lists["gedit"]["ok"] == "h"


def test_partial_transcript_presses_each_word_once_with_a_30ms_tap():
    sender, clock = FakeSender(), FakeClock()
    vk = make(sender, clock)
    assert vk.pid == 4242 and sender.launched == ["gedit"]
    assert vk.feed_partial("hello") == [{"at": vk.pressed[0]["at"], "word": "hello", "key": "h", "pid": 4242}]
    assert sender.presses == [{"pid": 4242, "key": "h", "hold_ms": 30}]
    got = vk.feed_partial("hello world")                    # cumulative partial
    assert [e["key"] for e in got] == ["w"]
    assert vk.feed_partial("hello world") == []             # same partial again: nothing new
    got = vk.feed_partial("hello world up please")          # "please" is not in the list
    assert [e["key"] for e in got] == ["up"]
    assert [p["key"] for p in sender.presses] == ["h", "w", "up"]
    assert all(p["hold_ms"] == 30 for p in sender.presses)
    # final utterance resets; the next utterance presses again
    vk.reset_utterance()
    got = vk.feed_partial("hello")
    assert [e["key"] for e in got] == ["h"]
    # a replacement partial that is not a prefix starts a fresh utterance
    got = vk.feed_partial("world")
    assert [e["key"] for e in got] == ["w"]
    # repeated word in one utterance presses once per occurrence
    vk.reset_utterance()
    got = vk.feed_partial("up up")
    assert [e["key"] for e in got] == ["up", "up"]


def test_refuses_when_focused_window_is_not_our_test_window():
    sender = FakeSender(pid=4242, focused=9999)
    vk = make(sender)
    assert vk.feed_partial("hello world") == []
    assert sender.presses == []
    assert len(vk.refusals) == 2 and all("refused" in r for r in vk.refusals)
    with pytest.raises(RuntimeError, match="refused: the focused window is not the test window"):
        vk.press_word("hello")
    sender.focused = 4242
    vk.reset_utterance()
    assert [e["key"] for e in vk.feed_partial("hello world")] == ["h", "w"]   # focused now ok
    sender.exe_ok = False
    vk.reset_utterance()
    assert vk.feed_partial("up") == []
    assert sender.presses and all(p["pid"] == 4242 for p in sender.presses)
    assert vk.status()["focused"] == 4242


def test_switches_off_after_ten_idle_minutes_and_activity_resets_the_timer():
    sender, clock = FakeSender(), FakeClock(1000.0)
    vk = make(sender, clock)
    vk.feed_partial("hello")
    clock.advance(500)
    assert vk.check_idle() is True
    vk.feed_partial("world")                                 # activity at 1500
    assert len(sender.presses) == 2
    clock.advance(500)
    assert vk.check_idle() is True                           # 500 s idle since last press
    clock.advance(101)
    assert vk.check_idle() is False                          # 601 s idle -> off
    vk.reset_utterance()
    assert vk.feed_partial("hello") == []                    # off: no press
    assert len(sender.presses) == 2
    assert vk.status()["active"] is False and vk.status()["idle_remaining_s"] == 0.0


def test_close_stops_and_closes_the_test_window():
    sender = FakeSender()
    vk = make(sender)
    vk.close()
    assert sender.closed and vk.active is False


def test_real_sender_refuses_non_test_window_apps():
    s = lk.X11TestWindowSender()
    with pytest.raises(RuntimeError, match="not a test window app"):
        s.launch("dota")


@pytest.mark.linux
def test_real_gedit_test_window_receives_the_taps_and_closes():
    import time
    lists = lk.load_word_lists()
    vk = lk.VoiceKeys(lists, app="gedit", tap_ms=30)
    try:
        assert vk.pid is not None and vk.sender.focused_pid() == vk.pid
        got = vk.feed_partial("hello")
        got += vk.feed_partial("hello world")
        assert [e["key"] for e in got] == ["h", "w"]
        time.sleep(0.5)
        obs = vk.sender.agent.observe()
        assert "hw" in obs.get("text", "")
        assert vk.status()["pressed"] == 2 and vk.status()["refusals"] == 0
    finally:
        vk.close()
