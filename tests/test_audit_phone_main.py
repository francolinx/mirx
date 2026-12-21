"""S-87 audit: `python -m mirx.server.practice` must serve /phone (PHONE_HTML defined before main runs)."""
from __future__ import annotations

import runpy
import sys

from fastapi.testclient import TestClient


def test_practice_run_as_main_serves_phone(monkeypatch):
    import mirx.server.practice as practice
    import uvicorn

    statuses = {}

    def fake_run(app, host="127.0.0.1", port=8770, log_level="warning"):
        c = TestClient(app)
        statuses["phone"] = c.get("/phone").status_code
        statuses["mail"] = c.get("/mail").status_code

    monkeypatch.setattr(uvicorn, "run", fake_run)
    monkeypatch.setattr(sys, "argv", ["practice", "--port", "8799"])
    runpy.run_module("mirx.server.practice", run_name="__main__")
    assert statuses["phone"] == 200
    assert statuses["mail"] == 200
    assert practice.PHONE_HTML.startswith("<!doctype html>")


def test_validator_possessive_only_strips_the_suffix():
    from mirx.dota.validator import validate_text
    # "Mars" ends in "s": rstrip("'s") turned it into "mar" and let a known hero name through
    ok, bad = validate_text("Mars was near.", {"you"}, set())
    assert not ok and bad == ["Mars"]
    # "Lina's" (unknown hero not in facts) is still rejected at sentence start
    ok, bad = validate_text("Lina's gank came late.", {"you"}, set())
    assert not ok and bad


def test_voice_partial_revision_does_not_repeat_shared_words():
    """A revised partial ("up down" -> "up up") presses only the words past the shared prefix."""
    from mirx.agents import linux_keys as lk

    class Sender:
        def press(self, pid, key, hold_ms=30):
            pass

        def focused_pid(self):
            return 4242

        def owned_exe_ok(self, pid):
            return True

        def launch(self):
            return 4242

        def close(self):
            pass

    vk = lk.VoiceKeys(lk.load_word_lists(), app="gedit", sender=Sender(), now=lambda: 0.0,
                      idle_timeout_s=600.0, launch=False)
    vk.pid = 4242
    vk.feed_partial("up down")
    n = len(vk.pressed)
    out = vk.feed_partial("up up")
    assert [e["word"] for e in out] == ["up"]
    assert len(vk.pressed) == n + 1


def test_parse_screen_tolerates_null_and_float_coordinates():
    from mirx.agents.screenshot import parse_screen
    out = parse_screen('{"app": "Settings", "controls": [{"label": "Wi-Fi", "x": null, "y": "12.5"}]}')
    assert out["elements"] == {"#1": "Wi-Fi at (0,12)"}


def test_wait_seconds_are_bounded_numbers():
    from mirx.commands import ParseError, parse
    assert parse("wait 2").target == "2"
    for bad in ("wait 1e9", "wait -1", "wait abc", "wait 0", "wait 601"):
        try:
            parse(bad)
        except ParseError:
            continue
        raise AssertionError(f"{bad} should be refused")


def test_linux_agent_is_allowed_fails_closed_when_exe_unreadable(monkeypatch):
    from mirx.agents.linux import LinuxAgent
    a = LinuxAgent.__new__(LinuxAgent)
    a._dota = None
    a.owned = {7: "gedit"}
    a.allowed_apps = {"gedit"}
    monkeypatch.setattr(LinuxAgent, "_proc_exe", staticmethod(lambda pid: ""))
    assert a.is_allowed(7) is False
    monkeypatch.setattr(LinuxAgent, "_proc_exe", staticmethod(lambda pid: "gedit"))
    assert a.is_allowed(7) is True


def test_live_screen_blanks_when_front_app_unknown_and_forbidden_list_set():
    from mirx.live_screen import BLANK_LABEL, LiveScreenSender

    sent = []
    s = LiveScreenSender(lambda: b"", lambda j, label: sent.append(label), lambda: True,
                         front_app=lambda: "", forbidden=["1Password"])
    assert s.step() == "blank" and sent == [BLANK_LABEL]
    s2 = LiveScreenSender(lambda: b"", lambda j, label: sent.append(label), lambda: True,
                          front_app=lambda: "", forbidden=[])
    assert s2.step() != "blank"
