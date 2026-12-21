"""Round 2 audit fixes in src/mirx/agents: pay verb, fail-closed dialog guard, install hints,
picture-mode refusals, scroll refusal, MIRX_LIVE on Mac, Go-to-Folder save navigation, neutral
wording, docstrings, and the helpers that had no tests."""

from __future__ import annotations

import pathlib
import sys
import types

import pytest

from mirx.commands import parse

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent / "mac"))
from fake_ax import CMD_FLAG, FakeBackend, FakeEl  # noqa: E402


# ---------- windows: pay verb, dialog fail-closed, install hint, scroll, type in picture mode ----------

class _Ctl:
    def __init__(self, text="", aid="", value=""):
        self._text, self._aid = text, aid
        self.iface_value = type("V", (), {"CurrentValue": value})()
        self.clicked = False
        self.invoked = False
        self.element_info = type("EI", (), {"control_type": "Edit"})()

    def window_text(self):
        return self._text

    def automation_id(self):
        return self._aid

    def invoke(self):
        self.invoked = True

    def click_input(self):
        self.clicked = True


class _Win:
    def __init__(self, controls):
        self.controls = controls
        self.focused = False

    def descendants(self):
        return list(self.controls)

    def set_focus(self):
        self.focused = True


def _text_agent(controls, owned=None):
    from mirx.agents import windows as W
    agent = W.WindowsAgent()
    win = _Win(controls)
    agent._active_hwnd = lambda: 999
    agent._wrapper = lambda h: win
    agent.is_allowed = lambda h: True
    agent.owned = {999: "notepad"} if owned is None else owned
    agent._refs = {f"#{i + 1}": (999, c, "Button") for i, c in enumerate(controls)}
    return agent, win


def test_windows_pay_verb_clicks_like_send():
    btn = _Ctl("Send", "1")
    agent, win = _text_agent([btn])
    agent.act(parse("pay #1"))
    assert btn.invoked


def test_windows_pay_verb_in_picture_mode(monkeypatch):
    from mirx.agents import windows as W
    clicks = []
    fake = types.ModuleType("pywinauto")
    fake.mouse = types.SimpleNamespace(click=lambda **kw: clicks.append(kw))
    monkeypatch.setitem(sys.modules, "pywinauto", fake)
    agent = W.WindowsAgent(observe="image")
    agent.owned = {999: "notepad"}
    agent._last_size = (100, 100)
    agent._picture_rect = (10, 20, 100, 100)
    win = _Win([])
    agent._active_hwnd = lambda: 999
    agent._wrapper = lambda h: win
    agent.act(parse("pay 5,7"))
    assert clicks == [{"button": "left", "coords": (15, 27)}]


def test_windows_picture_mode_type_is_a_clear_refusal():
    from mirx.agents import windows as W
    agent = W.WindowsAgent(observe="image")
    with pytest.raises(RuntimeError, match="picture mode only supports"):
        agent.act(parse('type #1 "hi"'))


def test_windows_dialog_without_a_readable_file_field_fails_closed():
    agent, _win = _text_agent([])
    agent.owned = {}                              # active window is a dialog, not an owned app
    dialog = _Win([])                             # no Edit control: _file_field returns None
    with pytest.raises(RuntimeError, match="cannot read this dialog"):
        agent._guard_file_dialog(dialog, parse("press enter"), 999)
    with pytest.raises(RuntimeError, match="cannot read this dialog"):
        agent._guard_file_dialog(dialog, parse('type #1 "C:\\repo\\runs\\x.txt"'), 999)
    cancel = _Ctl("Cancel", "2")
    agent._refs["#3"] = (999, cancel, "Button")
    agent._guard_file_dialog(dialog, parse("click #3"), 999)      # Cancel is still allowed


def test_windows_scroll_is_refused_not_ignored():
    agent, _win = _text_agent([])
    with pytest.raises(RuntimeError, match="scroll is not supported by this agent"):
        agent.act(parse("scroll down"))


