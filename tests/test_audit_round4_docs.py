"""Round-4 audit fixes (20 December 2026): docs consistency, retired files, env switches,
plan-price source note, the narrowed folder rule in tests/conftest.py and the rehearsal output dir."""
from __future__ import annotations

import importlib.util
import pathlib
import re

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]


def _read(name: str) -> str:
    return (ROOT / name).read_text(encoding="utf-8")


def _conftest():
    spec = importlib.util.spec_from_file_location("mirx_tests_conftest", ROOT / "tests" / "conftest.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_subway_numbers_present_and_sourced():
    # Both records are true: the later high score on the newer M-65 code, and the MLOOP219 median.
    for name in ("README.md", "docs/DEMO_SCRIPT.md", "docs/SUBMISSION.md"):
        text = _read(name)
        assert "1,820" in text and "36.8 s" in text, f"{name} lacks the latest high score"
        assert "MLOOP219" in text and "11.45 s" in text and "24.7 s" in text, f"{name} lacks the MLOOP219 median"
    assert "1,820" in _read("docs/MASTER.md") and "36.8 s alive" in _read("docs/MASTER.md")
    now = _read("docs/fleet/status/mac/NOW.md")
    assert "MLOOP219" in now and "11.45 s" in now and "24.7 s" in now
    readme = _read("README.md")
    assert "`MASTER.md` §9" in readme and "`machine/mac` NOW.md" in readme


def test_master_has_historical_banner_and_no_dead_adviser_reference():
    master = _read("docs/MASTER.md")
    assert "Historical planner log, not setup instructions" in master
    assert "docs/fleet/status/mac/ADVISER.md" in master
    assert "never merged into this repository" in master
    assert not (ROOT / "docs" / "fleet" / "status" / "mac" / "ADVISER.md").exists()


def test_demo_script_paths_are_labelled_francos_machine():
    demo = _read("docs/DEMO_SCRIPT.md")
    assert "Franco's own machine paths" in demo
    assert "not setup instructions" in demo


def test_submission_repo_wording_is_honest_without_placeholder():
    sub = _read("docs/SUBMISSION.md")
    assert "https://github.com/francolinx/mirx" in sub
    assert "private during the buildathon" in sub
    assert "private until Franco publishes it" not in sub
    assert "replace with the result" not in sub


def test_retired_files_are_removed_and_unreferenced_by_code():
    assert not (ROOT / "README_PACK.txt").exists()
    assert not (ROOT / "MASTER_PROMPT.md").exists()
    for folder in ("src", "scripts", "tests"):
        for p in (ROOT / folder).rglob("*.py"):
            if p.resolve() == pathlib.Path(__file__).resolve():
                continue
            text = p.read_text(encoding="utf-8", errors="ignore")
            assert "README_PACK.txt" not in text, p
            assert "MASTER_PROMPT.md" not in text, p


def test_env_example_documents_every_mirx_switch_read_by_the_package():
    example = _read(".env.example")
    assert "NEXUS_BASE_URL=https://api.fireworks.ai/inference/v1" in example
    documented = set(re.findall(r"MIRX_[A-Z0-9_]+", example))
    source = "\n".join(p.read_text(encoding="utf-8", errors="ignore")
                       for p in (ROOT / "src" / "mirx").rglob("*.py"))
    used = set(re.findall(r"os\.environ\.get\(\s*[\"'](MIRX_[A-Z0-9_]+)", source))
    used |= set(re.findall(r"os\.getenv\(\s*[\"'](MIRX_[A-Z0-9_]+)", source))
    assert used, "no MIRX_ env switches found in src/mirx"
    assert used <= documented, f"not documented in .env.example: {sorted(used - documented)}"
    for key in ("MIRX_LIVE", "MIRX_STT", "MIRX_STT_MODEL", "MIRX_CONFIG_DIR", "MIRX_DOTA_LOCAL_LOBBY"):
        assert key in documented


def test_prices_plan_prices_carry_a_source_note():
    path = ROOT / "src" / "mirx" / "config" / "prices.toml"
    if not path.exists():
        path = ROOT / "config" / "prices.toml"
    text = path.read_text(encoding="utf-8")
    assert "https://fireworks.ai/pricing" in text
    assert "docs/HANDOFF.md and README cite no plan price" in text
    urls = set(re.findall(r"https?://[^\s)]+", text))
    assert urls == {"https://fireworks.ai/pricing"}


def test_real_demo_rehearsal_accepts_an_output_dir():
    script = _read("scripts/real_demo_rehearsal.py")
    assert "MIRX_REAL_DEMO_OUT" in script and '"--out"' in script
    test = _read("tests/test_join_and_real_demo.py")
    assert "MIRX_REAL_DEMO_OUT" in test and "tmp_path" in test


class _FakeItem:
    def __init__(self, path: str, marks=()):
        self.path = path
        self.keywords: dict = {}
        self._marks = list(marks)
        self.added = []

    def add_marker(self, marker):
        self.added.append(marker)

    def iter_markers(self, name=None):
        all_marks = self._marks + self.added
        if name is not None:
            return [m for m in all_marks if m.name == name]
        return iter(all_marks)


def test_folder_rule_skips_only_non_offline_modules(monkeypatch):
    conftest = _conftest()
    monkeypatch.setattr(conftest, "current_system", lambda: "windows")
    monkeypatch.setattr(conftest, "_browser_ok", lambda: False)
    monkeypatch.setattr(conftest, "_windows_ok", lambda: True)
    monkeypatch.setattr(conftest, "_mac_ok", lambda: False)
    monkeypatch.setattr(conftest, "_linux_ok", lambda: True)
    offline_mac = _FakeItem("/repo/tests/mac/test_mac_offline.py")
    online_mac = _FakeItem("/repo/tests/mac/test_mac_desktop.py")
    offline_linux = _FakeItem("/repo/tests/linux/test_dota_bars.py")
    online_linux = _FakeItem("/repo/tests/linux/test_linux_desktop.py")
    conftest.pytest_collection_modifyitems(None, [offline_mac, online_mac, offline_linux, online_linux])
    assert offline_mac.added == [] and offline_linux.added == []
    assert any(m.name == "skip" for m in online_mac.added)
    assert any(m.name == "skip" for m in online_linux.added)


def test_offline_test_file_list_is_real_and_excludes_desktop_modules():
    conftest = _conftest()
    files = conftest.OFFLINE_TEST_FILES
    for rel in files:
        assert (ROOT / rel).is_file(), f"OFFLINE_TEST_FILES names a missing file: {rel}"
    for rel in ("tests/linux/test_linux_desktop.py", "tests/mac/test_mac_desktop.py",
                "tests/mac/test_mac_backend_real.py"):
        assert rel not in files
    for rel in ("tests/linux/test_linux_offline.py", "tests/linux/test_linux_live.py",
                "tests/linux/test_linux_dota_target.py"):
        assert rel in files


def test_mac_offline_tests_write_runs_under_tmp_path():
    for rel in ("tests/mac/test_mac_offline.py", "tests/mac/test_mac_conformance_offline.py"):
        text = _read(rel)
        assert "def runs_dir(tmp_path, monkeypatch):" in text
        assert 'monkeypatch.setattr(guards, "RUNS_DIR", runs)' in text
