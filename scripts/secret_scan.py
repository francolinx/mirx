"""H02 secret scan: looks for real secrets in the whole git history without ever printing one.

Usage (from the repository root):
    python scripts/secret_scan.py              # exact values from .env (KEY/TOKEN/SECRET/PASSWORD, >= 12 chars)
    python scripts/secret_scan.py --patterns   # key-shaped strings (provider prefixes, bearer tokens, headers, URLs)

Exit code 1 on a hit. Prints commit and path (and value length / random-looking for --patterns), never a value.
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENV = ROOT / ".env"
SECRET_WORDS = ("KEY", "TOKEN", "SECRET", "PASSWORD")


def env_secrets() -> dict[str, str]:
    """Names and values of .env entries whose name holds KEY/TOKEN/SECRET/PASSWORD and value is >= 12 chars."""
    out: dict[str, str] = {}
    if not ENV.exists():
        return out
    for line in ENV.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, _, value = line.partition("=")
        name = name.strip()
        value = value.strip().strip('"').strip("'")
        if any(w in name.upper() for w in SECRET_WORDS) and len(value) >= 12:
            out[name] = value
    return out


def history() -> bytes:
    return subprocess.run(["git", "-C", str(ROOT), "log", "-p", "--all"], capture_output=True, check=True).stdout


def iter_changes(raw: bytes):
    """Yield (commit, path, line) for every line of the history diff."""
    commit, path = "?", "?"
    for bline in raw.splitlines():
        line = bline.decode("utf-8", errors="replace")
        if line.startswith("commit "):
            commit = line.split()[1][:12]
        elif line.startswith("diff --git "):
            m = re.match(r"diff --git a/(.*) b/(.*)$", line)
            path = m.group(2) if m else "?"
        yield commit, path, line


def scan_exact(raw: bytes, secrets: dict[str, str]) -> int:
    hits = 0
    seen = set()
    for commit, path, line in iter_changes(raw):
        for name, value in secrets.items():
            if value in line:
                key = (commit, path, name)
                if key not in seen:
                    seen.add(key)
                    hits += 1
                    print(f"REAL SECRET {name} in commit {commit} path {path}")
    return hits


PATTERNS = [
    ("provider prefix", re.compile(r"\b(?:sk-[A-Za-z0-9_\-]{16,}|sk-ant-[A-Za-z0-9_\-]{16,}|sk-proj-[A-Za-z0-9_\-]{16,}|"
                                   r"fw_[A-Za-z0-9]{16,}|ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|"
                                   r"AKIA[0-9A-Z]{16}|xox[baprs]-[A-Za-z0-9\-]{10,}|AIza[0-9A-Za-z_\-]{35})")),
    ("bearer token", re.compile(r"Bearer\s+([A-Za-z0-9._~+/=\-]{20,})")),
    ("env assignment", re.compile(r"\b(?:FLEET_TOKEN|FIREWORKS_API_KEY)\s*[=:]\s*[\"']?([^\s\"'`]+)")),
    ("url token", re.compile(r"[?&]token=([^&\s\"'`]+)")),
    ("header", re.compile(r"(?:X-Fleet-Token|X-Fireworks-Api-Key)\s*[:=]\s*[\"']?([^\s\"'`,}]+)", re.I)),
    ("key assignment", re.compile(r"\b[A-Z_]*(?:KEY|TOKEN|SECRET|PASSWORD)\s*[=:]\s*[\"']([A-Za-z0-9_\-+/=]{12,})[\"']")),
]


def looks_random(value: str) -> bool:
    if len(value) < 20:
        return False
    has_letter = any(c.isalpha() for c in value)
    has_digit = any(c.isdigit() for c in value)
    return has_letter and has_digit


def scan_patterns(raw: bytes) -> tuple[int, int]:
    random_hits = placeholder_hits = 0
    seen = set()
    for commit, path, line in iter_changes(raw):
        if not line.startswith("+") or line.startswith("+++"):
            continue
        for label, rx in PATTERNS:
            for m in rx.finditer(line):
                value = m.group(1) if m.groups() else m.group(0)
                key = (commit, path, label, len(value), looks_random(value))
                if key in seen:
                    continue
                seen.add(key)
                kind = "RANDOM-LOOKING" if looks_random(value) else "placeholder"
                if looks_random(value):
                    random_hits += 1
                else:
                    placeholder_hits += 1
                print(f"{kind:14} {label:15} commit {commit} path {path} value_len={len(value)}")
    return random_hits, placeholder_hits


def main(argv: list[str]) -> int:
    raw = history()
    secrets = env_secrets()
    exact = scan_exact(raw, secrets)
    print(f"exact scan: {len(secrets)} secret value(s) from .env checked against history; {exact} hit(s)")
    if "--patterns" in argv:
        random_hits, placeholder_hits = scan_patterns(raw)
        print(f"pattern scan: {random_hits} random-looking hit(s), {placeholder_hits} placeholder hit(s)")
        if random_hits:
            return 1
    return 1 if exact else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
