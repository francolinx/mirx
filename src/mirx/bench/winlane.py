"""The Windows eyes in the benchmark: what Mirx really reads from a Chrome window (src/mirx/see_win.py), on a desktop
nobody sees.

`python -m mirx.bench.run --eyes windows` starts itself again on a Windows desktop of its own (CreateDesktop), so no
window ever comes up on the person's screen and their mouse and keyboard are never touched. There the reading is the
product's own: UI Automation, the same calls, the same arranging. Clicks and keys go to the page through Chrome's own
debugging port instead of the system's input, which only works on the desktop that is showing; so this checks the
eyes and the picking from lists, not the real mouse.

    python -m mirx.bench.winlane --compare        no model: the same pages read both ways, side by side
"""

from __future__ import annotations

import ctypes
import os
import subprocess
import sys
import time
import uuid

from .. import see_win as W
from ..see_cdp import MOD, ChromeSight

DESKTOP = "MirxUnseen"
UNSEEN_FLAGS = ("--disable-features=CalculateNativeWinOcclusion", "--window-position=20,20")


def here() -> bool:
    return os.environ.get("MIRX_UNSEEN") == "1"


def start_unseen(argv: list[str], limit_s: float = 3 * 3600) -> int:
    """Run `python argv...` on a desktop of its own and wait for it. Its output goes where this program's goes."""
    import msvcrt

    import win32api
    import win32con
    import win32event
    import win32process
    u = ctypes.WinDLL("user32", use_last_error=True)
    u.CreateDesktopW.restype = ctypes.c_void_p
    u.CreateDesktopW.argtypes = [ctypes.c_wchar_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_void_p]
    u.CloseDesktop.argtypes = [ctypes.c_void_p]
    desk = u.CreateDesktopW(DESKTOP, None, None, 0, 0x10000000, None)          # GENERIC_ALL, for this program and its children
    if not desk:
        raise OSError(f"no desktop of its own (error {ctypes.get_last_error()})")
    si = win32process.STARTUPINFO()
    si.lpDesktop = "WinSta0\\" + DESKTOP
    si.dwFlags = win32con.STARTF_USESTDHANDLES
    for name, stream in (("hStdOutput", sys.stdout), ("hStdError", sys.stderr)):
        h = msvcrt.get_osfhandle(stream.fileno())
        win32api.SetHandleInformation(h, 1, 1)                                  # the child may write to it
        setattr(si, name, h)
    env = {**os.environ, "MIRX_UNSEEN": "1", "PYTHONUNBUFFERED": "1"}
    try:
        p, _t, _pid, _tid = win32process.CreateProcess(None, subprocess.list2cmdline([sys.executable, *argv]), None, None, True,
                                                       0x08000000, env, os.getcwd(), si)
        if win32event.WaitForSingleObject(p, int(limit_s * 1000)) != 0:
            win32process.TerminateProcess(p, 1)
        return int(win32process.GetExitCodeProcess(p))
    finally:
        u.CloseDesktop(desk)


class PageApi:
    """What the Windows eyes ask of the desktop, answered for one Chrome window; keys go to its page."""

    def __init__(self, hwnd: int, hands: ChromeSight):
        import win32gui
        self.gui, self.hwnd, self.hands = win32gui, hwnd, hands

    def front(self):
        return {"hwnd": self.hwnd, "exe": "chrome.exe"}

    def foreground(self):
        return self.hwnd

    def title_of(self, hwnd):
        return self.gui.GetWindowText(hwnd)

    def label(self, _w):
        return "Google Chrome"

    def app_windows(self):
        return []

    def password_field(self):
        return False

    def press(self, chord):
        self.hands.keys(chord)

    def type_text(self, text):
        if len(text) <= 4 and text.isalnum():                    # short enough to be a part of a date: key by key
            for ch in text:
                self.hands.keys(ch)
            return
        self.hands.page.send("Input.insertText", {"text": text})

    def wheel(self, notches, _view=None):
        self.hands.page.send("Input.dispatchMouseEvent", {"type": "mouseWheel", "x": 400, "y": 300, "deltaX": 0, "deltaY": -100 * notches})


