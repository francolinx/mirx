"""Real-desktop steps: their shape, what may not run, which app a spoken name means, and the order things
happen in. Written before the first real key was sent; a stand-in replaces the keyboard and the windows."""
import pytest

from mirx import desktop_cmd as dc
from mirx.policy import Policy
from mirx.voice_intent import interpret_real
from mirx.voice_local import command_of

POLICY = Policy.load()
NAMES = ["Google Chrome", "Microsoft Edge", "File Explorer", "Calculator", "Notepad", "Paint", "Settings",
         "Visual Studio Code", "OBS Studio (64bit)", "Spotify", "Terminal", "Command Prompt", "Paint 3D", "Outlook (new)"]


def test_steps_keep_only_the_shapes_this_file_knows():
    got = dc.clean_steps([{"do": "open", "app": " Google   Chrome "}, {"do": "keys", "keys": "Control L"},
                          {"do": "type", "text": "fireworks\nai"}, {"do": "keys", "keys": "Enter"},
                          {"do": "scroll", "dir": "down", "amount": 99}, {"do": "window", "op": "switch", "app": "Notepad"},
                          {"do": "wait", "seconds": 60}])
    assert got == [{"do": "open", "app": "Google Chrome"}, {"do": "keys", "keys": "ctrl+l"},
                   {"do": "type", "text": "fireworks ai"}, {"do": "keys", "keys": "enter"},
                   {"do": "scroll", "dir": "down", "amount": 10}, {"do": "window", "op": "switch", "app": "Notepad"},
                   {"do": "wait", "seconds": 5.0}]
    assert dc.describe(got).startswith('open Google Chrome, press ctrl+l, type "fireworks ai", press enter, scroll down')
    for bad in ([], "open chrome", [{"do": "run", "cmd": "format c:"}], [{"do": "open"}], [{"do": "type", "text": " "}],
                [{"do": "window", "op": "kill"}], [{"do": "open", "app": "x"}] * 9, [{"do": "window", "op": "switch"}]):
        with pytest.raises(ValueError):
            dc.clean_steps(bad)


@pytest.mark.parametrize("said,app", [("Chrome", "Google Chrome"), ("the calculator", "Calculator"),
                                      ("file explorer", "File Explorer"), ("vs code", "Visual Studio Code"),
                                      ("obs", "OBS Studio (64bit)"), ("note pad", "Notepad"), ("edge", "Microsoft Edge"),
                                      ("settings app", "Settings"), ("paint", "Paint"), ("outlook", "Outlook (new)")])
def test_a_spoken_name_finds_the_installed_app(said, app):
    assert dc.match_app(said, NAMES) == app


def test_no_guess_when_nothing_is_close():
    assert dc.match_app("photoshop", NAMES) is None and dc.match_app("", NAMES) is None
    assert dc.match_app("the", NAMES) is None
    # seen on the laptop, where Chrome is not installed: another program that shares a word is not it
    there = ["Chrome RDP for Google Cloud Platform", "Photos", "Microsoft Edge", "Calculator", "Microsoft Teams"]
    assert dc.match_app("chrome", there) is None and dc.match_app("photoshop", there) is None
    assert dc.match_app("edge", there) == "Microsoft Edge" and dc.match_app("teams", there) == "Microsoft Teams"
    assert dc.match_app("calculater", there) == "Calculator"


def _why(step, exe="C:/Program Files/Google/Chrome/Application/chrome.exe", pw=None):
    return dc.check_step(dc.clean_steps([step])[0], POLICY, exe, pw)


def test_what_may_not_run():
    assert _why({"do": "type", "text": "hello there"}) == ""
    assert "password field" in _why({"do": "type", "text": "hello"}, pw=True)
    assert "secret" in _why({"do": "type", "text": "password: hunter2"})
    assert "secret" in _why({"do": "type", "text": "4111 1111 1111 1111"})
    assert "runs as a command" in _why({"do": "type", "text": "dir"}, exe="C:/Windows/System32/cmd.exe")
    assert "runs as a command" in _why({"do": "type", "text": "notepad"}, exe="C:/Windows/SystemApps/x/SearchHost.exe")
    assert "alone" in _why({"do": "type", "text": "dir"}, exe="C:/Program Files/WindowsApps/x/WindowsTerminal.exe")
    assert "alone" in _why({"do": "keys", "keys": "enter"}, exe="C:/x/WindowsTerminal.exe")     # a forbidden app: the gate
    assert "Delete" in _why({"do": "keys", "keys": "delete"}) and "Delete" in _why({"do": "keys", "keys": "shift+delete"})
    assert "not a key" in _why({"do": "keys", "keys": "win+r"}) and "not a key" in _why({"do": "keys", "keys": "alt+f4"})
    assert "send" in _why({"do": "keys", "keys": "enter"}, exe="C:/x/slack.exe")
    assert "send" in _why({"do": "keys", "keys": "enter"}, exe="C:/Program Files/Microsoft Office/OUTLOOK.EXE")
    assert _why({"do": "keys", "keys": "enter"}) == "" and _why({"do": "keys", "keys": "ctrl+t"}) == ""
    assert "I do not open Terminal" in _why({"do": "open", "app": "Terminal"})
    assert _why({"do": "open", "app": "Google Chrome"}) == "" and _why({"do": "scroll", "dir": "down"}) == ""


