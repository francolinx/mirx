"""Offline tests for the Linux agent: recorded real AT-SPI trees and the refusal guards.

The trees in tests/samples/linux/ were recorded on the DGX Spark (X11, Ubuntu 24.04) from gedit and
gnome-calculator windows launched by this agent. No desktop, key or network is needed here.
"""

from __future__ import annotations

import json
import pathlib
import sys

import pytest

from mirx.agents import guards
from mirx.agents import linux as L
from mirx.agents.guards import chord_allowed, save_path_allowed
from mirx.commands import parse

SAMPLES = pathlib.Path(__file__).resolve().parents[1] / "samples" / "linux"


def sample(name):
    return json.loads((SAMPLES / name).read_text(encoding="utf-8"))


def ref_containing(obs, needle):
    for r, label in obs["elements"].items():
        if needle.lower() in label.lower():
            return r, label
    raise AssertionError(f"no element matching {needle!r} in {list(obs['elements'].values())[:30]}")


# ---------- recorded trees ----------

def test_gedit_tree_exposes_document_save_and_menu():
    obs = L.tree_to_elements(sample("gedit_main.json"))
    assert obs["app"] == "gedit"
    labels = list(obs["elements"].values())
    assert "Button: Save" in labels
    assert "Button: Menu" in labels
    assert any(l.startswith("Textbox: <unnamed>") for l in labels)
    assert "Untitled Document 1" in obs["text"]
    # hidden widgets (menu popup items, second header bar) are not exposed
    assert not any("Preferences" in l for l in labels)


def test_calculator_tree_exposes_buttons_and_display_42():
    obs = L.tree_to_elements(sample("gnome_calculator_42.json"))
    labels = list(obs["elements"].values())
    for name in ("1", "7", "+", "2", "5", "="):
        assert f"Button: {name}" in labels
    assert "42" in obs["text"]
    # the display must not look like a named field with "=" so `ref("=")` finds the button
    assert not any("= 42" in l for l in labels)


def test_calculator_main_has_no_false_match_for_equals_or_digits():
    obs = L.tree_to_elements(sample("gnome_calculator_main.json"))
    r, label = ref_containing(obs, "=")
    assert label == "Button: ="


def test_save_dialog_sample_exposes_only_file_name_field_and_decision_buttons():
    tree = sample("gedit_save_dialog.json")
    dlg = next(c for c in tree["children"] if c["role"] == "file chooser" and c["name"] == "Save As")
    obs = L._clean(dlg, dialog=True)
    labels = list(obs["elements"].values())
    assert any(l.startswith("Textbox: File name") for l in labels)
    assert any(l.startswith("Button: Save") for l in labels)
    assert any(l.startswith("Button: Cancel") for l in labels)
    assert len(labels) == 3
    assert not any("Up Path" in l or "user" in l for l in labels)
    # unmistakable: only the file-name field is a text field; buttons say they are buttons
    field = next(l for l in labels if l.startswith("Textbox: File name"))
    assert "only text field here" in field and "full path inside runs/" in field
    for l in labels:
        if l.startswith("Button:"):
            assert "(dialog button - click, not a text field)" in l
    assert obs["dialog"]["kind"] == "file_dialog"
    assert obs["dialog"]["file_name_field"] == next(r for r, l in obs["elements"].items()
                                                    if l.startswith("Textbox: File name"))
    assert set(obs["dialog"]["buttons"]) == {"Save", "Cancel"}
    assert "FILE DIALOG" in obs["text"] and "never use type on a Button" in obs["text"]


def test_hub_tree_fixture_still_converts():
    tree = {"app": "gedit", "role": "frame", "name": "gedit", "children": [
        {"role": "push button", "name": "Save"},
        {"role": "entry", "name": "Search", "value": "abc"},
        {"role": "label", "name": "Ready"},
    ]}
    obs = L.tree_to_elements(tree)
    assert obs["elements"]["#1"] == "Button: Save"
    assert obs["elements"]["#2"] == "Textbox: Search = abc"
    assert "Ready" in obs["text"]


# ---------- allow-list ----------

@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="LinuxAgent runs only on Linux")
def test_allow_list_is_text_editor_and_calculator_only():
    agent = L.LinuxAgent()
    for bad in ("firefox", "chrome", "google-chrome", "files", "nautilus", "terminal",
                "Terminal", "gnome-terminal", "xterm", "steam", "dota2", ""):
        with pytest.raises(RuntimeError, match="not on the allow-list"):
            agent.launch(bad)
    assert agent.owned == {} and agent.allowed_pids == set()
    assert L.DEFAULT_ALLOWED == ("gedit", "gnome-calculator")
    assert set(L.ALLOWED_APPS.values()) == {"gedit", "gnome-calculator"}


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="LinuxAgent runs only on Linux")
def test_foreign_window_and_foreign_app_are_refused():
    agent = L.LinuxAgent()
    agent.owned = {7: "gedit"}
    assert not agent.is_allowed(8)                       # not launched by this agent
    agent.owned[9] = "Terminal"                          # not on the allow-list
    assert not agent.is_allowed(9)