class UnseenSight(W.Sight):
    """The Windows body on a window nobody sees: its own eyes and lists, with the page's own clicks and keys."""

    def __init__(self, chrome, page, context=None):
        import win32gui
        self.hands = ChromeSight(chrome, page, context, size=None)
        hwnd = self._window(page)
        win32gui.ShowWindow(hwnd, 3)                             # as large as the screen, and no larger: its foot, where
        super().__init__(api=PageApi(hwnd, self.hands))          # sites put their short messages, hung below the taskbar

    @staticmethod
    def _window(page) -> int:
        """The window this page is in: the one that shows a title only this page has."""
        import win32gui
        mark = "mirx-" + uuid.uuid4().hex[:10]
        page.js(f"document.title = '{mark}'")
        found: list[int] = []
        t_end = time.time() + 12
        while time.time() < t_end and not found:
            win32gui.EnumWindows(lambda h, _: found.append(h) or True if mark in win32gui.GetWindowText(h) else True, None)
            time.sleep(0.1)
        if not found:
            raise RuntimeError("the window of the page was not found")
        return found[0]

    def look(self, tries: int = 4) -> dict:
        self.hands._follow()
        if self.hands.page.dialog:
            self.last = self.hands.look()
            return self.last
        return super().look(tries)

    def click(self, thing: dict, count: int = 1, button: str = "left", hold: str = "") -> str:
        if thing.get("dialog"):
            return self.hands.click(thing)
        return super().click(thing, count, button, hold)

    def click_at(self, x: int, y: int, count: int = 1, button: str = "left", hold: str = "") -> None:
        rc = self._doc.CurrentBoundingRectangle                                 # the page as Windows counts it: its width there
        ratio = (rc.right - rc.left) / max(1.0, float(self.hands.page.js("window.innerWidth") or 1.0))       # against its own
        at = {"x": (x - rc.left) / ratio, "y": (y - rc.top) / ratio, **({"modifiers": MOD[hold]} if hold else {})}
        self.hands.page.send("Input.dispatchMouseEvent", {"type": "mouseMoved", **at})
        for n in range(1, count + 1):
            for kind in ("mousePressed", "mouseReleased"):
                self.hands._done(self.hands.page.call("Input.dispatchMouseEvent", {"type": kind, "button": button, "clickCount": n, **at}))

    def _copied(self, wait: float = 5.0) -> str:                                # the clipboard is the person's: in a benchmark
        return self.hands._copied()                                             # that runs for hours it is left alone

    def goto(self, url: str) -> str:
        return self.hands.goto(url)

    def back(self) -> str:
        return self.hands.back()

    def open(self, app: str) -> str:
        return self.hands.open(app)

    def keys(self, chord: str) -> str:
        return self.hands.keys(chord)

    def scroll(self, direction: str, amount: float = 1.0) -> str:
        view = (self.last or {}).get("view") or (0, 0, 1200, 700)
        n = W.notches_for(amount, view[3] - view[1], (self.last or {}).get("scale") or 1.0, True)
        self.api.wheel(n if direction == "up" else -n)
        time.sleep(0.15)
        return ""

    def close(self) -> None:
        self.hands.close()


PAGES = ("home.harbor.test/", "mail.harbor.test/", "mail.harbor.test/m/3", "admin.harbor.test/orders?tab=unfulfilled", "admin.harbor.test/orders/1003",
         "admin.harbor.test/products", "books.harbor.test/inbox", "books.harbor.test/new?doc=D1", "books.harbor.test/vendors", "market.harbor.test/search?q=boat",
         "shop.harbor.test/", "calendar.harbor.test/", "chat.harbor.test/", "sheets.harbor.test/d/s1", "drive.harbor.test/", "apply.harbor.test/step/3",
         "handbook.harbor.test/p/expenses", "account.harbor.test/")


def compare(out: str) -> None:
    """Every kind of page read by the Windows eyes and by Chrome's own list: what one has and the other lacks."""
    import tempfile
    from ..cdp import OwnChrome
    from .world import World
    world = World()
    chrome = OwnChrome(tempfile.mkdtemp(prefix="mirx_unseen_"), headless=False, flags=(*world.chrome_flags(), *UNSEEN_FLAGS))
    with open(out, "w", encoding="utf-8") as fh:
        def say(*a):
            print(*a, file=fh, flush=True)
        try:
            world.new("w1", 1)
            page = chrome.new_page()
            page.send("Network.setCookie", {"name": "sid", "value": "w1", "url": "http://home.harbor.test/", "domain": ".harbor.test", "path": "/"})
            eyes = UnseenSight(chrome, page)
            for url in PAGES:
                eyes.goto(url)
                time.sleep(1.0)
                win = eyes.below(eyes.look())
                cdp = eyes.hands.below(eyes.hands.look())
                a, b = {(t["role"], t["name"]) for t in win["things"]}, {(t["role"], t["name"]) for t in cdp["things"]}
                say(f"\n===== {url}   windows {win['ms']}+{win.get('below_ms')} ms, {len(win['things'])} things, {len(win['lines'])} lines; "
                    f"chrome {cdp['ms']} ms, {len(cdp['things'])} things, {len(cdp['lines'])} lines")
                say("  only windows:", sorted(a - b)[:14])
                say("  only chrome: ", sorted(b - a)[:14])
                say("\n".join("   W " + x for x in win["lines"][:34]))
                say("   read:", repr(eyes.read_page()[:260]))
        except Exception:  # noqa: BLE001
            import traceback
            say(traceback.format_exc()[-1600:])
        finally:
            chrome.close()
            world.close()
            say("END")


if __name__ == "__main__":
    if "--compare" in sys.argv:
        target = sys.argv[sys.argv.index("--compare") + 1] if len(sys.argv) > sys.argv.index("--compare") + 1 else "compare.txt"
        if here():
            compare(target)
        else:
            raise SystemExit(start_unseen(["-m", "mirx.bench.winlane", "--compare", target], 240))
