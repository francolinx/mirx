"""The Mirx bar on a Mac: the set starts only with iPhone Mirroring in front, and the bar says what it waits for."""
from mirx import mac_bar as B


class Proc:
    def __init__(self): self.code, self.stopped = None, False
    def poll(self): return self.code
    def stop(self): self.stopped = True; self.code = -15


class Mac:
    """A stand-in for the Mac: which app is in front, which ways macOS honours, what the player printed."""
    def __init__(self, front="com.apple.Terminal", honoured=()):
        self.now, self.front_app, self.honoured = 1000.0, front, set(honoured)
        self.brought, self.procs, self.log, self.events = [], [], "", []
    def bar(self, **kw):
        return B.Bar(front=lambda: self.front_app, bring=self.bring, start=self.start, read_log=lambda: self.log,
                     on_event=self.events.append, clock=lambda: self.now, **kw)
    def bring(self, way):
        self.brought.append(way)
        if way in self.honoured: self.front_app = B.PHONE
    def start(self):
        self.procs.append(Proc()); return self.procs[-1]
    def run(self, bar, seconds, step=0.25):
        end = self.now + seconds
        while self.now < end:
            self.now += step; bar.tick()


def test_the_macos_answer_is_read_in_both_of_its_shapes():
    assert B.parse_bundle('"CFBundleIdentifier"="com.apple.Terminal"\n') == "com.apple.Terminal"
    seen_on_francos_mac = '[ NULL ]  ASN:0x0-0xeb0eb: (in front)\n"CFBundleIdentifier"="com.apple.ScreenContinuity"\n[ NULL ]\n[ NULL ]\n!!none\n'
    assert B.parse_bundle(seen_on_francos_mac) == B.PHONE
    assert B.parse_bundle("[ NULL ]\ncom.apple.Terminal\n[ NULL ]\n!!none") == "com.apple.Terminal"
    assert B.parse_bundle("") == "" and B.parse_bundle("[ NULL ]") == ""


def test_with_the_phone_in_front_the_set_starts_at_once_and_nothing_is_brought_forward():
    mac = Mac(front=B.PHONE); bar = mac.bar()
    bar.press_play()
    assert bar.state == B.RUNNING and len(mac.procs) == 1 and mac.brought == []
    assert bar.status == "Playing a set of 3. Take the mouse and it waits." and bar.play_label() == "Stop"
    mac.log = "run 1: 478\nset of 3: 478, 1770, 1681; median 1681\n"; mac.procs[0].code = 0
    mac.run(bar, 0.5)
    assert bar.state == B.IDLE and bar.status == "The set is over. set of 3: 478, 1770, 1681; median 1681" and bar.mood == "ok"
    assert mac.events[0]["outcome"] == "done" and mac.events[0]["front_by"] == "it was in front" and mac.events[0]["why"] is None


def test_the_ways_are_tried_one_after_the_other_and_the_one_that_worked_is_named():
    mac = Mac(honoured={"accessibility"}); bar = mac.bar()
    bar.press_play()
    assert bar.state == B.FRONTING and mac.brought == ["open"] and mac.procs == []
    mac.run(bar, 3.0)
    assert mac.brought == ["open", "handoff", "accessibility"] and bar.state == B.RUNNING and len(mac.procs) == 1
    mac.procs[0].code = 0; mac.run(bar, 0.5)
    assert mac.events[0]["front_by"] == "accessibility" and mac.events[0]["tried"] == ["open", "handoff", "accessibility"]


def test_the_way_macos_27_honours_is_tried_first_and_the_set_starts_within_a_second():
    mac = Mac(honoured={"open"}); bar = mac.bar()
    bar.press_play(); mac.run(bar, 0.5)
    assert mac.brought == ["open"] and bar.state == B.RUNNING
    mac.procs[0].code = 0; mac.run(bar, 0.5)
    assert mac.events[0]["front_by"] == "open"


def test_when_macos_honours_none_of_them_the_bar_asks_for_one_click_and_starts_on_it():
    mac = Mac(); bar = mac.bar()
    bar.press_play(); mac.run(bar, 4.0)
    assert mac.brought == list(B.WAYS) and bar.state == B.FRONTING and mac.procs == []
    assert bar.status == "Click iPhone Mirroring in the Dock. The set starts when it is in front." and bar.mood == "ask"
    mac.run(bar, 6.0)                                        # he reads it
    mac.front_app = B.PHONE                                  # he clicks the Dock icon
    mac.run(bar, 0.5)
    assert bar.state == B.RUNNING and len(mac.procs) == 1
    mac.procs[0].code = 0; mac.run(bar, 0.5)
    assert mac.events[0]["front_by"] == "your click"


def test_nothing_is_started_when_the_phone_never_comes_forward():
    mac = Mac(); bar = mac.bar()
    bar.press_play(); mac.run(bar, B.ASK_S + 2)
    assert bar.state == B.IDLE and mac.procs == [] and bar.mood == "bad"
    assert bar.status == "iPhone Mirroring was not in front. Nothing was started."
    assert mac.events == [{"button": "subway", "outcome": "not started", "why": "iPhone Mirroring was not in front, so nothing was started",
                           "result": None, "code": None, "seconds": mac.events[0]["seconds"], "front_by": None, "tried": list(B.WAYS),
                           "set": None}]