def test_windows_launch_oserror_names_the_app_to_install(monkeypatch):
    from mirx.agents import windows as W
    monkeypatch.setattr(W, "_enum_visible", lambda: [])
    monkeypatch.setattr(W.subprocess, "Popen", lambda *a, **k: (_ for _ in ()).throw(FileNotFoundError("nope")))
    with pytest.raises(RuntimeError, match="install Notepad"):
        W.WindowsAgent().launch("notepad")


def test_windows_live_env_switch(monkeypatch):
    from mirx.agents import windows as W
    monkeypatch.setenv("MIRX_LIVE", "0")
    assert W.WindowsAgent().live_enabled is False
    monkeypatch.setenv("MIRX_LIVE", "1")
    assert W.WindowsAgent().live_enabled is True
    assert W.WindowsAgent(live=False).live_enabled is False


# ---------- linux: install hint, scroll refusal (LinuxAgent built with sys.platform patched) ----------

def _linux_agent(monkeypatch):
    from mirx.agents import linux as L
    monkeypatch.setattr(sys, "platform", "linux")
    return L.LinuxAgent()


def test_linux_launch_oserror_names_the_app_to_install(monkeypatch):
    from mirx.agents import linux as L
    agent = _linux_agent(monkeypatch)
    monkeypatch.setattr(L.subprocess, "Popen",
                        lambda *a, **k: (_ for _ in ()).throw(FileNotFoundError("nope")))
    with pytest.raises(RuntimeError, match="install gedit"):
        agent.launch("gedit")


def test_linux_scroll_is_refused_not_ignored(monkeypatch):
    agent = _linux_agent(monkeypatch)
    agent._alive_pids = lambda: [1]
    agent._active_pid = lambda: 1
    agent.is_allowed = lambda pid: True
    agent._find_app = lambda pid: None
    with pytest.raises(RuntimeError, match="scroll is not supported by this agent"):
        agent.act(parse("scroll down"))


# ---------- browser: mod mapping, missing office error ----------

def test_browser_mod_chord_uses_host_modifier(monkeypatch):
    from mirx.agents import browser as B
    monkeypatch.setattr(sys, "platform", "darwin")
    assert B._chord("mod+a") == "Meta+a"
    assert B._chord("cmd+s") == "Meta+s"
    assert B._chord("command+s") == "Meta+s"
    assert B._chord("meta+s") == "Meta+s"
    assert B._host_system() == "mac"
    monkeypatch.setattr(sys, "platform", "linux")
    assert B._chord("mod+a") == "Control+a"
    assert B._host_system() == "linux"
    monkeypatch.setattr(sys, "platform", "win32")
    assert B._chord("mod+a") == "Control+a"
    assert B._host_system() == "windows"


@pytest.mark.browser
def test_browser_missing_office_names_the_start_command():
    import socket
    from mirx.agents.browser import BrowserAgent
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    with pytest.raises(RuntimeError, match="python -m mirx.server.practice --port"):
        BrowserAgent(base_url=f"http://127.0.0.1:{port}")


# ---------- screenshot helpers ----------

def _png(w=64, h=64):
    from io import BytesIO
    from PIL import Image
    buf = BytesIO()
    Image.new("RGB", (w, h), "white").save(buf, format="PNG")
    return buf.getvalue()


class _LocateRouter:
    def __init__(self, answers):
        self.answers = list(answers)
        self.calls = 0

    def stream_json(self, messages, parse, **kw):
        self.calls += 1
        return parse(self.answers.pop(0) if self.answers else '{"not_found": true}')


def test_locate_checked_second_locate_only_when_risky():
    from mirx.agents.screenshot import locate_checked
    png = _png()
    r1 = _LocateRouter(['{"x": 500, "y": 500}'])
    assert locate_checked(r1, png, "Save", risky=False) == {"x": 500, "y": 500}
    assert r1.calls == 1
    r2 = _LocateRouter(['{"x": 500, "y": 500}', '{"x": 510, "y": 505}'])
    assert locate_checked(r2, png, "Save", risky=True) == {"x": 510, "y": 505}
    assert r2.calls == 2
    r3 = _LocateRouter(['{"x": 100, "y": 100}', '{"x": 900, "y": 900}'])
    assert locate_checked(r3, png, "Delete", risky=True) == {"not_found": True}


