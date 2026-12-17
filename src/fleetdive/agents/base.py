"""The interface every machine agent implements (Mac, Linux, Windows, mock)."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from ..commands import Command


@runtime_checkable
class Agent(Protocol):
    name: str

    def observe(self) -> dict:
        """Screen as text: {"app": str, "elements": {"#1": "Button: Save", ...}}.

        Text first. Take a screenshot only when the text is not enough.
        """

    def act(self, cmd: Command) -> None:
        """Carry out one command. Raise RuntimeError if it cannot be done."""
