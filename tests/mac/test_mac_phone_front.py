"""M-72: bringing the phone window to the front from a background process.

Offline, with a fake backend: no window, no phone, no real AppKit. Covers
- `mac_ax.bring_to_front`: retries activate, uses the strict `front_pid() == pid` check,
  returns False when the app never becomes the front app, and stops at its budget;
- `PyObjCBackend.activate`: asks LaunchServices (NSWorkspace.openApplication) first, because
  NSRunningApplication.activateWithOptions_ is ignored from a background process on current
  macOS, and falls back to activateWithOptions_ when the open call fails;
- `PyObjCBackend.front_pid`: pumps the run loop before reading NSWorkspace's front app
  (the answer is cached inside a process until the run loop runs once on macOS 27.3).
"""

from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from mirx.agents import mac_ax as AX  # noqa: E402


class FakeBackend:
    """front_pid() is whatever `front` says; activate(pid) runs the scripted effect."""

    def __init__(self, front, on_activate=None):
        self.front = front
        self.on_activate = on_activate
        self.activations = []

    def front_pid(self):
        return self.front

    def activate(self, pid):
        self.activations.append(pid)
        if self.on_activate is not None:
            self.front = self.on_activate(len(self.activations), pid, self.front)


class FakeClock:
    def __init__(self):
        self.t = 1000.0
        self.slept = []

    def now(self):
        return self.t

    def sleep(self, s):
        self.slept.append(s)
        self.t += s


def test_bring_to_front_returns_true_once_the_fake_backend_comes_forward():
    clock = FakeClock()
    # The first activate does nothing (a slow LaunchServices request); the second lands.
    b = FakeBackend(front=99, on_activate=lambda n, pid, front: pid if n >= 2 else front)
    ok = AX.bring_to_front(b, 42, clock=clock.now, sleep=clock.sleep)
    assert ok is True
    assert b.activations == [42, 42]
    assert clock.t - 1000.0 < 4.0


def test_bring_to_front_never_starts_when_already_front():
    clock = FakeClock()
    b = FakeBackend(front=42)
    assert AX.bring_to_front(b, 42, clock=clock.now, sleep=clock.sleep) is True
    assert b.activations == []
    assert clock.slept == []


def test_bring_to_front_is_strict_and_gives_up_after_four_seconds():
    clock = FakeClock()
    # activate brings a DIFFERENT app forward: not the phone, so the check must stay false.
    b = FakeBackend(front=99, on_activate=lambda n, pid, front: 7)
    ok = AX.bring_to_front(b, 42, clock=clock.now, sleep=clock.sleep)
    assert ok is False
    assert 4.0 <= clock.t - 1000.0 <= 4.0 + 0.06      # stopped at the 4 s budget, not before
    assert b.activations[0] == 42 and len(b.activations) >= 2   # retried, not called once
    assert sum(clock.slept) <= 4.06


def test_bring_to_front_never_calls_activate_after_the_budget():
    clock = FakeClock()
    b = FakeBackend(front=None)
    assert AX.bring_to_front(b, 42, clock=clock.now, sleep=clock.sleep) is False
    assert clock.t - 1000.0 <= 4.06
    assert all(p == 42 for p in b.activations)


# ---------- PyObjCBackend with a stub AppKit (no real window touched) ----------

class _StubApp:
    def __init__(self, url="file:///System/Applications/iPhone%20Mirroring.app/"):
        self._url = url
        self.activated_with = None

    def bundleURL(self):
        return self._url

    def activateWithOptions_(self, opts):
        self.activated_with = opts


class _StubConfig:
    @staticmethod
    def configuration():
        return object()


class _StubWorkspace:
    def __init__(self, app, log, raise_on_open=False):
        self.app = app
        self.log = log
        self.raise_on_open = raise_on_open
        self.front = 7

    def openApplicationAtURL_configuration_completionHandler_(self, url, cfg, handler):
        self.log.append(("openApplication", url))
        if self.raise_on_open:
            raise RuntimeError("LaunchServices refused")
        self.front = 42

    def frontmostApplication(self):
        self.log.append(("read_front",))
        return type("A", (), {"processIdentifier": lambda self_: self.front})()


class _StubAppKit:
    NSApplicationActivateIgnoringOtherApps = 1 << 1
    NSWorkspaceOpenConfiguration = _StubConfig

    def __init__(self, app, workspace):
        self._app = app
        self._ws = workspace
        self.NSRunningApplication = type("NR", (), {
            "runningApplicationWithProcessIdentifier_": staticmethod(lambda pid: app)})
        self.NSWorkspace = type("NW", (), {"sharedWorkspace": staticmethod(lambda: workspace)})


def _backend_with_stub(app, workspace):
    b = object.__new__(AX.PyObjCBackend)          # no real AppKit / takeover watch
    b.AppKit = _StubAppKit(app, workspace)
    return b


def test_activate_asks_launch_services_first():
    log = []
    app = _StubApp()
    ws = _StubWorkspace(app, log)
    b = _backend_with_stub(app, ws)
    b.activate(42)
    assert log == [("openApplication", app._url)]
    assert app.activated_with is None                # the old, ignored call was not used


def test_activate_falls_back_to_activate_with_options_when_open_fails():
    log = []
    app = _StubApp()
    ws = _StubWorkspace(app, log, raise_on_open=True)
    b = _backend_with_stub(app, ws)
    b.activate(42)
    assert log == [("openApplication", app._url)]
    assert app.activated_with == _StubAppKit.NSApplicationActivateIgnoringOtherApps


def test_activate_uses_activate_with_options_when_there_is_no_bundle_url():
    log = []
    app = _StubApp(url=None)
    ws = _StubWorkspace(app, log)
    b = _backend_with_stub(app, ws)
    b.activate(42)
    assert log == []
    assert app.activated_with == _StubAppKit.NSApplicationActivateIgnoringOtherApps


def test_front_pid_pumps_the_run_loop_before_reading():
    log = []
    app = _StubApp()
    ws = _StubWorkspace(app, log)
    b = _backend_with_stub(app, ws)
    pumped = []
    b._pump_run_loop = lambda: (pumped.append(True), log.append(("pump",)))
    assert b.front_pid() == 7
    assert pumped == [True]
    assert log == [("pump",), ("read_front",)]      # the pump comes before the read
