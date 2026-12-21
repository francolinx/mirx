"""Policy gate: deterministic never-do rules. Code, not prompt text. No model can override it.

Every command is checked after the model writes it and before anything runs.
Decisions: "allow", "confirm" (wait for the phone), or "block" (with the rule that fired).
"""

from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlparse

from .commands import Command

POLICY_FILE = Path(__file__).resolve().parents[2] / "config" / "policy.toml"

# Built in and not configurable: the agent never types secrets, whoever asks.
SECRET_PATTERNS = (
    r"(?i)pass(word|code|phrase)\s*[:=]",
    r"\b(sk|fw|pk|rk)[-_][A-Za-z0-9_\-]{16,}\b",
    r"\b(?:\d[ -]?){13,19}\b",          # card-number-shaped
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
)


@dataclass(frozen=True)
class Verdict:
    decision: str          # "allow" | "confirm" | "block"
    rule: str = ""

    @property
    def label(self) -> str:
        return self.decision if self.decision != "block" else f"block: {self.rule}"


@dataclass
class Policy:
    forbidden_apps: list[str] = field(default_factory=list)
    forbidden_domains: list[str] = field(default_factory=list)
    forbidden_verbs: list[str] = field(default_factory=list)
    forbidden_text: list[str] = field(default_factory=list)       # regexes
    confirm_verbs: list[str] = field(default_factory=lambda: ["send", "delete", "pay"])

    @classmethod
    def from_text(cls, text: str) -> "Policy":
        """Parse policy TOML text (the dispatcher's copy).

        Raises ValueError on bad TOML, a missing [policy] table, an unknown key, a value of the
        wrong type, or a forbidden_text pattern that does not compile."""
        try:
            raw = tomllib.loads(text)
        except tomllib.TOMLDecodeError as exc:
            raise ValueError(f"policy is not valid TOML: {exc}") from exc
        data = raw.get("policy")
        if not isinstance(data, dict):
            raise ValueError("policy must contain a [policy] table")
        unknown = set(data) - set(cls.__dataclass_fields__)
        if unknown:
            raise ValueError(f"unknown policy keys: {sorted(unknown)}")
        for name in ("forbidden_apps", "forbidden_domains", "forbidden_verbs", "forbidden_text", "confirm_verbs"):
            value = data.get(name)
            if value is None:
                continue
            if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
                raise ValueError(f"policy key {name!r} must be a list of strings")
        for pattern in data.get("forbidden_text", []):
            try:
                re.compile(pattern)
            except re.error as exc:
                raise ValueError(f"forbidden_text pattern {pattern!r} is not a valid regex: {exc}") from exc
        return cls(**data)

    @classmethod
    def load(cls, path: str | Path | None = None) -> "Policy":
        path = Path(path) if path else POLICY_FILE
        try:
            text = path.read_text(encoding="utf-8")
        except FileNotFoundError as exc:
            raise FileNotFoundError(
                f"policy file not found: {path}. Run from the repository root, or reinstall Mirx "
                f"with its config folder (pip install -e .) so config/policy.toml is present."
            ) from exc
        return cls.from_text(text)

    def check(self, cmd: Command, focused_app: str | None = None, element_label: str | None = None) -> Verdict:
        if cmd.verb in (v.lower() for v in self.forbidden_verbs):
            return Verdict("block", f"verb '{cmd.verb}' is forbidden")
        apps = [a.lower() for a in self.forbidden_apps]
        if cmd.verb == "open" and (cmd.target or "").lower() in apps:
            return Verdict("block", f"app '{cmd.target}' is forbidden")
        if focused_app and focused_app.lower() in apps and cmd.verb not in ("done", "wait"):
            return Verdict("block", f"acting inside forbidden app '{focused_app}'")
        # A click on a control whose label says what it does gets the same verdict as the verb:
        # clicking "Send" is sending, clicking "Delete" is deleting, clicking "Pay" is paying.
        if cmd.verb == "click" and element_label:
            if re.search(r"(?i)\b(pay|purchase|buy|checkout|transfer money)\b", element_label):
                return Verdict("block", "clicking a pay-like control")
            if re.search(r"(?i)\b(send|delete|remove|submit|trash|erase|confirm|unsubscribe|approve)\b", element_label):
                return Verdict("confirm", "'click' on a send/delete/confirm control needs approval on the phone")

        if cmd.verb == "goto":
            host = (urlparse(cmd.text or "").hostname or "").lower()
            if not host:
                return Verdict("block", "goto without a valid URL")
            for dom in self.forbidden_domains:
                dom = dom.lower()
                if host == dom or host.endswith("." + dom):
                    return Verdict("block", f"domain '{dom}' is forbidden")

        if cmd.verb == "type" and cmd.text:
            for pat in SECRET_PATTERNS:
                if re.search(pat, cmd.text):
                    return Verdict("block", "typing something that looks like a secret")
            for pat in self.forbidden_text:
                if re.search(pat, cmd.text):
                    return Verdict("block", f"text matches forbidden pattern '{pat}'")

        if cmd.verb in (v.lower() for v in self.confirm_verbs):
            return Verdict("confirm", f"'{cmd.verb}' needs approval on the phone")
        return Verdict("allow")
