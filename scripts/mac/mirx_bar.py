#!/usr/bin/env python3
"""The Mirx bar on a Mac: the logo, the name, one Play button and an X, in a small dark bar with no window frame.

    .venv/bin/python scripts/mac/mirx_bar.py          (Mirx.app starts it in Terminal)

Play starts Subway Surfers on the phone and keeps playing, set after set, until you click Stop (the same button).
X closes Mirx. The bar stays on the screen the whole time.

It is drawn with AppKit, which the Mac's own setup already has (pyobjc), so it needs no Tk. The bar is a
floating panel that does NOT become the front app when you click it: iPhone Mirroring stays in front, which is
what the game player needs. What the buttons do is in src/mirx/mac_bar.py (tested off a Mac); this file only
draws, and asks macOS the four things that class needs.

It runs from Terminal on purpose: the player then has the permissions Terminal already has (Screen Recording
and Accessibility). The bar asks for no permission of its own and opens iPhone Mirroring never: it only brings
a running one forward.

Exit code 0: closed with X. Any other code: the bar could not be drawn, and the caller
(scripts/mac/app_bar.command) falls back to the pill, then to the plain box.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from mirx import mac_bar  # noqa: E402

W, H = 430.0, 74.0
PLAYER = ["scripts/mac/phone_subway_play.py", "--allow-iphone-mirror", "--runs", "3"]
LOG = ROOT / "runs" / "app" / "subway.log"
EVENTS = ROOT / "runs" / "app" / "events.jsonl"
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
    """One line per finished set or click on Play, kept on this Mac (runs/app/events.jsonl); sent on only if the
    owner switched that on (src/mirx/session_report.py). In a thread: the bar never waits for the network."""
    row = {"ts": round(time.time(), 1), **ev}
    print(f"[{time.strftime('%H:%M:%S')}] {ev.get('outcome')}: {ev.get('result') or ev.get('why') or ''}"
          f"  (iPhone Mirroring in front by: {ev.get('front_by') or 'it never was'}; tried: {', '.join(ev.get('tried') or []) or 'nothing'})",
          flush=True)

    def work() -> None:
        try:
            from mirx import session_report
            session_report.note_run(row)
        except Exception:  # noqa: BLE001 - no report module here, or it failed: keep the line at least
            try:
                EVENTS.parent.mkdir(parents=True, exist_ok=True)
                with open(EVENTS, "a", encoding="utf-8") as f:
                    f.write(json.dumps(row) + "\n")
            except OSError:
                pass

    threading.Thread(target=work, daemon=True).start()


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

    bar = mac_bar.Bar(front=front, bring=bring, start=Player, read_log=read_log, on_event=note_event, loop=True)
    standalone = os.environ.get("MIRX_BAR_STANDALONE") == "1"       # opened by Mirx.app itself, not through Terminal

    def missing_permissions() -> list:
        """What macOS has not allowed this app yet, of the two things the player needs. Asked only when Mirx.app
        runs by itself: from Terminal the player has Terminal's permissions and nothing is checked here."""
        lacking = []
        try:
            import Quartz
            if not Quartz.CGPreflightScreenCaptureAccess():
                lacking.append("Screen Recording")
        except Exception:  # noqa: BLE001
            pass
        try:
            if AS is not None and not AS.AXIsProcessTrusted():
                lacking.append("Accessibility")
        except Exception:  # noqa: BLE001
            pass
        return lacking

    def ask_permissions(lacking: list) -> None:
        """Have macOS put its own questions on the screen. Only the person at the Mac can answer them."""
        try:
            import Quartz
            if "Screen Recording" in lacking:
                Quartz.CGRequestScreenCaptureAccess()
            if "Accessibility" in lacking and AS is not None:
                AS.AXIsProcessTrustedWithOptions({"AXTrustedCheckOptionPrompt": True})
        except Exception:  # noqa: BLE001
            traceback.print_exc()

    def colour(rgb, alpha=1.0):
        return AppKit.NSColor.colorWithCalibratedRed_green_blue_alpha_(rgb[0], rgb[1], rgb[2], alpha)

    def layer_of(view):
        """The view's own layer, which carries its colour and its round corners. AppKit makes it when asked;
        if it has not yet, one is given to the view."""
        view.setWantsLayer_(True)
        lay = view.layer()
        if lay is None:
            from Quartz import CALayer
            lay = CALayer.layer()
            view.setLayer_(lay)
        return lay

    class BarButton(AppKit.NSButton):
        def acceptsFirstMouse_(self, event):     # the first click counts, although the bar is never the key window
            return True

    def button(title, x, w, rgb, action, target):
        b = BarButton.alloc().initWithFrame_(AppKit.NSMakeRect(x, 30.0, w, 36.0))
        b.setBordered_(False)
        layer_of(b).setCornerRadius_(11.0)
        b.setTarget_(target)
        b.setAction_(action)
        paint(b, title, rgb)
        return b

    def paint(b, title, rgb):
        layer_of(b).setBackgroundColor_(colour(rgb).CGColor())
        style = AppKit.NSMutableParagraphStyle.alloc().init()
        style.setAlignment_(AppKit.NSTextAlignmentCenter)
        attrs = {AppKit.NSForegroundColorAttributeName: AppKit.NSColor.whiteColor(),
                 AppKit.NSFontAttributeName: AppKit.NSFont.boldSystemFontOfSize_(13.5),
                 AppKit.NSParagraphStyleAttributeName: style}
        b.setAttributedTitle_(AppKit.NSAttributedString.alloc().initWithString_attributes_(title, attrs))

    def guarded(fn):
        try:
            fn()
        except Exception:  # noqa: BLE001 - one bad click or tick must not take the bar down
            traceback.print_exc()

    class Controller(AppKit.NSObject):
        def play_(self, sender):
            lacking = missing_permissions() if standalone and bar.state == mac_bar.IDLE else []
            if lacking:
                bar.status = (f"Mirx needs {' and '.join(lacking)}. macOS is asking: allow it, then close Mirx "
                              "with X and open it again.")
                bar.mood = "ask"
                ask_permissions(lacking)
            else:
                guarded(bar.press_stop if bar.state != mac_bar.IDLE else bar.press_play)
            guarded(self.render)

        def quit_(self, sender):
            guarded(bar.press_stop)
            AppHelper.stopEventLoop()

        def tick_(self, timer):
            try:
                guarded(bar.tick)
                guarded(self.render)
            except KeyboardInterrupt:            # Ctrl-C in the Terminal window: the same as X
                guarded(bar.press_stop)
                AppHelper.stopEventLoop()

        @objc.python_method
        def render(self):
            now = (bar.status, bar.mood, bar.state)
            if getattr(self, "mirx_shown", None) == now:
                return
            self.mirx_shown = now
            self.mirx_status.setStringValue_(bar.status)
            self.mirx_status.setTextColor_(colour(COLOURS.get(bar.mood, COLOURS["idle"])))
            paint(self.mirx_play, bar.play_label(), (0.85, 0.25, 0.22) if bar.state != mac_bar.IDLE else (0.10, 0.48, 0.98))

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
    layer_of(back).setBackgroundColor_(colour((0.07, 0.08, 0.10), 0.96).CGColor())
    layer_of(back).setCornerRadius_(20.0)
    layer_of(back).setBorderWidth_(1.0)
    layer_of(back).setBorderColor_(colour((1.0, 1.0, 1.0), 0.14).CGColor())
    panel.setContentView_(back)

    logo = AppKit.NSImage.alloc().initWithContentsOfFile_(str(ROOT / "assets" / "mirx.png"))
    if logo is not None:
        view = AppKit.NSImageView.alloc().initWithFrame_(AppKit.NSMakeRect(14.0, 30.0, 36.0, 36.0))
        view.setImage_(logo)
        view.setImageScaling_(AppKit.NSImageScaleProportionallyUpOrDown)
        back.addSubview_(view)

    title = AppKit.NSTextField.labelWithString_("Mirx")
    title.setFrame_(AppKit.NSMakeRect(58.0, 36.0, 110.0, 24.0))
    title.setFont_(AppKit.NSFont.boldSystemFontOfSize_(18.0))
    title.setTextColor_(AppKit.NSColor.whiteColor())
    back.addSubview_(title)

    status = AppKit.NSTextField.labelWithString_(bar.status)          # one line under the buttons, cut at its end
    status.setFrame_(AppKit.NSMakeRect(16.0, 7.0, W - 32.0, 16.0))
    status.setFont_(AppKit.NSFont.systemFontOfSize_(11.5))
    status.setTextColor_(colour(COLOURS["idle"]))
    status.setLineBreakMode_(AppKit.NSLineBreakByTruncatingTail)
    status.setSelectable_(False)
    back.addSubview_(status)

    ctl = Controller.alloc().init()
    ctl.mirx_status = status
    ctl.mirx_play = button(bar.play_label(), 176.0, 196.0, (0.10, 0.48, 0.98), "play:", ctl)
    back.addSubview_(ctl.mirx_play)
    back.addSubview_(button("\u2715", 380.0, 36.0, (0.26, 0.29, 0.34), "quit:", ctl))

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
