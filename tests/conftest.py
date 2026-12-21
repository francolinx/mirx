"""Markers and availability skips: `browser` tests need Playwright + Chromium; `windows`, `mac` and
`linux` tests need that real desktop with its app set. Unavailable ones are skipped, not failed.

A test marked with several system markers (the shared conformance suite) runs only on the system
it is currently on, and only if that system's desktop is available.

The machine-owned folders tests/linux and tests/mac are skipped on other systems, except the
pure-offline modules listed in OFFLINE_TEST_FILES (fakes and recorded samples only: no real
desktop, no platform-only import), which run on every system."""

import importlib.util
import os
import shutil
import sys

import pytest

SYSTEM_MARKERS = ("windows", "mac", "linux")

# Pure-offline modules inside the machine folders: no real desktop and no platform-only import, so
# they run on every OS. Modules that build LinuxAgent carry their own Linux skipif so they run their
# offline checks on Linux and skip elsewhere; modules that need a real desktop stay out of this set.
OFFLINE_TEST_FILES = {
    "tests/linux/test_dota_bars.py",
    "tests/linux/test_dota_bridge_e2e.py",
    "tests/linux/test_dota_captain.py",
    "tests/linux/test_dota_clips.py",
    "tests/linux/test_dota_coach_page.py",
    "tests/linux/test_dota_first_contact.py",
    "tests/linux/test_dota_hands.py",
    "tests/linux/test_dota_install.py",
    "tests/linux/test_dota_item_coach_afford.py",
    "tests/linux/test_dota_lua.py",
    "tests/linux/test_dota_memory.py",
    "tests/linux/test_dota_modes.py",
    "tests/linux/test_dota_pixels.py",
    "tests/linux/test_dota_real_match.py",
    "tests/linux/test_dota_rescue_blackbox.py",
    "tests/linux/test_dota_screen_map.py",
    "tests/linux/test_dota_start.py",
    "tests/linux/test_dota_strategist_prompt.py",
    "tests/linux/test_dota_team_feed.py",
    "tests/linux/test_dota_watcher_p6.py",
    "tests/linux/test_linux_dota_target.py",
    "tests/linux/test_linux_live.py",
    "tests/linux/test_linux_offline.py",
    "tests/linux/test_voice_keys.py",
    "tests/mac/test_human_takeover.py",
    "tests/mac/test_mac_blackbox.py",
    "tests/mac/test_mac_conformance_offline.py",
    "tests/mac/test_mac_hardware_click.py",
    "tests/mac/test_mac_iphone.py",
    "tests/mac/test_mac_offline.py",
    "tests/mac/test_mac_phone_keys.py",
    "tests/mac/test_mac_phone_move.py",
    "tests/mac/test_mac_phone_typing.py",
    "tests/mac/test_mac_picture.py",
    "tests/mac/test_mac_saturday_kit.py",
    "tests/mac/test_mac_takeover.py",
}


def _is_offline_module(path: str) -> bool:
    return any(path.endswith("/" + rel) for rel in OFFLINE_TEST_FILES)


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
        # machine-owned test folders run only on that machine (e.g. tests/linux builds LinuxAgent),
        # except the pure-offline modules in OFFLINE_TEST_FILES, which run everywhere
        path = str(getattr(item, "path", "")).replace("\\", "/")
        offline = _is_offline_module(path)
        if "/tests/linux/" in path and here != "linux" and not offline:
            item.add_marker(pytest.mark.skip(reason="Linux agent tests run on Linux only"))
            continue
        if "/tests/mac/" in path and here != "mac" and not offline:
            item.add_marker(pytest.mark.skip(reason="macOS agent tests run on macOS only"))
            continue
        marks = set(SYSTEM_MARKERS) & {m.name for m in item.iter_markers()}
        if marks:
            if here not in marks or not ok[here]:
                item.add_marker(pytest.mark.skip(reason=f"{'/'.join(sorted(marks))} desktop unavailable here ({here})"))
        if "browser" in item.keywords and not browser_ok:
            item.add_marker(pytest.mark.skip(reason="sandbox browser unavailable"))
