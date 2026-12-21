"""Skill replay: a task that worked once is saved as its command lines and reruns with no model.

A saved skill is only as good as the screen it was recorded on, so the executor
re-validates each element before acting and falls back to the planner on a mismatch.
"""

from __future__ import annotations

import json
import re
import time
from pathlib import Path


def key_for(intent: str, app: str | None = None) -> str:
    text = re.sub(r"[^a-z0-9 ]+", " ", intent.lower())
    text = re.sub(r"\b(please|the|a|an|my|can you|could you)\b", " ", text)
    return f"{(app or '*').lower()}::{' '.join(text.split())}"


class SkillStore:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self._skills: dict[str, dict] = {}
        if self.path.exists():
            try:
                loaded = json.loads(self.path.read_text(encoding="utf-8"))
            except (OSError, ValueError) as exc:
                raise RuntimeError(f"saved skills file {self.path} is not readable JSON ({exc}); "
                                   "delete it to start with no saved skills") from exc
            if not isinstance(loaded, dict):
                raise RuntimeError(f"saved skills file {self.path} is not a JSON object; "
                                   "delete it to start with no saved skills")
            self._skills = loaded

    def get(self, intent: str, app: str | None = None) -> list[str] | None:
        skill = self._skills.get(key_for(intent, app))
        return list(skill["lines"]) if skill else None

    def save(self, intent: str, lines: list[str], app: str | None = None,
             expect: dict[str, str] | None = None, steps: list[dict] | None = None) -> None:
        """`expect` maps "#N" to the element label seen when the skill was recorded.
        `steps` records, per command line, the element ref and label seen just before it ran,
        so replay can re-validate each element on the live screen before acting."""
        self._skills[key_for(intent, app)] = {
            "intent": intent, "app": app, "lines": list(lines),
            "expect": expect or {}, "steps": steps or [],
            "saved_at": round(time.time()), "runs": 0,
        }
        self._flush()

    def steps_of(self, intent: str, app: str | None = None) -> list[dict]:
        skill = self._skills.get(key_for(intent, app))
        return list(skill.get("steps") or []) if skill else []

    def expectations(self, intent: str, app: str | None = None) -> dict[str, str]:
        skill = self._skills.get(key_for(intent, app))
        return dict(skill["expect"]) if skill else {}

    def mark_run(self, intent: str, app: str | None = None) -> None:
        skill = self._skills.get(key_for(intent, app))
        if skill:
            skill["runs"] += 1
            self._flush()

    def forget(self, intent: str, app: str | None = None) -> None:
        if self._skills.pop(key_for(intent, app), None) is not None:
            self._flush()

    def _flush(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self._skills, indent=2), encoding="utf-8")
