"""iPhone Mirroring is prepared and never run: offline tests with a fake window list.

The session can only exist with --allow-iphone-mirror AND the confirmation phrase typed at the
keyboard; it observes pictures only, refuses banking/wallet/password/payment apps by label, and
never quits the mirroring app.
"""

from __future__ import annotations

import struct
import sys
import pathlib

import pytest

from mirx.agents import mac_iphone as I
from mirx.commands import parse

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from fake_ax import FakeBackend  # noqa: E402


def png_header(width, height, color=(255, 255, 255)):
    """A real PNG of the given size and solid colour (frames.grey_grid reads it; the coordinate
    mapping reads its IHDR width/height)."""
    import zlib
    raw = b"".join(b"\x00" + bytes(color) * width for _ in range(height))

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


class MirrorBackend(FakeBackend):
    def __init__(self, windows=None, png=None):
        super().__init__()
        self.bundles = {777: I.IPHONE_BUNDLE_ID, 888: "com.apple.calculator"}
        self._cg = windows if windows is not None else [
            {"id": 501, "pid": 777, "owner": "iPhone Mirroring", "name": "iPhone Mirroring", "layer": 0,
             "x": 100.0, "y": 200.0, "w": 200.0, "h": 400.0},
            {"id": 502, "pid": 777, "owner": "iPhone Mirroring", "name": "overlay", "layer": 25,
             "x": 100.0, "y": 200.0, "w": 200.0, "h": 400.0},
            {"id": 503, "pid": 888, "owner": "Calculator", "name": "Calculator", "layer": 0,
             "x": 0.0, "y": 0.0, "w": 230.0, "h": 408.0},
        ]
        self.png = png if png is not None else png_header(200, 400)

    def bundle_id(self, pid: int) -> str:
        return self.bundles.get(pid, "")

    def cg_windows(self, pid=None):
        return [w for w in self._cg if pid is None or w["pid"] == pid]

    def capture_window(self, window_id):
        if any(w["id"] == window_id for w in self._cg):
            self.captures.append(window_id)
            return self.png
        return None


def session(allow=True, confirmed=True, backend=None, obs=None):
    calls = []

    def observe_fn(router, png, hint=""):
        calls.append((png, hint))
        return obs or {"app": "iPhone home", "elements": {
            "#1": "Button: Messages at (40,90)", "#2": "Button: Bank at (50,50)",
            "#3": "Button: Settings at (120,90)"}, "text": "Hello"}

    backend = backend or MirrorBackend()
    s = I.IPhoneMirrorSession(backend, router=object(), allow_iphone_mirror=allow, confirmed=confirmed,
                              observe_fn=observe_fn)
    return s, backend, calls


# ---------- confirmation ----------

def test_confirmation_needs_a_tty_and_the_exact_phrase():
    printed = []
    assert not I.confirm_iphone_mirror(input_fn=lambda _p: I.PHRASE, print_fn=printed.append, is_tty=False)
    assert any("refused" in p for p in printed)
    assert not I.confirm_iphone_mirror(input_fn=lambda _p: "yes", print_fn=printed.append, is_tty=True)
    assert not I.confirm_iphone_mirror(input_fn=lambda _p: "yes: " + I.PHRASE, print_fn=printed.append, is_tty=True)
    assert I.confirm_iphone_mirror(input_fn=lambda _p: I.PHRASE, print_fn=printed.append, is_tty=True)

    def eof(_p):
        raise EOFError
    assert not I.confirm_iphone_mirror(input_fn=eof, print_fn=printed.append, is_tty=True)


def test_session_refuses_without_flag_and_confirmation():
    for allow, confirmed in ((False, False), (True, False), (False, True)):
        with pytest.raises(RuntimeError, match="refused"):
            I.IPhoneMirrorSession(MirrorBackend(), allow_iphone_mirror=allow, confirmed=confirmed)


# ---------- ownership by bundle id (fake window list) ----------

def test_owned_windows_are_found_by_bundle_id_only():
    wins = MirrorBackend().cg_windows()
    found = I.owned_iphone_windows(wins, lambda pid: {777: I.IPHONE_BUNDLE_ID, 888: "com.apple.calculator"}.get(pid, ""))
    assert [w["id"] for w in found] == [501]                 # not the layer-25 overlay, not Calculator
    s, _, _ = session()
    owned = s.discover()
    assert list(owned) == [501] and owned[501]["pid"] == 777
    assert s.is_allowed(501) and not s.is_allowed(503) and not s.is_allowed(0)


def test_a_fake_window_list_with_a_lookalike_is_refused():
    fake = [{"id": 600, "pid": 999, "owner": "iPhone Mirroring", "name": "iPhone Mirroring", "layer": 0,
             "x": 0, "y": 0, "w": 200, "h": 400}]
    assert I.owned_iphone_windows(fake, lambda pid: "com.example.fake") == []
    s, _, _ = session(backend=MirrorBackend(windows=fake))
    assert s.discover() == {} and s.observe()["elements"] == {}