def test_point_of_and_half_png():
    from mirx.agents.screenshot import half_png, point_of, point_px
    assert point_of({"box": [100, 200, 300, 400]}) == (200.0, 300.0)
    assert point_of({"start": {"x": 10, "y": 20}, "end": {"x": 30, "y": 40}}) == (10, 20)
    assert point_of({"not_found": True}) is None
    assert point_px({"x": 500, "y": 250}, (400, 800)) == (200, 200)
    small = half_png(_png(64, 48))
    from io import BytesIO
    from PIL import Image
    assert Image.open(BytesIO(small)).size == (32, 24)
    assert half_png(_png(8, 8)) is None


def test_parse_screen_caps_controls_and_text():
    from mirx.agents.screenshot import SYSTEM, parse_screen
    controls = ",".join(f'{{"label": "B{i}", "x": {i}, "y": {i}}}' for i in range(20))
    obs = parse_screen('{"app": "A", "controls": [' + controls + '], "text": "' + "x" * 500 + '"}')
    assert len(obs["elements"]) == 16 and len(obs["text"]) == 400
    assert "y < 720" not in SYSTEM and "max 400 chars" in SYSTEM


# ---------- mac_ocr / mac_takeover / linux_dota helpers ----------

def test_mac_ocr_find_text_and_item_center():
    from mirx.agents.mac_ocr import find_text, item_center
    items = [{"text": "Clock", "x": 10, "y": 20, "w": 30, "h": 10},
             {"text": "World Clock", "x": 0, "y": 0, "w": 10, "h": 10}]
    assert find_text(items, "clock")["text"] == "Clock"
    assert find_text(items, "world")["text"] == "World Clock"
    assert find_text(items, "Weather") is None
    assert item_center(items[0]) == (25.0, 25.0)


def test_mac_takeover_is_mirx_event():
    from mirx.agents import mac_ax as AX
    from mirx.agents.mac_takeover import is_mirx_event
    assert is_mirx_event(AX.MIRX_EVENT_TAG) is True
    assert is_mirx_event(0) is False and is_mirx_event(None) is False


def test_linux_dota_parse_point():
    from mirx.agents.linux_dota import parse_point
    assert parse_point("10,20") == (10, 20)
    assert parse_point(" 10 20 ") == (10, 20)
    assert parse_point("-5,6") == (-5, 6)
    assert parse_point("abc") is None


# ---------- mac: MIRX_LIVE, close stops takeover, Go-to-Folder save, scroll refusal, docstrings ----------

def _mac_agent(**kw):
    from mirx.agents import mac as M
    backend = FakeBackend()
    agent = M.MacAgent(backend=backend, **kw)
    agent._sleep = lambda _s: None
    return agent, backend


def test_mac_live_env_switch(monkeypatch):
    from mirx.agents import mac as M
    monkeypatch.setenv("MIRX_LIVE", "0")
    assert M.MacAgent(backend=FakeBackend()).live_enabled is False
    monkeypatch.setenv("MIRX_LIVE", "1")
    assert M.MacAgent(backend=FakeBackend()).live_enabled is True
    assert M.MacAgent(backend=FakeBackend(), live_enabled=False).live_enabled is False


def test_mac_close_stops_the_takeover_watch_and_launch_restarts_it():
    class Watch:
        def __init__(self):
            self._thread = None
            self.stops = self.starts = 0

        def start(self):
            self.starts += 1
            self._thread = object()

        def stop(self):
            self.stops += 1
            self._thread = None

    agent, backend = _mac_agent()
    watch = Watch()
    backend.takeover = watch
    agent.act(parse('open "TextEdit"'))
    assert watch.starts == 1
    agent.close()
    assert watch.stops == 1 and watch._thread is None
    agent.act(parse('open "TextEdit"'))
    assert watch.starts == 2


def test_mac_picture_modes_refuse_scroll():
    from mirx.agents import mac as M
    for mode in ("controls", "one_call"):
        agent = M.MacAgent(backend=FakeBackend(), observe="image", picture_mode=mode)
        agent._sleep = lambda _s: None
        with pytest.raises(RuntimeError, match="scroll is not supported by this agent"):
            agent.act(parse("scroll down"))
    text_agent = M.MacAgent(backend=FakeBackend(), observe="text")
    text_agent._sleep = lambda _s: None
    with pytest.raises(RuntimeError, match="scroll is not supported by this agent"):
        text_agent.act(parse("scroll down"))


