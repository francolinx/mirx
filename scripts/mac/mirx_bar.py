#!/usr/bin/env python3
"""The Mirx bar on a Mac: full-size buttons in a small dark bar at the top of the screen.

    .venv/bin/python scripts/mac/mirx_bar.py          (Mirx.app starts it in Terminal)

It is drawn with AppKit, which the Mac's own setup already has (pyobjc), so it needs no Tk. The bar is a
floating panel that does NOT become the front app when you click it: iPhone Mirroring stays in front, which is
what the game player needs. What the buttons do is in src/mirx/mac_bar.py (tested off a Mac); this file only
draws, and asks macOS the four things that class needs.

It runs from Terminal on purpose: the player then has the permissions Terminal already has (Screen Recording
and Accessibility). The bar asks for no permission of its own and opens iPhone Mirroring never: it only brings
a running one forward.

Exit code 0: closed with Quit. Any other code: the bar could not be drawn, and the caller
(scripts/mac/app_bar.command) falls back to the plain box.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from mirx import mac_bar  # noqa: E402

W, H = 820.0, 92.0
PLAYER = ["scripts/mac/phone_subway_play.py", "--allow-iphone-mirror", "--runs", "3"]
LOG = ROOT / "runs" / "app" / "subway.log"
EVENTS = ROOT / "runs" / "app" / "events.jsonl"
BEST = ROOT / "runs" / "subway" / "best_run.mp4"
COLOURS = {"idle": (0.72, 0.75, 0.80), "busy": (0.55, 0.78, 1.0), "ask": (1.0, 0.80, 0.30),
           "ok": (0.50, 0.90, 0.60), "bad": (1.0, 0.50, 0.45)}


class Player:
    """The game player as a child process; its output goes to runs/app/subway.log."""

    def __init__(self):
        LOG.parent.mkdir(parents=True, exist_ok=True)
        self.out = open(LOG, "w", encoding="utf-8")
        py = os.environ.get("MIRX_PYTHON") or str(ROOT / ".venv" / "bin" / "python")
        self.p = subprocess.Popen([py, *PLAYER], cwd=str(ROOT), stdout=self.out, stderr=subprocess.STDOUT)

    def poll(self):
        code = self.p.poll()
        if code is not None and not self.out.closed:
            self.out.close()
        return code

    def stop(self):
        if self.p.poll() is None:
            self.p.terminate()


def read_log() -> str:
    try:
        return LOG.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def note_event(ev: dict) -> None:
    """One line per finished click on Play, kept on this Mac; sent on only if the owner switched that on."""
    row = {"ts": round(time.time(), 1), **ev}
    print(f"[{time.strftime('%H:%M:%S')}] {ev.get('outcome')}: {ev.get('result') or ev.get('why') or ''}"
          f"  (iPhone Mirroring in front by: {ev.get('front_by') or 'it never was'}; tried: {', '.join(ev.get('tried') or []) or 'nothing'})",
          flush=True)
    try:
        EVENTS.parent.mkdir(parents=True, exist_ok=True)
        with open(EVENTS, "a", encoding="utf-8") as f:
            f.write(json.dumps(row) + "\n")
    except OSError:
        pass
    try:
        from mirx import session_report
        if hasattr(session_report, "run_event"):
            session_report.run_event(row)
    except Exception:  # noqa: BLE001 - a report is never the thing that breaks a set
        pass


def main() -> int:
    import AppKit
    import objc
    from PyObjCTools import AppHelper

    try:
        import ApplicationServices as AS
    except Exception:  # noqa: BLE001
        AS = None

    ws = AppKit.NSWorkspace.sharedWorkspace()

    def phone_app():
        apps = AppKit.NSRunningApplication.runningApplicationsWithBundleIdentifier_(mac_bar.PHONE)
        return apps[0] if apps is not None and len(apps) else None

    def front() -> str:
        """The app in front. This process runs an event loop, so NSWorkspace is current here."""
        try:
            app = ws.frontmostApplication()
            return str(app.bundleIdentifier() or "") if app is not None else ""
        except Exception:  # noqa: BLE001
            return ""

    def bring(way: str) -> None:
        target = phone_app()
        if target is None:
            return
        if way == "activate":
            target.activateWithOptions_(AppKit.NSApplicationActivateAllWindows)
        elif way == "handoff":                   # macOS 14 and later: the app in front may hand its place on
            me = AppKit.NSApplication.sharedApplication()
            me.activateIgnoringOtherApps_(True)
            if me.respondsToSelector_("yieldActivationToApplication:"):
                me.yieldActivationToApplication_(target)
            if target.respondsToSelector_("activateFromApplication:options:"):
                target.activateFromApplication_options_(AppKit.NSRunningApplication.currentApplication(),
                                                        AppKit.NSApplicationActivateAllWindows)
            else:
                target.activateWithOptions_(AppKit.NSApplicationActivateAllWindows)
        elif way == "accessibility" and AS is not None:      # Terminal already holds this permission
            el = AS.AXUIElementCreateApplication(target.processIdentifier())
            AS.AXUIElementSetAttributeValue(el, "AXFrontmost", True)
            err, wins = AS.AXUIElementCopyAttributeValue(el, "AXWindows", None)
            if not err and wins:
                AS.AXUIElementPerformAction(wins[0], "AXRaise")
        elif way == "open":                      # LaunchServices: what the Mac's own player uses, measured to work
            try:
                conf = AppKit.NSWorkspaceOpenConfiguration.configuration()
                ws.openApplicationAtURL_configuration_completionHandler_(target.bundleURL(), conf, None)
            except Exception:  # noqa: BLE001
                subprocess.Popen(["/usr/bin/open", "-b", mac_bar.PHONE], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    bar = mac_bar.Bar(front=front, bring=bring, start=Player, read_log=read_log, on_event=note_event)

    def colour(rgb, alpha=1.0):
        return AppKit.NSColor.colorWithCalibratedRed_green_blue_alpha_(rgb[0], rgb[1], rgb[2], alpha)

    class BarButton(AppKit.NSButton):
        def acceptsFirstMouse_(self, event):     # the first click counts, although the bar is never the key window
            return True

    def button(title, x, w, rgb, action, target):
        b = BarButton.alloc().initWithFrame_(AppKit.NSMakeRect(x, 20.0, w, 52.0))
        b.setBordered_(False)
        b.setWantsLayer_(True)
        b.layer().setCornerRadius_(14.0)
        b.setTarget_(target)
        b.setAction_(action)
        paint(b, title, rgb)
        return b

    def paint(b, title, rgb):
        b.layer().setBackgroundColor_(colour(rgb).CGColor())
        style = AppKit.NSMutableParagraphStyle.alloc().init()
        style.setAlignment_(AppKit.NSTextAlignmentCenter)
        attrs = {AppKit.NSForegroundColorAttributeName: AppKit.NSColor.whiteColor(),
                 AppKit.NSFontAttributeName: AppKit.NSFont.boldSystemFontOfSize_(16.0),
                 AppKit.NSParagraphStyleAttributeName: style}
        b.setAttributedTitle_(AppKit.NSAttributedString.alloc().initWithString_attributes_(title, attrs))

    class Controller(AppKit.NSObject):
        def play_(self, sender):
            guarded(bar.press_stop if bar.state != mac_bar.IDLE else bar.press_play)
            self.render()

        def best_(self, sender):
            if BEST.is_file():
                subprocess.Popen(["/usr/bin/open", str(BEST)])
            else:
                bar.status, bar.mood = "There is no best-run video yet (runs/subway/best_run.mp4).", "bad"
            self.render()

        def quit_(self, sender):
            guarded(bar.press_stop)
            AppHelper.stopEventLoop()

        def tick_(self, timer):
            guarded(bar.tick)
            self.render()

        @objc.python_method
        def render(self):
            if getattr(self, "shown", None) == (bar.status, bar.mood, bar.state):
                return
            self.shown = (bar.status, bar.mood, bar.state)
            self.status.setStringValue_(bar.status)
            self.status.setTextColor_(colour(COLOURS.get(bar.mood, COLOURS["idle"])))
            paint(self.playButton, bar.play_label(), (0.85, 0.25, 0.22) if bar.state != mac_bar.IDLE else (0.10, 0.48, 0.98))

    def guarded(fn):
        try:
            fn()
        except Exception:  # noqa: BLE001 - one bad tick must not take the bar down
            traceback.print_exc()

    app = AppKit.NSApplication.sharedApplication()
    app.setActivationPolicy_(AppKit.NSApplicationActivationPolicyAccessory)          # no Dock icon, no menu bar

    screen = AppKit.NSScreen.mainScreen().visibleFrame()
    x = screen.origin.x + (screen.size.width - W) / 2.0
    y = screen.origin.y + screen.size.height - H - 10.0
    mask = AppKit.NSWindowStyleMaskBorderless | getattr(AppKit, "NSWindowStyleMaskNonactivatingPanel", 1 << 7)
    panel = AppKit.NSPanel.alloc().initWithContentRect_styleMask_backing_defer_(
        AppKit.NSMakeRect(x, y, W, H), mask, AppKit.NSBackingStoreBuffered, False)
    panel.setLevel_(AppKit.NSStatusWindowLevel)
    panel.setFloatingPanel_(True)
    panel.setHidesOnDeactivate_(False)
    panel.setBecomesKeyOnlyIfNeeded_(True)
    panel.setOpaque_(False)
    panel.setBackgroundColor_(AppKit.NSColor.clearColor())
    panel.setHasShadow_(True)
    panel.setMovableByWindowBackground_(True)
    panel.setReleasedWhenClosed_(False)
    panel.setCollectionBehavior_(AppKit.NSWindowCollectionBehaviorCanJoinAllSpaces
                                 | AppKit.NSWindowCollectionBehaviorStationary
                                 | AppKit.NSWindowCollectionBehaviorFullScreenAuxiliary)

    back = AppKit.NSView.alloc().initWithFrame_(AppKit.NSMakeRect(0.0, 0.0, W, H))
    back.setWantsLayer_(True)
    back.layer().setBackgroundColor_(colour((0.07, 0.08, 0.10), 0.96).CGColor())
    back.layer().setCornerRadius_(22.0)
    back.layer().setBorderWidth_(1.0)
    back.layer().setBorderColor_(colour((1.0, 1.0, 1.0), 0.14).CGColor())
    panel.setContentView_(back)

    logo = AppKit.NSImage.alloc().initWithContentsOfFile_(str(ROOT / "assets" / "mirx.png"))
    if logo is not None:
        view = AppKit.NSImageView.alloc().initWithFrame_(AppKit.NSMakeRect(18.0, 18.0, 56.0, 56.0))
        view.setImage_(logo)
        view.setImageScaling_(AppKit.NSImageScaleProportionallyUpOrDown)
        back.addSubview_(view)

    title = AppKit.NSTextField.labelWithString_("Mirx")
    title.setFrame_(AppKit.NSMakeRect(86.0, 50.0, 200.0, 26.0))
    title.setFont_(AppKit.NSFont.boldSystemFontOfSize_(19.0))
    title.setTextColor_(AppKit.NSColor.whiteColor())
    back.addSubview_(title)

    status = AppKit.NSTextField.wrappingLabelWithString_(bar.status)
    status.setFrame_(AppKit.NSMakeRect(86.0, 12.0, 268.0, 36.0))
    status.setFont_(AppKit.NSFont.systemFontOfSize_(12.5))
    status.setTextColor_(colour(COLOURS["idle"]))
    status.setMaximumNumberOfLines_(2)
    status.setSelectable_(False)
    back.addSubview_(status)

    ctl = Controller.alloc().init()
    ctl.status = status
    ctl.playButton = button(bar.play_label(), 366.0, 220.0, (0.10, 0.48, 0.98), "play:", ctl)
    back.addSubview_(ctl.playButton)
    back.addSubview_(button("Show the best run", 596.0, 150.0, (0.26, 0.29, 0.34), "best:", ctl))
    back.addSubview_(button("Quit", 756.0, 50.0, (0.26, 0.29, 0.34), "quit:", ctl))

    timer = AppKit.NSTimer.timerWithTimeInterval_target_selector_userInfo_repeats_(0.25, ctl, "tick:", None, True)
    AppKit.NSRunLoop.currentRunLoop().addTimer_forMode_(timer, AppKit.NSRunLoopCommonModes)

    panel.orderFrontRegardless()
    print("Mirx: the bar with the buttons is at the top of the screen. Closing this window ends Mirx.", flush=True)
    if phone_app() is None:
        print("iPhone Mirroring is not open yet. Open it on the game; Mirx does not open it by itself.", flush=True)
    AppHelper.runEventLoop(installInterrupt=True)
    guarded(bar.press_stop)
    print("Mirx closed.", flush=True)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except SystemExit:
        raise
    except BaseException:  # noqa: BLE001 - the caller needs a code to fall back on
        traceback.print_exc()
        raise SystemExit(3)