# ---------- picture observation only ----------

def test_observe_is_picture_only_and_hides_banking_apps():
    s, backend, calls = session()
    obs = s.observe()
    assert obs["picture"] is True and obs["app"] == "iPhone home"
    assert "#1" in obs["elements"] and "#3" in obs["elements"]
    assert "#2" not in obs["elements"]                         # "Bank" is not offered as a target
    assert s.model_calls == 1 and backend.captures == [501] and len(calls) == 1
    assert s.last_png is not None


def test_phone_forbidden_labels_cover_banking_wallet_password_and_payment():
    for label in ("Button: Chase Bank", "Button: Wallet", "Button: Passwords", "Button: PayPal",
                  "Button: Venmo", "Button: Cash App", "Button: 1Password", "Button: Apple Pay",
                  "Button: Coinbase", "Button: Credit Card"):
        assert I.phone_app_forbidden(label), label
    for label in ("Button: Messages", "Button: Settings", "Button: Photos", "Button: Calendar"):
        assert not I.phone_app_forbidden(label), label


def test_act_clicks_by_coordinates_inside_the_owned_window_only():
    s, backend, _ = session()
    s.observe()
    s.act(parse("click #1"))                                   # Messages at (40, 90) in a 200x400 window
    clicks = [e for e in backend.events if e[0] == "click"]
    assert clicks == [("click", 777, 140.0, 290.0)]
    # a point outside the window is refused
    s.last_observation["elements"]["#9"] = "Button: Away at (900,90)"
    with pytest.raises(RuntimeError, match="refused"):
        s.act(parse("click #9"))
    # a banking app label is refused even if it somehow appears in the observation
    s.last_observation["elements"]["#8"] = "Button: Wallet at (10,10)"
    with pytest.raises(RuntimeError, match="refused"):
        s.act(parse("click #8"))
    assert len([e for e in backend.events if e[0] == "click"]) == 1


def test_retina_png_coordinates_are_scaled_to_window_points():
    backend = MirrorBackend(png=png_header(400, 800))          # 2x Retina capture of a 200x400 window
    s, _, _ = session(backend=backend)
    s.observe()
    s.act(parse("click #1"))                                   # (40, 90) px -> (20, 45) pt + (100, 200)
    assert [e for e in backend.events if e[0] == "click"] == [("click", 777, 120.0, 245.0)]


def test_type_and_other_verbs_are_refused_in_picture_only_mode():
    # M-N02: press home/switcher and open "<allowed app>" are the phone's only keys (tested in
    # test_mac_phone_keys.py); type and any other chord stay refused.
    s, backend, _ = session()
    s.observe()
    for line in ('type #1 "hello"', 'press cmd+s', 'press a', 'goto http://x'):
        with pytest.raises(RuntimeError, match="refused"):
            s.act(parse(line))
    assert backend.events == [] or all(e[0] != "key" for e in backend.events)
    s.act(parse("wait 0"))
    s.act(parse('done "ok"'))
    # M-P1: scroll is now a swipe on the phone (test_mac_phone_move.py); this fake backend has no
    # hardware drag path, so it fails closed instead of being silently ignored.
    with pytest.raises(RuntimeError, match="refused"):
        s.act(parse("scroll down"))


def test_mode_flags_are_always_ask_and_no_replay():
    assert I.IPhoneMirrorSession.always_ask is True
    assert I.IPhoneMirrorSession.replay is False


def test_unchanged_frame_costs_no_model_call_and_reset_reads_again():
    s, backend, calls = session()
    s.observe()
    assert s.model_calls == 1 and len(calls) == 1
    s.observe()
    assert s.model_calls == 1 and len(calls) == 1          # same picture: nothing sent
    backend.png = png_header(200, 400, (0, 0, 0))           # the screen changed (different capture)
    s.observe()
    assert s.model_calls == 2 and len(calls) == 2
    s.reset()
    s.observe()
    assert s.model_calls == 3                               # a new task reads the screen again


def test_close_never_quits_the_mirroring_app():
    s, backend, _ = session()
    s.discover()
    s.observe()
    s.close()
    assert backend.terminated == [] and s.owned == {} and s.last_observation is None


def test_discover_prefers_the_largest_mirroring_window():
    wins = [
        {"id": 601, "pid": 777, "owner": "iPhone Mirroring", "name": "panel", "layer": 0,
         "x": 10.0, "y": 10.0, "w": 120.0, "h": 80.0},
        {"id": 602, "pid": 777, "owner": "iPhone Mirroring", "name": "iPhone Mirroring", "layer": 0,
         "x": 100.0, "y": 100.0, "w": 300.0, "h": 620.0},
    ]
    s, _, _ = session(backend=MirrorBackend(windows=wins))
    owned = s.discover()
    assert list(owned)[0] == 602
    assert s.observe() is not None and s.last_window == 602
    s.close()