def test_mac_reset_and_close_have_real_docstrings():
    from mirx.agents import mac as M
    assert M.MacAgent.reset.__doc__ and M.MacAgent.close.__doc__


def _goto_folder_app(pid):
    """A TextEdit-like app whose cmd+s opens a real-panel save sheet with a Where popup and
    an AXBrowser; cmd+shift+g adds a Go-to-Folder sheet whose Go button sets the folder."""
    name_field = FakeEl("AXTextField", title="Save As:", value="Untitled.txt",
                        identifier="saveAsNameTextField", settable=("AXValue",), frame=(1, 1, 10, 10))
    where = FakeEl("AXPopUpButton", identifier="where popup", value="Documents", frame=(1, 2, 10, 10))
    browser = FakeEl("AXBrowser", children=[FakeEl("AXTextField", value="old.txt")])
    holder: dict = {}

    def go_to(be, _el):
        sheet = holder["sheet"]
        box = FakeEl("AXTextField", identifier="GoToFolderTextField", settable=("AXValue",),
                     frame=(1, 3, 10, 10))

        def press_go(be2, _el2):
            where.attrs["AXValue"] = pathlib.Path(str(box.attrs.get("AXValue") or "")).name
            if go_sheet in sheet.children:
                sheet.children.remove(go_sheet)

        go_sheet = FakeEl("AXSheet", children=[
            box, FakeEl("AXButton", title="Go", actions=("AXPress",), on_press=press_go)])
        holder["go_sheet"] = go_sheet
        sheet.children.append(go_sheet)

    sheet = FakeEl("AXSheet", children=[
        name_field, where, browser,
        FakeEl("AXButton", title="Save", actions=("AXPress",)),
        FakeEl("AXButton", title="Cancel", actions=("AXPress",))])
    holder["sheet"] = sheet
    window = FakeEl("AXWindow", title="Untitled", frame=(0, 0, 600, 500), wid=1000 + pid,
                    children=[FakeEl("AXScrollArea", children=[
                        FakeEl("AXTextArea", value="note", settable=("AXValue",))])])
    app = types.SimpleNamespace(pid=pid, bundle="com.apple.TextEdit", windows=[window], alive=True,
                                on_key=None, on_terminate=None, text_area=None, display=None,
                                menu_bar=None, on_calc_key=None)

    def on_key(be, p, keycode, flags):
        if keycode == 1 and flags & CMD_FLAG:
            if not any(c.role == "AXSheet" for c in window.children):
                window.children.append(sheet)
        elif keycode == 5 and flags == (CMD_FLAG | 0x020000):       # cmd+shift+g
            go_to(be, None)

    app.on_key = on_key
    return app, where, name_field


def test_mac_save_panel_outside_home_uses_go_to_folder(monkeypatch, tmp_path):
    from mirx.agents import mac as M

    class Builder:
        def __call__(self, pid):
            app, self.where, self.name_field = _goto_folder_app(pid)
            return app

    builder = Builder()
    backend = FakeBackend(builders={"com.apple.TextEdit": builder})
    agent = M.MacAgent(backend=backend)
    agent._sleep = lambda _s: None
    monkeypatch.setattr(M.pathlib.Path, "home", classmethod(lambda cls: tmp_path / "fakehome"))
    agent.act(parse('open "TextEdit"'))
    agent.act(parse("press cmd+s"))
    obs = agent.observe()
    assert "Textbox: Save As" in " ".join(obs["elements"].values())
    target = M.RUNS_DIR / "round2_go_to_folder_test.txt"
    agent.act(parse(f'type #1 "{target}"'))
    assert builder.where.attrs.get("AXValue") == target.parent.name
    assert builder.name_field.attrs.get("AXValue") == target.name


# ---------- mac_iphone: neutral wording, docstring, duration note ----------

def _phone_session():
    from mirx.agents import mac_iphone as I
    backend = types.SimpleNamespace(capture_window=lambda w: None)
    return I.IPhoneMirrorSession(backend, allow_iphone_mirror=True, confirmed=True)


