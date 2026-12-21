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


@pytest.fixture(scope="module")
def probe_window(tmp_path_factory):
    """One recording test window (scripts/mac/click_window.py) for the whole module: killing one
    Python GUI process and launching another in the same test run can leave macOS's front-app
    state pointing at the dead process, so both real event tests share one window."""
    import json
    import pathlib
    import subprocess
    from mirx.agents.mac_ax import PyObjCBackend

    root = pathlib.Path(__file__).resolve().parents[2]
    runs = tmp_path_factory.mktemp("backend_real_probe")     # never write into the repo's runs/
    log_path, ready_path = runs / "backend_real_probe.jsonl", runs / "backend_real_probe_ready.json"
    backend = PyObjCBackend()
    proc = subprocess.Popen([sys.executable, str(root / "scripts/mac/click_window.py"),
                             str(log_path), str(ready_path)])
    try:
        end = time.time() + 15
        while time.time() < end and not ready_path.exists():
            time.sleep(0.05)
        assert ready_path.exists(), "the test window should appear"
        time.sleep(0.5)
        ready = json.loads(ready_path.read_text())
        rf = ready["frame_top_left"]
        wins = [w for w in backend.cg_windows(int(proc.pid)) if w["layer"] == 0
                and abs(w["x"] - rf[0]) <= 2 and abs(w["y"] - rf[1]) <= 2]
        assert wins, "the test window should be in the CG window list"
        frame = (wins[0]["x"], wins[0]["y"], wins[0]["w"], wins[0]["h"])
        yield {"proc": proc, "backend": backend, "log": log_path, "frame": frame}
    finally:
        proc.kill()
        proc.wait(timeout=5)
        for p in (log_path, ready_path):
            p.unlink(missing_ok=True)


def test_takeover_watch_counts_untagged_events_and_ignores_mirx_events(probe_window):
    """Part E1 on the real Mac: a second process posts an untagged event (counts as physical);
    events Mirx posts (tagged with MIRX_EVENT_TAG) do not count."""
    import subprocess
    from mirx.agents.mac_ax import chord_key
    from mirx.agents.mac_takeover import MacTakeoverWatch

    backend, proc = probe_window["backend"], probe_window["proc"]
    w = MacTakeoverWatch().start()
    try:
        pid = int(proc.pid)
        # Mirx's own hardware key events (tagged) do not count as a takeover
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


def test_hardware_click_lands_with_hold_on_our_own_window(probe_window):
    """Part F1 on the real Mac: hardware_click on our own test window lands at the right point,
    honours the hold, and is refused for an unowned window or a point outside the frame."""
    import json

    backend, proc, log_path = probe_window["backend"], probe_window["proc"], probe_window["log"]
    frame = probe_window["frame"]
    log_path.write_text("")
    with pytest.raises(RuntimeError, match="refused"):
        backend.hardware_click(int(proc.pid), frame[0] + 10, frame[1] + 10, frame=frame, owned=False)
    with pytest.raises(RuntimeError, match="refused"):
        backend.hardware_click(int(proc.pid), frame[0] + frame[2] + 20, frame[1] + 10, frame=frame, owned=True)
    targets = [(60.0, 60.0), (frame[2] - 60.0, frame[3] - 60.0), (frame[2] / 2, frame[3] / 2)]
    for x, y in targets:
        backend.hardware_click(int(proc.pid), frame[0] + x, frame[1] + y, frame=frame, owned=True, hold_ms=60)
        time.sleep(0.1)
    time.sleep(0.4)
    rows = [json.loads(l) for l in log_path.read_text().splitlines() if l.strip()]
    assert len(rows) == len(targets)
    for row, (x, y) in zip(rows, targets):
        assert abs(row["x"] - x) <= 2.0 and abs(row["y"] - y) <= 2.0
        assert 45.0 <= row["hold_ms"] <= 150.0, row["hold_ms"]


def test_hardware_key_delivers_and_leaves_no_modifier_stuck(probe_window):
    """Part F2 on the real Mac: hardware_key delivers Command-3 and a letter to our own window
    (keycode + flags recorded, never text) and the key-up clears the modifier so the session's
    modifier state is clean afterwards."""
    import json
    import Quartz as Q
    from mirx.agents.mac_ax import chord_key, text_key

    backend, proc, log_path = probe_window["backend"], probe_window["proc"], probe_window["log"]
    log_path.write_text("")
    pid = int(proc.pid)
    kc = chord_key("cmd+3")
    backend.hardware_key(pid, kc[0], kc[1], owned=True)
    time.sleep(0.1)
    tk = text_key("a")
    backend.hardware_key(pid, tk[0], tk[1], owned=True)
    time.sleep(0.3)
    rows = [json.loads(l) for l in log_path.read_text().splitlines() if l.strip()]
    keys = [r for r in rows if r.get("kind") == "key"]
    assert len(keys) >= 2
    assert keys[0]["keycode"] == kc[0] and (keys[0]["flags"] & 0x100000) == 0x100000
    assert keys[1]["keycode"] == tk[0] and (keys[1]["flags"] & 0x100000) == 0
    flags = int(Q.CGEventSourceFlagsState(Q.kCGEventSourceStateCombinedSessionState))
    assert (flags & 0x100000) == 0, "Command must not be left stuck in the session modifier state"
