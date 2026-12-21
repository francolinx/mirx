"""M-75: the Subway Surfers player when the phone is not showing the game, and when a person's hand
is on the mouse/keyboard as the set starts (a click on the bar's Play button is a person's mouse
event a moment before the player acts).

Offline: fake backend, fake phone session and fake OCR. No phone, no window, no key, no network.

- A screen the player does not know (the Home Screen here) stops it with
  `FAIL: the phone is not showing the game` and nothing is tapped or swiped.
- The Kingshot ad that comes up after PLAY is closed with its own X (top right), or the App Store
  sheet's X (top left) when the ad opened the product page; never Get / Play Now.
- A person on the mouse at the moment of a tap is a wait ("You have the mouse. Waiting." /
  "Resuming."), never a traceback.
"""

from __future__ import annotations

import importlib.util
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

import pytest  # noqa: E402


def load_player():
    spec = importlib.util.spec_from_file_location("phone_subway_play", ROOT / "scripts" / "mac" / "phone_subway_play.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def items(*texts):
    """OCR items in the player's picture space (425 x 936); the text sits low, so it is never a HUD score."""
    return [{"text": t, "x": 40.0 + 30 * i, "y": 400.0 + 40 * i, "w": 120.0, "h": 20.0, "conf": 0.9}
            for i, t in enumerate(texts)]


HOME_SCREEN = items("Notes", "Clock", "Calendar", "Camera", "Settings", "Search")
KINSHOT_AD = items("Kingshot", "Play Now", "App Store", "Strategy", "Get", "In-App Purchases")
KINSHOT_STORE = items("Kingshot", "Century Games Pte. Ltd.", "Get", "244K RATINGS", "AGE RATING", "9+")
RATING_PROMPT = items("Rate Subway Surfers?", "Love the game?", "Not right now", "Sure!")
GAME_OVER_NO_PLAY = items("Score", "269", "Coins", "+500", "Get Rewards", "Watch Video", "ADD FRIENDS")
GAME_OVER_PLAY = items("Score", "269", "Coins", "+500", "Get Rewards", "Watch Video", "ADD FRIENDS", "PLAY")


class FakeBackend:
    def __init__(self, pid=4242):
        self.pid = pid
        self.waited = 0
        self.releases = 0

    def cg_windows(self, pid=None):
        return []

    def bundle_id(self, pid):
        return "com.apple.ScreenContinuity"

    def capture_window(self, wid):
        return b"png"

    def front_pid(self):
        return self.pid

    def activate(self, pid):
        pass

    def wait_for_human(self, quiet_s=None):
        self.waited += 1

    def release_mouse(self, *a, **k):
        self.releases += 1


class FakeSession:
    """The phone session the player wraps: click is what main() patches."""

    def __init__(self, backend, *, takeover_click=False):
        self.backend = backend
        self.last_window = None
        self.takeover_click = takeover_click
        self.clicks, self.swipes, self.acts = [], [], []

    def discover(self):
        pass

    def click(self, x, y):
        self.clicks.append((round(float(x), 1), round(float(y), 1)))
        if self.takeover_click:
            self.takeover_click = False
            from mirx.agents.mac_ax import HumanTakeover
            raise HumanTakeover("human has the mouse/keyboard")

    def swipe(self, x0, y0, x1, y1):
        self.swipes.append((x0, y0, x1, y1))

    def act(self, cmd):
        self.acts.append(cmd)


@pytest.fixture()
def harness(monkeypatch, tmp_path):
    """Everything main() builds for a real phone, replaced by fakes. `ocr` is the list of OCR
    answers, one per read (the last one repeats)."""

    mod = load_player()
    from mirx import blackbox
    from mirx.agents import mac_ax, mac_iphone, mac_ocr

    state = {"ocr": [HOME_SCREEN], "reads": 0, "session": None, "backend": FakeBackend()}

    def fake_ocr(png, **k):
        i = min(state["reads"], len(state["ocr"]) - 1)
        state["reads"] += 1
        return state["ocr"][i]

    window = {"id": 7, "pid": 4242, "x": 0.0, "y": 0.0, "w": 425.0, "h": 936.0}

    def make_session(backend, **k):
        state["session"] = FakeSession(backend, takeover_click=state.get("takeover_click", False))
        return state["session"]

    monkeypatch.setattr(mac_ax, "PyObjCBackend", lambda: state["backend"])
    monkeypatch.setattr(mac_iphone, "owned_iphone_windows", lambda wins, bid: [window])
    monkeypatch.setattr(mac_iphone, "pick_phone_window", lambda wins, capturable=None: window)
    monkeypatch.setattr(mac_iphone, "IPhoneMirrorSession", make_session)
    monkeypatch.setattr(mac_ocr, "ocr_items", fake_ocr)
    monkeypatch.setattr(blackbox, "DEFAULT_ROOT", tmp_path / "blackbox")
    monkeypatch.setattr(mod, "BENCH", tmp_path / "GAME_BENCH.md")
    monkeypatch.setattr(sys, "argv", ["phone_subway_play.py", "--allow-iphone-mirror", "--runs", "1"])
    state["mod"] = mod
    return state


def run_player(harness, capsys):
    code = harness["mod"].main()
    return code, capsys.readouterr().out


def test_home_screen_is_not_the_game_and_nothing_is_touched(harness, capsys):
    harness["ocr"] = [HOME_SCREEN]
    code, out = run_player(harness, capsys)
    assert code == 1
    assert "FAIL: the phone is not showing the game" in out
    assert "Traceback" not in out
    s = harness["session"]
    assert s.acts == [] and s.swipes == [] and s.clicks == []
    assert harness["backend"].waited == 0


def test_kingshot_ad_is_closed_with_its_x_top_right(harness, capsys):
    harness["ocr"] = [KINSHOT_AD] * 4 + [HOME_SCREEN] * 40   # start_from_menu, the wait loop, then the ad branch
    code, out = run_player(harness, capsys)
    assert code == 1 and "Traceback" not in out
    assert "FAIL: the phone is not showing the game" in out
    s = harness["session"]
    assert s.clicks == [(396.0, 110.0)]          # the ad's X; never Get / Play Now
    assert s.swipes == [] and s.acts == []


def test_kingshot_app_store_sheet_is_closed_with_the_sheet_x_top_left(harness, capsys):
    harness["ocr"] = [KINSHOT_STORE] * 4 + [HOME_SCREEN] * 40
    code, out = run_player(harness, capsys)
    assert code == 1 and "Traceback" not in out
    assert harness["session"].clicks == [(42.0, 143.0)]
    assert harness["session"].swipes == [] and harness["session"].acts == []


def test_human_takeover_on_a_tap_waits_and_does_not_crash(harness, capsys):
    harness["ocr"] = [RATING_PROMPT] * 40
    harness["takeover_click"] = True
    code, out = run_player(harness, capsys)
    assert "Traceback" not in out
    assert "You have the mouse. Waiting." in out and "Resuming." in out
    assert harness["backend"].waited == 1
    assert harness["session"].clicks[0] == (160.0, 490.0)    # "Not right now": the first, waited tap
    assert code == 1 and "FAIL: the phone is not showing the game" in out


def test_game_over_screen_is_never_taken_for_an_ad_even_before_play_reads(harness, capsys):
    # the game-over screen carries "Get Rewards" / "Watch Video" (ad words). While PLAY is not read
    # yet it must wait and look again, not stop with "not showing the game" and not touch Get Rewards.
    harness["ocr"] = [GAME_OVER_NO_PLAY] * 5 + [GAME_OVER_PLAY] * 10 + [HOME_SCREEN] * 40
    code, out = run_player(harness, capsys)
    assert "Traceback" not in out
    s = harness["session"]
    assert s.clicks, "PLAY was never tapped after the game-over screen became readable"
    assert s.clicks[0] == (310.0, 690.0)          # the PLAY button, never Get Rewards / Watch Video
    assert all(c == (310.0, 690.0) for c in s.clicks)
