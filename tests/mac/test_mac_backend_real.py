"""Real macOS checks of the PyObjC backend that need no Accessibility permission: process launch,
the CG window list, window capture (Screen Recording) and terminate. Marked `mac`; skipped when
PyObjC is not installed (other systems)."""

from __future__ import annotations

import sys
import time

import pytest

pytestmark = pytest.mark.mac

if sys.platform != "darwin":
    pytest.skip("macOS only", allow_module_level=True)

ApplicationServices = pytest.importorskip("ApplicationServices")
from mirx.agents.mac_ax import PyObjCBackend  # noqa: E402


def test_permission_reads_match_the_system_checks():
    backend = PyObjCBackend()
    assert backend.trusted() == bool(ApplicationServices.AXIsProcessTrusted())
    assert isinstance(backend.screen_capture_trusted(), bool)


def test_launch_window_list_capture_and_terminate_without_accessibility():
    backend = PyObjCBackend()
    pid = backend.launch("/System/Applications/Calculator.app", "com.apple.calculator")
    assert pid, "Calculator should start"
    try:
        end = time.time() + 8
        wins: list[dict] = []
        while time.time() < end:
            wins = [w for w in backend.cg_windows(pid) if w["layer"] == 0 and 0 < w["w"] < 1200 and w["h"] > 100]
            if wins:
                break
            time.sleep(0.25)
        assert wins, "the Calculator window should appear in the CG window list"
        assert backend.bundle_id(pid) == "com.apple.calculator"
        png = backend.capture_window(wins[0]["id"]) if backend.screen_capture_trusted() else None
        if backend.screen_capture_trusted():
            assert png is not None and png.startswith(b"\x89PNG")
    finally:
        backend.terminate(pid)
    end = time.time() + 5
    while time.time() < end and backend.pid_alive(pid):
        time.sleep(0.2)
    assert not backend.pid_alive(pid), "terminate() should end the launched process"
