"""The voice strip's own rules, with the strip, the model and the recogniser replaced by stand-ins:
speech that is not a request closes the microphone after three in a row; a request starts the count
again; long speech with no pause is never sent to the model."""

from __future__ import annotations

import importlib.util
import json
import threading
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


class FakeOverlay:
    def __init__(self, on_event=None, **_kw):
        self.on_event = on_event
        self.alive = False
        self.ready, self.stop, self.quit = threading.Event(), threading.Event(), threading.Event()
        self.muted = True
        self.notes: list[str] = []
        self.states: list[str] = []

    def set_muted(self, on: bool) -> None:
        self.muted = bool(on)

    hotkeys: dict = {}

    def state(self, title, sub="", kind="", detail_ms=0) -> None:
        self.states.append(title)

    def note(self, text, where=None, ms=0) -> None:
        self.notes.append(text)

    def close(self) -> None:
        pass


@pytest.fixture()
def bar(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("mirx_voice_script", ROOT / "scripts" / "mirx_voice.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    asked: list[str] = []

    def fake_interpret(router, text, picture=None, task_id=None):
        asked.append(text)
        return {"action": "task", "text": text} if text.startswith("open") else {"action": "none"}

    monkeypatch.setattr(mod, "ROOT", tmp_path)
    monkeypatch.setattr(mod, "SYSTEM", "win32")          # these are the Windows laptop's rules, on any test machine
    monkeypatch.setattr(mod, "Overlay", FakeOverlay)
    router_kw: dict = {}
    monkeypatch.setattr(mod, "Router", lambda led, **kw: router_kw.update(kw) or object())
    monkeypatch.setattr(mod, "interpret", fake_interpret)
    b = mod.VoiceBar(listen=True, hear_only=False, automute=3)
    b.real_default = b.real                              # on from the start (21 Dec); the tests below that are
    b.real = False                                       # about the sandbox decisions start with it off
    b.asked, b.mod, b.router_kw = asked, mod, router_kw
    yield b
    b.quit.set()


def _say(bar, text, seconds=2.0):
    bar.handle(text, t_end=time.time(), source="voice", seconds=seconds)
    end = time.time() + 5
    while bar.busy.is_set() and time.time() < end:
        time.sleep(0.01)


def _log(bar):
    return [json.loads(l) for l in (bar.out / "voice.jsonl").read_text(encoding="utf-8").splitlines()]


def test_three_remarks_in_a_row_close_the_microphone_and_the_strip_says_so(bar):
    assert bar.ov.muted is False
    _say(bar, "you got to have some of those moments")
    _say(bar, "between space and time")
    assert bar.ov.muted is False
    _say(bar, "next one thing")
    assert bar.ov.muted is True
    assert any("muted myself" in n and "Ctrl+Alt+M" in n for n in bar.ov.notes)
    rows = _log(bar)
    assert [r["in_a_row"] for r in rows if r["kind"] == "not_a_request"] == [1, 2, 3]
    assert any(r["kind"] == "mute" and r.get("by") == "auto" for r in rows)
    assert _wait(lambda: bar.ov.states[-1] == "Muted")             # the strip says so a moment after the work has ended


def test_unmuting_starts_the_count_again(bar):
    _say(bar, "a remark")
    _say(bar, "another remark")
    bar.on_event({"event": "mute", "on": False})          # the person clicked the microphone
    _say(bar, "a third remark")
    assert bar.ov.muted is False and bar.stray.n == 1


def test_long_speech_with_no_pause_is_not_sent_to_the_model(bar, monkeypatch):
    monkeypatch.setattr(bar.mod, "transcribe", lambda pcm: {"text": "words from a video that go on and on",
                                                            "ms": 400, "seconds": 9.0, "model": "stand-in"})
    for _ in range(3):                                    # 27 s of speech with no pause
        bar.process(b"\0\0" * 1600, time.time())
    assert bar.asked == [] and bar.pieces == [] and bar.stray.n == 1 and bar.ov.muted is False
    rows = _log(bar)
    assert [r["why"] for r in rows if r["kind"] == "not_a_request"] == ["long speech with no pause"]
    for _ in range(3):                                    # the video goes on: 54 s is past the 40 s allowance
        bar.process(b"\0\0" * 1600, time.time())
    assert bar.ov.muted is True and bar.asked == []


def test_automute_zero_keeps_the_microphone_open(tmp_path, monkeypatch, bar):
    bar.stray = bar.mod.StrayCounter(0)
    for i in range(6):
        _say(bar, f"remark number {i}")
    assert bar.ov.muted is False


def test_a_window_command_asks_no_model_and_changes_only_the_windows_state(bar, monkeypatch):
    from mirx import window_cmd
    done: list[str] = []
    monkeypatch.setattr(window_cmd, "run", lambda op: done.append(op) or {"ok": True, "op": op, "app": "Chrome",
                                                                          "said": "Minimized Chrome."})
    _say(bar, "You minimize the screen.")
    assert done == ["minimize"] and bar.asked == []              # the grammar decided: nothing went to the model
    row = [r for r in _log(bar) if r["kind"] == "result"][-1]
    assert row["ok"] is True and row["command"] == "window" and row["decided_by"] == "grammar" and row["app"] == "Chrome"
    assert "Minimized Chrome." in bar.ov.notes


def _real_bar(bar, monkeypatch, typed: bool, plan=None):
    from mirx import desktop_cmd
    ran: list[list] = []
    asked: list[int] = []
    steps = plan or [{"do": "open", "app": "Google Chrome"}, {"do": "type", "text": "hello"}]
    monkeypatch.setattr(bar.mod, "interpret_real", lambda router, text, picture=None, front_app=None, task_id=None, **kw:
                        {"action": "desktop", "steps": desktop_cmd.clean_steps(steps)})
    monkeypatch.setattr(desktop_cmd, "run_steps", lambda steps, policy, **kw: ran.append(steps) or
                        {"ok": True, "done": steps, "said": "Done: " + desktop_cmd.describe(steps) + "."})
    bar.real_ready, bar.real_word = True, True           # these tests are about the typed word (MIRX_REAL_WORD=1)
    bar.ask_real = lambda: asked.append(1) or typed
    return ran, asked


def test_with_real_desktop_off_nothing_changes_and_no_box_comes_up(bar, monkeypatch):
    ran, asked = _real_bar(bar, monkeypatch, typed=True)
    _say(bar, "that looks nice")
    assert bar.asked == ["that looks nice"] and ran == [] and asked == [] and bar.real is False


def test_the_word_has_to_be_typed_and_without_it_real_desktop_stays_off(bar, monkeypatch):
    ran, asked = _real_bar(bar, monkeypatch, typed=False)
    _say(bar, "Turn on real mode.")
    assert asked == [1] and bar.real is False and ran == [] and bar.asked == []
    row = [r for r in _log(bar) if r["kind"] == "result"][-1]
    assert row["ok"] is False and row["command"] == "real" and any("stays off" in n for n in bar.ov.notes)


def test_once_the_word_was_typed_the_steps_run_and_the_box_does_not_come_again(bar, monkeypatch):
    ran, asked = _real_bar(bar, monkeypatch, typed=True)
    _say(bar, "Turn on real mode.")
    assert asked == [1] and bar.real is True and ran == []
    _say(bar, "open chrome and type hello")
    assert asked == [1] and len(ran) == 1 and bar.asked == []     # the real-desktop decision, not the old one
    row = [r for r in _log(bar) if r["kind"] == "result"][-1]
    assert row["ok"] is True and row["did"].startswith("open Google Chrome") and row["decided_by"] == "auto"
    _say(bar, "New tab.")
    assert ran[-1] == [{"do": "keys", "keys": "ctrl+t"}]          # one plain command: the grammar, no model
    assert [r for r in _log(bar) if r["kind"] == "result"][-1]["decided_by"] == "grammar"
    _say(bar, "turn off real mode")
    assert bar.real is False
    _say(bar, "that looks nice")
    assert bar.asked == ["that looks nice"] and len(ran) == 2     # off again: the old decision, nothing runs


def test_a_plan_that_arrives_with_real_desktop_off_still_meets_the_box(bar, monkeypatch):
    ran, asked = _real_bar(bar, monkeypatch, typed=False)
    monkeypatch.setattr(bar, "decide", lambda text, tid: {"action": "desktop", "by": "auto",
                                                          "steps": [{"do": "keys", "keys": "ctrl+t"}]})
    _say(bar, "new tab")
    assert asked == [1] and ran == [] and bar.real is False


def test_every_request_is_in_the_sessions_report_and_closing_finishes_it(bar, monkeypatch):
    from mirx import session_report, window_cmd
    monkeypatch.setenv("MIRX_STATE", str(bar.out / "state"))
    monkeypatch.delenv("MIRX_REPORT_SEND", raising=False)
    monkeypatch.setattr(window_cmd, "run", lambda op, **kw: {"ok": False, "op": op, "app": "", "why": "no window is open",
                                                             "said": "There is no window to minimize."})
    bar.work("Minimize the screen.", time.time(), 400, source="voice")
    rep = json.loads((bar.out / "report.json").read_text(encoding="utf-8"))          # there after the first request
    assert rep["counts"]["requests"] == 1 and rep["requests"][0]["outcome"] == "stuck"
    assert rep["requests"][0]["why"] == "no window is open"
    sent = []
    monkeypatch.setattr(session_report, "send", lambda rep, **kw: sent.append(rep) or {"sent": False, "why": "sending is off (MIRX_REPORT_SEND)"})
    bar.close()
    assert len(sent) == 1 and (bar.out / "report.md").is_file()
    assert any(n.startswith("Session: 0 of 1 done, 1 not done") for n in bar.ov.notes)
    assert [r for r in _log(bar) if r.get("kind") == "report"][0]["sent"] is False


# ----- a goal that needs the screen: worked on step by step, with the person's yes before paying -----

def _go_bar(bar, monkeypatch, steps, shop=None):
    """Real desktop on, a stand-in shop for the screen, a scripted model for the steps."""
    import sys
    sys.path.insert(0, str(ROOT / "tests"))
    import test_go_task as T
    from mirx import go_task
    from mirx.agents import guards

    class Watch:
        def __init__(self): self.t = False
        def start(self): return self
        def touched(self): return self.t
        def clear(self): self.t = False
        def brake(self): self.t = True
        def stop(self): pass

    FakeOverlay.chips = lambda self, items: setattr(self, "chip_list", list(items))
    monkeypatch.setattr(guards, "TakeoverWatch", Watch)
    monkeypatch.setattr(go_task, "model_caller", lambda router, task_id=None, deadline_s=12.0: T.script(*steps))
    monkeypatch.setattr(go_task, "_settle", lambda step, body, before, clock, sleep, stop, **kw: (body.look(), True))
    monkeypatch.setattr(bar, "decide", lambda text, tid: {"action": "go", "text": text, "by": "auto"})
    bar.real_ready, bar.real = True, True
    bar.sight = shop or T.Shop()
    bar.ledger_rows = []
    monkeypatch.setattr(bar.led, "record", lambda **kw: bar.ledger_rows.append(kw))
    return bar.sight, T


def _wait(cond, seconds=5.0):
    end = time.time() + seconds
    while not cond() and time.time() < end:
        time.sleep(0.01)
    return cond()


def _asked(bar, text, kind=None):
    """A question is up. The strip sets `pending` first (so no answer is lost), then shows the state, the
    buttons and the note, in that order: wait for the note, the last of them, before looking at any of them."""
    return _wait(lambda: bar.pending is not None and (kind is None or bar.pending["kind"] == kind)
                 and any(text in n for n in list(bar.ov.notes)))


def test_a_goal_runs_step_by_step_and_asks_before_the_order_is_placed(bar, monkeypatch):
    import sys
    sys.path.insert(0, str(ROOT / "tests"))
    import test_go_task as T
    shop, _ = _go_bar(bar, monkeypatch, T.BUY)
    bar.handle("buy a twelve pack of paper towels on shop.example", t_end=time.time(), source="voice")
    assert _asked(bar, "Order total $21.38")                         # it went all the way to the order button and stopped
    assert shop.at == "checkout" and "click Place your order" not in shop.log
    assert [c["id"] for c in bar.ov.chip_list] == ["yes", "no"] and "Waiting for you" in bar.ov.states
    assert any("Order total $21.38" in n and "place the order" in n for n in bar.ov.notes)
    bar.handle("yes", t_end=time.time(), source="voice")            # a bare yes does not spend money
    assert _wait(lambda: not bar.busy.is_set())
    assert shop.at == "checkout" and "click Place your order" not in shop.log
    row = [r for r in _log(bar) if r["kind"] == "result"][-1]
    assert row["ok"] is False and row["state"] == "declined" and row["command"] == "go"
    assert "Paper towels" not in json.dumps(row) and row["did"] == "goto, type, click x4"   # no page text in the log
    asked = [r for r in _log(bar) if r["kind"] == "asked"][-1]
    assert {k: asked[k] for k in ("kind", "what", "yes", "by")} == {"kind": "asked", "what": "pay", "yes": False, "by": "voice"}
    assert asked["question"].startswith('Click "Place your order"') and asked["heard"] == "yes"   # the whole exchange,
    from mirx import session_report                                                               # in the local log only
    got = session_report.classify(row)
    assert got["outcome"] == "stopped" and got["code"] == "not_confirmed" and "Place your order" not in got["why"]


def test_the_order_is_placed_when_the_person_says_so_or_clicks_the_button(bar, monkeypatch):
    import sys
    sys.path.insert(0, str(ROOT / "tests"))
    import test_go_task as T
    shop, _ = _go_bar(bar, monkeypatch, T.BUY)
    bar.handle("buy paper towels", t_end=time.time(), source="voice")
    assert _wait(lambda: bar.pending is not None)
    bar.handle("yes, place the order", t_end=time.time(), source="voice")
    assert _wait(lambda: not bar.busy.is_set())
    assert shop.at == "thanks" and shop.log[-1] == "click Place your order"
    row = [r for r in _log(bar) if r["kind"] == "result"][-1]
    assert row["ok"] is True and row["state"] == "done" and any(n.startswith("Ordered the 12 rolls") for n in bar.ov.notes)
    assert (bar.out / "go-1.json").is_file() and bar.ov.chip_list == []

    shop2, _ = _go_bar(bar, monkeypatch, T.BUY, shop=T.Shop())      # the same again, answered with the button
    bar.handle("buy paper towels", t_end=time.time(), source="voice")
    assert _wait(lambda: bar.pending is not None)
    bar.on_event({"event": "chip", "id": "yes"})
    assert _wait(lambda: not bar.busy.is_set()) and shop2.at == "thanks"
    shop3, _ = _go_bar(bar, monkeypatch, T.BUY, shop=T.Shop())
    bar.handle("buy paper towels", t_end=time.time(), source="voice")
    assert _wait(lambda: bar.pending is not None)
    bar.on_event({"event": "chip", "id": "no"})
    assert _wait(lambda: not bar.busy.is_set()) and shop3.at == "checkout"


def test_words_said_while_it_works_go_into_the_goal_and_a_question_takes_the_next_words(bar, monkeypatch):
    import sys
    sys.path.insert(0, str(ROOT / "tests"))
    import test_go_task as T
    steps = [{"do": "goto", "url": "shop.example"}, {"do": "ask", "question": "Sign in yourself, then say continue."},
             {"do": "wait", "seconds": 0.2}, {"do": "done", "say": "Signed in and ready."}]
    shop, _ = _go_bar(bar, monkeypatch, steps)
    bar.handle("check out on shop.example", t_end=time.time(), source="voice")
    assert _asked(bar, "Sign in yourself", kind="words")
    bar.takeover.t = True                                            # the person types their own password meanwhile
    bar.handle("continue", t_end=time.time(), source="voice")
    assert _wait(lambda: not bar.busy.is_set())
    row = [r for r in _log(bar) if r["kind"] == "result"][-1]
    assert row["ok"] is True and bar.waiting is None                 # the answer did not start a task of its own


def test_a_hand_on_the_mouse_or_the_word_stop_ends_a_goal(bar, monkeypatch):
    import sys
    sys.path.insert(0, str(ROOT / "tests"))
    import test_go_task as T
    steps = [{"do": "goto", "url": "shop.example"}, {"do": "ask", "question": "One pack or two?"}, {"do": "done", "say": "x"}]
    shop, _ = _go_bar(bar, monkeypatch, steps)
    bar.handle("buy towels", t_end=time.time(), source="voice")
    assert _wait(lambda: bar.pending is not None)
    bar.handle("stop", t_end=time.time(), source="voice")
    assert _wait(lambda: not bar.busy.is_set())
    row = [r for r in _log(bar) if r["kind"] == "result"][-1]
    assert row["ok"] is False and row["state"] in ("no answer", "stopped")


def test_without_the_typed_word_a_goal_does_not_start(bar, monkeypatch):
    ran, asked = _real_bar(bar, monkeypatch, typed=False)
    monkeypatch.setattr(bar, "decide", lambda text, tid: {"action": "go", "text": text, "by": "auto"})
    bar.sight = object()                                             # would fail loudly if it were used
    _say(bar, "order paper towels on amazon")
    assert asked == [1] and bar.real is False
    row = [r for r in _log(bar) if r["kind"] == "result"][-1]
    assert row["ok"] is False and row["state"] == "refused: real desktop is off"


def test_on_a_mac_or_on_linux_the_same_words_become_a_goal_for_the_eyes_and_hands(bar):
    here = bar.mod.VoiceBar.here
    steps = {"action": "desktop", "steps": [{"do": "open", "app": "Safari"}], "by": "auto"}
    assert here(steps, "open safari", "win32") is steps
    assert here(steps, "open safari", "darwin") == {"action": "go", "text": "open safari", "by": "auto"}
    assert here({"action": "task", "text": "x", "by": "auto"}, "save a note", "linux")["action"] == "go"
    assert here({"action": "window", "what": "minimize", "by": "grammar"}, "minimize this", "darwin")["action"] == "go"
    assert here({"action": "draw", "what": "a cat", "by": "auto"}, "draw a cat", "darwin")["action"] == "cannot"
    go = {"action": "go", "text": "order towels", "by": "auto"}
    assert here(go, "order towels", "darwin") is go and here({"action": "none"}, "hm", "linux") == {"action": "none"}


def test_a_missing_key_is_said_in_plain_words_and_filed_as_set_up():
    """Franco on the laptop, 21 Dec: six requests in a row ended "Could not do that (RuntimeError)"."""
    import importlib.util
    from mirx import session_report
    spec = importlib.util.spec_from_file_location("mv_plain", ROOT / "scripts" / "mirx_voice.py")
    mv = importlib.util.module_from_spec(spec); spec.loader.exec_module(mv)
    said = mv.plain_error(RuntimeError("FIREWORKS_API_KEY is not set. Put it in .env (never commit it)."))
    assert "No Fireworks key" in said and ".env" in said and "RuntimeError" not in said
    assert "RuntimeError" not in mv.plain_error(type("APIConnectionError", (Exception,), {})("x"))
    got = session_report.classify({"command": "task", "ok": False,
                                   "error": "RuntimeError: FIREWORKS_API_KEY is not set. Put it in .env"})
    assert (got["stage"], got["code"]) == ("setup", "no_key")


def test_real_desktop_is_on_from_the_start_and_turning_it_on_again_needs_no_typed_word(bar, monkeypatch):
    """Franco, 21 Dec: "I don't need the real mode ... every time I use it, it is the real mode." """
    assert bar.real_default is True
    ran, asked = _real_bar(bar, monkeypatch, typed=False)
    bar.real_word, bar.real = False, True
    _say(bar, "turn off real mode")
    assert bar.real is False and bar.real_said_off is True
    bar.decide = lambda text, tid: {"action": "desktop", "by": "auto", "steps": [{"do": "keys", "keys": "ctrl+t"}]}
    _say(bar, "new tab")
    assert ran == [] and asked == []                          # said off: it stays off, and no box comes up
    del bar.decide                                            # the bar's own decision again
    _say(bar, "Turn on real mode.")
    assert bar.real is True and asked == []                   # on again by voice alone
    _say(bar, "open chrome and type hello")
    assert len(ran) == 1


def test_an_order_in_plain_words_goes_straight_to_the_goal_loop():
    import importlib.util
    spec = importlib.util.spec_from_file_location("mv_goal", ROOT / "scripts" / "mirx_voice.py")
    mv = importlib.util.module_from_spec(spec); spec.loader.exec_module(mv)
    for text in ("Go back to Amazon and search for a screen protector for an iPhone 18 Pro, add to cart and check out.",
                 "Okay, can you go to amazon dot com?", "Order me a pack of AA batteries on Amazon.",
                 "Um, find a USB C cable on eBay and add it to the cart",
                 "Hey can you go to a Facebook marketplace and then find me a boat, a nice boat."):
        assert mv.is_goal(text), text
    for text in ("Yeah, this is very frustrating. I asked it to go to Chrome and then go to Amazon.com",
                 "I was on Amazon yesterday", "Okay, cool. Now let's go ahead and cancel that order we just made.",
                 "Search for fireworks", "open chrome", ""):
        assert not mv.is_goal(text), text


def test_everything_the_pill_shows_and_every_model_step_is_logged_in_the_session(bar, monkeypatch):
    """Franco, 21 Dec 12:46: "anytime there is a session, I need everything, all the input and the output ... logged"."""
    import sys
    sys.path.insert(0, str(ROOT / "tests"))
    import test_go_task as T
    shop, _ = _go_bar(bar, monkeypatch, T.BUY)
    bar.handle("buy a twelve pack of paper towels on shop.example", t_end=time.time(), source="voice")
    assert _wait(lambda: bar.pending is not None)
    bar.handle("what are you waiting on?", t_end=time.time(), source="voice")     # not a no: the question again
    assert _asked(bar, "I'm waiting for your yes to one thing")      # the log row comes just before the note
    assert any(r.get("kind") == "asked_again" for r in _log(bar))
    bar.handle("no", t_end=time.time(), source="voice")
    assert _wait(lambda: not bar.busy.is_set())
    rows = _log(bar)
    assert any(r["kind"] == "pill" and r["what"] == "note" for r in rows)
    assert any(r["kind"] == "pill" and r["what"] == "state" and r["title"] == "Working" for r in rows)
    trace = [json.loads(l) for l in (bar.out / "go-1-trace.jsonl").read_text(encoding="utf-8").splitlines()]
    assert len(trace) >= 6 and "<<<SCREEN" in trace[0]["shown"] and '"do"' in trace[0]["answer"]


def test_a_goal_says_where_it_is_after_a_minute_and_answers_what_are_you_doing():
    import importlib.util
    spec = importlib.util.spec_from_file_location("mv_puzzled", ROOT / "scripts" / "mirx_voice.py")
    mv = importlib.util.module_from_spec(spec); spec.loader.exec_module(mv)
    for text in ("What are you waiting on?", "what are you doing", "Hello?", "why is it taking so long", "are you stuck"):
        assert mv.PUZZLED.search(text), text
    for text in ("add the blue one", "place the order", "no"):
        assert not mv.PUZZLED.search(text), text
    import sys
    sys.path.insert(0, str(ROOT / "tests"))
    import test_go_task as T
    from mirx import go_task as G
    said, t = [], {"t": 0.0}
    def clk():
        t["t"] += 7.0                                        # every reading of the clock is 7 s of work
        return t["t"]
    model = T.script(*([{"do": "scroll", "dir": "down", "amount": 1}] * 12), {"do": "done", "say": "ok"})
    res = G.run("x", T.Shop(), model, clock=clk, sleep=lambda s: None, on_slow=said.append, max_seconds=999)
    assert said and said[0].startswith("This is taking a while") and "tell me what to change" in said[0]
    assert res["check_ins"] == len(said) <= 3 and any(x["code"] == "over_a_minute" for x in res["trouble"])


def test_the_model_is_warmed_with_the_goal_rules_at_start(bar, monkeypatch):
    """21 Dec: the first step of every goal took 2.5 to 5 s (no open connection, nothing cached), the rest about 1 s."""
    from mirx import go_task
    seen = []
    monkeypatch.setenv("FIREWORKS_API_KEY", "test-key-not-real")
    bar.warm_model(caller=lambda router, task_id=None, deadline_s=12.0: (lambda messages: seen.append(messages) or '{"do":"wait","seconds":0.1}'))
    assert seen and seen[0][0]["content"] == go_task.SYSTEM
    row = [r for r in _log(bar) if r["kind"] == "warm_up"][-1]
    assert "error" not in row
    monkeypatch.setenv("MIRX_WARM_UP", "0")
    bar.warm_model(caller=lambda *a, **k: (lambda m: seen.append(m)))
    assert len(seen) == 1


def test_the_strip_does_not_wait_for_a_keep_alive_in_front_of_a_call(bar):
    assert bar.router_kw == {"warm_before_call": False}


def test_speech_starting_warms_the_connection_in_the_background(bar):
    class Warm:
        n = 0

        def warm_soon(self):
            self.n += 1
            return True

    bar.router = Warm()
    bar.ov.set_muted(False)
    bar.on_hearing(True)
    assert bar.router.n == 1
    bar.on_hearing(False)
    assert bar.router.n == 1                    # only when speech starts
    bar.ov.set_muted(True)
    bar.on_hearing(True)
    assert bar.router.n == 1                    # a closed microphone sends nothing, so there is nothing to warm for

    class Broken:
        def warm_soon(self):
            raise RuntimeError("no network")

    bar.router = Broken()
    bar.ov.set_muted(False)
    bar.on_hearing(True)                        # hearing goes on whatever the keep-alive does
    assert bar.hearing is True


# ----- a long job, "continue", what was asked before, and what to remember -----

def test_a_long_job_says_which_part_it_is_on_and_continue_goes_on_after_a_stop(bar, monkeypatch):
    import sys
    sys.path.insert(0, str(ROOT / "tests"))
    import test_go_task as T
    shop, _ = _go_bar(bar, monkeypatch, [{"do": "plan", "parts": ["Look at the shop", "Tell the price"]}, {"do": "done", "say": "looked", "note": "towels are $19.99"},
                                         {"do": "ask", "question": "Which one?"}])
    bar.handle("look at the shop and tell me the price", t_end=time.time(), source="voice")
    assert _asked(bar, "Which one?") and any(n.startswith("Part 1 of 2: Look at the shop") for n in bar.ov.notes)
    bar.handle("stop", t_end=time.time(), source="voice")
    assert _wait(lambda: not bar.busy.is_set())
    row = [r for r in _log(bar) if r["kind"] == "result"][-1]
    assert row["ok"] is False and bar.work_file.is_file()                                       # the job is kept, the first part done
    from mirx import go_task
    seen = []

    def model(messages):
        seen.append(messages[-1]["content"])
        return json.dumps({"do": "done", "say": "They are $19.99."})
    monkeypatch.setattr(go_task, "model_caller", lambda router, task_id=None, deadline_s=12.0: model)
    bar.decide = type(bar).decide.__get__(bar)                                                  # the bar's own decision again
    bar.handle("Mirx, continue", t_end=time.time(), source="voice")
    assert _wait(lambda: not bar.busy.is_set()) and _wait(lambda: len([r for r in _log(bar) if r["kind"] == "result"]) == 2)
    row = [r for r in _log(bar) if r["kind"] == "result"][-1]
    assert row["ok"] is True and row["command"] == "go" and "part 1 [done] Look at the shop" in seen[0] and "towels are $19.99" in seen[0]
    assert not bar.work_file.exists()
    bar.handle("continue", t_end=time.time(), source="voice")
    assert _wait(lambda: any("nothing left open" in n for n in bar.ov.notes))


def test_the_next_request_knows_what_was_asked_before(bar, monkeypatch):
    import sys
    sys.path.insert(0, str(ROOT / "tests"))
    import test_go_task as T
    from mirx import go_task
    _go_bar(bar, monkeypatch, [])
    seen = []

    def model(messages):
        seen.append(messages[-1]["content"])
        return json.dumps({"do": "done", "say": "It is $19.99."})
    monkeypatch.setattr(go_task, "model_caller", lambda router, task_id=None, deadline_s=12.0: model)
    bar.handle("what do the paper towels cost", t_end=time.time(), source="voice")
    assert _wait(lambda: not bar.busy.is_set() and len(bar.talk.said) == 1)
    bar.handle("and the napkins", t_end=time.time(), source="voice")
    assert _wait(lambda: not bar.busy.is_set() and len(bar.talk.said) == 2)
    assert '"what do the paper towels cost" -> done: It is $19.99.' in seen[1] and "Asked just before" not in seen[0]


def test_remember_and_forget_need_no_model_and_stay_on_this_computer(bar, tmp_path):
    bar.handle("Remember that the stock sheet is the one called Weekly", t_end=time.time(), source="voice")
    assert bar.asked == [] and any("I'll remember: The stock sheet is the one called Weekly" in n for n in bar.ov.notes)
    assert "- The stock sheet is the one called Weekly" in (tmp_path / "runs" / "know" / "you.md").read_text(encoding="utf-8")
    bar.handle("remember my password is hunter2", t_end=time.time(), source="voice")
    assert any("I don't keep that" in n for n in bar.ov.notes) and "hunter2" not in (tmp_path / "runs" / "know" / "you.md").read_text(encoding="utf-8")
    bar.handle("forget what I told you about the stock sheet", t_end=time.time(), source="voice")
    assert any(n.startswith("Forgotten: The stock sheet") for n in bar.ov.notes) and bar.know.told == []


def test_his_own_words_are_the_request_and_the_reading_stands_beside_them():
    from mirx.voice_intent import whole_request
    assert whole_request("go on Amazon and find towels", "go on Amazon and find towels.") == "go on Amazon and find towels"
    assert whole_request("now the same for Dana", "message Dana that the boxes came") == "now the same for Dana\n(read as: message Dana that the boxes came)"
    assert whole_request("please go on amazon and find towels", "go on Amazon and find towels") == "please go on amazon and find towels"


def test_a_question_that_needs_no_looking_up_is_answered_at_once(bar, monkeypatch):
    """21 Dec: "what's 18 percent of 240" opened the calculator, typed the sum and never said the answer."""
    from mirx import voice_intent

    class Router:
        def __init__(self, text): self.text, self.shown = text, ""
        def call(self, kind, messages, **kw):
            self.shown = messages[-1]["content"]
            return type("R", (), {"text": self.text})()
    r = Router('{"action":"answer","say":"43.2"}')
    assert voice_intent.interpret_real(r, "what's 18 percent of 240", before=['"x" -> done: y']) == {"action": "answer", "say": "43.2"}
    assert "It is " in r.shown and 'Asked just before: "x" -> done: y' in r.shown
    monkeypatch.setattr(bar, "decide", lambda text, tid: {"action": "answer", "say": "18 percent of 240 is 43.2.", "by": "auto"})
    _say(bar, "what's 18 percent of 240")
    assert "18 percent of 240 is 43.2." in bar.ov.notes and bar.talk.before()[-1].endswith("done: 18 percent of 240 is 43.2.")
    row = [r for r in _log(bar) if r["kind"] == "result"][-1]
    assert row["ok"] is True and row["command"] == "answer"
    from mirx import session_report
    assert session_report.classify(row)["outcome"] == "done"
