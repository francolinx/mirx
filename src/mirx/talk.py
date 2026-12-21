"""What was said just before: short memory for one sitting, so "now do the same for Dana" and "no, the other one" mean something.

It holds the last few requests with how each ended, in memory only; nothing is written to a file here. The goal loop is
shown them as context for words like "it" and "the same" and is told not to do them again. The words of the person that
say something about the last result ("no, that's the wrong one", "perfect") are what the notes are learned from
(src/mirx/know.py).
"""

from __future__ import annotations

import re
import time

KEEP, FRESH_S = 4, 20 * 60.0

CONTINUE = re.compile(r"^(?:continue|keep going|go on|carry on|resume|finish it|finish that|go ahead and finish(?: it)?|keep at it|"
                      r"pick up where you left off|continue (?:with )?(?:that|it|the job|the task|where you left off)|try (?:that |it )?again)$")
REMEMBER = re.compile(r"(?i)^(?:please\s+)?(?:remember|keep in mind|make a note|note)(?:\s+(?:that|this|for (?:next time|later|me)))?\s*[:,]?\s+(.{4,400})$")
FORGET = re.compile(r"(?i)^(?:please\s+)?forget\s+(?:about\s+|that\s+|what i (?:said|told you) about\s+)?(.{3,200})$")
ABOUT_IT = re.compile(r"(?i)^(?:no\b|nope\b|wrong\b|that'?s (?:not|wrong|right|it|perfect|great|good)|not (?:that|this|the)\b|perfect\b|great\b|good job|"
                      r"you (?:did|picked|got|missed|forgot|should)\b|i (?:said|meant|wanted)\b|it should\b|next time\b|why did you\b)")
NOT_A_FACT = re.compile(r"(?i)^(?:to\s+\w|me\b)")                      # "remember to call Dana" is a reminder, not a fact about how to work


def is_continue(text: str) -> bool:
    t = re.sub(r"[^a-z' ]+", " ", str(text or "").lower())
    t = re.sub(r"^(?:(?:ok|okay|please|yes|yeah|and|now|hey|mirx|mercs|merks|mertz)\s+)+", "", " ".join(t.split()))
    return bool(CONTINUE.match(re.sub(r"\s+(?:please|now|then)$", "", t)))


def fact_in(text: str) -> str:
    """The fact in "remember that ...", or ""."""
    m = REMEMBER.match(str(text or "").strip())
    return m[1].strip() if m and not NOT_A_FACT.match(m[1].strip()) else ""


def forget_in(text: str) -> str:
    m = FORGET.match(str(text or "").strip(" ."))
    return m[1].strip() if m and not re.match(r"(?i)^(?:it|that|this|about it)$", m[1].strip()) else ""


class Talk:
    def __init__(self, clock=time.time):
        self.clock, self.said = clock, []                       # [{"t", "text", "state", "say", "res"}]

    def add(self, text: str, state: str, say: str, res: dict | None = None) -> None:
        self.said.append({"t": self.clock(), "text": " ".join(str(text or "").split()), "state": state, "say": " ".join(str(say or "").split()), "res": res})
        del self.said[:-KEEP]

    def _fresh(self) -> list[dict]:
        return [s for s in self.said if self.clock() - s["t"] <= FRESH_S]

    def before(self, most: int = 3) -> list[str]:
        """The last requests as lines for the model, the newest last."""
        return [f'"{s["text"][:240]}" -> {s["state"]}: {s["say"][:240]}' for s in self._fresh()[-most:]]

    def about_the_last(self, text: str) -> dict | None:
        """The last finished request, when these words say something about how it went."""
        fresh = [s for s in self._fresh() if s.get("res")]
        return fresh[-1] if fresh and ABOUT_IT.match(str(text or "").strip()) else None
