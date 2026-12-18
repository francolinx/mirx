"""Save-path guard and Calculator identification for the Windows agent (offline, fake controls)."""

import sys

import pytest

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Windows agent module needs win32")

from fleetdive.agents import windows as W  # noqa: E402
from fleetdive.commands import parse  # noqa: E402


def test_save_path_must_resolve_inside_runs(tmp_path):
    runs = tmp_path / "runs"
    assert W.save_path_allowed(str(runs / "note.txt"), runs)
    assert W.save_path_allowed(str(runs / "sub" / "a.txt"), runs)
    assert not W.save_path_allowed(str(tmp_path / "elsewhere.txt"), runs)
    assert not W.save_path_allowed(str(runs / ".." / "escape.txt"), runs)
    assert not W.save_path_allowed("note.txt", runs)                 # relative: folder unknown
    assert not W.save_path_allowed(r"\\server\share\x.txt", runs)
    assert not W.save_path_allowed("", runs)
    assert not W.save_path_allowed(r"C:\Users\Public\Desktop\x.txt", runs)


class FakeCtl:
    def __init__(self, text="", aid="", value=""):
        self._text, self._aid = text, aid
        self.iface_value = type("V", (), {"CurrentValue": value})()
        self.clicked = False
        self.element_info = type("EI", (), {"control_type": "Edit"})()

    def window_text(self):
        return self._text

    def automation_id(self):
        return self._aid

    def invoke(self):
        self.clicked = True


class FakeDialog:
    def __init__(self, field):
        self.field = field

    def descendants(self, control_type=None):
        return [self.field] if self.field else []


def dialog_agent(field_value):
    agent = W.WindowsAgent()
    field = FakeCtl("File name:", "1001", field_value)
    save, cancel = FakeCtl("Save", "1"), FakeCtl("Cancel", "2")
    dlg = 999
    agent._active_hwnd = lambda: dlg
    agent._wrapper = lambda h: FakeDialog(field)
    agent.is_allowed = lambda h: True
    agent._refs = {"#1": (dlg, field, "Edit"), "#2": (dlg, save, "Button"), "#3": (dlg, cancel, "Button")}
    return agent, save, cancel


def test_typing_a_path_outside_runs_into_a_file_dialog_is_refused(tmp_path):
    agent, save, _ = dialog_agent("")
    with pytest.raises(RuntimeError, match="refused"):
        agent.act(parse(f'type #1 "{tmp_path / "stray.txt"}"'))
    with pytest.raises(RuntimeError, match="refused"):
        agent.act(parse('type #1 "Hello from Fleetdive.txt"'))       # relative name: refused too


def test_confirming_a_dialog_whose_path_is_outside_runs_is_refused(tmp_path):
    agent, save, cancel = dialog_agent(str(tmp_path / "stray.txt"))
    with pytest.raises(RuntimeError, match="outside"):
        agent.act(parse("click #2"))
    assert not save.clicked
    with pytest.raises(RuntimeError, match="outside"):
        agent.act(parse("press enter"))
    agent.act(parse("click #3"))                                     # Cancel is always allowed
    assert cancel.clicked


def test_confirming_a_path_inside_runs_is_allowed():
    agent, save, _ = dialog_agent(str(W.RUNS_DIR / "ok.txt"))
    agent.act(parse("click #2"))
    assert save.clicked


def test_calculator_needs_the_calculator_process_not_just_the_frame_host():
    frame = {"hwnd": 1, "pid": 10, "title": "Calculator"}
    exes = {10: "applicationframehost.exe", 20: "calculatorapp.exe", 30: "notepad.exe"}
    exe_of = exes.get
    assert W.identify(frame, "calculator", exe_of, lambda h: {10, 20})
    assert not W.identify(frame, "calculator", exe_of, lambda h: {10})           # bare frame host
    assert not W.identify(frame, "calculator", exe_of, lambda h: {10, 30})       # hosts something else
    other = {"hwnd": 2, "pid": 10, "title": "Settings"}
    assert not W.identify(other, "calculator", exe_of, lambda h: {10, 20})       # not titled Calculator
    assert not W.identify(frame, "paint", exe_of, lambda h: {10, 20})
    assert W.identify({"hwnd": 3, "pid": 30, "title": "x - Notepad"}, "notepad", exe_of, lambda h: set())
    assert "applicationframehost.exe" not in W.APP_EXE.values()


def test_a_split_button_open_is_guarded_like_save(tmp_path):
    agent, _, _ = dialog_agent(str(tmp_path / "outside.txt"))
    split_open = FakeCtl("Open", "1")
    agent._refs["#4"] = (999, split_open, "SplitButton")
    with pytest.raises(RuntimeError, match="outside"):
        agent.act(parse("click #4"))
    assert not split_open.clicked


def test_keyboard_accelerators_cannot_confirm_a_dialog_outside_runs(tmp_path):
    agent, save, _ = dialog_agent(str(tmp_path / "outside.txt"))
    for keys in ("alt+s", "alt+o", "enter", "space"):
        with pytest.raises(RuntimeError, match="outside"):
            agent.act(parse(f"press {keys}"))


def test_dialog_text_is_typed_literally_not_as_key_codes():
    assert W.literal_keys("a{BACKSPACE}b~c+d") == "a{{}BACKSPACE{}}b{~}c{+}d"
    assert W.literal_keys(r"C:\repo\runs\x (1).txt") == r"C:\repo\runs\x {(}1{)}.txt"


def test_os_level_key_chords_are_refused():
    for bad in ("win+r", "lwin", "alt+tab", "ctrl+esc", "ctrl+alt+delete", "ctrl+shift+esc", "Win+D", "{LWIN}", "^{ESC}", "%{TAB}"):
        assert not W.chord_allowed(bad), bad
    for ok in ("ctrl+s", "ctrl+shift+s", "enter", "alt+f", "ctrl+o", "esc", "mod+s"):
        assert W.chord_allowed(ok), ok
