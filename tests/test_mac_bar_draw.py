"""scripts/mac/mirx_bar.py with AppKit replaced by stand-ins: every line of the drawing code runs once, the
buttons reach the Bar class, and the four ways of bringing the phone forward are each asked of macOS.
This cannot show that the bar looks right on a Mac; it shows that the file runs and is wired."""
import importlib.util
import sys
import time
import types
from pathlib import Path
from unittest.mock import MagicMock

ROOT = Path(__file__).resolve().parents[1]


class Obj:
    @classmethod
    def alloc(cls): return cls()
    def init(self): return self
    def __getattr__(self, name):
        m = MagicMock(name=name); object.__setattr__(self, name, m); return m


def load(monkeypatch, tmp_path, front_bundle):
    target = MagicMock(name="iPhoneMirroring")
    appkit = MagicMock(name="AppKit")
    appkit.NSObject, appkit.NSButton = type("NSObject", (Obj,), {}), type("NSButton", (Obj,), {})
    appkit.NSWindowStyleMaskBorderless, appkit.NSWindowStyleMaskNonactivatingPanel = 0, 128
    for name in ("NSWindowCollectionBehaviorCanJoinAllSpaces", "NSWindowCollectionBehaviorStationary",
                 "NSWindowCollectionBehaviorFullScreenAuxiliary"):
        setattr(appkit, name, 1)
    appkit.NSRunningApplication.runningApplicationsWithBundleIdentifier_.return_value = [target]
    appkit.NSWorkspace.sharedWorkspace.return_value.frontmostApplication.return_value.bundleIdentifier.side_effect = front_bundle
    frame = appkit.NSScreen.mainScreen.return_value.visibleFrame.return_value
    frame.origin.x, frame.origin.y, frame.size.width, frame.size.height = 0.0, 0.0, 1920.0, 1050.0
    AS = MagicMock(name="ApplicationServices")
    AS.AXUIElementCopyAttributeValue.return_value = (0, [MagicMock(name="window")])
    helper = MagicMock(name="AppHelper")
    tools = types.ModuleType("PyObjCTools"); tools.AppHelper = helper
    objc = types.ModuleType("objc"); objc.python_method = lambda f: f
    for name, mod in (("AppKit", appkit), ("ApplicationServices", AS), ("PyObjCTools", tools), ("objc", objc)):
        monkeypatch.setitem(sys.modules, name, mod)
    spec = importlib.util.spec_from_file_location("mirx_bar_under_test", ROOT / "scripts" / "mac" / "mirx_bar.py")
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    monkeypatch.setattr(mod, "LOG", tmp_path / "subway.log"); monkeypatch.setattr(mod, "EVENTS", tmp_path / "events.jsonl")
    monkeypatch.setattr(mod.subprocess, "Popen", MagicMock(name="Popen"))          # nothing real is ever started here
    return mod, appkit, AS, helper, target


def test_the_bar_is_built_and_a_click_on_play_tries_every_way_then_asks(monkeypatch, tmp_path):
    from mirx import mac_bar
    monkeypatch.setattr(mac_bar, "STEP_S", 0.0)
    mod, appkit, AS, helper, target = load(monkeypatch, tmp_path, lambda: "com.apple.Terminal")
    started = []
    monkeypatch.setattr(mod, "Player", lambda: started.append(1) or MagicMock())
    seen = {}

    def loop(installInterrupt=None):
        ctl = appkit.NSTimer.timerWithTimeInterval_target_selector_userInfo_repeats_.call_args[0][1]
        ctl.play_(None)
        for _ in range(8):
            ctl.tick_(None)
        seen["status"] = ctl.mirx_status.setStringValue_.call_args[0][0]
        seen["button"] = appkit.NSAttributedString.alloc.return_value.initWithString_attributes_.call_args[0][0]
        ctl.quit_(None)

    helper.runEventLoop.side_effect = loop
    assert mod.main() == 0
    assert appkit.NSPanel.alloc.return_value.initWithContentRect_styleMask_backing_defer_.call_args[0][1] == 128
    appkit.NSPanel.alloc.return_value.initWithContentRect_styleMask_backing_defer_.return_value.orderFrontRegardless.assert_called_once()
    assert target.activateWithOptions_.called and target.activateFromApplication_options_.called        # activate, handoff
    AS.AXUIElementSetAttributeValue.assert_called_once(); AS.AXUIElementPerformAction.assert_called_once()   # accessibility
    ws = appkit.NSWorkspace.sharedWorkspace.return_value
    assert ws.openApplicationAtURL_configuration_completionHandler_.call_args[0][0] is target.bundleURL.return_value   # open
    assert started == []                                                    # the phone never came forward: no player
    assert seen["status"] == "Click iPhone Mirroring in the Dock. The set starts when it is in front."
    assert seen["button"] == "Stop"
    helper.stopEventLoop.assert_called_once()


