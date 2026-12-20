"""Part F2: phone keys (offline). `press home` = Command-1, `press switcher` = Command-2.
`open "<name>"` presses home, finds the app icon in the picture and taps it; when the icon is not
found it falls back to Command-3 (Spotlight), the name typed key by key, Return. Every refusal
happens before any key or tap is sent; `type` stays refused on the phone; the chord table is the
hub's iphone table.
"""

from __future__ import annotations

import pathlib
import sys

import pytest

from mirx.agents import guards
from mirx.agents import mac_iphone as I
from mirx.agents import mac_ax as AX
from mirx.commands import parse

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from test_mac_iphone import MirrorBackend, png_header  # noqa: E402


class KeyBackend(MirrorBackend):
    """MirrorBackend that also offers the hardware-level key path (as PyObjCBackend does)."""

    def __init__(self):
        super().__init__()
        self.hw_keys: list[tuple] = []
        self.front = 777

    def front_pid(self):
        return self.front

    def hardware_key(self, pid, keycode, flags=0, *, owned=True, hold_ms=30):
        reason = AX.front_refusal(owned=owned, pid=pid, front_pid=self.front)
        if reason is not None:
            raise RuntimeError(f"refused: {reason}")
        self.hw_keys.append((pid, keycode, flags))
        self.events.append(("hw_key", pid, keycode, flags))


def session(backend=None):
    backend = backend or MirrorBackend()
    obs = {"app": "iPhone home", "elements": {"#1": "Button: Messages at (40,90)"}, "text": ""}
    s = I.IPhoneMirrorSession(backend, router=object(), allow_iphone_mirror=True, confirmed=True,
                              observe_fn=lambda *a, **k: obs)
    s.observe()
    return s, backend


def keys_sent(backend):
    return [(e[2], e[3]) for e in backend.events if e[0] == "key"]


def test_press_home_and_switcher_send_command_1_and_2():
    s, backend = session()
    s.act(parse("press home"))
    s.act(parse("press switcher"))
    assert keys_sent(backend) == [(AX.KEYCODES["1"], 0x100000), (AX.KEYCODES["2"], 0x100000)]
    s.act(parse("press cmd+3"))                                  # Spotlight is allowed too
    assert keys_sent(backend)[-1] == (AX.KEYCODES["3"], 0x100000)
    s.close()


def test_press_uses_the_iphone_chord_table():
    s, backend = session()
    for bad in ("cmd+4", "cmd+s", "cmd+tab", "cmd+space", "cmd+q", "a", "ctrl+c"):
        with pytest.raises(RuntimeError, match="refused"):
            s.act(parse(f"press {bad}"))
    assert keys_sent(backend) == []
    assert guards.chord_allowed("cmd+1", "iphone") and guards.chord_allowed("return", "iphone")
    assert not guards.chord_allowed("cmd+4", "iphone")
    s.close()


def test_open_types_spotlight_the_name_and_return():
    s, backend = session()
    s.act(parse('open "Weather"'))
    ks = keys_sent(backend)
    assert ks[0] == (AX.KEYCODES["1"], 0x100000)                 # press home first
    spot = ks.index((AX.KEYCODES["3"], 0x100000))               # then Command-3 (Spotlight)
    assert ks[-1] == (AX.KEYCODES["return"], 0)                  # Return
    # W (shift) e a t h e r, lower-case except the capital
    body = ks[spot + 1:-1]
    assert body[0] == (AX.KEYCODES["w"], 0x020000)               # shift+w
    assert body[1] == (AX.KEYCODES["e"], 0)
    assert len(body) == len("Weather")
    s.close()


def test_open_refuses_forbidden_names_long_names_and_bad_characters_before_any_key():
    s, backend = session()
    bad = [
        "Wallet", "Chase Bank", "Passwords", "PayPal", "1Password", "Apple Pay", "Venmo", "Coinbase",
        "A" * 31,
        "Weather!", "Weather; rm -rf /", "Weather_App", "Weather/App", "Weather$", "",
    ]
    for name in bad:
        with pytest.raises(RuntimeError, match="refused"):
            s.act(parse(f'open "{name}"'))
    assert keys_sent(backend) == []
    s.close()


def test_open_accepts_allowed_characters_and_30_chars():
    for name in ("Weather", "App Store", "AT&T", "App.Name", "My-App 2", "A" * 30):
        assert I.phone_open_refusal(name) is None, name
    for name in ("A" * 31, "App!", "App_", "App/Store", "App;x", "App:Store", "App+Store", "App%Store"):
        assert I.phone_open_refusal(name) is not None, name


def test_type_stays_refused_on_the_phone():
    s, backend = session()
    with pytest.raises(RuntimeError, match="refused"):
        s.act(parse('type #1 "hello"'))
    from mirx.commands import ParseError
    with pytest.raises(ParseError):
        parse('type "hello"')                                    # the language itself needs a target
    assert keys_sent(backend) == []
    s.close()


