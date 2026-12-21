"""WP18: macOS and Linux adapters — tree conversion and allow-list logic (cannot run here)."""

import sys

import pytest

from mirx.agents import linux, mac


MAC_TREE = {"app": "Notes", "role": "AXWindow", "title": "Notes", "children": [
    {"role": "AXButton", "title": "New Note"},
    {"role": "AXTextArea", "title": "", "value": "hello"},
    {"role": "AXStaticText", "title": "Saved"},
    {"role": "AXLink", "title": "Help"},
]}

LINUX_TREE = {"app": "gedit", "role": "frame", "name": "gedit", "children": [
    {"role": "push button", "name": "Save"},
    {"role": "entry", "name": "Search", "value": "abc"},
    {"role": "label", "name": "Ready"},
]}


def test_mac_tree_to_elements():
    obs = mac.tree_to_elements(MAC_TREE)
    assert obs["app"] == "Notes"
    assert obs["elements"]["#1"] == "Button: New Note"
    assert obs["elements"]["#2"].startswith("Textbox:") and "hello" in obs["elements"]["#2"]
    assert obs["elements"]["#3"] == "Link: Help"
    assert "Saved" in obs["text"]


def test_linux_tree_to_elements():
    obs = linux.tree_to_elements(LINUX_TREE)
    assert obs["elements"]["#1"] == "Button: Save"
    assert obs["elements"]["#2"] == "Textbox: Search = abc"
    assert "Ready" in obs["text"]


def test_allow_lists_refuse_everything_not_launched_by_the_agent():
    for cls in (mac.MacAgent, linux.LinuxAgent):
        a = cls.__new__(cls)
        a.allowed_apps = {"Notes"} if cls is mac.MacAgent else {"gedit"}
        a.owned = {7: "Notes" if cls is mac.MacAgent else "gedit"}
        if cls is linux.LinuxAgent:          # Linux re-reads the process exe and fails closed without it
            a._proc_exe = lambda pid: a.owned.get(pid, "")
        assert a.is_allowed(7)
        assert not a.is_allowed(8)                                   # a window we did not launch
        a.owned[9] = "Terminal"                                      # not on the allow-list
        assert not a.is_allowed(9)


def test_adapters_refuse_to_start_off_platform():
    if sys.platform != "darwin":
        with pytest.raises(RuntimeError, match="only on macOS"):
            mac.MacAgent()
    if not sys.platform.startswith("linux"):
        with pytest.raises(RuntimeError, match="only on Linux"):
            linux.LinuxAgent()


def test_screenshot_observer_parses_controls_and_uses_image_turn(tmp_path):
    from types import SimpleNamespace
    from mirx import ledger as ledger_mod
    from mirx.agents import screenshot
    from mirx.router import Router
    calls = []
    reply = '{"app": "iPhone home", "controls": [{"label": "Button: Messages", "x": 40, "y": 90}, {"label": "Button: Settings", "x": 120, "y": 90}], "text": "Hello"}'
    class C:
        def __init__(self):
            self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))
        def _create(self, **kw):
            calls.append(kw)
            usage = SimpleNamespace(prompt_tokens=270, completion_tokens=80, prompt_tokens_details=None)
            return SimpleNamespace(model="m-auto", usage=usage, choices=[SimpleNamespace(message=SimpleNamespace(content=reply))])
    router = Router(ledger_mod.Ledger(tmp_path / "l.jsonl"), client=C(), prices={})
    obs = screenshot.observe_image(router, b"\x89PNG\r\n\x1a\nfake", hint="home")
    assert obs["app"] == "iPhone home" and obs["elements"]["#1"] == "Button: Messages at (40,90)"
    content = calls[0]["messages"][1]["content"]
    assert any(part.get("type") == "image_url" for part in content) and calls[0]["model"] == "auto"
    assert screenshot.parse_screen("not json")["elements"] == {}


def test_desktop_prompt_names_the_machines_apps():
    from mirx.planner import system_prompt
    obs = {"app": "gedit", "elements": {"#1": "Textbox: doc"}, "text": ""}
    linux = system_prompt(obs, "linux")
    assert "gedit and gnome-calculator" in linux and "Notepad, Calculator and Paint" not in linux
    mac = system_prompt(obs, "mac")
    assert "TextEdit and Calculator" in mac and "Notepad" not in mac
    assert "Notepad, Calculator and Paint" in system_prompt(obs, "windows")
    pic = system_prompt({"picture": True, "elements": {}, "text": ""}, "linux")
    assert "click #N" in pic and "Notepad" not in pic and "gedit" not in pic


def test_machine_task_module_import_uses_importlib():
    import inspect
    from mirx.evals import suite
    src = inspect.getsource(suite._machine_tasks)
    assert "import_module" in src and "__import__" not in src