def test_with_the_phone_in_front_the_click_starts_the_player_and_the_end_is_written_down(monkeypatch, tmp_path):
    mod, appkit, AS, helper, target = load(monkeypatch, tmp_path, lambda: "com.apple.ScreenContinuity")
    from mirx import mac_bar
    monkeypatch.setattr(mac_bar, "QUICK_S", 0.0)
    from mirx import session_report
    kept = []
    monkeypatch.setattr(session_report, "note_run", lambda row, **kw: kept.append(row) or {"sent": False})
    monkeypatch.setattr(mod.threading, "Thread", lambda target, daemon=None: types.SimpleNamespace(start=target))
    proc = MagicMock(); proc.poll.return_value = None
    started = []
    monkeypatch.setattr(mod, "Player", lambda: started.append(1) or proc)

    def loop(installInterrupt=None):
        ctl = appkit.NSTimer.timerWithTimeInterval_target_selector_userInfo_repeats_.call_args[0][1]
        ctl.play_(None); ctl.tick_(None)
        (tmp_path / "subway.log").write_text("set of 3: 478, 1770, 1681; median 1681\n", encoding="utf-8")
        time.sleep(0.05); proc.poll.return_value = 0
        ctl.tick_(None)                                   # the set is over: it is written down and the next one starts
        proc.poll.return_value = None
        ctl.tick_(None)
        loop.status = ctl.mirx_status.setStringValue_.call_args[0][0]
        loop.players = len(started)

    helper.runEventLoop.side_effect = loop
    assert mod.main() == 0
    assert not target.activateWithOptions_.called and loop.players == 2
    assert loop.status == "Playing, set 2. It keeps going until you click Stop. Last set: set of 3: 478, 1770, 1681; median 1681"
    assert kept and kept[0]["outcome"] == "done" and kept[0]["front_by"] == "it was in front" and kept[0]["button"] == "subway"


def test_by_itself_the_bar_asks_macos_for_what_is_missing_and_starts_nothing(monkeypatch, tmp_path):
    monkeypatch.setenv("MIRX_BAR_STANDALONE", "1")
    quartz = MagicMock(name="Quartz"); quartz.CGPreflightScreenCaptureAccess.return_value = False
    monkeypatch.setitem(sys.modules, "Quartz", quartz)
    mod, appkit, AS, helper, target = load(monkeypatch, tmp_path, lambda: "com.apple.ScreenContinuity")
    AS.AXIsProcessTrusted.return_value = False
    started = []
    monkeypatch.setattr(mod, "Player", lambda: started.append(1) or MagicMock())

    def loop(installInterrupt=None):
        ctl = appkit.NSTimer.timerWithTimeInterval_target_selector_userInfo_repeats_.call_args[0][1]
        ctl.play_(None)
        loop.status = ctl.mirx_status.setStringValue_.call_args[0][0]
        quartz.CGPreflightScreenCaptureAccess.return_value = True; AS.AXIsProcessTrusted.return_value = True
        ctl.play_(None)                                  # allowed now: the same click starts the set
        loop.started = len(started)

    helper.runEventLoop.side_effect = loop
    assert mod.main() == 0
    assert loop.status.startswith("Mirx needs Screen Recording and Accessibility. macOS is asking")
    quartz.CGRequestScreenCaptureAccess.assert_called_once(); AS.AXIsProcessTrustedWithOptions.assert_called_once()
    assert loop.started == 1


def test_from_terminal_nothing_is_checked_and_nothing_is_asked(monkeypatch, tmp_path):
    monkeypatch.delenv("MIRX_BAR_STANDALONE", raising=False)
    quartz = MagicMock(name="Quartz"); quartz.CGPreflightScreenCaptureAccess.return_value = False
    monkeypatch.setitem(sys.modules, "Quartz", quartz)
    mod, appkit, AS, helper, target = load(monkeypatch, tmp_path, lambda: "com.apple.ScreenContinuity")
    started = []
    monkeypatch.setattr(mod, "Player", lambda: started.append(1) or MagicMock())
    helper.runEventLoop.side_effect = lambda installInterrupt=None: appkit.NSTimer.timerWithTimeInterval_target_selector_userInfo_repeats_.call_args[0][1].play_(None)
    assert mod.main() == 0 and started == [1]
    quartz.CGRequestScreenCaptureAccess.assert_not_called(); AS.AXIsProcessTrustedWithOptions.assert_not_called()
