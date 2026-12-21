"""The wider instant set and the click by its label (part of the build; MIRX_INSTANT_PLUS=0 turns it off).

Design after Echo / Freefall (docs/THIRD_PARTY.md): more spoken commands answered with no model call,
and a named control found in the accessibility table instead of asking a model where it is."""
import pytest

from mirx import grammar
from mirx.agents.mock import MockDesktop
from mirx.executor import run_task
from mirx import ledger as ledger_mod
from mirx.ledger import Ledger
from mirx.policy import Policy

NOTES = {"#1": "Text area: note body", "#2": "Button: Save", "#3": "Button: Delete note"}
CALC = {"#4": "Button: Seven", "#5": "Button: Plus", "#6": "Button: Equals", "#7": "Button: Multiply by",
        "#8": "Text: Display is 0"}


@pytest.fixture
def plus(monkeypatch):
    monkeypatch.setenv("MIRX_INSTANT_PLUS", "1")


def test_on_by_default_and_zero_turns_it_off(monkeypatch):
    monkeypatch.delenv("MIRX_INSTANT_PLUS", raising=False)
    assert grammar.instant("zoom in") == ["press mod+="] and grammar.instant_click("click save", NOTES) == ["click #2"]
    monkeypatch.setenv("MIRX_INSTANT_PLUS", "0")
    assert grammar.instant("zoom in") is None and grammar.instant("scroll down three times") is None
    assert grammar.instant_click("click save", NOTES) is None
    assert grammar.instant("scroll down") == ["scroll down"]            # the old set is as it was


def test_scroll_counts_pages_and_fixed_phrases(plus):
    assert grammar.instant("Scroll down three times.") == ["scroll down"] * 3
    assert grammar.instant("scroll up 2") == ["scroll up"] * 2
    assert grammar.instant("scroll down a lot") == ["scroll down"] * 5
    assert grammar.instant("scroll down a bit") == ["scroll down"]
    assert grammar.instant("scroll down 40") is None                     # more than ten: the planner decides
    assert grammar.instant("go down two pages") == ["press pagedown"] * 2
    assert grammar.instant("scroll up a page") == ["press pageup"]
    assert grammar.instant("zoom in") == ["press mod+="] and grammar.instant("find") == ["press mod+f"]
    assert grammar.instant("scroll down and click the first result") is None


def test_press_a_key_or_chord_only_when_every_word_is_a_key_and_the_chord_is_allowed(plus):
    assert grammar.instant("press enter") == ["press enter"]
    assert grammar.instant("press control s") == ["press ctrl+s"]
    assert grammar.instant("press ctrl+shift+z") == ["press ctrl+shift+z"]
    assert grammar.instant("hit escape") == ["press esc"]
    assert grammar.instant("press alt f4") is None and grammar.instant("press control w") is None   # never instant
    assert grammar.instant("press windows r") is None
    assert grammar.instant("press the save button") is None              # a control, not a key
    assert grammar.instant("press a b") is None and grammar.instant("press control") is None
    assert grammar.instant("press control s", system="linux") == ["press ctrl+s"]
    assert grammar.instant("press control r", system="linux") is None    # not on that system's short list


def test_click_by_label_needs_exactly_one_clickable_element(plus):
    assert grammar.instant_click("click save", NOTES) == ["click #2"]
    assert grammar.instant_click("Press the Save button.", NOTES) == ["click #2"]
    assert grammar.instant_click("click delete note", NOTES) == ["click #3"]
    assert grammar.instant_click("click note", NOTES) is None            # part of a label is not the label
    assert grammar.instant_click("click note body", NOTES) is None       # a text area is typed into, not clicked
    assert grammar.instant_click("click save and close the window", NOTES) is None
    assert grammar.instant_click("click save", {**NOTES, "#9": "Menu item: Save"}) is None      # two of them
    assert grammar.instant_click("click save", {}) is None and grammar.instant_click("save it", NOTES) is None


def test_calculator_words_and_signs(plus):
    assert grammar.instant_click("tap seven", CALC) == ["click #4"]
    assert grammar.instant_click("click 7", CALC) == ["click #4"]
    assert grammar.instant_click("press the plus button", CALC) == ["click #5"]
    assert grammar.instant_click("click equals", CALC) == ["click #6"]
    assert grammar.instant_click("click times", CALC) == ["click #7"]
    assert grammar.instant_click("click display is 0", CALC) is None


def _no_planner(*_a, **_k):
    raise AssertionError("the planner was called")


def test_executor_clicks_a_named_control_with_no_model_call_and_the_gate_still_asks(plus, tmp_path):
    desk, led = MockDesktop(), Ledger(tmp_path / "l.jsonl")
    desk.app = "Notes"
    out = run_task("click save", desk, _no_planner, Policy.load(), led, dry_run=False)
    assert out["success"] and desk.log == ["click #2"]
    rows = [r for r in ledger_mod.read(tmp_path / "l.jsonl") if r.get("command") == "click #2"]
    assert rows and rows[-1]["kind"] == "instant"
    desk2 = MockDesktop()
    desk2.app = "Notes"
    out = run_task("click delete note", desk2, _no_planner, Policy.load(), Ledger(tmp_path / "l2.jsonl"), dry_run=False)
    assert not out["success"] and desk2.log == []                       # a delete control: asks, and nobody said yes


def test_the_chord_rules_of_the_agents_own_system_apply(plus, tmp_path):
    from mirx.executor import _system_of

    class LinuxAgent:
        __module__ = "mirx.agents.linux"

    assert _system_of(LinuxAgent()) == "linux" and _system_of(MockDesktop()) == "windows"