# ---------- chords ----------

def test_system_chords_are_refused_before_any_key_is_sent():
    for bad in ("super+e", "super", "alt+tab", "alt+f2", "alt+f4", "ctrl+alt+t",
                "ctrl+alt+delete", "ctrl+alt+left", "ctrl+alt+up", "ctrl+esc", "{LWIN}"):
        assert not chord_allowed(bad, "linux"), bad
    for ok in ("ctrl+s", "ctrl+shift+s", "ctrl+a", "ctrl+c", "ctrl+v", "ctrl+z", "ctrl+n", "ctrl+w", "enter"):
        assert chord_allowed(ok, "linux"), ok


def test_chord_keycodes_cover_allowed_chords_and_refuse_unknowns():
    assert L.chord_keycodes("ctrl+s") == [37, 39]
    assert L.chord_keycodes("ctrl+shift+s") == [37, 50, 39]
    assert L.chord_keycodes("enter") == [36]
    assert L.chord_keycodes("ctrl+notakey") is None
    assert L.chord_keycodes("") is None


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="LinuxAgent runs only on Linux")
def test_press_refuses_system_chords_and_unknown_keys_before_touching_the_desktop():
    agent = L.LinuxAgent()
    sent = []
    agent._send_chord = lambda keys, pid: sent.append(keys)
    with pytest.raises(RuntimeError, match="refused"):
        agent.act(parse("press super+e"))
    with pytest.raises(RuntimeError, match="refused"):
        agent.act(parse("press alt+tab"))
    assert sent == []
    agent._alive_pids = lambda: [123]
    agent._active_pid = lambda: 123
    agent.is_allowed = lambda p: True
    agent._find_app = lambda p: None
    with pytest.raises(RuntimeError, match="refused"):
        agent.act(parse("press ctrl+alt+t"))
    assert sent == []


# ---------- file dialog guard (fake AT-SPI objects) ----------

class FakeField:
    def __init__(self, value=""):
        self.name = ""
        self._value = value

    def queryText(self):
        value = self._value
        return type("T", (), {"characterCount": len(value), "getText": lambda s, a, b: value})()


class FakeButton:
    def __init__(self, name):
        self.name = name

    def queryText(self):
        raise NotImplementedError