def test_the_players_own_reason_is_what_the_bar_says():
    mac = Mac(front=B.PHONE); bar = mac.bar()
    bar.press_play()
    mac.log = "FAIL: iPhone Mirroring is not the front app\n"; mac.procs[0].code = 1
    mac.run(bar, 0.5)
    assert bar.status == "It did not run: FAIL: iPhone Mirroring is not the front app" and bar.mood == "bad"
    assert mac.events[0]["outcome"] == "failed" and B.reason_code(mac.events[0]["why"]) == "not_front"


def test_stop_ends_the_set_and_a_second_click_on_play_does_not_start_a_second_player():
    mac = Mac(front=B.PHONE); bar = mac.bar()
    bar.press_play(); bar.press_play()
    assert len(mac.procs) == 1
    bar.press_stop(); assert mac.procs[0].stopped
    mac.run(bar, 0.5)
    assert bar.state == B.IDLE and bar.status == "Stopped." and mac.events[0]["outcome"] == "stopped"
    mac2 = Mac(); bar2 = mac2.bar(); bar2.press_play(); bar2.press_stop()          # stopped while it waited for the phone
    assert bar2.state == B.IDLE and mac2.procs == [] and mac2.events[0]["outcome"] == "stopped"


def test_a_player_that_cannot_start_is_a_reason_not_a_crash():
    mac = Mac(front=B.PHONE)
    def boom(): raise FileNotFoundError("no .venv/bin/python")
    bar = B.Bar(front=lambda: B.PHONE, bring=mac.bring, start=boom, read_log=lambda: "", on_event=mac.events.append)
    bar.press_play()
    assert bar.state == B.IDLE and "the player did not start: FileNotFoundError" in bar.status


def test_a_reason_gets_a_code_for_reports_without_free_text():
    assert B.reason_code("FAIL: no iPhone Mirroring window found") == "no_phone_window"
    assert B.reason_code("RuntimeError: boom") == "RuntimeError" and B.reason_code("") == ""
    assert B.why_it_ended("", 3) == ("failed", "it stopped with code 3")


def test_in_a_loop_set_follows_set_until_stop_and_every_set_is_written_down():
    mac = Mac(front=B.PHONE); bar = mac.bar(loop=True)
    bar.press_play()
    assert bar.status == "Playing, set 1. It keeps going until you click Stop."
    for k, line in enumerate(("set of 3: 478, 1770, 1681; median 1681", "set of 3: 116, 614, 895; median 614"), start=1):
        mac.run(bar, 30.0)                                   # a set takes its time
        mac.log = line + "\n"; mac.procs[-1].code = 0
        mac.run(bar, 0.5)
        assert bar.state == B.RUNNING and len(mac.procs) == k + 1            # the next set is already running
        assert bar.status == f"Playing, set {k + 1}. It keeps going until you click Stop. Last set: {line}"
    assert [e["outcome"] for e in mac.events] == ["done", "done"] and [e["set"] for e in mac.events] == [1, 2]
    bar.press_stop(); mac.run(bar, 0.5)
    assert bar.state == B.IDLE and mac.procs[-1].stopped and len(mac.procs) == 3
    assert bar.status == "Stopped. 2 sets played. Last set: set of 3: 116, 614, 895; median 614"
    assert mac.events[-1]["outcome"] == "stopped"


def test_a_loop_ends_on_a_set_that_fails_and_does_not_spin_on_a_player_that_ends_at_once():
    mac = Mac(front=B.PHONE); bar = mac.bar(loop=True)
    bar.press_play(); mac.run(bar, 20.0)
    mac.log = "FAIL: no iPhone Mirroring window found\n"; mac.procs[-1].code = 1; mac.run(bar, 0.5)
    assert bar.state == B.IDLE and len(mac.procs) == 1 and bar.status == "It did not run: FAIL: no iPhone Mirroring window found"
    mac2 = Mac(front=B.PHONE); bar2 = mac2.bar(loop=True)
    bar2.press_play()
    for _ in range(4):                                       # a player that says "done" the moment it starts
        if mac2.procs and bar2.state == B.RUNNING:
            mac2.procs[-1].code = 0
        mac2.run(bar2, 0.25)
    assert bar2.state == B.IDLE and len(mac2.procs) == 2 and "ended at once, twice in a row" in bar2.status


def test_while_the_player_waits_for_the_mouse_the_bar_says_so():
    mac = Mac(front=B.PHONE); bar = mac.bar(loop=True)
    bar.press_play()
    mac.log = "run 1\nYou have the mouse. Waiting.\n"; mac.run(bar, 0.5)
    assert bar.status == "Take your hand off the mouse. It goes on when the mouse is still." and bar.mood == "ask"
    mac.log += "run 1 goes on\n"; mac.run(bar, 0.5)
    assert bar.status.startswith("Playing, set 1.") and bar.mood == "busy"


def test_a_crash_is_reported_by_its_last_line_and_its_place():
    log = 'Traceback (most recent call last):\n  File "/Users/x/mirx/scripts/mac/phone_subway_play.py", line 99, in main\n    from mirx.agents import mac_ocr\nImportError: cannot import name mac_ocr\n'
    out, why = B.why_it_ended(log, 1)
    assert out == "failed" and why.startswith("ImportError: cannot import name mac_ocr  [File ") and "line 99" in why
