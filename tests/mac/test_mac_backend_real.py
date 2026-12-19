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


def test_takeover_watch_counts_untagged_events_and_ignores_mirx_events():
    """Part E1 on the real Mac: a second process posts an untagged event (counts as physical);
    events Mirx posts (tagged with MIRX_EVENT_TAG) do not count."""
    import json
    import pathlib
    import subprocess
    from mirx.agents.mac_ax import MIRX_EVENT_TAG, PyObjCBackend
    from mirx.agents.mac_takeover import MacTakeoverWatch

    root = pathlib.Path(__file__).resolve().parents[2]
    runs = root / "runs"
    runs.mkdir(exist_ok=True)
    log_path, ready_path = runs / "takeover_probe.jsonl", runs / "takeover_probe_ready.json"
    for p in (log_path, ready_path):
        if p.exists():
            p.unlink()
    backend = PyObjCBackend()
    proc = subprocess.Popen([sys.executable, str(root / "scripts/mac/click_window.py"),
                             str(log_path), str(ready_path)])
    w = MacTakeoverWatch().start()
    try:
        end = time.time() + 15
        while time.time() < end and not ready_path.exists():
            time.sleep(0.05)
        assert ready_path.exists(), "the test window should appear"
        time.sleep(0.4)
        pid = int(proc.pid)
        # Mirx's own hardware key events (tagged) do not count as a takeover
        from mirx.agents.mac_ax import chord_key
        kc = chord_key("cmd+3")
        backend.hardware_key(pid, kc[0], kc[1], owned=True)
        time.sleep(0.4)
        assert w.touched() is False, "Mirx's own tagged events must not count"
        assert w.events_seen >= 1 and w.mirx_events_ignored >= 1, "the tap should see and tag-ignore Mirx events"
        # a second process posts an untagged mouse move at the HID tap: counts as physical
        poster = ("import Quartz, time\n"
                  "ev = Quartz.CGEventCreateMouseEvent(None, Quartz.kCGEventMouseMoved, (600.0, 400.0), Quartz.kCGMouseButtonLeft)\n"
                  "Quartz.CGEventPost(Quartz.kCGHIDEventTap, ev)\n"
                  "time.sleep(0.05)\n")
        subprocess.run([sys.executable, "-c", poster], check=True, timeout=10)
        end = time.time() + 2
        while time.time() < end and not w.touched():
            time.sleep(0.02)
        assert w.touched() is True, "an untagged event from another process must count"
        assert w.last_at is not None
        w.clear()
        assert w.touched() is False
    finally:
        w.stop()
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
