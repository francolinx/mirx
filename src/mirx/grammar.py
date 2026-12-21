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


_STORY = re.compile(r"^(next card|clear card|card\s+([a-z0-9][a-z0-9\-]{0,19})|keep card\s+([a-z0-9][a-z0-9\-]{0,19}))$")


def story_request(utterance: str) -> tuple[str, str | None] | None:
    """N13: `next card`, `card <id>`, `clear card`, `keep card <id>` -> (action, id) or None."""
    m = _STORY.match(normalise(utterance).rstrip(".!?"))
    if not m:
        return None
    text = m.group(1)
    if text == "next card":
        return ("next", None)
    if text == "clear card":
        return ("clear", None)
    if m.group(2):
        return ("card", m.group(2))
    return ("keep", m.group(3))


def normalise(utterance: str) -> str:
    text = utterance.strip().lower()
    prev = None
    while prev != text:
        prev, text = text, _FILLER.sub("", text).strip()
    return re.sub(r"\s+", " ", text)


# ---- the wider set (MIRX_INSTANT_PLUS=0 turns it off): design after Echo / Freefall's instant grammar and
# its accessibility-first click (docs/THIRD_PARTY.md); written here from scratch, no code copied.
_PLUS_FIXED = {
    "zoom in": ["press mod+="],
    "zoom out": ["press mod+-"],
    "find": ["press mod+f"],
    "open the find bar": ["press mod+f"],
    "search this page": ["press mod+f"],
    "redo": ["press mod+shift+z"],
    "new document": ["press mod+n"],
}
_COUNT = {"a": 1, "one": 1, "once": 1, "two": 2, "twice": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
          "eight": 8, "nine": 9, "ten": 10}
_SCROLL_N = re.compile(r"^scroll (up|down) (?:by )?(\d{1,2}|[a-z]+)(?: (?:times?|notch(?:es)?|steps?|lines?))?$")
_SCROLL_SOME = re.compile(r"^scroll (up|down) (a bit|a little|a little bit|a lot|more)$")
_PAGES = re.compile(r"^(?:scroll|go|move) (up|down) (?:by )?(\d{1,2}|[a-z]+) (?:full |whole )?(?:pages?|screens?)$")
_PRESS = re.compile(r"^(?:press|hit) (?:the )?([a-z0-9+ \-=\[\]]{1,30}?)(?: keys?)?$")
_KEY_WORDS = {"control": "ctrl", "ctrl": "ctrl", "command": "cmd", "cmd": "cmd", "shift": "shift", "alt": "alt",
              "option": "alt", "escape": "esc", "esc": "esc", "return": "enter", "enter": "enter", "tab": "tab",
              "space": "space", "spacebar": "space", "backspace": "backspace", "delete": "delete", "home": "home",
              "end": "end", "up": "up", "down": "down", "left": "left", "right": "right", "pageup": "pageup",
              "pagedown": "pagedown", "plus": "+", "and": "+"}
_CLICK_NAME = re.compile(r"^(?:click|press|tap|hit|push|select|choose)(?: on)?(?: the)? (.{1,40}?)"
                         r"(?: (?:button|key|tab|menu|item|link|icon|box|checkbox|option))?$")
_NOT_CLICKED = {"textbox", "field", "text area", "text", "edit", "document"}
_NUM_WORDS = {"0": "zero", "1": "one", "2": "two", "3": "three", "4": "four", "5": "five", "6": "six", "7": "seven",
              "8": "eight", "9": "nine", "+": "plus", "-": "minus", "=": "equals", "*": "multiply by", "x": "multiply by",
              "times": "multiply by", "/": "divide by", "divided by": "divide by", "equal": "equals"}


def plus_enabled() -> bool:
    """The wider instant set is part of the build; MIRX_INSTANT_PLUS=0 turns it off."""
    import os
    return os.environ.get("MIRX_INSTANT_PLUS", "1").strip().lower() not in ("0", "off", "false", "no")


def _count(word: str, top: int = 10) -> int | None:
    n = int(word) if word.isdigit() else _COUNT.get(word)
    return n if n is not None and 1 <= n <= top else None


