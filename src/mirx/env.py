"""Load key=value pairs from the repo-root .env into os.environ (never printed, never logged)."""

from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def load_dotenv(path: str | Path | None = None) -> None:
    path = Path(path) if path else ROOT / ".env"
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def fleet_token() -> str:
    load_dotenv()
    token = os.environ.get("FLEET_TOKEN", "")
    if not token:
        raise RuntimeError("FLEET_TOKEN is not set. Put it in .env (never commit it); "
                           "`python scripts/first_run.py` creates .env and a fleet token.")
    return token
