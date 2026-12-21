"""Where Mirx finds files it ships: the config TOMLs and cockpit pages.

A checkout keeps `config/*.toml` at the repo root (editable installs, scripts), while a wheel
ships copies inside the `mirx` package (`src/mirx/config/`, declared as package-data). Both layouts
resolve through `config_dir()`, with `MIRX_CONFIG_DIR` as an explicit override.
"""

from __future__ import annotations

import os
from pathlib import Path

PACKAGE_DIR = Path(__file__).resolve().parent


def package_dir() -> Path:
    """The installed `mirx` package directory (works for wheels and editable installs)."""
    return PACKAGE_DIR


def config_dir() -> Path:
    """Config directory: `MIRX_CONFIG_DIR` if set, else repo-root `config/` in a checkout,
    else the packaged `config/` inside the wheel."""
    override = os.environ.get("MIRX_CONFIG_DIR")
    if override:
        return Path(override)
    repo_config = PACKAGE_DIR.parents[1] / "config"
    if (repo_config / "policy.toml").is_file():
        return repo_config
    return PACKAGE_DIR / "config"
