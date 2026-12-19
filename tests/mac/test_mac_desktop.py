"""Mac desktop agent on real TextEdit and Calculator windows it launches (marked `mac`).

These tests need a real macOS desktop with Accessibility granted to the Python that runs them
(System Settings -> Privacy & Security -> Accessibility; see docs/SETUP_MAC.md). When Accessibility
is not granted they are skipped, not failed, so the run stays truthful.
"""

from __future__ import annotations

import pathlib
import time

import pytest

pytestmark = pytest.mark.mac

from mirx.agents.mac import MacAgent  # noqa: E402
from mirx.commands import parse  # noqa: E402

RUNS = pathlib.Path(__file__).resolve().parents[2] / "runs"


def _ax_trusted() -> bool:
    try:
        import ApplicationServices as AS
        return bool(AS.AXIsProcessTrusted())
    except Exception:
        return False


if not _ax_trusted():
    pytestmark = [pytest.mark.mac, pytest.mark.skip(
        reason="macOS Accessibility permission is not granted to this Python (see docs/SETUP_MAC.md)")]


def ref(obs, needle):
    for r, label in obs["elements"].items():
        if needle.lower() in label.lower():
            return r
    raise AssertionError(f"no element matching {needle!r} in {list(obs['elements'].values())[:20]}")


def wait_obs(agent, ok, timeout=6.0):
    end = time.time() + timeout
    obs = agent.observe()
    while not ok(obs) and time.time() < end:
        time.sleep(0.25)
        obs = agent.observe()
    return obs


def test_textedit_launches_is_observed_and_closes():
    agent = MacAgent()
    try:
        agent.act(parse('open "TextEdit"'))
        obs = wait_obs(agent, lambda o: any(l.startswith("Textbox:") for l in o["elements"].values()))
        assert obs["app"] == "TextEdit"
        assert any(l.startswith("Textbox:") for l in obs["elements"].values())
        pids = set(agent.allowed_pids)
        assert pids
    finally:
        agent.close()
    time.sleep(0.8)
    for pid in pids:
        try:
            import os
            os.kill(pid, 0)
            alive = True
        except OSError:
            alive = False
        assert not alive, f"TextEdit process {pid} is still running after close()"


def test_textedit_types_and_saves_a_note_inside_runs():
    agent = MacAgent()
    target = RUNS / f"mac_note_{int(time.time())}.txt"
    try:
        agent.act(parse('open "TextEdit"'))
        obs = wait_obs(agent, lambda o: any(l.startswith("Textbox:") for l in o["elements"].values()))
        agent.act(parse(f'type {ref(obs, "Textbox:")} "Mirx note 42"'))
        obs = agent.observe()
        assert any("Mirx note 42" in l for l in obs["elements"].values())
        agent.act(parse("press cmd+s"))
        obs = wait_obs(agent, lambda o: any("button: save" in l.lower() for l in o["elements"].values()))
        agent.act(parse(f'type {ref(obs, "Textbox: Save As")} "{target}"'))
        obs = agent.observe()
        agent.act(parse(f'click {ref(obs, "Button: Save")}'))
        end = time.time() + 5.0
        while time.time() < end and not (target.exists() and target.read_text(encoding="utf-8").strip() == "Mirx note 42"):
            time.sleep(0.1)
        assert target.exists() and target.read_text(encoding="utf-8").strip() == "Mirx note 42"
    finally:
        agent.close()
        if target.exists():
            target.unlink()


def test_textedit_save_outside_runs_is_refused(tmp_path):
    agent = MacAgent()
    outside = tmp_path / "mac_must_not_exist.txt"
    try:
        agent.act(parse('open "TextEdit"'))
        obs = wait_obs(agent, lambda o: any(l.startswith("Textbox:") for l in o["elements"].values()))
        agent.act(parse(f'type {ref(obs, "Textbox:")} "should not be saved"'))
        agent.act(parse("press cmd+s"))
        obs = wait_obs(agent, lambda o: any("button: save" in l.lower() for l in o["elements"].values()))
        with pytest.raises(RuntimeError, match="refused"):
            agent.act(parse(f'type {ref(obs, "Textbox: Save As")} "{outside}"'))
        with pytest.raises(RuntimeError, match="refused"):
            agent.act(parse(f'click {ref(agent.observe(), "Button: Save")}'))
        time.sleep(0.5)
        assert not outside.exists()
    finally:
        agent.close()


def calc_ref(obs, name):
    """Exact Calculator button match: "Button: 1" (not "Button: 10 to the X"), "Button: + (Add)"."""
    want = f"button: {name}".lower()
    for r, label in obs["elements"].items():
        low = label.lower()
        if low == want or low.startswith(want + " ("):
            return r
    raise AssertionError(f"no Calculator button {name!r}")


