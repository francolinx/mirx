"""see_linux: pure helpers and the hands-off watch (no X server, no AT-SPI needed)."""
from __future__ import annotations

from mirx import see_linux as L


def test_human_source_is_anything_but_xtest():
    assert L.is_human_source(7, {4, 5}) is True
    assert L.is_human_source(4, {4, 5}) is False
    assert L.is_human_source(0, {4, 5}) is False          # unknown source is not counted as a person


def test_key_codes_cover_the_loop_keys():
    assert L.key_codes("enter") == ([], 36)
    assert L.key_codes("ctrl+a") == ([37], 38)
    assert L.key_codes("alt+left") == ([64], 113)
    assert L.key_codes("ctrl+alt+x") is None and L.key_codes("nope") is None


def test_to_raw_maps_roles_and_text():
    node = {"role": "push button", "name": "Add to cart", "frame": (10, 20, 30, 40), "enabled": True}
    raw = L.to_raw(node)
    assert raw["type"] and raw["name"] == "Add to cart" and raw["rect"] == (10, 20, 40, 60)
    assert L.to_raw({"role": "text", "name": "", "value": "hello", "editable": False})["name"] == "hello"
    assert L.to_raw({"role": "password text", "name": "Password"})["password"] is True
    assert L.to_raw({"role": "unknown thing"}) is None


def test_touched_is_false_when_no_watch_can_be_made(monkeypatch):
    s = L.Sight(atspi=object())
    def boom():
        raise RuntimeError("no display")
    monkeypatch.setattr(L, "_RawWatch", boom)
    assert s.touched() is False


def test_touched_asks_the_raw_watch(monkeypatch):
    class W:
        def __init__(self):
            self.v = False
        def human(self):
            return self.v
    s = L.Sight(atspi=object())
    monkeypatch.setattr(L, "_RawWatch", W)
    assert s.touched() is False
    s._raw.v = True
    assert s.touched() is True


def test_a_new_task_and_an_answered_question_forget_what_the_person_did_before(monkeypatch):
    class W:
        def __init__(self):
            self.pending = True                               # the click that started the request

        def human(self):
            got, self.pending = self.pending, False           # reading the events takes them off the queue
            return got
    monkeypatch.setattr(L, "_RawWatch", W)
    s = L.Sight(atspi=object())
    s.begin()
    assert s.touched() is False                               # that click was before the task
    s._raw.pending = True                                     # they typed their sign-in when asked to
    s.hands_back()
    assert s.touched() is False
    s._raw.pending = True                                     # and this is a takeover
    assert s.touched() is True
