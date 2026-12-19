"""Part E1 on the Mac: notice that a person touched the mouse or keyboard while a task runs.

`MacTakeoverWatch` has the same surface as the hub's `guards.TakeoverWatch` (`start`, `stop`,
`touched`, `clear`) and is passed to `executor.run_task(..., takeover=watch)`, which pauses the
task with state `paused_by_user` before the next action.

It reads ONLY the event's Mirx marker (`kCGEventSourceUserData`, set on every event Mirx posts by
`mac_ax.PyObjCBackend`) and the time of the event: never which key, never the text, never where.
An event without the marker counts as physical input (a person, or any other process).

A listen-only Quartz event tap at the session tap runs on its own thread with its own run loop
(no NSApplication loop is needed). It needs only the Accessibility permission the Mac agent
already has; if the tap cannot be created, `start()` leaves the watch off and `touched()` stays
False (fail safe, no crash).
"""

from __future__ import annotations

import threading
import time

from .mac_ax import MIRX_EVENT_TAG


def is_mirx_event(tag: int) -> bool:
    """True when the event carries Mirx's marker and must not count as a takeover."""
    return int(tag or 0) == MIRX_EVENT_TAG


class MacTakeoverWatch:
    """Takeover watch for macOS. Only the event marker and the time are ever read."""

    def __init__(self, *, tag: int = MIRX_EVENT_TAG, enabled: bool = True, event_tag_fn=None):
        self.tag = int(tag)
        self.enabled = enabled
        self._touched = False
        self.last_at: float | None = None
        self.events_seen = 0                # count only (diagnostics); no event detail is kept
        self.mirx_events_ignored = 0
        self._event_tag_fn = event_tag_fn    # tests inject a fake reader; the real one uses Quartz
        self._thread: threading.Thread | None = None
        self._ready = threading.Event()
        self._stop = threading.Event()
        self._tap = None
        self._run_loop = None

    # ---------- surface shared with guards.TakeoverWatch ----------
    def start(self) -> "MacTakeoverWatch":
        if not self.enabled or self._thread is not None:
            return self
        try:
            import Quartz  # noqa: F401
        except Exception:                    # not macOS / no PyObjC: stays off, never crashes
            return self
        self._stop.clear()
        self._ready.clear()
        self._thread = threading.Thread(target=self._tap_loop, name="mirx-takeover-mac", daemon=True)
        self._thread.start()
        self._ready.wait(timeout=1.0)
        return self

    def stop(self) -> None:
        self._stop.set()
        rl = self._run_loop
        if rl is not None:
            try:
                import CoreFoundation
                CoreFoundation.CFRunLoopStop(rl)
            except Exception:
                pass
        t = self._thread
        if t is not None:
            t.join(timeout=1.0)
        self._thread = None
        self._run_loop = None
        self._tap = None

    def touched(self) -> bool:
        return self._touched

    def clear(self) -> None:
        self._touched = False
        self.last_at = None

    # ---------- reading one event ----------
    def _tag_of(self, event) -> int:
        if self._event_tag_fn is not None:
            return int(self._event_tag_fn(event) or 0)
        try:
            import Quartz as Q
            field = getattr(Q, "kCGEventSourceUserData", 42)
            return int(Q.CGEventGetIntegerValueField(event, field))
        except Exception:
            return 0

    def on_event(self, event) -> None:
        """One event: an untagged (physical) event sets touched; Mirx's own tagged events do not.
        Nothing is read except the marker; only the time of a takeover is kept."""
        if not self.enabled:
            return
        self.events_seen += 1
        if self._tag_of(event) == self.tag:
            self.mirx_events_ignored += 1
            return
        self._touched = True
        self.last_at = time.time()

    # ---------- real event tap ----------
    def _tap_loop(self) -> None:
        try:
            import CoreFoundation
            import Quartz as Q
            mask = (Q.CGEventMaskBit(Q.kCGEventLeftMouseDown) | Q.CGEventMaskBit(Q.kCGEventLeftMouseUp) |
                    Q.CGEventMaskBit(Q.kCGEventRightMouseDown) | Q.CGEventMaskBit(Q.kCGEventRightMouseUp) |
                    Q.CGEventMaskBit(Q.kCGEventOtherMouseDown) | Q.CGEventMaskBit(Q.kCGEventOtherMouseUp) |
                    Q.CGEventMaskBit(Q.kCGEventMouseMoved) | Q.CGEventMaskBit(Q.kCGEventScrollWheel) |
                    Q.CGEventMaskBit(Q.kCGEventKeyDown) | Q.CGEventMaskBit(Q.kCGEventKeyUp) |
                    Q.CGEventMaskBit(Q.kCGEventFlagsChanged))

            def callback(proxy, etype, event, refcon):
                self.on_event(event)         # reads the marker and the time only
                return event

            tap = Q.CGEventTapCreate(Q.kCGSessionEventTap, Q.kCGHeadInsertEventTap,
                                     Q.kCGEventTapOptionListenOnly, mask, callback, None)
            if tap is None:
                self._ready.set()
                return
            src = CoreFoundation.CFMachPortCreateRunLoopSource(None, tap, 0)
            rl = CoreFoundation.CFRunLoopGetCurrent()
            CoreFoundation.CFRunLoopAddSource(rl, src, CoreFoundation.kCFRunLoopCommonModes)
            Q.CGEventTapEnable(tap, True)
            self._tap, self._run_loop = tap, rl
            self._ready.set()
            while not self._stop.is_set():
                CoreFoundation.CFRunLoopRunInMode(CoreFoundation.kCFRunLoopDefaultMode, 0.05, False)
            try:
                Q.CGEventTapEnable(tap, False)
            except Exception:
                pass
        except Exception:
            self._tap, self._run_loop = None, None
            self._ready.set()
