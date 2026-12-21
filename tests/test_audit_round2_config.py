"""Open-source readiness audit, round 2: packaging and config regressions.

Builds a wheel from a temporary copy of the repository (no network) to check that files outside
`*.py` actually ship, and simulates the layout of a non-editable install to document the config
loading gap.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
import tomllib
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config"


def _extras() -> dict[str, list[str]]:
    return tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["optional-dependencies"]


def test_browser_extra_declares_pillow_used_by_picture_and_live_mode():
    """browser.py imports PIL in picture observe and live capture; frames.py grey_grid does too."""
    names = [re.split(r"[<>=!~ ]", r)[0].lower() for r in _extras()["browser"]]
    assert "websockets" in names and "pillow" in names


def test_first_run_and_readme_extras_exist_in_pyproject():
    extras = _extras()
    # scripts/first_run.py PARTS: every extra it can name must be installable.
    text = (ROOT / "scripts" / "first_run.py").read_text(encoding="utf-8")
    block = text.split("PARTS = [", 1)[1].split("\n]", 1)[0]
    for extra in re.findall(r'"([a-z]+)",\s*"[A-Za-z0-9_.]+",\s*(?:True|False)', block):
        assert extra in extras, f"first_run.py names extra {extra!r} missing from pyproject.toml"
    # README install lines: every extra it tells a stranger to install must exist.
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    named = [e.strip() for group in re.findall(r'pip install -e "\.\[([^\]]+)\]"', readme)
             for e in group.split(",")]
    assert named, "README has no pip install -e line"
    for extra in named:
        assert extra in extras, f"README installs extra {extra!r} missing from pyproject.toml"


def test_policy_toml_comment_does_not_claim_validation_and_all_fields_load():
    text = (CONFIG / "policy.toml").read_text(encoding="utf-8")
    assert "validated" not in text
    assert "not yet read by the code" in text
    from mirx.policy import Policy
    data = tomllib.loads(text)["policy"]
    pol = Policy.load()
    for key, value in data.items():
        assert getattr(pol, key) == value, key


def test_wheel_ships_cockpit_pages(tmp_path):
    """A non-editable `pip install .` must include the cockpit HTML the dispatcher serves."""
    if shutil.which(sys.executable) is None:  # pragma: no cover
        pytest.skip("no python executable")
    work = tmp_path / "repo"
    work.mkdir()
    for name in ("pyproject.toml", "README.md", "LICENSE"):
        shutil.copy2(ROOT / name, work / name)
    shutil.copytree(ROOT / "src", work / "src",
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    out = tmp_path / "dist"
    out.mkdir()
    script = (
        "import setuptools.build_meta as b, sys; "
        "print(b.build_wheel(sys.argv[1]))"
    )
    proc = subprocess.run([sys.executable, "-c", script, str(out)], cwd=work,
                          capture_output=True, text=True)
    if proc.returncode != 0:
        if "No module named 'setuptools'" in proc.stderr:
            pytest.skip("setuptools is not installed")
        pytest.fail(f"wheel build failed:\n{proc.stdout}\n{proc.stderr}")
    wheel = next(out.glob("*.whl"))
    names = set(zipfile.ZipFile(wheel).namelist())
    assert "mirx/cockpit/index.html" in names
    assert "mirx/cockpit/mic_clock.html" in names
    meta = zipfile.ZipFile(wheel).read("mirx-0.1.0.dist-info/METADATA").decode("utf-8")
    assert "License: MIT" in meta and "Mirx is a phone cockpit" in meta


@pytest.mark.xfail(strict=False, reason=(
    "config/*.toml are outside the package and the loaders resolve Path(__file__).parents[2]/config, "
    "so a non-editable wheel install cannot find them; tracked in OPEN_SOURCE_AUDIT"))
def test_wheel_layout_can_load_config(tmp_path):
    """Simulate a non-editable install (site-packages/mirx, no repo-root config/) and load every config."""
    site = tmp_path / "venv" / "lib" / "python3.11" / "site-packages"
    site.mkdir(parents=True)
    shutil.copytree(ROOT / "src" / "mirx", site / "mirx",
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    runs = tmp_path / "runs"
    code = (
        "from mirx.policy import Policy; "
        "assert Policy.load().forbidden_verbs; "
        "from mirx.router import load_prices; "
        "assert load_prices(); "
        "from mirx.story import CardDeck; "
        f"assert CardDeck({str(runs)!r}).cards(); "
        "from mirx.agents.linux_keys import load_word_lists; "
        "assert load_word_lists()"
    )
    env = {"PYTHONPATH": str(site), "PATH": "/usr/bin:/bin", "HOME": str(tmp_path)}
    proc = subprocess.run([sys.executable, "-c", code], cwd=tmp_path, env=env,
                          capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
