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
    out = parse_screen('{"app": "Settings", "controls": [{"label": "Bad", "x": Infinity, "y": 1e400}]}')
    assert out["elements"] == {"#1": "Bad at (0,0)"}


def test_wait_seconds_are_bounded_numbers():
    from mirx.commands import ParseError, parse
    assert parse("wait 2").target == "2"
    for bad in ("wait 1e9", "wait -1", "wait abc", "wait 601"):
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
    s3 = LiveScreenSender(lambda: b"", lambda j, label: sent.append(label), lambda: True,
                          front_app=lambda: "  ", forbidden=["1Password"])
    assert s3.step() == "blank"


def test_stamp_pid_requires_the_module_invocation(monkeypatch):
    from mirx import story
    monkeypatch.setattr(story, "process_command_line", lambda pid: "python -c sleep tests/test_stamp_window.py")
    assert story.is_stamp_pid(4242) is False
    monkeypatch.setattr(story, "process_command_line", lambda pid: "python -m mirx.stamp_window --text hi")
    assert story.is_stamp_pid(4242) is True


def test_blackbox_allowlist_string_is_ignored(tmp_path):
    from mirx import blackbox as B
    p = tmp_path / "typed.toml"
    p.write_text('allowed = "golden gate"\n', encoding="utf-8")
    import os
    os.environ["MIRX_TYPED_ALLOWED_FILE"] = str(p)
    try:
        allowed = B.typed_allowed()
    finally:
        os.environ.pop("MIRX_TYPED_ALLOWED_FILE", None)
    assert "g" not in allowed and "golden gate" not in allowed


def test_practice_rename_refuses_overwrite_and_infinity_is_400(tmp_path):
    from fastapi.testclient import TestClient
    from mirx.server.practice import create_app
    c = TestClient(create_app())
    r = c.post("/api/files/action", json={"action": "rename", "folder": "Inbox", "name": "report.txt", "new_name": "notes.txt"})
    assert r.status_code == 409
    r = c.post("/api/mail/action", content='{"action":"delete","id":Infinity}', headers={"content-type": "application/json"})
    assert r.status_code == 400 and "id must be a number" in r.text
    # move also refuses to overwrite
    c.post("/api/files/action", json={"action": "move", "folder": "Inbox", "to": "Archive", "name": "notes.txt"})
    c.post("/api/files/action", json={"action": "rename", "folder": "Inbox", "name": "report.txt", "new_name": "notes.txt"})
    r = c.post("/api/files/action", json={"action": "move", "folder": "Inbox", "to": "Archive", "name": "notes.txt"})
    assert r.status_code == 409


def test_change_gate_raised_threshold_is_honoured(monkeypatch):
    from mirx.agents import frames
    def grid(png, size):
        return [0.0] * (size * size) if png == b"a" else [0.0235] * (size * size)
    monkeypatch.setattr(frames, "grey_grid", grid)
    g = frames.ChangeGate(threshold=0.5, size=4)
    assert g.changed(b"a") is True
    assert g.changed(b"b") is False          # uniform +0.0235 is under 0.5: not sent
    g2 = frames.ChangeGate(size=4)            # defaults still catch a small change
    assert g2.changed(b"a") and g2.changed(b"b")


def test_locate_keeps_first_box_when_closer_look_misses():
    import io
    from PIL import Image
    from mirx.agents.screenshot import locate
    from mirx.router import DeadlineMissed

    buf = io.BytesIO()
    Image.new("RGB", (400, 800), "white").save(buf, format="PNG")
    png = buf.getvalue()

    class R:
        calls = 0

        def stream_json(self, messages, parse, **kw):
            R.calls += 1
            if R.calls == 1:
                return parse('{"box": [500, 500, 510, 510]}')
            raise DeadlineMissed("late")

    out = locate(R(), png, "Settings")
    assert out == {"box": [500, 500, 510, 510]}


def test_locate_retries_at_half_size_after_a_real_timeout():
    import io
    import time
    from PIL import Image
    from mirx.agents.screenshot import locate_with_status
    from mirx.router import DeadlineMissed

    buf = io.BytesIO()
    Image.new("RGB", (400, 800), "white").save(buf, format="PNG")
    png = buf.getvalue()

    class R:
        calls = 0
        deadlines = []

        def stream_json(self, messages, parse, **kw):
            R.calls += 1
            R.deadlines.append(kw.get("deadline_s"))
            time.sleep(0.07)
            raise DeadlineMissed("late")

    out = locate_with_status(R(), png, "Settings", deadline_s=0.2)
    assert out == {"timeout": True}
    assert R.calls == 2                       # first look, then the half-size retry
    assert R.deadlines == [0.2, 0.2]


def test_linux_dota_names_missing_xprop_and_xwd(monkeypatch):
    import shutil
    import subprocess as sp
    from mirx.agents import linux_dota as D
    t = D.DotaTarget(xid=1, pid=2, x=0, y=0, w=100, h=100)
    monkeypatch.setattr(shutil, "which", lambda name: None)
    try:
        t.focus()
    except RuntimeError as e:
        assert "x11-utils" in str(e)
    else:
        raise AssertionError("expected RuntimeError")
    def boom(*a, **k):
        raise FileNotFoundError("xwd")
    monkeypatch.setattr(D.subprocess, "run", boom)
    try:
        t.capture_png()
    except RuntimeError as e:
        assert "x11-apps" in str(e)
    else:
        raise AssertionError("expected RuntimeError")
