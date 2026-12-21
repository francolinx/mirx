"""Window commands by voice: the words, which window is "in front", and what is done to it. Written
before the first real window was touched; a stand-in replaces the window manager."""
import pytest

from mirx import window_cmd as wc
from mirx.voice_local import command_of, end_ms_for


@pytest.mark.parametrize("said,op", [
    ("You minimize the screen.", "minimize"),                   # as it was heard on the laptop
    ("Now can you minimize the current window", "minimize"),
    ("Minimize my screen", "minimize"), ("minimise this", "minimize"), ("Minimize.", "minimize"),
    ("Hey Mirx, could you hide this window please", "minimize"), ("put the window away", "minimize"),
    ("Maximize the window", "maximize"), ("make this window full screen", "maximize"), ("go fullscreen", "maximize"),
    ("make it bigger", "maximize"), ("Bring it back", "restore"), ("restore the window", "restore"),
    ("can you bring the window back up", "restore"), ("show it again", "restore"),
    ("Show me the desktop", "desktop"), ("minimize everything", "desktop"), ("Minimize all the windows.", "desktop"),
    ("go to the desktop", "desktop"),
])
def test_these_are_window_commands(said, op):
    assert wc.request(said) == op and command_of(said) == ("window", op)


@pytest.mark.parametrize("said", [
    "close the window", "minimize the cost of the trip in my notes", "open Notepad and type minimize the window",
    "draw a window", "hide the body", "bring back the old picture", "show me the desktop wallpaper settings",
    "put it in the calculator", "make the boat bigger", "open the calculator", "", "full screen video of a cat",
    "go to the start menu and open the calculator",
])
def test_these_are_not(said):
    assert wc.request(said) is None and command_of(said)[0] != "window"


def test_it_can_be_turned_off_and_a_whole_command_ends_the_wait_early(monkeypatch):
    assert end_ms_for("minimize the screen", 900) < 600
    monkeypatch.setenv("MIRX_WINDOW_COMMANDS", "0")
    assert command_of("minimize the screen") == ("task", "minimize the screen")


def _w(hwnd, cls="Chrome_WidgetWin_1", **kw):
    base = {"hwnd": hwnd, "cls": cls, "visible": True, "iconic": False, "zoomed": False, "cloaked": False,
            "tool": False, "appwindow": False, "owner": 0, "titled": True, "pid": 100 + hwnd, "rect": (0, 0, 1200, 800)}
    return {**base, **kw}


def test_the_window_in_front_is_never_the_pill_the_taskbar_or_a_hidden_window():
    pill = _w(1, cls="TkTopLevel", tool=True, rect=(700, 10, 1100, 60))
    wins = [pill, _w(2, cls="Shell_TrayWnd"), _w(3, visible=False), _w(4, iconic=True), _w(5, cloaked=True),
            _w(6, owner=9), _w(7, rect=(0, 0, 40, 20)), _w(8), _w(9, cls="Notepad"), _w(10, cls="Progman")]
    assert wc.pick_front(wins)["hwnd"] == 8                     # the first real one from the top
    assert wc.pick_front(wins, foreground=9)["hwnd"] == 9       # the one with the keyboard, when it is real
    assert wc.pick_front(wins, foreground=1)["hwnd"] == 8       # a click on the pill does not make the pill "in front"
    assert wc.pick_front([pill, _w(2, cls="Progman"), _w(3, cls="WorkerW")]) is None
    assert wc.is_app_window(_w(11, tool=True, appwindow=True))


