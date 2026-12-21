"""A fake desktop for offline tests: a notes app and a mail app. Not a real machine."""

from __future__ import annotations

from ..commands import Command


class MockDesktop:
    name = "mock"

    def __init__(self):
        self.app = "Notes"
        self.note = ""
        self.sent: list[str] = []
        self.deleted = False
        self.log: list[str] = []
        self.save_label = "Button: Save"

    def launch(self, app: str) -> int:
        raise RuntimeError(f"refused: the mock desktop cannot launch {app!r}")

    WINDOW_ID = 1                 # the one mock window id

    def is_allowed(self, window_id: int) -> bool:
        return window_id == self.WINDOW_ID

    def reset(self) -> None:
        """The mock has no windows to close."""

    def close(self) -> None:
        """The mock has no processes to close."""

    def observe(self) -> dict:
        if self.app == "Notes":
            elements = {"#1": "Text area: note body", "#2": self.save_label, "#3": "Button: Delete note"}
        elif self.app == "Mail":
            elements = {"#1": "Field: To", "#2": "Field: Body", "#3": "Button: Send"}
        else:
            elements = {}
        return {"app": self.app, "elements": elements}

    def act(self, cmd: Command) -> None:
        self.log.append(cmd.raw)
        elements = self.observe()["elements"]
        if cmd.target and cmd.target.startswith("#") and cmd.target not in elements:
            raise RuntimeError(f"no element {cmd.target} in {self.app}")
        if cmd.verb == "open":
            self.app = cmd.target or self.app
        elif cmd.verb == "type" and self.app == "Notes" and cmd.target == "#1":
            self.note += cmd.text or ""
        elif cmd.verb in ("send", "pay"):
            self.sent.append(self.app)
        elif cmd.verb == "delete":
            self.deleted = True