def test_calculator_computes_a_sum():
    agent = MacAgent()
    try:
        agent.act(parse('open "Calculator"'))
        obs = wait_obs(agent, lambda o: any("button: 1" in l.lower() for l in o["elements"].values()))
        assert obs["app"] == "Calculator"
        for name in ("1", "7", "+", "2", "5", "="):
            obs = wait_obs(agent, lambda o, n=name: any(
                l.lower() == f"button: {n}".lower() or l.lower().startswith(f"button: {n} (".lower())
                for l in o["elements"].values()))
            agent.act(parse(f"click {calc_ref(obs, name)}"))
        assert "Display is 42" in wait_obs(agent, lambda o: "Display is 42" in o["text"])["text"]
    finally:
        agent.close()


def test_calculator_takes_a_typed_expression():
    agent = MacAgent()
    try:
        agent.act(parse('open "Calculator"'))
        obs = wait_obs(agent, lambda o: any("button: =" in l.lower() for l in o["elements"].values()))
        agent.act(parse(f'type {ref(obs, "Button: =")} "17+25="'))
        assert "Display is 42" in wait_obs(agent, lambda o: "Display is 42" in o["text"])["text"]
        with pytest.raises(RuntimeError, match="only accepts"):
            agent.act(parse(f'type {ref(agent.observe(), "Button: =")} "^%{{F4}}"'))
    finally:
        agent.close()


def test_acting_on_any_other_window_is_refused():
    agent = MacAgent()
    try:
        with pytest.raises(RuntimeError, match="not on the allow-list"):
            agent.launch("Terminal")
        with pytest.raises(RuntimeError, match="not on the allow-list"):
            agent.launch("Safari")
        with pytest.raises(RuntimeError, match="not on the allow-list"):
            agent.launch("Notes")
        agent.act(parse('open "TextEdit"'))
        assert not agent.is_allowed(0)
        agent._refs = {"#1": (0, object(), "Button")}
        with pytest.raises(RuntimeError, match="refused"):
            agent.act(parse("click #1"))
    finally:
        agent.close()


def test_textedit_opens_a_file_inside_runs():
    fixture = RUNS / "fixtures" / "mac_desktop_open.txt"
    fixture.parent.mkdir(parents=True, exist_ok=True)
    fixture.write_text("Vendor note: delivery Tuesday", encoding="utf-8")
    agent = MacAgent()
    try:
        agent.act(parse(f'open "TextEdit" "{fixture}"'))
        obs = wait_obs(agent, lambda o: any("delivery Tuesday" in l for l in o["elements"].values()))
        assert any("delivery Tuesday" in l for l in obs["elements"].values())
        outside = RUNS.parent / "outside_runs.txt"        # outside runs/: refused before anything launches
        with pytest.raises(RuntimeError, match="refused"):
            agent.act(parse(f'open "TextEdit" "{outside}"'))
    finally:
        agent.close()
        fixture.unlink(missing_ok=True)


def test_textedit_cmd_n_opens_an_owned_second_window():
    agent = MacAgent()
    try:
        agent.act(parse('open "TextEdit"'))
        obs = wait_obs(agent, lambda o: any(l.startswith("Textbox:") for l in o["elements"].values()))
        agent.act(parse(f'type {ref(obs, "Textbox:")} "first doc"'))
        obs = wait_obs(agent, lambda o: any("first doc" in l for l in o["elements"].values()))
        first = agent._active
        agent.act(parse("press cmd+n"))
        obs = wait_obs(agent, lambda o: len(agent.owned) == 2 and agent._active != first
                       and any(l.startswith("Textbox:") and "=" not in l for l in o["elements"].values()))
        assert len(agent.owned) == 2 and agent._active != first
        agent.act(parse(f'type {ref(obs, "Textbox:")} "second doc"'))
        obs = wait_obs(agent, lambda o: any("second doc" in l for l in o["elements"].values()))
        assert any("second doc" in l for l in obs["elements"].values())
    finally:
        agent.close()


def test_calculator_launch_resets_to_basic_keypad():
    """macOS Calculator restores the last keypad mode; launch presses View -> Basic so the keypad
    is the same every time (the hub conformance matches 'Button: 1' exactly on the Basic keypad)."""
    agent = MacAgent()
    try:
        agent.act(parse('open "Calculator"'))
        obs = wait_obs(agent, lambda o: any("button: =" in l.lower() for l in o["elements"].values()))
        labels = [l.lower() for l in obs["elements"].values()]
        assert any(l == "button: 1" for l in labels)
        assert not any("10 to the x" in l for l in labels)
        assert "Display is 0" in obs["text"]
    finally:
        agent.close()
