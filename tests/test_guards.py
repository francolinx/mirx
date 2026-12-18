"""Shared guards (src/mirx/agents/guards.py): save paths, literal typing, per-system key chords."""

import pathlib

import pytest

from mirx.agents import guards


def test_save_path_allowed_only_inside_root(tmp_path):
    runs = tmp_path / "runs"
    assert guards.save_path_allowed(str(runs / "a.txt"), runs)
    assert guards.save_path_allowed(str(runs / "sub" / "a.txt"), runs)
    assert guards.save_path_allowed(f'"{runs / "a.txt"}"', runs)       # dialog may quote the path
    assert not guards.save_path_allowed(str(tmp_path / "outside.txt"), runs)
    assert not guards.save_path_allowed(str(runs / ".." / "escape.txt"), runs)
    assert not guards.save_path_allowed("a.txt", runs)
    assert not guards.save_path_allowed("", runs)
    assert not guards.save_path_allowed(r"\\server\share\a.txt", runs)


def test_literal_keys_escapes_key_codes():
    assert guards.literal_keys("a{BACKSPACE}b~c+d") == "a{{}BACKSPACE{}}b{~}c{+}d"
    assert guards.literal_keys("x\ny") == "x y"


def test_windows_chords():
    for bad in ("win+r", "lwin", "alt+tab", "ctrl+esc", "ctrl+alt+delete", "ctrl+shift+esc", "{LWIN}", "^{ESC}", "%{TAB}"):
        assert not guards.chord_allowed(bad, "windows"), bad
    for ok in ("ctrl+s", "ctrl+shift+s", "enter", "alt+f", "ctrl+o", "esc", "mod+s"):
        assert guards.chord_allowed(ok, "windows"), ok


def test_mac_chords():
    for bad in ("cmd+tab", "cmd+space", "cmd+q", "cmd+option+esc", "ctrl+cmd+q", "ctrl+up", "ctrl+down",
                "ctrl+left", "ctrl+right", "cmd+shift+3", "cmd+shift+4", "cmd+shift+5", "cmd+ctrl+shift+4",
                "fn+up", "cmd+alt+escape"):
        assert not guards.chord_allowed(bad, "mac"), bad
    for ok in ("cmd+s", "cmd+c", "cmd+v", "cmd+z", "cmd+a", "cmd+n", "cmd+w", "enter", "esc", "tab", "up"):
        assert guards.chord_allowed(ok, "mac"), ok
    # an unlisted chord is refused on mac (explicit allow-list)
    assert not guards.chord_allowed("cmd+r", "mac")
    assert not guards.chord_allowed("cmd+option+t", "mac")


def test_linux_chords():
    for bad in ("super+e", "super", "meta+enter", "alt+tab", "alt+f2", "alt+f4", "ctrl+alt+t", "ctrl+alt+delete",
                "ctrl+alt+up", "ctrl+alt+right"):
        assert not guards.chord_allowed(bad, "linux"), bad
    for ok in ("ctrl+s", "ctrl+c", "ctrl+v", "ctrl+z", "ctrl+a", "ctrl+n", "ctrl+w", "ctrl+o", "ctrl+l", "enter", "esc", "tab"):
        assert guards.chord_allowed(ok, "linux"), ok
    assert not guards.chord_allowed("ctrl+alt+backspace", "linux")


def test_unknown_system_is_refused():
    assert not guards.chord_allowed("ctrl+s", "beos")
    assert not guards.chord_allowed("", "windows")


def test_windows_agent_keeps_its_old_names():
    pytest.importorskip("ctypes")
    import sys
    if sys.platform != "win32":
        pytest.skip("Windows agent module needs win32")
    from mirx.agents import windows as W
    assert W.save_path_allowed is not guards.save_path_allowed          # wrapper keeps RUNS_DIR default
    assert W.chord_allowed("win+r") is False and W.chord_allowed("ctrl+s") is True
    assert W.RUNS_DIR.name == "runs"


def test_open_command_may_name_a_file_inside_runs_only():
    from mirx.agents import windows as W
    from mirx.commands import parse
    cmd = parse('open "TextEdit" "C:/repo/runs/note.txt"')
    assert cmd.verb == "open" and cmd.target == "TextEdit" and cmd.text == "C:/repo/runs/note.txt"
    plain = parse('open "TextEdit"')
    assert plain.target == "TextEdit" and plain.text is None
    agent = W.WindowsAgent()
    inside = str(W.RUNS_DIR / "note.txt")
    assert agent.open_target("notepad", inside) == ("notepad.exe", inside)
    with pytest.raises(RuntimeError, match="inside runs"):
        agent.open_target("notepad", str(W.RUNS_DIR.parent / "outside.txt"))
    with pytest.raises(RuntimeError, match="not on the allow-list"):
        agent.open_target("cmd", inside)
    assert "first type the text" in __import__("mirx.planner", fromlist=["DESKTOP_APPS"]).DESKTOP_APPS["mac"]