class FakeDesk:
    def __init__(self, front_exe="C:/x/chrome.exe", apps=None, comes_front=True, password=None):
        self.exe, self.apps, self.comes_front, self.password = front_exe, apps or {n: f"id:{n}" for n in NAMES}, comes_front, password
        self.fg = 100
        self.calls: list[tuple] = []
        self.wins = [{"hwnd": 100, "cls": "Chrome_WidgetWin_1", "visible": True, "iconic": False, "zoomed": False,
                      "cloaked": False, "tool": False, "appwindow": False, "owner": 0, "pid": 1, "exe": front_exe,
                      "rect": (0, 0, 1200, 800)},
                     {"hwnd": 200, "cls": "Notepad", "visible": True, "iconic": True, "zoomed": False, "cloaked": False,
                      "tool": False, "appwindow": False, "owner": 0, "pid": 2, "exe": "C:/Windows/notepad.exe",
                      "rect": (0, 0, 800, 600)}]

    def foreground(self):
        return self.fg

    def foreground_exe(self):
        return self.exe

    def password_field(self):
        return self.password

    def start_apps(self):
        return self.apps

    def launch(self, app_id):
        self.calls.append(("launch", app_id))
        if self.comes_front:
            self.fg, self.exe = 300, "C:/Windows/notepad.exe" if "Notepad" in app_id else "C:/x/new.exe"

    def front(self):
        return self.wins[0]

    def windows(self):
        return self.wins

    def exe_of(self, w):
        return w.get("exe", "")

    def app_windows(self):
        return self.wins

    def type_text(self, text):
        self.calls.append(("type", text))

    def press(self, keys):
        self.calls.append(("press", keys))

    def wheel(self, notches, rect=None):
        self.calls.append(("wheel", notches))

    def close_window(self, hwnd):
        self.calls.append(("close", hwnd))

    def bring(self, hwnd):
        self.calls.append(("bring", hwnd))


@pytest.fixture(autouse=True)
def quick(monkeypatch):
    monkeypatch.setattr(dc.time, "sleep", lambda s: None)


def test_open_then_type_then_enter_in_that_order():
    api = FakeDesk()
    steps = dc.clean_steps([{"do": "open", "app": "the calculater"}, {"do": "type", "text": "hello from Mirx"},
                            {"do": "keys", "keys": "enter"}, {"do": "scroll", "dir": "down", "amount": 2}])
    seen = []
    got = dc.run_steps(steps, POLICY, api, on_step=lambda s: seen.append(s["do"]))
    assert got["ok"] and api.calls == [("launch", "id:Calculator"), ("type", "hello from Mirx"), ("press", "enter"), ("wheel", -6)]
    assert seen == ["open", "type", "keys", "scroll"] and got["said"].startswith("Done: open Calculator, type")


def test_nothing_is_typed_when_the_app_never_came_to_the_front(monkeypatch):
    clock = {"t": 0.0}
    monkeypatch.setattr(dc.time, "time", lambda: clock.__setitem__("t", clock["t"] + 0.5) or clock["t"])
    api = FakeDesk(comes_front=False)
    got = dc.run_steps(dc.clean_steps([{"do": "open", "app": "Calculator"}, {"do": "type", "text": "hello"}]), POLICY, api)
    assert not got["ok"] and "did not come to the front" in got["said"] and ("type", "hello") not in api.calls


