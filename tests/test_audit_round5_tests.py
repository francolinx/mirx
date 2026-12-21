"""Round-5 audit fixes (20 December 2026): the remaining offline Linux modules are allowlisted
with their own Linux skips, and historical docs no longer point at the old `config/` location."""
from __future__ import annotations

import ast
import importlib.util
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]

NEWLY_ALLOWLISTED = (
    "tests/linux/test_linux_offline.py",
    "tests/linux/test_linux_live.py",
    "tests/linux/test_linux_dota_target.py",
)


def _read(name: str) -> str:
    return (ROOT / name).read_text(encoding="utf-8")


def _conftest():
    spec = importlib.util.spec_from_file_location("mirx_tests_conftest_r5", ROOT / "tests" / "conftest.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class _FakeItem:
    def __init__(self, path: str):
        self.path = path
        self.keywords: dict = {}
        self.added = []

    def add_marker(self, marker):
        self.added.append(marker)

    def iter_markers(self, name=None):
        return iter(self.added)


def test_allowlist_includes_the_newly_enabled_linux_modules():
    files = _conftest().OFFLINE_TEST_FILES
    for rel in NEWLY_ALLOWLISTED:
        assert rel in files, f"{rel} missing from OFFLINE_TEST_FILES"
        assert (ROOT / rel).is_file()


def test_newly_allowlisted_modules_are_not_skipped_by_the_folder_rule_on_other_os(monkeypatch):
    conftest = _conftest()
    for here in ("windows", "mac"):
        monkeypatch.setattr(conftest, "current_system", lambda h=here: h)
        monkeypatch.setattr(conftest, "_browser_ok", lambda: False)
        monkeypatch.setattr(conftest, "_windows_ok", lambda: True)
        monkeypatch.setattr(conftest, "_mac_ok", lambda: True)
        monkeypatch.setattr(conftest, "_linux_ok", lambda: False)
        items = [_FakeItem("/repo/" + rel) for rel in NEWLY_ALLOWLISTED]
        conftest.pytest_collection_modifyitems(None, items)
        for item in items:
            assert item.added == [], f"{item.path} was skipped by the folder rule on {here}"


def test_every_linux_agent_construction_is_guarded_for_non_linux():
    # test_linux_offline.py: tests that build LinuxAgent (directly or via dialog_agent) carry a
    # per-test skipif; the helper itself must not carry the decorator (it would not skip anything).
    tree = ast.parse(_read("tests/linux/test_linux_offline.py"))

    def uses_agent(fn: ast.FunctionDef) -> bool:
        for node in ast.walk(fn):
            if isinstance(node, ast.Call):
                name = node.func.attr if isinstance(node.func, ast.Attribute) else getattr(node.func, "id", "")
                if name in ("LinuxAgent", "dialog_agent"):
                    return True
        return False

    def is_skipped(fn: ast.FunctionDef) -> bool:
        for dec in fn.decorator_list:
            text = ast.unparse(dec)
            if "skipif" in text and "startswith" in text and "linux" in text and "not " in text:
                return True
        return False

    found = False
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name == "dialog_agent":
            assert not node.decorator_list, "dialog_agent is a helper: a skipif on it skips no test"
        if isinstance(node, ast.FunctionDef) and node.name.startswith("test_") and uses_agent(node):
            found = True
            assert is_skipped(node), f"{node.name} builds LinuxAgent without a Linux skipif"
    assert found

    for rel in ("tests/linux/test_linux_live.py", "tests/linux/test_linux_dota_target.py"):
        text = _read(rel)
        assert re.search(r"^pytestmark = pytest\.mark\.skipif\(not sys\.platform\.startswith\(\"linux\"\)",
                         text, re.M), f"{rel} lacks a module-level Linux skipif"


def test_historical_docs_point_at_the_moved_config_directory():
    live_path_docs = (
        "docs/ARCHITECTURE_GAPS_18DEC.md",
        "docs/PATTERNS.md",
        "docs/CODE_REVIEW.md",
        "docs/SETUP_DOTA.md",
        "docs/fleet/status/spark/RESULTS.md",
        "docs/REAL_APPS.md",
        "docs/SKETCH_AND_VOICE.md",
    )
    for name in live_path_docs:
        text = _read(name)
        assert not re.search(r"(?<![A-Za-z0-9_/])config/[a-z_]+\.toml", text), f"{name} still says config/*.toml"
        for rel in re.findall(r"`(src/mirx/config/[a-z_]+\.toml)`", text):
            assert (ROOT / rel).is_file(), f"{name} names a missing file: {rel}"


def test_setup_docs_neutralize_personal_names_but_keep_provenance():
    mac = _read("docs/SETUP_MAC.md")
    spark = _read("docs/SETUP_SPARK.md")
    assert "Franco" not in mac and "Franco" not in spark
    assert "18 December 2026" in mac and "macOS 27.3" in mac      # provenance kept
    assert "DGX Spark" in spark and "Ubuntu 24.04.5" in spark     # provenance kept


def test_docs_audit_tests_still_pass():
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "tests/test_audit_docs.py",
         "tests/test_audit_round4_docs.py"],
        cwd=ROOT, capture_output=True, text=True, timeout=180,
    )
    assert result.returncode == 0, result.stdout + result.stderr
