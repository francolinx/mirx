"""M-P2: typing on the phone, built and switched off (offline).

`type` stays refused on the phone by default. The `--allow-phone-typing` switch (off) needs its
own typed phrase on top of the phone phrase. With it on, text is checked before any key is sent:
at most 200 characters, only letters, digits, spaces and ordinary punctuation, and one picture
call must clearly answer that the screen is NOT a password, passcode, card number or
verification-code field (yes, unsure, unparseable, an error or no picture are all refused).
`send`, `delete` and `pay` stay risky verbs: they stop for approval like every phone action.
"""

from __future__ import annotations

import pathlib
import sys

import pytest

from mirx import ledger as ledger_mod
from mirx.agents import guards
from mirx.agents import mac_ax as AX
from mirx.agents import mac_iphone as I
from mirx.commands import parse
from mirx.executor import run_task
from mirx.policy import Policy

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from test_mac_iphone import MirrorBackend  # noqa: E402


class TypingBackend(MirrorBackend):
    """MirrorBackend with the hardware key path, recording every key posted."""

    def __init__(self, front=777):
        super().__init__()
        self.front = front
        self.hw_keys: list[tuple] = []

    def front_pid(self):
        return self.front

    def hardware_key(self, pid, keycode, flags=0, *, owned=True, hold_ms=30):
        reason = AX.front_refusal(owned=owned, pid=pid, front_pid=self.front)
        if reason is not None:
            raise RuntimeError(f"refused: {reason}")
        self.hw_keys.append((pid, keycode, flags))
        self.events.append(("hw_key", pid, keycode, flags))


class FakeReply:
    def __init__(self, text):
        self.text = text


class FakeRouter:
    """Answers the screen-sensitivity picture call with whatever text is queued."""

    def __init__(self, replies=None, exc=None):
        self.replies = list(replies or [])
        self.exc = exc
        self.calls: list[dict] = []

    def chat(self, kind, messages, **kw):
        self.calls.append({"kind": kind, "messages": messages, **kw})
        if self.exc is not None:
            raise self.exc
        return FakeReply(self.replies.pop(0) if self.replies else "")


OBS = {"app": "iPhone", "elements": {"#1": "Button: Messages at (40,90)", "#2": "Text field at (100,200)"},
       "text": ""}


def make_session(*, allow_typing=True, typing_confirmed=True, router=None, backend=None):
    backend = backend or TypingBackend()
    router = router if router is not None else FakeRouter(['{"sensitive": "no"}'])
    s = I.IPhoneMirrorSession(backend, router=router, allow_iphone_mirror=True, confirmed=True,
                              allow_phone_typing=allow_typing, typing_confirmed=typing_confirmed,
                              observe_fn=lambda *a, **k: OBS)
    s.observe()
    return s, backend, router


def keys_sent(backend):
    return [(keycode, flags) for _pid, keycode, flags in backend.hw_keys]


# ---------- the switch is off by default ----------

def test_type_stays_refused_without_the_switch_or_the_phrase():
    for kw in (dict(allow_typing=False, typing_confirmed=False),
               dict(allow_typing=True, typing_confirmed=False),
               dict(allow_typing=False, typing_confirmed=True)):
        s, backend, router = make_session(**kw)
        assert s.typing_enabled is False
        with pytest.raises(RuntimeError, match="refused"):
            s.act(parse('type #1 "hello"'))
        assert keys_sent(backend) == [] and router.calls == []
        s.close()


def test_typing_phrase_needs_a_tty_and_the_exact_phrase():
    assert I.confirm_phone_typing(input_fn=lambda _p: I.TYPING_PHRASE, print_fn=lambda *_: None,
                                  is_tty=False) is False
    assert I.confirm_phone_typing(input_fn=lambda _p: "yes", print_fn=lambda *_: None, is_tty=True) is False
    assert I.confirm_phone_typing(input_fn=lambda _p: I.TYPING_PHRASE, print_fn=lambda *_: None,
                                  is_tty=True) is True
    assert I.TYPING_PHRASE != I.PHRASE          # its own phrase, on top of the phone phrase


# ---------- text refusals happen before any key ----------

def test_text_longer_than_200_characters_is_refused_before_any_key():
    s, backend, router = make_session()
    with pytest.raises(RuntimeError, match="refused"):
        s.act(parse(f'type #1 "{"a" * 201}"'))
    assert keys_sent(backend) == [] and router.calls == []
    assert I.phone_typing_refusal("a" * 200) is None
    assert I.phone_typing_refusal("a" * 201) is not None
    s.close()