def test_it_stops_at_the_first_step_that_may_not_run_and_when_the_person_says_so():
    api = FakeDesk()
    got = dc.run_steps(dc.clean_steps([{"do": "type", "text": "one"}, {"do": "keys", "keys": "delete"},
                                       {"do": "type", "text": "two"}]), POLICY, api)
    assert not got["ok"] and api.calls == [("type", "one")] and "Delete" in got["said"]
    api = FakeDesk()
    flag = iter([False, True, True])
    got = dc.run_steps(dc.clean_steps([{"do": "type", "text": "one"}, {"do": "type", "text": "two"}]), POLICY, api,
                       stop=lambda: next(flag))
    assert not got["ok"] and api.calls == [("type", "one")] and got["said"] == "Stopped."
    assert "no app called" in dc.run_steps(dc.clean_steps([{"do": "open", "app": "photoshop"}]), POLICY, FakeDesk())["said"]
    refused = FakeDesk()
    assert "i do not open terminal" in dc.run_steps(dc.clean_steps([{"do": "open", "app": "terminal"}]), POLICY, refused)["said"].lower()
    assert refused.calls == []                                   # a forbidden app is never launched


def test_switch_and_close_name_no_window_they_did_not_find():
    api = FakeDesk()
    got = dc.run_steps(dc.clean_steps([{"do": "window", "op": "switch", "app": "Notepad"}]), POLICY, api)
    assert got["ok"] and api.calls == [("bring", 200)]
    assert "no open window" in dc.run_steps(dc.clean_steps([{"do": "window", "op": "switch", "app": "Spotify"}]),
                                             POLICY, FakeDesk())["said"]
    api = FakeDesk()
    assert dc.run_steps(dc.clean_steps([{"do": "window", "op": "close"}]), POLICY, api)["ok"] and api.calls == [("close", 100)]


class FakeRouter:
    def __init__(self, replies):
        self.replies, self.asked = list(replies), []

    def call(self, kind, messages, **kw):
        self.asked.append(messages[-1]["content"])
        text = self.replies.pop(0)
        if isinstance(text, Exception):
            raise text
        return type("R", (), {"text": text})()


def test_the_decision_for_real_desktop_is_checked_for_shape_before_anyone_runs_it():
    r = FakeRouter(['{"action":"desktop","steps":[{"do":"open","app":"Google Chrome"},{"do":"keys","keys":"ctrl+l"},'
                    '{"do":"type","text":"fireworks ai"},{"do":"keys","keys":"enter"}]}'])
    got = interpret_real(r, "open chrome and search for fireworks ai", None, "Notepad")
    assert got["action"] == "desktop" and [s["do"] for s in got["steps"]] == ["open", "keys", "type", "keys"]
    assert "Window in front now: Notepad" in r.asked[0]
    bad_then_good = FakeRouter(['{"action":"desktop","steps":[{"do":"shell","cmd":"del *"}]}', '{"action":"cannot","why":"x"}'])
    assert interpret_real(bad_then_good, "delete everything")["action"] == "cannot"
    assert interpret_real(FakeRouter(['{"action":"task","text":"add 2 and 2"}']), "add two and two") == {"action": "go", "text": "add 2 and 2"}
    assert interpret_real(FakeRouter([RuntimeError("down")]), "open chrome") == {"action": "unknown"}
    assert interpret_real(FakeRouter(["no json", "still none"]), "open chrome") == {"action": "unknown"}


def test_the_words_that_switch_the_mode():
    assert command_of("Turn on real mode.") == ("real", "on") and command_of("turn real desktop mode off") == ("real", "off")
    assert command_of("open the real estate page")[0] == "task"


def test_the_browser_with_no_name_is_this_computers_own():
    assert dc.browser_from_id("BraveHTML") == "Brave" and dc.browser_from_id("MSEdgeHTM") == "Microsoft Edge"
    assert dc.browser_from_id("FirefoxURL-308046B0AF4A39CB") == "Firefox" and dc.browser_from_id("") == ""
    assert dc.is_browser_word("my browser") and dc.is_browser_word("the Browser") and not dc.is_browser_word("Brave")
    api = FakeDesk(apps={"Brave": "id:Brave", "Microsoft Edge": "id:Edge"})
    api.default_browser = lambda: "Brave"
    assert dc.run_steps(dc.clean_steps([{"do": "open", "app": "Browser"}]), POLICY, api)["ok"] and api.calls == [("launch", "id:Brave")]
    api = FakeDesk(apps={"Brave": "id:Brave", "Microsoft Edge": "id:Edge"})
    api.default_browser = lambda: ""
    assert dc.run_steps(dc.clean_steps([{"do": "open", "app": "the browser"}]), POLICY, api)["ok"] and api.calls == [("launch", "id:Edge")]


