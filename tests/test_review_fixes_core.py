"""Regression tests for the clear bugs found in the top-level src/mirx review. Offline only."""

from __future__ import annotations

import urllib.error
from io import BytesIO

from PIL import Image

from mirx import ledger as ledger_mod
from mirx.agent_runner import Runner
from mirx.commands import parse
from mirx.draw import DrawParser
from mirx.executor import run_task
from mirx.live_screen import LiveScreenSender
from mirx.paint_art import PASSES, CorrectivePlanner, PassPlanner
from mirx.policy import Policy
from mirx.replay import SkillStore
from mirx.router import cache_prompt_enabled, fa_level


# ---------- 1. executor: replay index must advance on `wait until` lines ----------

class _Desk:
    def observe(self):
        return {"app": "Notes", "elements": {"#1": "Button: Alpha", "#2": "Textbox: Beta"}}

    def act(self, cmd):
        self.log.append(cmd.raw)


def test_replay_with_wait_until_keeps_the_saved_skill(tmp_path):
    desk = _Desk()
    desk.log = []
    store = SkillStore(tmp_path / "skills.json")
    lines = ["wait until settled", "click #1", 'type #2 "hi"', "done"]
    steps = [{"line": "wait until settled", "ref": None, "label": ""},
             {"line": "click #1", "ref": "#1", "label": "Button: Alpha"},
             {"line": 'type #2 "hi"', "ref": "#2", "label": "Textbox: Beta"}]
    store.save("write a note", lines, "Notes", expect={}, steps=steps)
    calls = []

    def planner(intent, obs):
        calls.append(intent)
        yield 'done "planner fallback"'

    out = run_task("write a note", desk, planner, Policy(), ledger_mod.Ledger(tmp_path / "l.jsonl"), store,
                   dry_run=False)
    assert out["source"] == "replay" and out["success"], out
    assert calls == []
    assert desk.log == ["click #1", 'type #2 "hi"']


# ---------- 2. policy: forbidden app blocks before the click-label confirm ----------

def test_click_with_send_label_inside_forbidden_app_is_blocked():
    p = Policy(forbidden_apps=["banking"])
    v = p.check(parse("click #3"), focused_app="banking", element_label="Button: Send")
    assert v.decision == "block" and "forbidden app" in v.rule
    # outside a forbidden app the same click still asks for approval
    assert p.check(parse("click #3"), focused_app="notes", element_label="Button: Send").decision == "confirm"


# ---------- 3. router: MIRX_FA=6 stays 6 (cache-friendly prompt off) ----------

def test_fa_level_six_is_not_clamped_to_five(monkeypatch):
    monkeypatch.setenv("MIRX_FA", "6")
    assert fa_level() == 6
    assert cache_prompt_enabled() is False
    monkeypatch.setenv("MIRX_FA", "5")
    assert fa_level() == 5 and cache_prompt_enabled() is True


# ---------- 4. live screen: re-watching an unchanged screen sends a frame again ----------

def _png(color, size=(1440, 900)):
    buf = BytesIO()
    Image.new("RGB", size, color).save(buf, format="PNG")
    return buf.getvalue()


def test_live_screen_resends_after_a_watch_pause_on_an_unchanged_screen():
    sent = []
    watch = {"on": True}
    frame = _png((255, 255, 255))
    s = LiveScreenSender(lambda: frame, lambda j, label: sent.append(label), lambda: watch["on"],
                         front_app=lambda: "chrome.exe", forbidden=[])
    assert s.step() == "sent" and len(sent) == 1
    assert s.step() == "same" and len(sent) == 1
    watch["on"] = False
    assert s.step() == "idle" and len(sent) == 1
    watch["on"] = True
    assert s.step() == "sent" and len(sent) == 2       # same picture, but a new viewer gets a frame


# ---------- 5. paint_art: braces in look feedback must not crash the corrective pass ----------

def test_corrective_pass_tolerates_braces_in_feedback():
    cp = CorrectivePlanner(None, "a cat", "the ears look like {wrong} triangles", [], DrawParser(["Black"]),
                           ["Black"], (1000, 600), None)
    msgs = cp._messages()
    assert "the ears look like {wrong} triangles" in msgs[0]["content"]


def test_words_pass_still_substitutes_the_words():
    planner = PassPlanner(None, "a sign", "words", PASSES[4][1], [], DrawParser(["Black"]), ["Black"],
                          (1000, 600), None)
    planner.request_words = "OPEN"
    assert "OPEN" in planner._messages()[0]["content"]


# ---------- 6. agent_runner: transient HTTP errors do not kill the loop ----------

class _FlakyClient:
    def __init__(self, stop_file=None, fail_next=True):
        self.stop_file, self.fail_next, self.heartbeats = stop_file, fail_next, 0

    def register(self, name, kind, info=None, machine_id=None, system=None, commit=None):
        return {"machine_id": "m1", "policy": "[policy]\n"}

    def next_message(self, mid, wait=0.0):
        if self.fail_next:
            self.fail_next = False                   # one transient failure, then the poll works again
            raise urllib.error.URLError("dispatcher restarting")
        return {}

    def heartbeat(self, mid, status="idle"):
        self.heartbeats += 1
        if self.stop_file is not None:
            self.stop_file.write_text("stop")
        raise urllib.error.URLError("dispatcher restarting")


def test_runner_loop_survives_transient_http_errors(tmp_path):
    from mirx.agents.mock import MockDesktop
    stop = tmp_path / "stop"
    client = _FlakyClient(stop_file=stop)
    runner = Runner(client, "mock", "laptop", dry_run=True, agent_factory=MockDesktop, stop_file=str(stop))
    runner.loop(once=False, poll=0.01, idle_timeout=1.0)      # raises before the fix
    assert client.heartbeats >= 1 and stop.exists()