# ---------- picking the real phone window among helper panels ----------

def test_pick_phone_window_skips_wide_helpers_and_uncapturable_windows():
    """Franco's Mac lists 7 iPhone Mirroring windows; the 640x662 Welcome helper is larger by area
    and cannot be captured, the phone is the tall 425x936 window. The pick is phone-shaped and
    capturable, and the session orders it first."""
    wins = [
        {"id": 124, "pid": 777, "owner": "iPhone Mirroring", "name": "", "layer": 0,
         "x": 0.0, "y": 0.0, "w": 1920.0, "h": 30.0},
        {"id": 136, "pid": 777, "owner": "iPhone Mirroring", "name": "", "layer": 0,
         "x": 0.0, "y": 580.0, "w": 64.0, "h": 64.0},
        {"id": 131, "pid": 777, "owner": "iPhone Mirroring", "name": "iPhone Mirroring", "layer": 0,
         "x": 635.0, "y": 45.0, "w": 425.0, "h": 936.0},
        {"id": 130, "pid": 777, "owner": "iPhone Mirroring", "name": "Welcome to iPhone Mirroring",
         "layer": 0, "x": 640.0, "y": 184.0, "w": 640.0, "h": 662.0},
    ]
    assert I.pick_phone_window(wins)["id"] == 131
    assert I.pick_phone_window(wins, capturable=lambda wid: None if wid == 131 else b"png")["id"] == 130
    assert I.pick_phone_window(wins, capturable=lambda wid: None) is None
    s, _, _ = session(backend=MirrorBackend(windows=wins))
    assert list(s.discover()) == [131, 130, 136, 124]


# ---------- rung 2: same-screen compare and View menu shortcuts ----------

def test_same_screen_ignores_a_live_widget_tick_but_sees_a_new_screen():
    white, black = png_header(200, 400, (255, 255, 255)), png_header(200, 400, (0, 0, 0))
    near = png_header(200, 400, (253, 253, 253))
    assert I.same_screen(white, near)
    assert not I.same_screen(white, black)
    assert not I.same_screen(None, white)


def test_view_menu_shortcut_reader_is_safe_without_accessibility():
    assert I.phone_view_menu_shortcuts(-1) == {} or isinstance(I.phone_view_menu_shortcuts(-1), dict)


def test_locate_phone_icon_takes_the_first_real_answer_among_racers(monkeypatch):
    """One hanging racer must not hide a fast one: the first non-not_found answer wins."""
    import threading
    import time
    from mirx.agents import screenshot as S

    import itertools
    counter = itertools.count()

    def fake_locate(router, png, target, *, task_id=None, deadline_s=None):
        if next(counter) == 0:
            time.sleep(5)                          # hangs past the others
            return {"not_found": True}
        time.sleep(0.05)
        return {"x": 400, "y": 400}

    monkeypatch.setattr(S, "locate", fake_locate)
    t0 = time.time()
    ans = I.locate_phone_icon(object(), png_header(10, 10), "Clock", deadline_s=2.0, racers=2)
    assert ans == {"x": 400, "y": 400} and time.time() - t0 < 1.0


def test_locate_phone_icon_returns_not_found_when_every_racer_says_so(monkeypatch):
    from mirx.agents import screenshot as S
    monkeypatch.setattr(S, "locate", lambda *a, **k: {"not_found": True})
    assert I.locate_phone_icon(object(), png_header(10, 10), "Clock", deadline_s=2.0, racers=2) == {"not_found": True}


# ---------- rung 7: special phone screens named, not failed blind ----------

def test_phone_screen_state_names_banner_in_use_disconnected_and_dimmed():
    assert I.phone_screen_state("Home Screen with Weather and Clock icons") == "ok"
    assert I.phone_screen_state("A notification banner covers the top of the screen") == "banner"
    assert I.phone_screen_state("iPhone in Use: continue on your iPhone") == "iphone_in_use"
    assert I.phone_screen_state("The phone is disconnected") == "disconnected"
    assert I.phone_screen_state("The screen is dimmed") == "dimmed"
    assert I.phone_screen_state("") == "ok"
    s, backend, calls = session(obs={"app": "iPhone", "elements": {}, "text": "iPhone in Use"})
    obs = s.observe()
    assert obs["state"] == "iphone_in_use" and "iPhone is in use" in obs["text"]


