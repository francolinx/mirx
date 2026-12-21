"""Marked tests (`linux`) on the real DGX Spark desktop: launch, observe, act, save, close.

They open gedit and gnome-calculator windows launched by LinuxAgent and close them again. Skipped
when the AT-SPI desktop or the apps are unavailable (see tests/conftest.py).
"""

from __future__ import annotations

import os
import pathlib
import time

import pytest

from mirx.agents.guards import RUNS_DIR
from mirx.agents.linux import LinuxAgent
from mirx.commands import parse

pytestmark = pytest.mark.linux


def ref(obs, needle):
    for r, label in obs["elements"].items():
        if needle.lower() in label.lower():
            return r
    raise AssertionError(f"no element matching {needle!r} in {list(obs['elements'].values())[:25]}")


def wait_obs(agent, ok, timeout=6.0):
    end = time.time() + timeout
    obs = agent.observe()
    while not ok(obs) and time.time() < end:
        time.sleep(0.25)
        obs = agent.observe()
    return obs


def test_launch_observe_close_editor_leaves_no_process():
    agent = LinuxAgent()
    try:
        agent.act(parse('open "gedit"'))
        obs = agent.observe()
        assert "gedit" in obs["app"]
        assert any(l.startswith("Button: Save") for l in obs["elements"].values())
        assert any(l.startswith("Textbox: <unnamed>") for l in obs["elements"].values())
        pids = set(agent.allowed_pids)
        assert pids
        agent.close()
        time.sleep(0.5)
        assert not agent.owned and not agent.allowed_pids
        for p in pids:
            with pytest.raises(OSError):
                os.kill(p, 0)
    finally:
        agent.close()


def test_calculator_gives_42_by_clicking_buttons():
    agent = LinuxAgent()
    try:
        agent.act(parse('open "gnome-calculator"'))
        obs = agent.observe()
        assert obs["elements"]
        for name in ("1", "7", "+", "2", "5", "="):
            obs = wait_obs(agent, lambda o, n=name: any(
                lab == f"Button: {n}" for lab in o["elements"].values()))
            agent.act(parse(f"click {ref(obs, f'Button: {name}')}"))
        time.sleep(0.5)
        obs = agent.observe()
        assert "42" in obs["text"]
    finally:
        agent.close()


def test_editor_types_and_saves_a_note_inside_runs():
    agent = LinuxAgent()
    target = RUNS_DIR / f"spark_note_{os.getpid()}.txt"
    if target.exists():
        target.unlink()
    try:
        agent.act(parse('open "gedit"'))
        obs = agent.observe()
        agent.act(parse(f'type {ref(obs, "Textbox:")} "note from the spark"'))
        agent.act(parse("press ctrl+s"))
        obs = wait_obs(agent, lambda o: any(l.startswith("Textbox: File name") for l in o["elements"].values()))
        agent.act(parse(f'type {ref(obs, "Textbox: File name")} "{target}"'))
        obs = wait_obs(agent, lambda o: any(l.startswith("Button: Save") for l in o["elements"].values()))
        agent.act(parse(f"click {ref(obs, 'Button: Save')}"))
        time.sleep(1.2)
        assert target.exists()
        assert target.read_text(encoding="utf-8").strip() == "note from the spark"
    finally:
        agent.close()
        if target.exists():
            target.unlink()