@pytest.mark.parametrize("said,steps", [
    ("Close this window.", [{"do": "window", "op": "close"}]), ("New tab.", [{"do": "keys", "keys": "ctrl+t"}]),
    ("Scroll down.", [{"do": "scroll", "dir": "down", "amount": 3}]), ("Go back", [{"do": "keys", "keys": "alt+left"}]),
    ("Switch to Notepad.", [{"do": "window", "op": "switch", "app": "notepad"}]),
    ("Can you open file explorer please", [{"do": "open", "app": "file explorer"}]),
    ("open the calculator", [{"do": "open", "app": "calculator"}]), ("Press enter", [{"do": "keys", "keys": "enter"}]),
    ("Mirx, type Dear Sam", [{"do": "type", "text": "Dear Sam"}]),
])
def test_one_plain_command_needs_no_model(said, steps):
    assert dc.quick_plan(said) == steps


@pytest.mark.parametrize("said", ["Open the file report.txt", "open brave and search for cats", "open it",
                                  "close the door", "go to the store", "write a poem about cats", "start the timer",
                                  "Open Notepad and write hello", "what a nice day", ""])
def test_anything_more_goes_to_the_model(said):
    assert dc.quick_plan(said) is None


def test_an_app_that_is_open_already_is_brought_forward_not_started_twice():
    api = FakeDesk()
    got = dc.run_steps(dc.clean_steps([{"do": "open", "app": "notepad"}, {"do": "type", "text": "hi"}]), POLICY, api)
    assert got["ok"] and api.calls == [("bring", 200), ("type", "hi")]


def test_the_window_in_front_can_be_taken_and_is_given_back():
    from mirx.agents.windows import WindowsAgent
    a = WindowsAgent()
    assert 4242 not in a.owned
    assert a.adopt_front(4242, "File  Explorer", 77) == "file explorer"
    assert a.owned[4242] == "file explorer" and 4242 in a.adopted and a._active == 4242 and 77 in a.allowed_pids
    assert "file explorer" in a.allowed_apps
    a.owned[1] = "notepad"                                        # a window of its own stays its own
    a.release_adopted()
    assert 4242 not in a.owned and not a.adopted and a.owned == {1: "notepad"}
    assert "file explorer" not in a.allowed_apps and {"notepad", "calculator", "paint"} <= a.allowed_apps


def test_the_planner_is_told_what_real_desktop_means():
    from mirx.planner import system_prompt
    said = system_prompt({"app": "File Explorer", "elements": {"#1": "ListItem: Downloads"}, "text": "x"}, "windows-real")
    assert "Real desktop (Windows)" in said and "window that is in front" in said and "the allowed apps are Notepad" not in said
    assert "the allowed apps are Notepad" in system_prompt({"app": "Notepad", "elements": {}, "text": "x"}, "windows")


def test_a_particular_thing_in_the_window_in_front_is_its_own_answer():
    got = interpret_real(FakeRouter(['{"action":"here","text":"click Downloads"}']), "click on downloads", None, "File Explorer")
    assert got == {"action": "go", "text": "click Downloads"}             # the older name for the same thing
    got = interpret_real(FakeRouter(['{"action":"go","text":"order a pack of AA batteries on Amazon"}']),
                         "go on amazon and order a pack of double a batteries", None, "Chrome")
    assert got == {"action": "go", "text": "order a pack of AA batteries on Amazon"}


class _Ctl:
    def __init__(self, name, aid=""):
        self.name, self.aid = name, aid

    def window_text(self):
        return self.name

    def automation_id(self):
        return self.aid


def test_the_title_bar_is_not_part_of_a_task_in_the_persons_window():
    from mirx.agents.windows import _window_chrome
    assert _window_chrome(_Ctl("System"), "MenuItem") and _window_chrome(_Ctl("Minimize Calculator", "Minimize"), "Button")
    assert _window_chrome(_Ctl("Maximize Calculator", "Maximize"), "Button") and _window_chrome(_Ctl("Close Calculator", "Close"), "Button")
    assert not _window_chrome(_Ctl("Close Navigation", "TogglePaneButton"), "Button")       # a button of the app itself
    assert not _window_chrome(_Ctl("Seven", "num7Button"), "Button") and not _window_chrome(_Ctl("File"), "MenuItem")
    assert not _window_chrome(_Ctl("Clear"), "Button") and not _window_chrome(_Ctl("Close tab", "CloseTab"), "Button")


def test_a_task_in_the_window_in_front_opens_no_app():
    from mirx.agents.windows import WindowsAgent
    from mirx.commands import parse
    a = WindowsAgent()
    a.adopt_front(4242, "Brave")
    with pytest.raises(RuntimeError, match="window in front only"):
        a.act(parse('open "Calculator"'))