class FakeApi:
    def __init__(self, wins, foreground=0, exes=None, stubborn=(), tray_ok=True):
        self.wins, self.fg, self.exes, self.stubborn, self.tray_ok = wins, foreground, exes or {}, set(stubborn), tray_ok
        self.calls: list[tuple] = []

    def windows(self):
        return self.wins

    def foreground(self):
        return self.fg

    def exe_of(self, w):
        return self.exes.get(w["hwnd"], "")

    def _find(self, hwnd):
        return next((w for w in self.wins if w["hwnd"] == hwnd), None)

    def state(self, hwnd):
        w = self._find(hwnd)
        return {"exists": w is not None, "iconic": bool(w and w["iconic"]), "zoomed": bool(w and w["zoomed"])}

    def show(self, hwnd, how):
        self.calls.append(("show", hwnd, how))
        w = self._find(hwnd)
        if w is None or hwnd in self.stubborn:
            return
        w["iconic"], w["zoomed"] = how == wc.SW_MINIMIZE, how == wc.SW_MAXIMIZE

    def syscommand(self, hwnd, what):
        self.calls.append(("sys", hwnd, what))

    def to_front(self, hwnd):
        self.calls.append(("front", hwnd))

    def tray(self, what):
        self.calls.append(("tray", what))
        return self.tray_ok


def test_minimize_then_bring_it_back_touches_only_that_window():
    api = FakeApi([_w(1, cls="TkTopLevel", tool=True), _w(2), _w(3, cls="Notepad")], foreground=2,
                  exes={2: r"C:\Program Files\Google\Chrome\Application\chrome.exe"})
    mem = {"minimized": [], "desktop": False}
    got = wc.run("minimize", api, mem)
    assert got["ok"] and got["app"] == "Chrome" and got["said"] == "Minimized Chrome."
    assert api.calls == [("show", 2, wc.SW_MINIMIZE)] and api.wins[1]["iconic"] and not api.wins[2]["iconic"]
    back = wc.run("restore", api, mem)
    assert back["ok"] and back["said"] == "Chrome is back." and not api.wins[1]["iconic"]
    assert api.calls[-2:] == [("show", 2, wc.SW_RESTORE), ("front", 2)] and mem["minimized"] == []
    again = wc.run("restore", api, mem)
    assert not again["ok"] and "Nothing to bring back" in again["said"]


def test_maximize_and_back_to_normal_size():
    api = FakeApi([_w(5, cls="Notepad")], exes={5: "C:/Windows/notepad.exe"})
    mem = {"minimized": [], "desktop": False}
    assert wc.run("maximize", api, mem)["said"] == "Maximized Notepad." and api.wins[0]["zoomed"]
    assert wc.run("restore", api, mem)["said"] == "Notepad is back to its normal size." and not api.wins[0]["zoomed"]


def test_the_desktop_and_back_go_through_the_taskbar_and_no_window_is_named():
    api = FakeApi([_w(2)])
    mem = {"minimized": [], "desktop": False}
    assert wc.run("desktop", api, mem)["ok"] and api.calls == [("tray", wc.TRAY_MINIMIZE_ALL)] and mem["desktop"]
    assert wc.run("restore", api, mem)["said"] == "The windows are back." and api.calls[-1] == ("tray", wc.TRAY_UNDO_MINIMIZE_ALL)
    assert not wc.run("desktop", FakeApi([], tray_ok=False), {"minimized": [], "desktop": False})["ok"]


def test_what_it_says_when_it_cannot():
    mem = {"minimized": [], "desktop": False}
    nothing = wc.run("minimize", FakeApi([_w(1, cls="Progman")]), mem)
    assert not nothing["ok"] and "no window to minimize" in nothing["said"]
    stuck = FakeApi([_w(2)], stubborn={2}, exes={2: "C:/x/regedit.exe"})
    got = wc.run("minimize", stuck, mem)
    assert not got["ok"] and "did not minimize" in got["said"] and ("sys", 2, wc.SC_MINIMIZE) in stuck.calls
    assert mem["minimized"] == []                                # nothing is remembered that was not put away
    assert not wc.run("close", FakeApi([_w(2)]), mem)["ok"]


def test_names_for_programs():
    assert wc.app_name(r"C:\Program Files\Mozilla Firefox\firefox.exe") == "Firefox"
    assert wc.app_name("C:/Windows/System32/ApplicationFrameHost.exe") == ""
    assert wc.app_name("C:/tools/Obsidian.exe") == "Obsidian" and wc.app_name("") == ""
