"""Machine-checkable claims in the user-facing docs (open-source readiness audit, 20 Dec 2026).

These tests do not judge prose. They check the things a stranger following README and the
SETUP_*.md files relies on: relative links resolve, the commands and paths named in the docs
exist, the environment switches they describe are real, and `.env.example` carries no secret.
"""
from __future__ import annotations

import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]
USER_DOCS = [
    "README.md",
    "docs/ARCHITECTURE.md",
    "docs/SETUP_SPARK.md",
    "docs/SETUP_MAC.md",
    "docs/SETUP_DOTA.md",
    "docs/REAL_APPS.md",
    "docs/HUMAN_TAKEOVER.md",
    "docs/ECHO_REVIEW.md",
    "docs/SKETCH_AND_VOICE.md",
    "docs/DOTA_COACH.md",
    "docs/DEMO_SCRIPT.md",
    "docs/SUBMISSION.md",
    "docs/MASTER.md",
]

_LINK = re.compile(r"\[[^\]]*\]\(([^)]+)\)")
_CODE_PATH = re.compile(
    r"`((?:scripts|src|tests|docs)/[A-Za-z0-9_./\-]+\.(?:py|lua|sh|ps1|md|toml|json|cfg))`"
)


def test_relative_links_in_user_docs_resolve():
    broken = []
    for name in USER_DOCS:
        f = ROOT / name
        for i, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            for m in _LINK.finditer(line):
                target = m.group(1).split("#")[0].strip()
                if not target or target.startswith(("http://", "https://", "mailto:")):
                    continue
                if not (f.parent / target).resolve().exists():
                    broken.append(f"{name}:{i}: {target}")
    assert broken == []


def test_code_paths_named_in_user_docs_exist():
    # MASTER.md is the planner's historical log and cites a status file from the Mac session
    # (docs/fleet/status/mac/ADVISER.md) that was never merged; the user-facing docs must hold.
    missing = []
    for name in USER_DOCS:
        if name == "docs/MASTER.md":
            continue
        f = ROOT / name
        for m in _CODE_PATH.finditer(f.read_text(encoding="utf-8")):
            rel = m.group(1)
            if not (ROOT / rel).exists():
                missing.append(f"{name}: {rel}")
    assert missing == []


def test_readme_has_macos_and_linux_commands():
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    assert ".venv/bin/python" in text
    assert "cp .env.example .env" in text
    assert "browser,mac,frames" in text
    assert "linux" in text and "instead of `mac`" in text


def test_readme_points_a_new_user_at_first_run():
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "scripts/first_run.py" in text
    assert (ROOT / "scripts" / "first_run.py").exists()


def test_documented_extras_exist_in_pyproject():
    text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    after = text.split("[project.optional-dependencies]", 1)[1].splitlines()[1:]
    extras = set()
    for line in after:
        if line.startswith("["):
            break
        m = re.match(r"^([a-z]+)\s*=", line)
        if m:
            extras.add(m.group(1))
    for extra in ("dev", "llm", "server", "browser", "windows", "mac", "linux", "frames", "voice"):
        assert extra in extras, f"extra {extra!r} is not in pyproject.toml"


def test_setup_spark_installs_frames_extra():
    # scripts/first_run.py lists picture mode (Pillow, extra frames) as needed for the first demo.
    text = (ROOT / "docs" / "SETUP_SPARK.md").read_text(encoding="utf-8")
    line = next(l for l in text.splitlines() if "pip install -e" in l)
    assert "frames" in line


def test_documented_env_switches_exist_in_source():
    files = list((ROOT / "src").rglob("*.py")) + list((ROOT / "scripts").glob("*.py"))
    src = "\n".join(p.read_text(encoding="utf-8", errors="ignore") for p in files)
    for switch in (
        "MIRX_LIVE",
        "MIRX_INSTANT_PLUS",
        "MIRX_STT_EARLY",
        "MIRX_DOTA_LOCAL_LOBBY",
        "MIRX_OVERLAY_POS",
    ):
        assert switch in src, f"{switch} is named in the docs but not read by src/mirx"
        named = any(switch in (ROOT / d).read_text(encoding="utf-8") for d in USER_DOCS)
        assert named, f"{switch} is read by src/mirx but no user-facing doc mentions it"


def test_cli_flags_named_in_setup_docs_exist():
    checks = {
        "scripts/first_run.py": ["--check"],
        "scripts/linux/dota_start.py": ["--check", "--print-config", "--sim", "--strategy-interval", "--interval"],
        "scripts/linux/dota_install.py": ["--check", "--apply", "--undo", "--stronger-desires"],
        "scripts/linux/dota_clips.py": ["--video", "--started-at", "--match-data"],
        "scripts/linux/run_linux_tasks.py": ["--set", "--only"],
        "scripts/sketch_paint.py": ["--plan-only", "--change", "--runs"],
        "scripts/mirx_voice.py": ["--listen", "--say", "--mic-check"],
    }
    for rel, flags in checks.items():
        text = (ROOT / rel).read_text(encoding="utf-8")
        for flag in flags:
            assert flag in text, f"{rel} does not define {flag} named in the docs"


def test_documented_agent_runner_flags_exist():
    text = (ROOT / "src" / "mirx" / "agent_runner.py").read_text(encoding="utf-8")
    for flag in ("--agent", "--name", "--url", "--real", "--allow-iphone-mirror"):
        assert flag in text, f"agent_runner.py does not define {flag}"


def test_env_example_has_no_secret_values_and_env_is_ignored():
    example = (ROOT / ".env.example").read_text(encoding="utf-8")
    for line in example.splitlines():
        s = line.strip()
        if s.startswith("#") or "=" not in s:
            continue
        key, value = s.split("=", 1)
        if key.strip() == "NEXUS_BASE_URL":
            assert value.strip().startswith("https://"), "NEXUS_BASE_URL should be a URL"
        else:
            assert value.strip() == "", f"{key.strip()} must be empty in .env.example"
    ignore = (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert ".env" in [l.strip() for l in ignore]
    assert "!.env.example" in [l.strip() for l in ignore]


def test_dota_docs_have_unique_section_numbers():
    text = (ROOT / "docs" / "SETUP_DOTA.md").read_text(encoding="utf-8")
    heads = re.findall(r"^###?\s+(\d+[a-z]?)\.", text, re.M)
    duplicates = {h for h in heads if heads.count(h) > 1}
    assert duplicates == set(), f"duplicate section numbers in SETUP_DOTA.md: {sorted(duplicates)}"