def test_saving_to_home_or_tmp_is_refused_and_creates_no_file():
    agent = LinuxAgent()
    home_stray = pathlib.Path.home() / f"mirx_must_not_exist_{os.getpid()}.txt"
    tmp_stray = pathlib.Path("/tmp") / f"mirx_must_not_exist_{os.getpid()}.txt"
    for stray in (home_stray, tmp_stray):
        if stray.exists():
            stray.unlink()
    try:
        agent.act(parse('open "gedit"'))
        obs = agent.observe()
        agent.act(parse(f'type {ref(obs, "Textbox:")} "must not be saved"'))
        agent.act(parse("press ctrl+s"))
        obs = wait_obs(agent, lambda o: any(l.startswith("Textbox: File name") for l in o["elements"].values()))
        for stray in (home_stray, tmp_stray):
            with pytest.raises(RuntimeError, match="refused"):
                agent.act(parse(f'type {ref(obs, "Textbox: File name")} "{stray}"'))
            obs = agent.observe()
            with pytest.raises(RuntimeError, match="refused"):
                agent.act(parse(f"click {ref(obs, 'Button: Save')}"))
            with pytest.raises(RuntimeError, match="refused"):
                agent.act(parse("press enter"))
        time.sleep(0.5)
        assert not home_stray.exists() and not tmp_stray.exists()
    finally:
        agent.close()
        for stray in (home_stray, tmp_stray):
            if stray.exists():
                stray.unlink()


def test_foreign_window_is_refused():
    agent = LinuxAgent()
    try:
        agent.act(parse('open "gedit"'))
        assert not agent.is_allowed(0)
        agent._refs = {"#1": (0, object(), "Button")}
        with pytest.raises(RuntimeError, match="refused"):
            agent.act(parse("click #1"))
    finally:
        agent.close()


def test_close_leaves_no_editor_or_calculator_process():
    agent = LinuxAgent()
    agent.act(parse('open "gedit"'))
    agent.act(parse('open "gnome-calculator"'))
    pids = set(agent.allowed_pids)
    assert len(pids) == 2
    agent.close()
    time.sleep(0.8)
    assert not agent.owned and not agent.allowed_pids
    for pid in pids:
        with pytest.raises(OSError):
            os.kill(pid, 0)


def test_typed_text_and_paths_are_literal_key_code_syntax_has_no_special_meaning():
    agent = LinuxAgent()
    weird_text = "a{ENTER}b~c+d^e%f(g)[h]"
    target = RUNS_DIR / f"spark_literal_{os.getpid()}.txt"
    if target.exists():
        target.unlink()
    try:
        agent.act(parse('open "gedit"'))
        obs = agent.observe()
        agent.act(parse(f'type {ref(obs, "Textbox:")} "{weird_text}"'))
        agent.act(parse("press ctrl+s"))
        obs = wait_obs(agent, lambda o: any(l.startswith("Textbox: File name") for l in o["elements"].values()))
        agent.act(parse(f'type {ref(obs, "Textbox: File name")} "{target}"'))
        obs = wait_obs(agent, lambda o: any(l.startswith("Button: Save") for l in o["elements"].values()))
        agent.act(parse(f"click {ref(obs, 'Button: Save')}"))
        time.sleep(1.2)
        assert target.read_text(encoding="utf-8").strip() == weird_text
    finally:
        agent.close()
        if target.exists():
            target.unlink()


def test_window_becomes_active_again_after_the_open_dialog_closes():
    """Regression: after clicking Open in gedit's file dialog the window was left inactive and the
    next chord (ctrl+shift+s) was refused. _focus_owned now asks the window manager to activate our
    own window by _NET_WM_PID; a pid with no window is refused."""
    from mirx.agents.linux import _x11_activate_pid

    agent = LinuxAgent()
    try:
        pid = agent.launch("gedit")
        assert _x11_activate_pid(os.getpid()) is False          # no window carries our own pid
        agent.act(parse("press ctrl+o"))
        time.sleep(0.5)
        agent.act(parse("press ctrl+l"))
        time.sleep(0.5)
        obs = agent.observe()
        field = ref(obs, "File name")
        note = RUNS_DIR / "fixtures" / f"vendor_note_linux_{os.getpid()}.txt"
        note.parent.mkdir(parents=True, exist_ok=True)
        note.write_text("Delivery arrives Tuesday.\n", encoding="utf-8")
        agent.act(parse(f'type {field} "{note}"'))
        time.sleep(0.3)
        agent.act(parse(f"click {ref(agent.observe(), 'Open')}"))
        time.sleep(1.0)
        assert agent._focus_owned(pid) is True
    finally:
        agent.close()
        note.unlink(missing_ok=True)              # leave no fixture behind in the repo's runs/
