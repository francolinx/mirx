"""Markers and availability skips: `browser` tests need Playwright + Chromium, `windows` tests need
a real Windows desktop with Notepad/Calculator. Unavailable ones are skipped, not failed."""

import importlib.util
import shutil

import pytest


def pytest_configure(config):
    config.addinivalue_line("markers", "browser: needs the sandbox Chromium (Playwright)")
    config.addinivalue_line("markers", "windows: needs a real Windows desktop with Notepad and Calculator")


def _browser_ok() -> bool:
    if importlib.util.find_spec("playwright") is None:
        return False
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            path = p.chromium.executable_path
            return bool(path)
    except Exception:
        return False


def _windows_ok() -> bool:
    import sys
    return sys.platform == "win32" and importlib.util.find_spec("pywinauto") is not None and \
        shutil.which("notepad.exe") is not None


def pytest_collection_modifyitems(config, items):
    browser_ok, windows_ok = _browser_ok(), _windows_ok()
    for item in items:
        if "browser" in item.keywords and not browser_ok:
            item.add_marker(pytest.mark.skip(reason="sandbox browser unavailable"))
        if "windows" in item.keywords and not windows_ok:
            item.add_marker(pytest.mark.skip(reason="Windows desktop unavailable"))