def _chord(spoken: str, system: str) -> str | None:
    """`control s`, `ctrl+shift+z`, `enter` -> a chord the agent is allowed to press, else None."""
    from .agents.guards import chord_allowed
    parts = []
    for tok in re.split(r"[ +]+", spoken.strip()):
        if not tok:
            continue
        key = _KEY_WORDS.get(tok, tok)
        if key == "+":
            continue
        if key not in _KEY_WORDS.values() and not re.fullmatch(r"[a-z0-9]|f(?:[1-9]|1[0-2])|[=\-\[\]]", key):
            return None                                   # a word that is no key: this is a task for the planner
        parts.append(key)
    if not parts or len(parts) > 3:
        return None
    mods = [k for k in parts if k in ("ctrl", "cmd", "shift", "alt")]
    if len(mods) == len(parts) or (len(parts) > 1 and not mods) or len(parts) - len(mods) != 1:
        return None                                       # modifiers alone, or more than one plain key
    keys = set(parts)
    if {"alt", "f4"} <= keys or (keys & {"ctrl", "cmd"} and keys & {"w", "q"}):
        return None                                       # closing or quitting is never an instant command
    chord = "+".join(parts)
    return chord if chord_allowed(chord, system) else None


def _chord_ok(command: str, system: str) -> bool:
    """A `press <keys>` command obeys that system's chord rule (`guards.chord_allowed`)."""
    if not command.startswith("press "):
        return True
    from .agents.guards import chord_allowed
    return chord_allowed(command[len("press "):], system)


def _plus(text: str, system: str) -> list[str] | None:
    if text in _PLUS_FIXED:
        out = list(_PLUS_FIXED[text])
        return out if all(_chord_ok(c, system) for c in out) else None
    m = _SCROLL_N.match(text)
    if m and (n := _count(m.group(2))) is not None:
        return [f"scroll {m.group(1)}"] * n
    m = _SCROLL_SOME.match(text)
    if m:
        return [f"scroll {m.group(1)}"] * {"a lot": 5, "more": 2}.get(m.group(2), 1)
    m = _PAGES.match(text)
    if m and (n := _count(m.group(2), top=5)) is not None:
        return [f"press page{m.group(1)}"] * n
    m = _PRESS.match(text)
    if m and (chord := _chord(m.group(1), system)) is not None:
        return [f"press {chord}"]
    return None


def _label_key(label: str) -> str:
    text = re.sub(r"[^a-z0-9+\-=*/ ]+", " ", str(label).lower())
    return re.sub(r"\s+", " ", text).strip()


def instant_click(utterance: str, elements: dict | None) -> list[str] | None:
    """`click Save`, `press the equals button`, `tap seven`: when exactly one element on the screen carries
    that label, the click itself, with no model call. `elements` is the observation's table (#N -> label).
    Two matches, no match, or anything longer than a name: None, and the planner decides as before. The
    command still passes the gate, so a click on "Send" or "Delete" still asks."""
    if not elements or not plus_enabled():
        return None
    m = _CLICK_NAME.match(normalise(utterance).rstrip(".!?"))
    if not m:
        return None
    want = _label_key(m.group(1))
    if not want or len(want.split()) > 4:
        return None
    wants = {want, _NUM_WORDS.get(want, want)}
    hits = []
    for ref, label in elements.items():
        role, _, name = str(label).partition(": ")          # the agents write "<Role>: <name>[ = <value>]"
        if not name:
            role, name = "", str(label)
        if role.strip().lower() in _NOT_CLICKED:
            continue
        if _label_key(name.split(" = ")[0]) in wants:
            hits.append(ref)
    if len(hits) != 1:
        return None
    ref = str(hits[0])
    return [f"click {ref if ref.startswith('#') else '#' + ref}"]


def instant(utterance: str, last: list[str] | None = None, system: str = "windows") -> list[str] | None:
    """`last` is the previous command list, used by "again"."""
    text = normalise(utterance)
    if text in ("again", "do that again", "repeat"):
        return list(last) if last else None
    if text in _FIXED:
        out = list(_FIXED[text])
        # Fixed key commands (here and in _PLUS_FIXED) obey the same chord rule as spoken ones
        # (`guards.chord_allowed`): Windows allows every fixed entry; macOS and Linux allow
        # copy/paste/undo/save/select all/close tab/find/new document and the single keys (page
        # up/down), and an iPhone allows only its short list. On macOS and Linux chord_allowed
        # accepts only the explicit in-app chords in guards._MAC_IN_APP_CHORDS /
        # guards._LINUX_IN_APP_CHORDS, which do not list the new-tab, next/previous-tab or
        # back/forward chords, so "new tab", "next tab", "previous tab", "go back" and
        # "go forward" are NOT instant there (the planner handles them); "zoom in" and "zoom out"
        # (cmd/ctrl+= and cmd/ctrl+-) are not in those lists either. This is pinned by
        # tests/test_top_level_fixes.py; the "closing or quitting is never instant" rule in _chord
        # applies only to spoken "press ..." requests.
        if not all(_chord_ok(c, system) for c in out):
            return None
        return out
    if plus_enabled():
        more = _plus(text.rstrip(".!?"), system)
        if more is not None:
            return more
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
