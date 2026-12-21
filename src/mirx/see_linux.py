"""Linux: the window in front, read through AT-SPI, and the hands (synthetic X11 events).

The same calls as the Windows part (src/mirx/see_win.py) and the Mac part (src/mirx/see_mac.py), so the goal
loop (src/mirx/go_task.py), its rules and its tests are the same on all three.

- The list comes from AT-SPI (the accessibility bus GNOME and its apps speak). A thing that does not say it is
  showing is skipped together with everything inside it, so only the part of a page that is on the screen is read.
- Clicks, the wheel and keys are AT-SPI's own synthetic events, which exist on X11 only. On Wayland `look` says
  that Mirx cannot act there yet, and nothing is sent.
- Chrome lists a page's contents on Linux only when accessibility is on for the session
  (`gsettings set org.gnome.desktop.interface toolkit-accessibility true`, then start the browser again) or when
  it is started with --force-renderer-accessibility. Firefox needs the same session setting.
- There is no hands-off watch on Linux yet (agents/guards.TakeoverWatch is Windows only): S-95 asks for one.

`to_raw` is a plain function, tested on every system (tests/test_see_mac.py). STATUS: written from the AT-SPI
documentation and this repo's own Linux agent; NOT yet run on Linux. The Spark session runs
`python -m mirx.see --look` first (S-95).
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
import time

from . import see_mac as M
from . import see_win as W

BROWSER_WORDS = ("chrome", "chromium", "firefox", "brave", "edge", "vivaldi", "opera")
KIND = {"push button": W.T_BUTTON, "toggle button": W.T_BUTTON, "link": W.T_LINK, "entry": W.T_EDIT,
        "password text": W.T_EDIT, "check box": W.T_CHECK, "radio button": W.T_RADIO, "combo box": W.T_COMBO,
        "menu item": W.T_MENUITEM, "check menu item": W.T_MENUITEM, "radio menu item": W.T_MENUITEM, "page tab": W.T_TAB,
        "list item": W.T_LISTITEM, "table cell": W.T_DATAITEM, "tree item": W.T_TREEITEM, "slider": W.T_SLIDER,
        "spin button": W.T_SPINNER, "label": W.T_TEXT, "static": W.T_TEXT, "paragraph": W.T_TEXT, "heading": W.T_TEXT,
        "document web": W.T_DOCUMENT, "document frame": W.T_DOCUMENT}
# X11 key codes (the evdev layout every current desktop uses).
KEYCODE = {"enter": 36, "tab": 23, "escape": 9, "backspace": 22, "space": 65, "up": 111, "down": 116, "left": 113,
           "right": 114, "home": 110, "end": 115, "pageup": 112, "pagedown": 117, "f5": 71, "delete": 119,
           "a": 38, "c": 54, "v": 55, "z": 52, "f": 41, "t": 28, "w": 25, "l": 46}
MODS = {"ctrl": 37, "shift": 50, "alt": 64}


def to_raw(node: dict) -> dict | None:
    """One thing as AT-SPI gave it -> one item for see_win.arrange(), or None. node: {"role" (AT-SPI's role name),
    "name", "value", "editable", "enabled", "focused", "frame": (x, y, w, h)}."""
    role = str(node.get("role") or "")
    kind = KIND.get(role)
    if role == "text":
        kind = W.T_EDIT if node.get("editable") else W.T_TEXT
    if kind is None:
        return None
    fr = node.get("frame") or (0, 0, 0, 0)
    name, value = str(node.get("name") or ""), str(node.get("value") or "")
    if kind == W.T_TEXT and not name:
        name = value
    return {"type": kind, "name": name, "value": value if kind in (W.T_EDIT, W.T_COMBO) else "",
            "rect": (fr[0], fr[1], fr[0] + fr[2], fr[1] + fr[3]), "offscreen": False,
            "enabled": node.get("enabled") is not False, "password": role == "password text",
            "focus": bool(node.get("focused")), "checked": node.get("checked"), "el": node.get("el")}


CHECKABLE = ("radio button", "check box", "toggle button", "check menu item", "radio menu item")
CHOOSABLE = ("page tab", "list item", "tree item", "table cell")


def checked_of(role: str, has) -> bool | None:
    """Is this thing the chosen one: True or False for a radio button, a check box or a switch, True for the
    selected tab or row, None for everything else. `has(name)` says whether the thing has that AT-SPI state."""
    if role in CHECKABLE:
        return bool(has("CHECKED") or has("PRESSED"))
    if role in CHOOSABLE and has("SELECTED"):
        return True
    return None


def key_codes(chord: str) -> tuple[list[int], int] | None:
    """(modifier key codes, key code) for one of the loop's key names, or None."""
    parts = [p for p in str(chord or "").lower().split("+") if p]
    if not parts or parts[-1] not in KEYCODE or any(p not in MODS for p in parts[:-1]):
        return None
    return [MODS[p] for p in parts[:-1]], KEYCODE[parts[-1]]


def address_from(raw: list[dict]) -> str:
    """The browser's address bar among the things read, and its text, or "". Firefox on Linux lists it as an
    editable combo box named after its placeholder ("Search with Google or enter address"), inside the tool bar
    "Navigation"; the placeholder changes with the language and the search engine, so the tool bar is the
    fallback. Chrome lists an entry named "Address and search bar" (already picked up by arrange)."""
    for it in raw:
        if it.get("type") in (W.T_EDIT, W.T_COMBO) and not it.get("password"):
            if W.ADDRESS_BAR.match(W.clean(it.get("name"))) and it.get("value"):
                return W.clean(it.get("value"), 300)
    for it in raw:
        if it.get("type") != W.T_COMBO or it.get("password") or not it.get("value"):
            continue
        try:
            par = it.get("el").get_parent() if it.get("el") is not None else None
            while par is not None and str(par.get_role_name() or "") not in ("tool bar", "frame", "window", "application"):
                par = par.get_parent()
            if par is not None and str(par.get_role_name() or "") == "tool bar" \
                    and str(par.get_name() or "") in ("Navigation", "Address"):
                return W.clean(it.get("value"), 300)
        except Exception:                                     # noqa: BLE001 - no parent to ask: keep looking
            continue
    return ""


def is_human_source(sourceid: int, xtest_ids: set[int]) -> bool:
    """True when a raw input event came from a device that is not Mirx's own XTEST pointer/keyboard."""
    return int(sourceid) > 0 and int(sourceid) not in xtest_ids


class _RawWatch:
    """XInput2 raw events on the root window: did input arrive from a device that is not Mirx's XTEST?

    A person's mouse and keyboard are real slave devices; the events Mirx sends through XTest
    (AT-SPI's synthetic events and agents/linux_dota.py) carry the XTEST pointer/keyboard as their source.
    Only the event's sourceid is read; no keys, positions or text."""

    def __init__(self):
        import ctypes
        self.ct = ctypes
        self.x11 = ctypes.CDLL("libX11.so.6")
        self.xi = ctypes.CDLL("libXi.so.6")
        c = ctypes
        self.x11.XOpenDisplay.restype = c.c_void_p
        self.x11.XOpenDisplay.argtypes = [c.c_char_p]
        self.x11.XDefaultRootWindow.restype = c.c_ulong
        self.x11.XDefaultRootWindow.argtypes = [c.c_void_p]
        self.x11.XQueryExtension.argtypes = [c.c_void_p, c.c_char_p, c.POINTER(c.c_int), c.POINTER(c.c_int),
                                             c.POINTER(c.c_int)]
        self.x11.XPending.argtypes = [c.c_void_p]
        self.x11.XNextEvent.argtypes = [c.c_void_p, c.c_void_p]
        self.x11.XGetEventData.argtypes = [c.c_void_p, c.c_void_p]
        self.x11.XFreeEventData.argtypes = [c.c_void_p, c.c_void_p]
        self.x11.XFlush.argtypes = [c.c_void_p]
        self.xi.XIQueryVersion.argtypes = [c.c_void_p, c.POINTER(c.c_int), c.POINTER(c.c_int)]

        class _DevInfo(c.Structure):
            _fields_ = [("deviceid", c.c_int), ("name", c.c_char_p), ("use", c.c_int), ("attachment", c.c_int),
                        ("enabled", c.c_int), ("num_classes", c.c_int), ("classes", c.c_void_p)]

        class _Mask(c.Structure):
            _fields_ = [("deviceid", c.c_int), ("mask_len", c.c_int), ("mask", c.POINTER(c.c_ubyte))]

        self.dpy = self.x11.XOpenDisplay(None)
        if not self.dpy:
            raise RuntimeError("no X11 display")
        major, minor = c.c_int(2), c.c_int(0)
        self.xi.XIQueryVersion(self.dpy, c.byref(major), c.byref(minor))
        op, ev, err = c.c_int(), c.c_int(), c.c_int()
        self.x11.XQueryExtension(self.dpy, b"XInputExtension", c.byref(op), c.byref(ev), c.byref(err))
        self.opcode = op.value
        self.xi.XIQueryDevice.restype = c.POINTER(_DevInfo)
        self.xi.XIQueryDevice.argtypes = [c.c_void_p, c.c_int, c.POINTER(c.c_int)]
        n = c.c_int(0)
        infos = self.xi.XIQueryDevice(self.dpy, 0, c.byref(n))   # XIAllDevices
        self.xtest: set[int] = set()
        for i in range(n.value):
            nm = (infos[i].name or b"").decode("utf-8", "replace").upper()
            if "XTEST" in nm:
                self.xtest.add(int(infos[i].deviceid))
        self.xi.XIFreeDeviceInfo(infos)
        root = self.x11.XDefaultRootWindow(self.dpy)
        mask = (c.c_ubyte * 4)()
        for num in (13, 14, 15, 16, 17):                       # raw key press/release, button press/release, motion
            mask[num >> 3] |= 1 << (num & 7)
        m = _Mask(0, 4, c.cast(mask, c.POINTER(c.c_ubyte)))    # XIAllDevices
        self.xi.XISelectEvents.argtypes = [c.c_void_p, c.c_ulong, c.POINTER(_Mask), c.c_int]
        self.xi.XISelectEvents(self.dpy, root, c.byref(m), 1)
        self.x11.XFlush(self.dpy)
        self.buf = (c.c_ubyte * 192)()

    def human(self) -> bool:
        """Drain pending X events; True when any raw input event came from a non-XTEST device."""
        c = self.ct
        seen = False
        while self.x11.XPending(self.dpy) > 0:
            self.x11.XNextEvent(self.dpy, self.buf)
            if c.c_int.from_buffer(self.buf, 0).value != 35:  # GenericEvent
                continue
            if c.c_int.from_buffer(self.buf, 32).value != self.opcode:
                continue
            evtype = c.c_int.from_buffer(self.buf, 36).value
            if evtype not in (13, 14, 15, 16, 17):
                continue
            if self.x11.XGetEventData(self.dpy, self.buf):
                data = c.c_void_p.from_buffer(self.buf, 48).value
                if data:
                    sourceid = c.c_int.from_address(data + 52).value
                    if is_human_source(sourceid, self.xtest):
                        seen = True
                self.x11.XFreeEventData(self.dpy, self.buf)
        return seen


class Sight:
    """Linux: looks at the window in front through AT-SPI and acts in it with synthetic X11 events."""

    def __init__(self, atspi=None):
        if atspi is None:
            if not sys.platform.startswith("linux"):
                raise RuntimeError("see_linux.Sight is the Linux part; this system has its own")
            import gi
            gi.require_version("Atspi", "2.0")
            from gi.repository import Atspi as atspi   # type: ignore
        self.A = atspi
        self.wayland = os.environ.get("XDG_SESSION_TYPE", "").lower() == "wayland"
        self.last: dict | None = None
        self.own_tab = False
        self.last_at = None
        self._raw = None
        self._slow_page = ""
        # The read below the screen is off on Linux until it is a gain there. Measured on the Spark (S-97): the
        # walk costs 0.6 to 0.75 s a step in Firefox, Firefox does not scroll to a thing when asked, and two of
        # four clicks on things below the screen did not land. MIRX_BELOW=1 turns it on for the work on it.
        self.read_below = os.environ.get("MIRX_BELOW", "") == "1"

    def touched(self) -> bool:
        """True when a person's own mouse or keyboard input arrived (hands-off rule; XInput2 raw events
        whose source device is not Mirx's XTEST)."""
        try:
            if self._raw is None:
                self._raw = _RawWatch()
            return self._raw.human()
        except Exception:  # noqa: BLE001 - no watch possible: do not claim a touch
            return False

    # ---- eyes ----
    def _active(self):
        A = self.A
        desk = A.get_desktop(0)
        for i in range(desk.get_child_count()):
            try:
                app = desk.get_child_at_index(i)
                for j in range(min(app.get_child_count(), 24)):
                    win = app.get_child_at_index(j)
                    st = win.get_state_set()
                    if st.contains(A.StateType.ACTIVE) and st.contains(A.StateType.SHOWING):
                        return app, win
            except Exception:  # noqa: BLE001 - an app that went away mid-walk
                continue
        return None, None

    def front(self) -> dict | None:
        app, win = self._active()
        if win is None:
            return None
        try:
            pid = int(win.get_process_id())
        except Exception:  # noqa: BLE001
            pid = 0
        return {"hwnd": pid, "pid": pid, "exe": str(app.get_name() or "").lower()}

    def _read(self, acc):
        A = self.A
        try:
            role = str(acc.get_role_name() or "")
            st = acc.get_state_set()
            ext = acc.get_extents(A.CoordType.SCREEN)
            node = {"el": acc, "role": role, "name": str(acc.get_name() or ""), "value": "",
                    "editable": bool(st.contains(A.StateType.EDITABLE)),
                    "enabled": bool(st.contains(A.StateType.ENABLED) or st.contains(A.StateType.SENSITIVE)),
                    "focused": bool(st.contains(A.StateType.FOCUSED)),
                    "checked": checked_of(role, lambda name: st.contains(getattr(A.StateType, name))),
                    "hidden": not (st.contains(A.StateType.SHOWING) and st.contains(A.StateType.VISIBLE)),
                    "frame": (float(ext.x), float(ext.y), float(ext.width), float(ext.height))}
            if role in ("frame", "window", "application", "dialog", "alert"):
                node["hidden"] = False                             # the window itself is where the walk starts
            if role != "password text" and (node["editable"] or (role in ("static", "paragraph", "heading", "label", "text")
                                                                  and not node["name"])):
                try:
                    n = A.Text.get_character_count(acc)
                    node["value"] = str(A.Text.get_text(acc, 0, min(int(n), 200)) or "").replace("\ufffc", "").strip()
                except Exception:  # noqa: BLE001 - it has no text of its own
                    pass
            count = min(int(acc.get_child_count()), 400)
            return node, [acc.get_child_at_index(i) for i in range(count)]
        except Exception:  # noqa: BLE001
            return None

    def look(self, tries: int = 3) -> dict:
        t0 = time.perf_counter()
        empty = {"app": "Desktop", "exe": "", "title": "", "hwnd": 0, "browser": False, "address": "", "things": [],
                 "lines": [], "private": [], "raw": [], "ms": 0, "frame": (0, 0, 0, 0), "view": (0, 0, 0, 0)}
        if self.wayland:
            self.last = {**empty, "blocked": "This desktop session is Wayland, where Mirx cannot click or type yet. Log in "
                                             "with the Xorg session and ask again."}
            return self.last
        look: dict = dict(empty)
        for attempt in range(max(1, tries)):
            app, win = self._active()
            if win is None:
                break
            name = str(app.get_name() or "")
            browser = any(wd in name.lower() for wd in BROWSER_WORDS)
            try:
                ext = win.get_extents(self.A.CoordType.SCREEN)
                frame = (float(ext.x), float(ext.y), float(ext.x + ext.width), float(ext.y + ext.height))
                pid = int(win.get_process_id())
            except Exception:  # noqa: BLE001
                break
            raw, info = M.walk(win, self._read, frame, convert=to_raw,
                               is_page=lambda node: node.get("role") in ("document web", "document frame"))
            top = info["top"] if browser else None
            got = W.arrange(raw, frame, top=top)
            look = {"app": name or "a window", "exe": name.lower(), "title": str(win.get_name() or ""), "hwnd": pid, "pid": pid,
                    "browser": browser, "frame": frame, "view": (frame[0], top if top is not None else frame[1], frame[2], frame[3]),
                    "raw": raw, "page": bool(info["page"]), "loading": bool(browser and not info["page"]), "scroll": None,
                    "scale": 1.0, "cut": info["cut"], **got}
            look["address"] = got.get("address") or address_from(raw)   # Firefox's address bar is a combo box
            if not look["loading"] or attempt == tries - 1:
                break
            time.sleep(0.4)
        look["ms"] = int((time.perf_counter() - t0) * 1000)
        self.last = look
        return look

    def _below_walk(self, win, vb: float, reach: float, deadline: float) -> list[dict]:
        """Walk the page under the view: nodes whose centre lies below the bottom of the view (`vb`) and
        whose top is within `reach`, whether or not the system calls them showing. Time-bounded, and in the
        page's own order (a thing, then what is inside it, then the next thing): that order is what keeps a
        search result's title, price and button together in the list."""
        A = self.A
        out: list[dict] = []
        stack = [win]
        seen = 0
        while stack and time.perf_counter() < deadline and seen < 8000:
            acc = stack.pop()
            seen += 1
            try:
                st = acc.get_state_set()
                if st.contains(A.StateType.DEFUNCT):
                    continue
                ext = acc.get_extents(A.CoordType.SCREEN)
                x, y, w, h = float(ext.x), float(ext.y), float(ext.width), float(ext.height)
            except Exception:  # noqa: BLE001
                continue
            if w >= 3 and h >= 3 and (y + h / 2) > vb and y < vb + reach:
                try:
                    role = str(acc.get_role_name() or "")
                    if role in ("document web", "document frame", "frame", "window", "application"):
                        raise ValueError("container")     # the page itself is not a thing below the screen
                    node = {"el": acc, "role": role, "name": str(acc.get_name() or ""), "value": "",
                            "editable": bool(st.contains(A.StateType.EDITABLE)),
                            "enabled": bool(st.contains(A.StateType.ENABLED) or st.contains(A.StateType.SENSITIVE)),
                            "checked": checked_of(role, lambda name: st.contains(getattr(A.StateType, name))),
                            "focused": False, "frame": (x, y, w, h)}
                    item = to_raw(node)
                    if item is not None and (item["name"] or item["type"] == W.T_TEXT):
                        out.append(item)
                except Exception:  # noqa: BLE001
                    pass
            if h <= 0 or w <= 0 or (y + h >= vb and y <= vb + reach):   # only what reaches into that band is opened
                try:
                    n = min(int(acc.get_child_count()), 400)
                except Exception:  # noqa: BLE001
                    continue
                kids = []
                for i in range(n):
                    try:
                        kids.append(acc.get_child_at_index(i))
                    except Exception:  # noqa: BLE001
                        continue
                stack.extend(reversed(kids))                      # the first child is looked at next
        self._below_seen = seen
        return out

    def below(self, look: dict, screens: float = 1.5, max_things: int = 70, max_lines: int = 110) -> dict:
        """Add to a look what is just under the screen on a web page (the next screen and a half), so the model
        can choose a thing there without scrolling first; a click on one scrolls it into view (`click`).
        Once per look (`look["deep"]`), only for a browser page, never while it is loading; a page whose
        below-read took over half a second is not read below again at every step."""
        if not self.read_below or look.get("deep") or not look.get("browser") or not look.get("page") or look.get("loading"):
            return look
        look["deep"] = True
        page = str(look.get("address") or "").split("#")[0]
        if not page:                                          # Firefox lists no address field on AT-SPI
            page = ("title:" + str(look.get("title") or "")) if look.get("title") else ""
        if self.last is not look or (page and self._slow_page == page):
            return look
        t0 = time.perf_counter()
        app, win = self._active()
        if win is None:
            return look
        try:
            if int(win.get_process_id()) != int(look.get("pid") or 0):
                return look
        except Exception:  # noqa: BLE001
            return look
        vl, vt, vr, vb = look["view"]
        reach = max(200.0, (vb - vt) * float(screens))
        self._below_seen = 0
        try:
            under = self._below_walk(win, vb, reach, time.perf_counter() + 0.7)
        except Exception:  # noqa: BLE001 - the page changed under the read: the screen's own list stands
            return look
        t1 = time.perf_counter()
        got = W.arrange(under, (vl, vb, vr, vb + reach + 4000), max_things=max_things, max_lines=max_lines,
                        first_id=len(look["things"]) + 1)
        base = len(look["raw"])
        for t in got["things"]:
            t["raw"] += base
            t["below"] = True
        if got["things"]:
            look["raw"] = look["raw"] + under
            look["things"] = look["things"] + got["things"]
            look["lines"] = look["lines"] + [W.BELOW] + got["lines"]
            look["private"] = look["private"] + got["private"]
        t2 = time.perf_counter()
        look["below_ms"] = int((t2 - t0) * 1000)
        look["below_nodes"] = int(getattr(self, "_below_seen", 0))     # how many things the walk looked at
        look["below_walk_ms"] = int((t1 - t0) * 1000)
        look["below_arrange_ms"] = int((t2 - t1) * 1000)
        if look["below_ms"] > 500 and page:
            self._slow_page = page
        return look

    def _into_view(self, thing: dict) -> str:
        """Bring a thing that is below the screen into view: the page is asked to scroll to it
        (AT-SPI Component, scroll_to), or the wheel is turned by its distance. '' once its state says it is showing
        and its place holds still; otherwise why it was not clicked."""
        look = self.last or {}
        try:
            el = look["raw"][thing["raw"]]["el"]
        except Exception:  # noqa: BLE001
            return "it is not there any more"
        try:                                                      # the Component call sits on the thing itself
            asked = bool(el.scroll_to(self.A.ScrollType.ANYWHERE))    # here (GObject introspection)
        except Exception:  # noqa: BLE001 - this page does not offer it: the wheel then
            asked = False
        if asked:
            # measured on the Spark (S-97): Firefox returns True and does not move a link inside a result, so
            # the call counts only when the thing actually says it is showing shortly after
            t_end = time.time() + 0.45
            shown = False
            while time.time() < t_end:
                time.sleep(0.12)
                try:
                    if el.get_state_set().contains(self.A.StateType.SHOWING):
                        shown = True
                        break
                except Exception:  # noqa: BLE001
                    break
            if not shown:
                asked = False
        if not asked:
            why = self._front_still()
            if why:
                return why
            view = look.get("view") or look.get("frame") or (0, 0, 0, 0)
            l, t, r, b = thing["rect"]
            distance = (t + b) / 2 - (view[1] + view[3]) / 2
            height = max(200.0, float(view[3] - view[1]))
            n = W.notches_for(abs(distance) / height / 0.85, height, 1.0, True)
            x, y = int((view[0] + view[2]) / 2), int((view[1] + view[3]) / 2)
            for _ in range(n):
                self.A.generate_mouse_event(x, y, "b5c" if distance > 0 else "b4c")
                time.sleep(0.02)
        was, t_end = None, time.time() + 1.6
        while time.time() < t_end:
            time.sleep(0.16)
            try:
                st = el.get_state_set()
                ext = el.get_extents(self.A.CoordType.SCREEN)
                now = (float(ext.x), float(ext.y), float(ext.width), float(ext.height))
            except Exception:  # noqa: BLE001
                return "it is not there any more"
            if now == was and st.contains(self.A.StateType.SHOWING):
                break
            was = now
        try:
            if not el.get_state_set().contains(self.A.StateType.SHOWING):
                return "it did not come onto the screen (scroll to it and look again)"
        except Exception:  # noqa: BLE001
            return "it is not there any more"
        return ""

    def begin(self) -> None:
        """A new task starts. What the person did with the mouse and keyboard before it (typing the request,
        clicking the pill) is not a takeover of this task: the watch starts here, with nothing in it."""
        self.own_tab = False
        self.last_at = None
        self.hands_back()

    def hands_back(self) -> None:
        """The person had the mouse and keyboard for a moment the task gave them (answering a question, signing
        in) and the task goes on: what they did meanwhile is forgotten."""
        try:
            if self._raw is None:
                self._raw = _RawWatch()
            self._raw.human()
        except Exception:  # noqa: BLE001 - no watch possible here
            pass

    # ---- hands ----
    def _front_still(self) -> str:
        want = int((self.last or {}).get("pid") or 0)
        f = self.front()
        if not want or f is None:
            return "there is no window in front"
        if int(f.get("pid") or 0) != want:
            return "another window came to the front, so nothing was sent to it"
        return ""

    def click(self, thing: dict) -> str:
        why = self._front_still()
        if why:
            return why
        if thing.get("below"):
            why = self._into_view(thing)
            if why:
                return why
        try:
            got = self._read((self.last or {})["raw"][thing["raw"]]["el"])
        except Exception:  # noqa: BLE001
            got = None
        item = to_raw(got[0]) if got else None
        if item is None or got[0].get("hidden") or W.clean(item["name"]) != thing["name"]:
            return "it is not there any more"
        l, t, r, b = item["rect"]
        x, y = int((l + r) / 2), int((t + b) / 2)
        vl, vt, vr, vb = (self.last or {}).get("view") or (l, t, r, b)
        if r - l < 3 or b - t < 3 or not (vl <= x <= vr and vt <= y <= vb):
            return "it moved off the screen"
        self.A.generate_mouse_event(x, y, "b1c")
        self.last_at = (x, y)
        return ""

    def _press(self, chord: str) -> str:
        codes = key_codes(chord)
        if codes is None:
            return f"no such key here: {chord}"
        A, (mods, key) = self.A, codes
        for m in mods:
            A.generate_keyboard_event(m, None, A.KeySynthType.PRESS)
        A.generate_keyboard_event(key, None, A.KeySynthType.PRESSRELEASE)
        for m in reversed(mods):
            A.generate_keyboard_event(m, None, A.KeySynthType.RELEASE)
        return ""

    def _password_focus(self) -> bool:
        for it in (self.last or {}).get("raw") or []:
            try:
                node = self._read(it["el"])[0]
                if node["focused"]:
                    return node["role"] == "password text"
            except Exception:  # noqa: BLE001
                continue
        return False

    def type_into(self, thing: dict, text: str, enter: bool = False, replace: bool = True) -> str:
        why = self.click(thing)
        if why:
            return why
        time.sleep(0.2)
        why = self._front_still()
        if why:
            return why
        if self._password_focus():
            return "the keyboard is in a password field: nothing is typed there"
        if replace:
            self._press("ctrl+a")
            time.sleep(0.05)
        self.A.generate_keyboard_event(0, text, self.A.KeySynthType.STRING)
        if enter:
            time.sleep(0.12)
            return self._press("enter")
        return ""

    def keys(self, chord: str) -> str:
        return self._front_still() or self._press(chord)

    def scroll(self, direction: str, amount: float = 1.0) -> str:
        why = self._front_still()
        if why:
            return why
        l, t, r, b = (self.last or {}).get("view") or (0, 0, 0, 0)
        if r - l < 10 or b - t < 10:
            return "there is nothing to scroll"
        n = W.notches_for(amount, b - t, 1.0, bool((self.last or {}).get("browser")))
        x, y = int((l + r) / 2), int((t + b) / 2)
        for _ in range(n):
            self.A.generate_mouse_event(x, y, "b4c" if direction == "up" else "b5c")
            time.sleep(0.02)
        return ""

    def back(self) -> str:
        return self._front_still() or self._press("alt+left")

    def open(self, app: str) -> str:
        """Open an app by name ("Browser": the system's own browser). '' once another window is in front."""
        before = self.front()
        try:
            if app.strip().lower() == "browser":
                subprocess.Popen(["xdg-open", "about:blank"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            else:
                done = subprocess.run(["gtk-launch", re.sub(r"[^a-z0-9.-]+", "-", app.strip().lower())],
                                      capture_output=True, timeout=10)
                if done.returncode != 0:
                    return f"there is no app called {app} here"
        except Exception as exc:  # noqa: BLE001
            return f"{app} did not open ({type(exc).__name__})"
        t_end = time.time() + 8.0
        while time.time() < t_end:
            time.sleep(0.3)
            f = self.front()
            if f is not None and (before is None or f.get("pid") != before.get("pid")
                                  or (app.strip().lower() == "browser" and any(w in str(f.get("exe")) for w in BROWSER_WORDS))):
                self.last = None
                return ""
        return f"{app} did not come to the front"

    def goto(self, url: str) -> str:
        f = self.front()
        if f is None or not any(w in str(f.get("exe")) for w in BROWSER_WORDS):
            why = self.open("Browser")
            if why:
                return why
            f = self.front()
            if f is None or not any(w in str(f.get("exe")) for w in BROWSER_WORDS):
                return "the browser did not come to the front, so nothing was typed"
            time.sleep(0.5)
            self.own_tab = False
        self.last = {**(self.last or {}), "pid": int(f.get("pid") or 0), "hwnd": int(f.get("pid") or 0)}
        blank = re.match(r"(?i)^(about:blank|about:newtab|chrome://newtab/?|)$", str((self.last or {}).get("address") or "x"))
        if blank and (self.last or {}).get("browser"):
            self.own_tab = True
        self._press("ctrl+t" if not self.own_tab else "ctrl+l")
        self.own_tab = True
        time.sleep(0.5)
        why = self._front_still()
        if why:
            return "the browser is not in front any more, so nothing was typed"
        self.A.generate_keyboard_event(0, url if "://" in url else "https://" + url, self.A.KeySynthType.STRING)
        time.sleep(0.12)
        self._press("delete")                                     # drops what the address field filled in by itself
        time.sleep(0.05)
        return self._press("enter")
