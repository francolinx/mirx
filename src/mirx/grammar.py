"""Instant commands: common requests answered by a local parser, with no model call.

Returns a list of command lines, or None when the request needs the planner.
Keep this small and exact: a wrong instant action is worse than a slower correct one.
"""

from __future__ import annotations

import re

_FIXED = {
    "scroll down": ["scroll down"],
    "scroll up": ["scroll up"],
    "page down": ["press pagedown"],
    "page up": ["press pageup"],
    "next tab": ["press ctrl+tab"],
    "previous tab": ["press ctrl+shift+tab"],
    "new tab": ["press mod+t"],
    "close tab": ["press mod+w"],
    "go back": ["press mod+["],
    "go forward": ["press mod+]"],
    "copy": ["press mod+c"],
    "paste": ["press mod+v"],
    "undo": ["press mod+z"],
    "save": ["press mod+s"],
    "select all": ["press mod+a"],
}
_OPEN = re.compile(r"^(?:open|launch|switch to)\s+([A-Za-z0-9][A-Za-z0-9 .\-]{0,24})$")
_OPEN_STOP = {"and", "then", "the", "to", "in", "cell", "with", "into", "from", "a", "an", "it", "of", "for"}
_FILLER = re.compile(r"^(?:please|can you|could you|hey|ok|okay)\s+|[.!?]+$")
_CLICK_PAIR = re.compile(r"^click\s+(\d{1,4})\s*,\s*(\d{1,4})$")     # I1: a tap on the live picture (0..1000 grid)
_DRAW = re.compile(r'^draw\s+(?:"([^"]{1,200})"|(.{1,200}))$')       # N12: draw "<what>" in Paint


def draw_request(utterance: str) -> str | None:
    """The picture to draw when the utterance is `draw "<what>"`, else None (no model call)."""
    m = _DRAW.match(normalise(utterance))
    if not m:
        return None
    what = (m.group(1) or m.group(2) or "").strip()
    return what or None


def normalise(utterance: str) -> str:
    text = utterance.strip().lower()
    prev = None
    while prev != text:
        prev, text = text, _FILLER.sub("", text).strip()
    return re.sub(r"\s+", " ", text)


def instant(utterance: str, last: list[str] | None = None) -> list[str] | None:
    """`last` is the previous command list, used by "again"."""
    text = normalise(utterance)
    if text in ("again", "do that again", "repeat"):
        return list(last) if last else None
    if text in _FIXED:
        return list(_FIXED[text])
    m = _CLICK_PAIR.match(text)
    if m:
        x, y = int(m.group(1)), int(m.group(2))
        if x <= 1000 and y <= 1000:
            return [f"click {x},{y}"]
    m = _OPEN.match(text)
    if m:
        words = m.group(1).split()
        if len(words) <= 3 and not any(w in _OPEN_STOP for w in words):
            return [f'open "{m.group(1).strip().title()}"']
    return None