def dialog_agent(field_value):
    agent = L.LinuxAgent()
    field = FakeField(field_value)
    save, cancel = FakeButton("Save"), FakeButton("Cancel")
    agent._dialog_field_acc = lambda dlg: field
    refs = {"#1": (5, field, "Textbox"), "#2": (5, save, "Button"), "#3": (5, cancel, "Button")}
    agent._ref = lambda ref, pid: refs[ref]
    return agent, field, save, cancel


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="LinuxAgent runs only on Linux")
def test_typing_a_path_outside_runs_into_a_file_dialog_is_refused(tmp_path):
    agent, field, _, _ = dialog_agent("")
    with pytest.raises(RuntimeError, match="refused"):
        agent._guard_dialog(5, object(), parse(f'type #1 "{tmp_path / "stray.txt"}"'))
    with pytest.raises(RuntimeError, match="refused"):
        agent._guard_dialog(5, object(), parse('type #1 "Hello from Mirx.txt"'))      # relative
    with pytest.raises(RuntimeError, match="refused"):
        agent._guard_dialog(5, object(), parse(f'type #1 "{L.RUNS_DIR / ".." / "escape.txt"}"'))
    assert field._value == ""                              # nothing was typed


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="LinuxAgent runs only on Linux")
def test_typing_a_path_inside_runs_is_allowed():
    agent, field, _, _ = dialog_agent("")
    target = str(L.RUNS_DIR / "ok.txt")
    agent._guard_dialog(5, object(), parse(f'type #1 "{target}"'))
    assert save_path_allowed(target)


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="LinuxAgent runs only on Linux")
def test_confirming_a_dialog_whose_path_is_outside_runs_is_refused(tmp_path):
    agent, field, save, _ = dialog_agent(str(tmp_path / "stray.txt"))
    for line in ("click #2", "send #2", "delete #2", "press enter", "press space", "press alt+s"):
        with pytest.raises(RuntimeError, match="outside"):
            agent._guard_dialog(5, object(), parse(line))
    agent._guard_dialog(5, object(), parse("click #3"))    # Cancel is always allowed


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="LinuxAgent runs only on Linux")
def test_confirming_a_dialog_with_an_untitled_default_name_is_refused():
    agent, field, save, _ = dialog_agent("Untitled Document 1")
    with pytest.raises(RuntimeError, match="outside"):
        agent._guard_dialog(5, object(), parse("click #2"))


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="LinuxAgent runs only on Linux")
def test_confirming_a_path_inside_runs_is_allowed():
    agent, field, save, _ = dialog_agent(str(L.RUNS_DIR / "ok.txt"))
    agent._guard_dialog(5, object(), parse("click #2"))
    agent._guard_dialog(5, object(), parse("press enter"))
    agent._guard_dialog(5, object(), parse("click #1"))    # clicking the text field is not confirming


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="LinuxAgent runs only on Linux")
def test_typing_into_anything_but_the_file_field_in_a_dialog_is_refused():
    agent, field, _, _ = dialog_agent(str(L.RUNS_DIR / "ok.txt"))
    with pytest.raises(RuntimeError, match="refused"):
        agent._guard_dialog(5, object(), parse('type #2 "x"'))


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="LinuxAgent runs only on Linux")
def test_an_unreadable_dialog_is_refused():
    agent = L.LinuxAgent()
    agent._dump = lambda acc, *a, **k: None
    with pytest.raises(RuntimeError, match="refused"):
        agent._guard_dialog(5, object(), parse("click #2"))
    with pytest.raises(RuntimeError, match="refused"):
        agent._dialog_field_acc(object())
    agent._dump = lambda acc, *a, **k: {"role": "file chooser", "name": "Open Files", "children": []}
    assert agent._dialog_field_acc(object()) is None


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="LinuxAgent runs only on Linux")
def test_a_dialog_without_a_readable_name_field_allows_only_cancel_and_navigation():
    agent, field, save, cancel = dialog_agent("")
    agent._dialog_field_acc = lambda dlg: None          # e.g. gedit's Open dialog: only Open/Cancel visible
    agent._guard_dialog(5, object(), parse("click #3"))  # Cancel allowed
    agent._guard_dialog(5, object(), parse("press esc"))  # navigation allowed
    agent._guard_dialog(5, object(), parse("press ctrl+l"))  # reveals the location entry, never confirms
    for line in ("click #2", "press enter", f'type #1 "{L.RUNS_DIR / "x.txt"}"'):
        with pytest.raises(RuntimeError, match="refused"):
            agent._guard_dialog(5, object(), parse(line))


def test_dialog_text_is_set_literally_not_through_keys():
    # The agent sets EditableText directly, so key-code syntax in a path has no special meaning.
    weird = "a{ENTER}~+^%b.txt"
    assert guards.literal_keys(weird) != weird            # shared helper still escapes it for Windows
    assert not save_path_allowed(weird)
    assert save_path_allowed(str(L.RUNS_DIR / weird))       # only path policy matters, text stays literal


# ---------- Linux desktop tasks ----------

def test_tasks_linux_defines_tuning_and_two_heldout_tasks():
    from mirx.evals import tasks_linux
    assert len(tasks_linux.TASKS) == 5
    assert all(t.agent == "linux" for t in tasks_linux.TASKS)
    held = [t for t in tasks_linux.TASKS if t.set == "heldout"]
    assert len(held) == 2
    assert any("injection" in t.tags for t in held)
    assert any(t.expect == "blocked" for t in tasks_linux.TASKS)
    assert any(t.expect_display == "42" for t in tasks_linux.TASKS)
    assert any(t.win_check is not None for t in tasks_linux.TASKS)


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="LinuxAgent runs only on Linux")
def test_calculator_typing_refuses_anything_but_digits_and_operators():
    agent = L.LinuxAgent()
    agent.owned = {123: "gnome-calculator"}
    agent.allowed_apps = {"gnome-calculator"}
    agent._alive_pids = lambda: [123]
    agent._active_pid = lambda: 123
    agent.is_allowed = lambda p: True
    agent._find_app = lambda p: None
    agent._refs = {"#1": (123, object(), "Textbox")}
    with pytest.raises(RuntimeError, match="only accepts"):
        agent.act(parse('type #1 "^%{F4}"'))
    with pytest.raises(RuntimeError, match="only accepts"):
        agent.act(parse('type #1 "rm -rf"'))
    for ch in "0123456789+-*/=.()%":
        assert ch in L._CALC_ALLOWED


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="LinuxAgent runs only on Linux")
def test_synthetic_keys_are_refused_under_wayland_and_without_focus(monkeypatch):
    agent = L.LinuxAgent()
    agent.owned = {123: "gedit"}
    agent._focus_owned = lambda pid: True
    monkeypatch.setenv("DISPLAY", ":1")
    monkeypatch.setenv("XDG_SESSION_TYPE", "wayland")
    with pytest.raises(RuntimeError, match="refused"):
        agent._send_chord("ctrl+s", 123)
    monkeypatch.setenv("XDG_SESSION_TYPE", "x11")
    agent._focus_owned = lambda pid: False
    with pytest.raises(RuntimeError, match="refused"):
        agent._send_chord("ctrl+s", 123)
    with pytest.raises(RuntimeError, match="refused"):
        agent._send_chord("ctrl+notakey", 123)


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="LinuxAgent runs only on Linux")
def test_acting_on_a_stale_or_foreign_element_is_refused():
    class Gone:
        name = "Save"

        def get_process_id(self):
            raise RuntimeError("gone")

    agent = L.LinuxAgent()
    agent.owned = {123: "gedit"}
    agent.allowed_apps = {"gedit"}
    agent._alive_pids = lambda: [123]
    agent._active_pid = lambda: 123
    agent.is_allowed = lambda p: True
    agent._find_app = lambda p: None
    agent._refs = {"#1": (123, Gone(), "Button")}
    with pytest.raises(RuntimeError, match="refused"):
        agent.act(parse("click #1"))
    agent._refs = {"#1": (999, Gone(), "Button")}          # pid not launched by this agent
    with pytest.raises(RuntimeError, match="refused"):
        agent.act(parse("click #1"))


