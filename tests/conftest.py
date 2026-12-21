"""Markers and availability skips: `browser` tests need Playwright + Chromium; `windows`, `mac` and
`linux` tests need that real desktop with its app set. Unavailable ones are skipped, not failed.

A test marked with several system markers (the shared conformance suite) runs only on the system
it is currently on, and only if that system's desktop is available."""

import importlib.util
import os
import shutil
import sys

import pytest

SYSTEM_MARKERS = ("windows", "mac", "linux")


def pytest_configure(config):
    config.addinivalue_line("markers", "browser: needs the sandbox Chromium (Playwright)")
    config.addinivalue_line("markers", "windows: needs a real Windows desktop with Notepad and Calculator")
    config.addinivalue_line("markers", "mac: needs a real macOS desktop with TextEdit and Calculator (PyObjC)")
    config.addinivalue_line("markers", "linux: needs a real Linux desktop with gedit and Calculator (AT-SPI)")


def _browser_ok() -> bool:
    if importlib.util.find_spec("playwright") is None:
        return False
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            path = p.chromium.executable_path
            # the path is known before the browser is downloaded: it must also be on disk
            # (`python -m playwright install chromium`), or the browser tests are skipped, not failed
            return bool(path) and os.path.exists(path)
    except Exception:
        return False


def _windows_ok() -> bool:
    return sys.platform == "win32" and importlib.util.find_spec("pywinauto") is not None and \
        shutil.which("notepad.exe") is not None


def _mac_ok() -> bool:
    if sys.platform != "darwin" or importlib.util.find_spec("ApplicationServices") is None or not shutil.which("open"):
        return False
    try:                                      # without Accessibility the Mac cannot act: skip, do not fail
        from ApplicationServices import AXIsProcessTrusted  # type: ignore
        return bool(AXIsProcessTrusted())
    except Exception:  # noqa: BLE001
        return False


def _linux_ok() -> bool:
    return sys.platform.startswith("linux") and importlib.util.find_spec("pyatspi") is not None and \
        bool(shutil.which("gedit"))


def current_system() -> str:
    if sys.platform == "win32":
        return "windows"
    if sys.platform == "darwin":
        return "mac"
    return "linux"


def pytest_collection_modifyitems(config, items):
    browser_ok = _browser_ok()
    ok = {"windows": _windows_ok(), "mac": _mac_ok(), "linux": _linux_ok()}
    here = current_system()
    for item in items:
        # machine-owned test folders run only on that machine (e.g. tests/linux builds LinuxAgent)
        path = str(getattr(item, "path", "")).replace("\\", "/")
        if "/tests/linux/" in path and here != "linux":
            item.add_marker(pytest.mark.skip(reason="Linux agent tests run on Linux only"))
            continue
        if "/tests/mac/" in path and here != "mac":
            item.add_marker(pytest.mark.skip(reason="macOS agent tests run on macOS only"))
            continue
        marks = set(SYSTEM_MARKERS) & {m.name for m in item.iter_markers()}
        if marks:
            if here not in marks or not ok[here]:
                item.add_marker(pytest.mark.skip(reason=f"{'/'.join(sorted(marks))} desktop unavailable here ({here})"))
        if "browser" in item.keywords and not browser_ok:
            item.add_marker(pytest.mark.skip(reason="sandbox browser unavailable"))