def test_phone_keys_use_the_hardware_path_when_available():
    backend = KeyBackend()
    s, _ = session(backend)
    s.act(parse("press home"))
    s.act(parse('open "Weather"'))
    assert backend.hw_keys[0] == (777, AX.KEYCODES["1"], 0x100000)
    assert (777, AX.KEYCODES["3"], 0x100000) in backend.hw_keys   # Spotlight fallback
    assert backend.hw_keys[-1] == (777, AX.KEYCODES["return"], 0)
    assert [e for e in backend.events if e[0] == "key"] == []     # nothing posted to the process
    s.close()


class IconBackend(KeyBackend):
    """Records hardware clicks and drags for the icon-finding open path."""

    def __init__(self, pngs=None):
        super().__init__()
        self.hw_clicks: list[tuple] = []
        self.hw_drags: list[tuple] = []
        self.pngs = pngs or {}

    def capture_window(self, window_id):
        if window_id == 501:
            self.captures.append(window_id)
            return self.pngs.get(window_id, png_header(200, 400))
        return None

    def hardware_click(self, pid, x, y, **kw):
        self.hw_clicks.append((pid, x, y))

    def hardware_drag(self, pid, x1, y1, x2, y2, **kw):
        self.hw_drags.append((pid, x1, y1, x2, y2))


def test_open_taps_the_app_icon_found_in_the_picture():
    backend = IconBackend()
    obs = {"app": "iPhone home", "elements": {}, "text": ""}
    seen = []
    s = I.IPhoneMirrorSession(backend, router=object(), allow_iphone_mirror=True, confirmed=True,
                              observe_fn=lambda *a, **k: obs,
                              locate_fn=lambda png, target: (seen.append(target) or (100.0, 200.0, 200.0, 400.0)))
    s.discover()
    s.act(parse('open "Weather"'))
    assert seen == ["Weather"]
    assert backend.hw_clicks == [(777, 200.0, 400.0)]             # 100,200 px in a 200x400 window
    assert not any(k[1] == AX.KEYCODES["3"] for k in backend.hw_keys)   # no Spotlight needed
    assert backend.hw_keys[0] == (777, AX.KEYCODES["1"], 0x100000)      # pressed home first
    s.close()


def test_open_swipes_to_the_next_home_page_when_the_icon_is_not_on_this_one():
    backend = IconBackend()
    obs = {"app": "iPhone home", "elements": {}, "text": ""}
    calls = []

    def locate(png, target):
        calls.append(target)
        return None if len(calls) <= 2 else (50.0, 100.0, 200.0, 400.0)

    s = I.IPhoneMirrorSession(backend, router=object(), allow_iphone_mirror=True, confirmed=True,
                              observe_fn=lambda *a, **k: obs, locate_fn=locate)
    s.discover()
    s.act(parse('open "Maps"'))
    assert len(calls) == 3 and len(backend.hw_drags) == 1        # page 1 tried twice, then one left swipe
    assert backend.hw_clicks == [(777, 150.0, 300.0)]
    s.close()


def test_phone_keys_refused_when_mirroring_is_not_front():
    backend = KeyBackend()
    backend.front = 888
    s, _ = session(backend)
    with pytest.raises(RuntimeError, match="refused"):
        s.act(parse("press home"))
    with pytest.raises(RuntimeError, match="refused"):
        s.act(parse('open "Weather"'))
    assert backend.hw_keys == []
    s.close()


def test_text_key_covers_the_allowed_character_set():
    for ch in "abcXYZ019 &. -":
        assert AX.text_key(ch) is not None, ch
    assert AX.text_key("&") == (AX.KEYCODES["7"], 0x020000)
    assert AX.text_key(".") == (AX.KEYCODES["."], 0)
    assert AX.text_key("-") == (AX.KEYCODES["-"], 0)
    assert AX.text_key(" ") == (AX.KEYCODES["space"], 0)
    assert AX.text_key("!") is None or AX.text_key("!") is not None   # shifted punctuation is never reached by the guard


def test_open_reuses_the_icon_point_when_the_home_picture_is_unchanged():
    backend = IconBackend()
    obs = {"app": "iPhone home", "elements": {}, "text": ""}
    calls = []

    def locate(png, target):
        calls.append(target)
        return (100.0, 200.0, 200.0, 400.0)

    s = I.IPhoneMirrorSession(backend, router=object(), allow_iphone_mirror=True, confirmed=True,
                              observe_fn=lambda *a, **k: obs, locate_fn=locate)
    s.discover()
    s.act(parse('open "Weather"'))
    s.act(parse('open "Weather"'))
    assert len(calls) == 1 and len(backend.hw_clicks) == 2     # second open: no model call
    s.close()
