"""The command language. The planner writes one command per line; nothing else is executable.

    click #12
    type #5 "hello world"
    press cmd+s
    open "Safari"
    open "TextEdit" "C:\\repo\\runs\\note.txt"     (a file inside runs/ only; see guards.save_path_allowed)
    goto "https://example.com"
    scroll down
    send #7
    delete #3
    pay #9
    wait 2
    done "summary of what was finished"

`#N` refers to an element in the agent's latest text observation of the screen.
"""

from __future__ import annotations

import shlex
from dataclasses import dataclass

VERBS = ("click", "type", "press", "open", "goto", "scroll", "send", "delete", "pay", "wait", "done")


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
    if verb in ("click", "send", "delete", "pay", "press", "scroll", "wait"):
        if len(args) != 1:
            raise ParseError(f"{verb} needs exactly one argument")
        return Command(verb, args[0], None, raw)
    raise ParseError(f"unhandled verb {verb!r}")