def test_phone_wording_is_neutral_and_docstring_matches_ocr_default():
    from mirx.agents import mac_iphone as I
    assert "Franco" not in I.__doc__ and "Franco" not in I.PHONE_SCREEN_NOTES["disconnected"]
    assert "person at the keyboard" in I.PHONE_SCREEN_NOTES["disconnected"]
    assert "Apple Vision OCR" in I.__doc__
    assert "Franco" not in I.phone_window_candidates.__doc__


def test_phone_timer_note_takes_the_duration_from_the_screen():
    s = _phone_session()
    note = s._screen_note({"text": "Timers Recents Hours",
                           "elements": {"#1": "Button: Start recent 5 minute timer at (10,10)"}})
    assert "5 min" in note and "15 min" not in note
    note2 = s._screen_note({"text": "Timers Recents Hours", "elements": {}})
    assert "15 min" not in note2 and "Pick a duration" in note2


# ---------- round 3: dialog guard via hold/drag and picture mode ----------

def test_windows_dialog_guard_treats_hold_and_drag_as_confirming():
    outside = "C:\\Users\\Public\\Desktop\\x.txt"
    field = _Ctl("File name:", "1001", outside)
    agent, _win = _text_agent([field], owned={})
    dialog = _Win([field])
    with pytest.raises(RuntimeError, match="outside"):
        agent._guard_file_dialog(dialog, parse("hold enter 500"), 999)
    agent._guard_file_dialog(dialog, parse("hold tab 500"), 999)      # navigation key: allowed
    with pytest.raises(RuntimeError, match="outside"):
        agent._guard_file_dialog(dialog, parse("drag #1 #1"), 999)
    no_field = _Win([])
    with pytest.raises(RuntimeError, match="cannot read this dialog"):
        agent._guard_file_dialog(no_field, parse("hold enter 500"), 999)
    with pytest.raises(RuntimeError, match="cannot read this dialog"):
        agent._guard_file_dialog(no_field, parse("drag 1,1 2,2"), 999)


def test_windows_picture_mode_calls_the_dialog_guard():
    from mirx.agents import windows as W
    outside = "C:\\Users\\Public\\Desktop\\x.txt"
    field = _Ctl("File name:", "1001", outside)
    win = _Win([field])
    agent = W.WindowsAgent(observe="image")
    agent.owned = {}
    agent._active_hwnd = lambda: 999
    agent._wrapper = lambda h: win
    agent._last_size = (100, 100)
    agent._picture_rect = (0, 0, 100, 100)
    with pytest.raises(RuntimeError, match="outside"):
        agent.act(parse("click 5,5"))
    with pytest.raises(RuntimeError, match="outside"):
        agent.act(parse("drag 1,1 2,2"))


def test_mac_goto_folder_requires_an_allowed_chord(monkeypatch):
    from mirx.agents import mac as M
    agent, backend = _mac_agent()
    agent._sheet_el = FakeEl("AXSheet")
    monkeypatch.setattr(M, "chord_allowed", lambda *a, **k: False)
    assert agent._sheet_goto_folder(pathlib.Path("/tmp/somewhere")) is False
    assert not any(e[0] == "key" for e in backend.events)
    from mirx.agents.guards import chord_allowed
    assert chord_allowed("cmd+shift+g", "mac") is True


def test_mock_desktop_rejects_unknown_windows_and_records_pay():
    from mirx.agents.mock import MockDesktop
    desk = MockDesktop()
    assert desk.is_allowed(MockDesktop.WINDOW_ID) is True
    assert desk.is_allowed(0) is False and desk.is_allowed(999) is False
    desk.act(parse('open "Mail"'))
    desk.act(parse("pay #3"))
    assert desk.sent == ["Mail"]


def test_mac_picture_refusal_message_names_pay():
    from mirx.agents import mac as M
    for mode in ("controls", "one_call"):
        agent = M.MacAgent(backend=FakeBackend(), observe="image", picture_mode=mode)
        with pytest.raises(RuntimeError, match="pay"):
            agent.act(parse("hold ctrl 100"))
