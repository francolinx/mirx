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
