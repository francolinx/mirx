"""A task inside the window in front (real desktop, step 3): notice when the planner starts a step over again.

The planner sees the window again after every click, and a small model sometimes does a step a second time
instead of saying done (seen live on Calculator: the navigation pane opened and the right mode chosen, then
both again). A second click can also undo the first one (a toggle). So before a step that was already done
is done again, Nexus is asked whether what was done so far is the whole task:

* yes: the task ends there, as done, and the step is not carried out a second time;
* no: the step is carried out (entering 100 on a keypad needs the 0 twice).

A request that itself asks for a repeat ("twice", "three times", "every") is never questioned.
"""
from __future__ import annotations

import re
from typing import Callable

_MANY = re.compile(r"\b(?:twice|again|times|each|every|all|both)\b")
_REF = re.compile(r"#\d+")


class Complete(Exception):
    """What was asked for is already done. Raised from inside a step to end the task; it is not an error."""


def says_many(text: str) -> bool:
    """True when the spoken request itself asks for something to be done more than once."""
    return bool(_MANY.search((text or "").lower()))


def step_key(raw: str, label: str) -> str:
    """One step, named by what it touches and not by its number in the list (numbers change between looks)."""
    return _REF.sub(f"[{label}]", raw, count=1) if label else raw


class RepeatWatch:
    """Wraps an agent's observe() and act() for one task. Use as a context manager around run_task.

    `ask_done(done_steps)` asks whether those steps already complete the task (one model call).
    `did` holds every step carried out, written as the executor writes them: 'click #3  [ListItem: Scientific]'.
    """

    def __init__(self, agent, ask_done: Callable[[list[str]], bool], *, many: bool = False, max_asks: int = 3):
        self.agent, self.ask_done, self.many, self.max_asks = agent, ask_done, many, max_asks
        self.did: list[str] = []
        self.keys: list[str] = []
        self.asks = 0
        self.finished = False
        self._els: dict = {}
        self._observe = self._act = None

    def __enter__(self) -> "RepeatWatch":
        self._observe, self._act = self.agent.observe, self.agent.act
        self.agent.observe, self.agent.act = self.observe, self.act
        return self

    def __exit__(self, *exc) -> bool:
        # the wrappers were set on the instance; taking them off again shows the class's own methods
        self.agent.__dict__.pop("observe", None)
        self.agent.__dict__.pop("act", None)
        return False

    def observe(self):
        obs = self._observe()
        self._els = dict((obs or {}).get("elements") or {})
        return obs

    def act(self, cmd) -> None:
        label = str(self._els.get(getattr(cmd, "target", None) or "", ""))[:60]
        key = step_key(cmd.raw, label)
        if (not self.many and cmd.verb in ("click", "type") and key in self.keys
                and self.asks < self.max_asks):
            self.asks += 1
            if self.ask_done(list(self.did)):
                self.finished = True
                raise Complete()
        self._act(cmd)
        if cmd.verb not in ("wait", "done"):
            self.did.append(f"{cmd.raw}  [{label}]" if label else cmd.raw)
            self.keys.append(key)