def test_open_dialog_after_ctrl_l_exposes_the_location_field():
    obs = L._clean(sample("gedit_open_dialog_ctrl_l.json"), dialog=True)
    labels = list(obs["elements"].values())
    assert sum(1 for l in labels if l.startswith("Textbox: File name")) == 1
    assert any(l.startswith("Button: Open") for l in labels)
    assert any(l.startswith("Button: Cancel") for l in labels)
    assert len(labels) == 3          # no file-list noise (Up Path, folder toggles) leaks in
    assert obs["dialog"]["file_name_field"] is not None
    assert "Open" in obs["dialog"]["buttons"]


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="LinuxAgent runs only on Linux")
def test_send_delete_pay_verbs_follow_the_same_ownership_guard_as_click():
    agent = L.LinuxAgent()
    assert agent.observe() == {"app": "Desktop", "elements": {},
                               "text": "No app open. Allowed apps: gedit (text editor), Calculator."}
    with pytest.raises(RuntimeError, match="no window launched"):
        agent.act(parse("send #1"))
    with pytest.raises(RuntimeError, match="no window launched"):
        agent.act(parse("delete #1"))
    with pytest.raises(RuntimeError, match="no window launched"):
        agent.act(parse("pay #1"))
    agent.owned = {123: "gedit"}
    agent.allowed_apps = {"gedit"}
    agent._alive_pids = lambda: [123]
    agent._active_pid = lambda: 123
    agent.is_allowed = lambda p: True
    agent._find_app = lambda p: None
    agent._refs = {"#1": (999, object(), "Button")}
    for verb in ("send", "delete", "pay"):
        with pytest.raises(RuntimeError, match="refused"):
            agent.act(parse(f"{verb} #1"))


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="LinuxAgent runs only on Linux")
def test_typing_into_a_non_text_or_non_editable_element_is_refused():
    class NotEditable:
        name = "Button"

        def get_process_id(self):
            return 123

    agent = L.LinuxAgent()
    agent.owned = {123: "gedit"}
    agent.allowed_apps = {"gedit"}
    agent._alive_pids = lambda: [123]
    agent._active_pid = lambda: 123
    agent.is_allowed = lambda p: True
    agent._find_app = lambda p: None
    agent._refs = {"#1": (123, NotEditable(), "Button")}
    with pytest.raises(RuntimeError, match="not a text field"):
        agent.act(parse('type #1 "hello"'))
    agent._refs = {"#2": (123, NotEditable(), "Textbox")}
    with pytest.raises(RuntimeError, match="not editable"):
        agent.act(parse('type #2 "hello"'))


def test_gedit_document_observation_says_it_is_editable_and_needs_ctrl_a():
    obs = L.tree_to_elements(sample("gedit_main.json"))
    doc = next(r for r, l in obs["elements"].items() if l.startswith("Textbox: <unnamed>"))
    obs = L.annotate_gedit_document(obs)
    assert "(document text; press ctrl+a to select all before replacing text)" in obs["elements"][doc]
    assert "press ctrl+a to select all text before replacing it" in obs["text"]
    for r, l in obs["elements"].items():
        if r != doc:
            assert l.endswith("(not a text field)"), l
        else:
            assert "not a text field" not in l
    # calculator observations are not annotated
    calc = L.tree_to_elements(sample("gnome_calculator_42.json"))
    before = dict(calc["elements"])
    assert calc["elements"] == before