def test_only_letters_digits_spaces_and_ordinary_punctuation_are_allowed():
    s, backend, router = make_session()
    for bad in ("", "   ", "hello\nworld", "hello\tworld", "hi 😀", "caf\u00e9", "a\\b", "a<b", "a>b",
                "a|b", "a[b]", "a{b}", "a~b", "a`b", "a*b", "a^b"):
        with pytest.raises(RuntimeError, match="refused"):
            s.act(parse(f'type #1 "{bad}"'))
    assert keys_sent(backend) == [] and router.calls == []
    for ok in ("Hello world", "Meet at 5:30pm!", "Is it ready? Yes, ok.", "Call (555) 123-4567",
               "Sam's note: don't forget", "a-b/c+d=e&f%g", 'say "hi"', "40% off; today only"):
        assert I.phone_typing_refusal(ok) is None, ok
    s.close()


def test_type_needs_a_ref_from_the_current_picture():
    s, backend, router = make_session()
    with pytest.raises(RuntimeError, match="no element"):
        s.act(parse('type #9 "hello"'))
    assert keys_sent(backend) == [] and router.calls == []
    s.close()


# ---------- the screen check: one picture call, only a clear "no" allows typing ----------

def test_screen_check_yes_unsure_unparseable_error_or_no_picture_all_refuse():
    for router in (FakeRouter(['{"sensitive": "yes"}']),
                   FakeRouter(['{"sensitive": "unsure"}']),
                   FakeRouter(['I am not sure']),
                   FakeRouter(['']),
                   FakeRouter(exc=RuntimeError("model down")),
                   None):
        s, backend, r = make_session(router=router)
        if router is None:
            s.router = None
        with pytest.raises(RuntimeError, match="refused"):
            s.act(parse('type #1 "hello"'))
        assert keys_sent(backend) == []
        if router is not None:
            assert len(router.calls) == 1              # exactly one picture call
            call = router.calls[0]
            assert call["kind"] == "plan"
            assert call["messages"][0]["content"] == I.SENSITIVE_SCREEN_SYSTEM
            parts = call["messages"][1]["content"]
            assert any(p.get("type") == "image_url" for p in parts)
        s.close()


def test_screen_check_without_a_picture_refuses():
    s, backend, router = make_session()
    s.last_png = None
    with pytest.raises(RuntimeError, match="refused"):
        s.act(parse('type #1 "hello"'))
    assert keys_sent(backend) == [] and router.calls == []
    s.close()


def test_clear_no_sends_every_key_in_order():
    s, backend, router = make_session()
    s.act(parse('type #1 "Hi!"'))
    assert len(router.calls) == 1
    ks = keys_sent(backend)
    assert ks == [(AX.KEYCODES["h"], AX._MOD_FLAGS["shift"]),      # H
                  (AX.KEYCODES["i"], 0),
                  (AX.KEYCODES["1"], AX._MOD_FLAGS["shift"])]      # !
    assert all(pid == 777 for pid, _kc, _flags in backend.hw_keys)
    s.close()


def test_typing_is_refused_when_mirroring_is_not_the_front_app():
    s, backend, router = make_session(backend=TypingBackend(front=888))
    with pytest.raises(RuntimeError, match="refused"):
        s.act(parse('type #1 "hello"'))
    assert keys_sent(backend) == []
    s.close()


# ---------- risky verbs stay risky: send/delete/pay stop for approval ----------

def test_send_delete_pay_need_approval_and_do_not_touch_the_phone_when_denied(tmp_path):
    for line in ("send #1", "delete #1", "pay #1"):
        cmd = parse(line)
        assert Policy().check(cmd).decision == "confirm"
        s, backend, router = make_session()
        led = ledger_mod.Ledger(tmp_path / "l.jsonl")
        out = run_task(f"do it ({line})", s, lambda i, o, l=line: [l, 'done "ok"'], Policy(), led,
                       approve=lambda c, rule: False, dry_run=False, task_id="t", takeover=None)
        assert out["success"] is False and "not approved" in (out.get("blocked") or "")
        assert s.always_ask is True and s.replay is False
        assert not any(e[0] in ("hw_key", "hw_click") for e in backend.events)
        s.close()
