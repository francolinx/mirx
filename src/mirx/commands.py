"""The command language. The planner writes one command per line; nothing else is executable.

    click #12
    type #5 "hello world"
    press cmd+s
    open "Safari"
    open "Notepad" "runs/note.txt"                (a file inside runs/ only; see guards.save_path_allowed)
    goto "https://example.com"
    scroll down
    drag #3 #9                                  (from one element or x,y to another)
    path x1,y1 x2,y2 x3,y3 ...                  (Paint only: one continuous brush stroke, 3 to 12 points)
    fill x,y                                    (Paint only: bucket fill at a point on the 0..1000 grid)
    size 1|2|3|4                                (Paint only: brush width)
    hold ctrl 800                               (hold a key for a number of milliseconds)
    send #7
    delete #3
    pay #9
    wait 2
    wait until text "Saved"                     (poll the machine's screen text, up to 5 s, no model call)
    wait until settled                          (poll the screen's frame hash until it stops changing, up to 5 s)
    done "summary of what was finished"

`#N` refers to an element in the agent's latest text observation of the screen.
"""

from __future__ import annotations

import shlex
from dataclasses import dataclass

VERBS = ("click", "type", "press", "open", "goto", "scroll", "drag", "hold", "send", "delete", "pay", "wait",
         "done", "path", "fill", "size")      # path/fill/size: drawing in Paint only (N12/P1)


@dataclass(frozen=True)
class Command:
    verb: str
    target: str | None = None    # "#12", an app name, a key chord, a direction
    text: str | None = None      # typed text, URL, or done-summary
    raw: str = ""

    @property
    def element(self) -> int | None:
        if self.target and self.target.startswith("#") and self.target[1:].isdigit():
            return int(self.target[1:])
        return None


class ParseError(ValueError):
    pass


def parse(line: str) -> Command:
    raw = line.strip()
    try:
        parts = shlex.split(raw)
    except ValueError as exc:
        raise ParseError(f"cannot parse {raw!r}: {exc}") from exc
    if not parts:
        raise ParseError("empty command")
    verb, args = parts[0].lower(), parts[1:]
    if verb not in VERBS:
        raise ParseError(f"unknown verb {verb!r}")
    if verb == "type":
        if len(args) != 2:
            raise ParseError('type needs a target and quoted text: type #5 "text"')
        return Command(verb, args[0], args[1], raw)
    if verb == "goto":
        if len(args) != 1:
            raise ParseError('goto needs one quoted URL')
        return Command(verb, None, args[0], raw)
    if verb == "done":
        return Command(verb, None, " ".join(args) or None, raw)
    if verb == "open":
        if len(args) == 2:                 # open "<App>" "<absolute path inside runs/>"
            return Command(verb, args[0], args[1], raw)
        if len(args) != 1:
            raise ParseError("open needs an app name (and optionally a file path inside runs/)")
        return Command(verb, args[0], None, raw)
    if verb == "drag":
        if len(args) != 2:
            raise ParseError("drag needs a start and an end: drag #3 #9")
        return Command(verb, args[0], args[1], raw)
    if verb in ("fill", "size"):
        if len(args) != 1:
            raise ParseError(f"{verb} needs exactly one argument")
        return Command(verb, args[0], None, raw)
    if verb == "path":
        if not 3 <= len(args) <= 12:
            raise ParseError("path needs 3 to 12 points x,y")
        return Command(verb, " ".join(args), None, raw)
    if verb == "hold":
        if len(args) != 2 or not args[1].isdigit() or not (0 < int(args[1]) <= 10000):
            raise ParseError("hold needs a key and milliseconds (1 to 10000): hold ctrl 800")
        return Command(verb, args[0], args[1], raw)
    if verb == "wait":
        if len(args) == 1 and args[0].lower() != "until":
            import re as _re
            if not _re.fullmatch(r"\d+(\.\d+)?", args[0]) or not (0 <= float(args[0]) <= 600):
                raise ParseError("wait needs seconds from 0 to 600 (e.g. wait 2), \"until settled\" or \"until text \\\"<text>\\\"\"")
            return Command(verb, args[0], None, raw)
        if len(args) == 2 and args[0].lower() == "until" and args[1].lower() == "settled":
            return Command(verb, "until settled", None, raw)
        if len(args) == 3 and args[0].lower() == "until" and args[1].lower() == "text":
            return Command(verb, "until text", args[2], raw)
        raise ParseError('wait needs seconds, "until settled" or "until text \"<text>\"')
    if verb in ("click", "send", "delete", "pay", "press", "scroll"):
        if len(args) != 1:
            raise ParseError(f"{verb} needs exactly one argument")
        return Command(verb, args[0], None, raw)
    raise ParseError(f"unhandled verb {verb!r}")