def test_phone_app_proof_reads_each_allowed_apps_own_screen():
    assert I.phone_app_proof("Clock", [{"text": "Alarms"}, {"text": "Other"}])
    assert I.phone_app_proof("Calculator", [{"text": "AC"}, {"text": "%"}, {"text": "="}])
    assert I.phone_app_proof("Calculator", [{"text": "\u0410C"}, {"text": "%"}, {"text": "+/-"}])
    assert I.phone_app_proof("Weather", [{"text": "Conditions"}, {"text": "35°"}])
    assert I.phone_app_proof("Maps", [{"text": "Apple Maps"}, {"text": "Places"}])
    assert I.phone_app_proof("App Store", [{"text": "Today"}, {"text": "Games"}, {"text": "Apps"}, {"text": "Search"}])
    home = [{"text": "Settings"}, {"text": "Clock"}, {"text": "Weather"}, {"text": "Photos"}]
    assert not any(I.phone_app_proof(a, home) for a in ("Clock", "Calculator", "Weather", "Maps"))


def test_phone_ocr_observation_lists_text_and_icon_buttons():
    items = [
        {"text": "Timers", "x": 60, "y": 170, "w": 40, "h": 20},
        {"text": "O hours", "x": 80, "y": 330, "w": 70, "h": 20},
        {"text": "Recents", "x": 60, "y": 730, "w": 50, "h": 15},
        {"text": "15:00", "x": 60, "y": 785, "w": 90, "h": 30},
    ]
    obs = I.phone_ocr_observation(items, 425, 936)
    labels = list(obs["elements"].values())
    assert any(l.startswith("Text: Timers at (80,180)") for l in labels)
    assert any("Button: Start timer at (355,528)" in l for l in labels)
    assert any("Start recent 15 minute timer" in l for l in labels)
    calc = I.phone_ocr_observation([{"text": "AC", "x": 140, "y": 420, "w": 50, "h": 30},
                                    {"text": "%", "x": 230, "y": 410, "w": 50, "h": 40},
                                    {"text": "+/-", "x": 48, "y": 806, "w": 38, "h": 34}], 425, 936)
    assert any("Calculator key =" in l for l in calc["elements"].values())


def test_observe_reads_the_screen_locally_when_no_observe_fn_is_given():
    backend = MirrorBackend()
    s = I.IPhoneMirrorSession(backend, router=None, allow_iphone_mirror=True, confirmed=True,
                              ocr_fn=lambda png: [{"text": "Settings", "x": 46, "y": 404, "w": 52, "h": 14},
                                                  {"text": "Clock", "x": 148, "y": 404, "w": 36, "h": 14}])
    obs = s.observe()
    assert s.model_calls == 0 and obs["picture"] is True and "Clock" in obs["text"]
    assert any("Text: Clock at (166,411)" in l for l in obs["elements"].values())


def test_session_refuses_apps_outside_tonights_allowed_four():
    backend = MirrorBackend()
    s = I.IPhoneMirrorSession(backend, router=None, allow_iphone_mirror=True, confirmed=True,
                              ocr_fn=lambda png: [], locate_fn=lambda png, t: (100.0, 100.0, 200.0, 400.0))
    s.discover()
    for name in ("Notes", "Settings", "Photos", "Gmail"):
        with pytest.raises(RuntimeError, match="refused"):
            s.act(parse(f'open "{name}"'))
    assert I.PHONE_SESSION_APPS[:4] == ("Clock", "Calculator", "Weather", "Maps")
    assert "App Store" in I.PHONE_SESSION_APPS
    s.close()


def test_observation_hides_app_icons_outside_the_allowed_four():
    backend = MirrorBackend()
    items = [{"text": "Notes", "x": 240, "y": 404, "w": 40, "h": 13},
             {"text": "Clock", "x": 148, "y": 404, "w": 36, "h": 13},
             {"text": "Search", "x": 185, "y": 764, "w": 56, "h": 15}]
    s = I.IPhoneMirrorSession(backend, router=None, allow_iphone_mirror=True, confirmed=True,
                              ocr_fn=lambda png: items)
    obs = I.phone_ocr_observation(items, 425, 936, allowed_apps=("Clock", "Notes"))
    labels = list(obs["elements"].values())
    assert any("Button: Clock (app icon)" in l for l in labels)
    assert any("Notes (app icon)" in l for l in labels)
    small = [{"text": "Notes", "x": 120, "y": 200, "w": 20, "h": 6},
             {"text": "Clock", "x": 74, "y": 200, "w": 18, "h": 6},
             {"text": "Search", "x": 92, "y": 380, "w": 28, "h": 7}]
    s2 = I.IPhoneMirrorSession(backend, router=None, allow_iphone_mirror=True, confirmed=True,
                               ocr_fn=lambda png: small)
    kept = list(s2.observe()["elements"].values())
    assert any("Clock (app icon)" in l for l in kept)
    assert not any("Notes" in l for l in kept)
