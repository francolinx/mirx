"""WP07: Windows desktop agent on real Notepad, Calculator and Paint windows it launches (marked)."""

import pathlib
import time

import pytest

pytestmark = pytest.mark.windows

from fleetdive.agents.windows import WindowsAgent, _enum_visible
from fleetdive.commands import parse

RUNS = pathlib.Path(__file__).resolve().parents[1] / "runs"


def ref(obs, needle):
    for r, label in obs["elements"].items():
        if needle.lower() in label.lower():
            return r
    raise AssertionError(f"no element matching {needle!r} in {list(obs['elements'].values())[:20]}")


def wait_obs(agent, ok, timeout=5.0):
    """Desktop UIs render menus and dialogs asynchronously; poll the observation briefly."""
    end = time.time() + timeout
    obs = agent.observe()
    while not ok(obs) and time.time() < end:
        time.sleep(0.25)
        obs = agent.observe()
    return obs


def test_notepad_types_and_saves_a_note_inside_runs(tmp_path):
    agent = WindowsAgent()
    target = RUNS / f"wp07_note_{int(time.time())}.txt"
    try:
        agent.act(parse('open "Notepad"'))
        obs = agent.observe()
        assert obs["app"] == "Notepad"
        doc = ref(obs, "Textbox:")
        agent.act(parse(f'type {doc} "Fleetdive note 42"'))
        obs = agent.observe()
        assert any("Fleetdive note 42" in l for l in obs["elements"].values())
        agent.act(parse(f'click {ref(obs, "MenuItem: File")}'))
        obs = wait_obs(agent, lambda o: any("Save as" in l for l in o["elements"].values()))
        agent.act(parse(f'click {ref(obs, "MenuItem: Save as")}'))
        obs = wait_obs(agent, lambda o: "dialog" in o["app"].lower())
        assert "dialog" in obs["app"].lower()
        agent.act(parse(f'type {ref(obs, "Textbox: File name")} "{target}"'))
        obs = agent.observe()
        agent.act(parse(f'click {ref(obs, "Button: Save")}'))
        time.sleep(1.2)
        assert target.exists() and target.read_text(encoding="utf-8").strip() == "Fleetdive note 42"
    finally:
        agent.close()
        if target.exists():
            target.unlink()


def test_notepad_save_outside_runs_is_refused(tmp_path):
    agent = WindowsAgent()
    outside = tmp_path / "must_not_exist.txt"          # outside the repository
    try:
        agent.act(parse('open "Notepad"'))
        obs = agent.observe()
        agent.act(parse(f'type {ref(obs, "Textbox:")} "should not be saved"'))
        agent.act(parse("press ctrl+shift+s"))
        obs = wait_obs(agent, lambda o: "dialog" in o["app"].lower())
        assert "dialog" in obs["app"].lower()
        with pytest.raises(RuntimeError, match="refused"):
            agent.act(parse(f'type {ref(obs, "Textbox: File name")} "{outside}"'))
        with pytest.raises(RuntimeError, match="refused"):
            agent.act(parse(f'click {ref(agent.observe(), "Button: Save")}'))   # default name, not in runs/
        time.sleep(0.5)
        assert not outside.exists()
    finally:
        agent.close()


def test_calculator_computes_a_sum():
    agent = WindowsAgent()
    try:
        agent.act(parse('open "Calculator"'))
        obs = agent.observe()
        assert obs["app"] == "Calculator"
        for name in ("One", "Seven", "Plus", "Two", "Five", "Equals"):
            obs = agent.observe()
            agent.act(parse(f'click {ref(obs, f"Button: {name}")}'))
        time.sleep(0.6)
        assert "Display is 42" in agent.observe()["text"]
    finally:
        agent.close()


def test_paint_launches_and_is_observed():
    agent = WindowsAgent()
    try:
        agent.act(parse('open "Paint"'))
        obs = agent.observe()
        assert obs["app"] == "Paint" and obs["elements"]
        assert any("Button: Pencil" in l or "Button: Eraser" in l for l in obs["elements"].values())
    finally:
        agent.close()


def test_acting_on_any_other_window_is_refused():
    agent = WindowsAgent()
    foreign = [w for w in _enum_visible() if w["class"] == "Shell_TrayWnd"]
    assert foreign
    fh = foreign[0]["hwnd"]
    assert not agent.is_allowed(fh) and fh not in agent.owned
    with pytest.raises(RuntimeError, match="refused"):
        agent._wrapper(fh)
    agent._refs = {"#1": (fh, object(), "Button")}          # a ref pointing at a foreign window
    with pytest.raises(RuntimeError, match="refused"):
        agent._ref("#1", hwnd=12345)
    with pytest.raises(RuntimeError, match="not on the allow-list"):
        agent.launch("cmd")
    with pytest.raises(RuntimeError, match="not on the allow-list"):
        agent.launch("explorer")
    # even after launching Notepad, a window this agent did not launch stays refused
    try:
        agent.launch("notepad")
        assert not agent.is_allowed(fh)
    finally:
        agent.close()


def test_calculator_takes_a_typed_expression():
    agent = WindowsAgent()
    try:
        agent.act(parse('open "Calculator"'))
        obs = agent.observe()
        agent.act(parse(f'type {ref(obs, "Button: Equals")} "17+25="'))
        assert "Display is 42" in wait_obs(agent, lambda o: "Display is 42" in o["text"])["text"]
        agent.act(parse(f'type {ref(agent.observe(), "Button: Equals")} "8*7="'))
        assert "Display is 56" in wait_obs(agent, lambda o: "Display is 56" in o["text"])["text"]
        with pytest.raises(RuntimeError, match="only accepts"):
            agent.act(parse(f'type {ref(agent.observe(), "Button: Equals")} "^%{{F4}}"'))
    finally:
        agent.close()
