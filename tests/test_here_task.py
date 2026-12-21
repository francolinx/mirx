"""Real desktop, step 3: a step that was already done is questioned before it is done again."""
from types import SimpleNamespace

import pytest

from mirx.here_task import Complete, RepeatWatch, says_many, step_key


class Agent:
    def __init__(self, screens):
        self.screens, self.i, self.acted = screens, 0, []

    def observe(self):
        els = self.screens[min(self.i, len(self.screens) - 1)]
        return {"app": "Calculator", "text": "", "elements": els}

    def act(self, cmd):
        self.acted.append(cmd.raw)
        self.i += 1


def cmd(raw):
    verb, _, rest = raw.partition(" ")
    target = rest.split(" ")[0] if rest.startswith("#") else None
    return SimpleNamespace(raw=raw, verb=verb, target=target)


def run(agent, watch, lines):
    with watch:
        for line in lines:
            agent.observe()
            agent.act(cmd(line))


def test_a_step_done_again_ends_the_task_when_the_work_is_complete():
    screens = [{"#1": "Button: Open Navigation"}, {"#3": "ListItem: Scientific Calculator"},
               {"#1": "Button: Open Navigation"}]
    agent, asked = Agent(screens), []
    watch = RepeatWatch(agent, lambda did: asked.append(did) or True)
    with pytest.raises(Complete):
        run(agent, watch, ["click #1", "click #3", "click #1"])
    assert agent.acted == ["click #1", "click #3"]              # the third click was never carried out
    assert watch.finished and watch.asks == 1
    assert asked[0] == ["click #1  [Button: Open Navigation]", "click #3  [ListItem: Scientific Calculator]"]
    assert "observe" not in agent.__dict__ and "act" not in agent.__dict__      # the agent is itself again


def test_a_step_done_again_is_carried_out_when_the_work_is_not_complete():
    screens = [{"#5": "Button: One"}, {"#6": "Button: Zero"}, {"#6": "Button: Zero"}]
    agent = Agent(screens)
    watch = RepeatWatch(agent, lambda did: False)
    run(agent, watch, ["click #5", "click #6", "click #6"])
    assert agent.acted == ["click #5", "click #6", "click #6"]  # 100 needs the 0 twice
    assert not watch.finished and watch.asks == 1 and len(watch.did) == 3


def test_the_same_control_under_a_new_number_is_the_same_step():
    screens = [{"#32": "Button: Seven"}, {"#28": "Button: Seven"}]
    agent = Agent(screens)
    watch = RepeatWatch(agent, lambda did: True)
    with pytest.raises(Complete):
        run(agent, watch, ["click #32", "click #28"])
    assert agent.acted == ["click #32"]
    assert step_key("click #28", "Button: Seven") == step_key("click #32", "Button: Seven")
    assert step_key('type #4 "12"', "Edit: Search") != step_key('type #4 "13"', "Edit: Search")


def test_a_request_for_a_repeat_is_never_questioned():
    agent = Agent([{"#7": "Button: Plus"}] * 3)
    watch = RepeatWatch(agent, lambda did: pytest.fail("not asked"), many=says_many("Click the plus button three times."))
    run(agent, watch, ["click #7", "click #7", "click #7"])
    assert agent.acted == ["click #7"] * 3 and watch.asks == 0
    assert says_many("press it twice") and says_many("check every box") and not says_many("click the seven button")


def test_no_more_than_three_questions_in_one_task():
    agent = Agent([{"#7": "Button: Plus"}] * 8)
    watch = RepeatWatch(agent, lambda did: False)
    run(agent, watch, ["click #7"] * 6)
    assert len(agent.acted) == 6 and watch.asks == 3


def test_scrolling_and_waiting_are_not_questioned():
    agent = Agent([{}] * 4)
    watch = RepeatWatch(agent, lambda did: pytest.fail("not asked"))
    run(agent, watch, ["scroll down", "scroll down", "wait 1", "wait 1"])
    assert watch.did == ["scroll down", "scroll down"]
