"""The interface every machine agent implements (Mac, Linux, Windows, mock)."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from ..commands import Command


@runtime_checkable
class Agent(Protocol):
    """The public surface every machine agent implements (CONTRACT section 4)."""

    name: str

    def launch(self, app: str) -> int:
        """Start an app from the allow-list, wait for its window, return its id."""

    def is_allowed(self, window_id: int) -> bool:
        """True only for windows this agent launched (re-checked against the process)."""

    def observe(self) -> dict:
        """Screen as text: {"app": str, "elements": {"#1": "Button: Save", ...}}.

        Text first. Take a screenshot only when the text is not enough.
        """

    def act(self, cmd: Command) -> None:
        """Carry out one command. Raise RuntimeError if it cannot be done."""

    def reset(self) -> None:
        """Close the windows the previous task opened."""

    def close(self) -> None:
        """Close everything this agent launched and leave no process behind."""
