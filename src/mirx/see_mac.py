"""macOS: the window in front, read through the Accessibility API, and the hands (Quartz events).

The same calls as the Windows part (src/mirx/see_win.py), so the goal loop (src/mirx/go_task.py), its rules and
its tests are the same on both: `look()` returns the window in front as a numbered list; `click`, `type_into`,
`keys`, `scroll`, `open`, `goto` and `back` act in it with real input, each one checked first.

How the Mac differs, and what this file does about it:

- The list comes from the Accessibility API (AXUIElement). One call per thing reads all it needs
  (AXUIElementCopyMultipleAttributeValues); what is off the screen is skipped together with everything inside it.
- Chrome and the browsers built on it list a page's contents only when asked: `AXManualAccessibility` is set on
  the application (the switch made for this; Safari needs none).
- Events are posted the way a mouse and a keyboard send them (the HID tap), tagged as Mirx's own so the hands-off
  watch (agents/mac_takeover.py) ignores them, and only while the application that was read is still in front.
- Shortcuts are the Mac's own: what the loop calls ctrl+l is Command-L here.

`walk`, `to_raw` and `mac_chord` are plain functions, tested on every system (tests/test_see_mac.py). Everything
that touches macOS goes through `agents/mac_ax.PyObjCBackend`. STATUS: written from the API's documentation and
this repo's own Mac code; NOT yet run on a Mac. The Mac session runs `python -m mirx.see --look` first (M-78).
"""

from __future__ import annotations

import re
import subprocess
import sys
import time

from . import see_win as W                                  # the arranging and the wording are the same everywhere

BROWSERS = {"com.apple.Safari": "Safari", "com.google.Chrome": "Chrome", "com.microsoft.edgemac": "Edge",
            "com.brave.Browser": "Brave", "org.mozilla.firefox": "Firefox", "company.thebrowser.Browser": "Arc",
            "com.vivaldi.Vivaldi": "Vivaldi", "com.operasoftware.Opera": "Opera", "org.chromium.Chromium": "Chromium"}
NEEDS_ASKING = set(BROWSERS) - {"com.apple.Safari", "org.mozilla.firefox"}     # the Chrome family
KIND = {"AXButton": W.T_BUTTON, "AXMenuButton": W.T_BUTTON, "AXDisclosureTriangle": W.T_BUTTON, "AXPopUpButton": W.T_COMBO,
        "AXComboBox": W.T_COMBO, "AXLink": W.T_LINK, "AXTextField": W.T_EDIT, "AXTextArea": W.T_EDIT,
        "AXSearchField": W.T_EDIT, "AXCheckBox": W.T_CHECK, "AXRadioButton": W.T_RADIO, "AXMenuItem": W.T_MENUITEM,
        "AXTab": W.T_TAB, "AXStaticText": W.T_TEXT, "AXHeading": W.T_TEXT, "AXRow": W.T_LISTITEM, "AXCell": W.T_DATAITEM,
        "AXSlider": W.T_SLIDER, "AXIncrementor": W.T_SPINNER, "AXWebArea": W.T_DOCUMENT}
NAMED_BY_CONTENT = ("AXLink", "AXButton", "AXHeading", "AXMenuItem", "AXTab")   # their words are often inside them
ONLY_VISIBLE = ("AXTable", "AXOutline", "AXList", "AXBrowser")                  # ask these for the rows that show
ATTRS = ["AXRole", "AXSubrole", "AXTitle", "AXDescription", "AXValue", "AXEnabled", "AXFocused", "AXPosition",
         "AXSize", "AXIdentifier"]
# The Accessibility tree of a Chrome page on macOS is deeper than UI Automation's on Windows: an Amazon search
# results page is about 3,980 nodes (0.35 s), and the first 1,600 hold only the header (measured, Mac mini M4,
# 21 Dec 2026, see docs/fleet/status/mac/APP.md). The time budget still stops a slow window.
WALK_LIMIT = 6000
# The loop's names for keys, and the Mac's.
CHORDS = {"ctrl+a": "cmd+a", "ctrl+c": "cmd+c", "ctrl+v": "cmd+v", "ctrl+z": "cmd+z", "ctrl+f": "cmd+f", "ctrl+t": "cmd+t",
          "ctrl+w": "cmd+w", "ctrl+l": "cmd+l", "alt+left": "cmd+[", "alt+right": "cmd+]", "f5": "cmd+r",
          "home": "cmd+up", "end": "cmd+down", "backspace": "delete", "ctrl+tab": "ctrl+tab"}


# Roles that only group other things: never a thing to click, so what is below the screen lists what is inside.
_CONTAINER_ROLES = {"AXWindow", "AXGroup", "AXScrollArea", "AXWebArea", "AXList", "AXOutline", "AXTable", "AXRow",
                    "AXColumn", "AXCell", "AXSection", "AXArticle", "AXToolbar", "AXTabGroup", "AXSplitGroup"}


def _container(role) -> bool:
    return str(role or "") in _CONTAINER_ROLES


def mac_chord(keys: str) -> str:
    """The Mac's chord for one of the loop's key names."""
    k = str(keys or "").strip().lower()
    return CHORDS.get(k, k)


def to_raw(node: dict) -> dict | None:
    """One thing as the Accessibility API gave it -> one item for see_win.arrange(), or None when it is of no kind
    the list shows. node: {"role", "subrole", "title", "desc", "value", "enabled", "focused", "frame": (x, y, w, h),
    "id", "inner": text found inside it}."""
    role, sub = str(node.get("role") or ""), str(node.get("subrole") or "")
    kind = KIND.get(role)
    if role == "AXRadioButton" and sub == "AXTabButton":
        kind = W.T_TAB
    if kind is None:
        return None
    fr = node.get("frame") or (0, 0, 0, 0)
    title, desc, value = (str(node.get(k) or "") for k in ("title", "desc", "value"))
    if kind == W.T_TEXT:
        name = value or title or desc or str(node.get("inner") or "")
    else:
        name = title or desc or str(node.get("inner") or "")
    if str(node.get("id") or "") == "WEB_BROWSER_ADDRESS_AND_SEARCH_FIELD" or (
            kind == W.T_EDIT and re.match(r"(?i)^(address and search( bar)?|smart search field)", name or "")):
        name = "Address and search bar"                          # Safari's and Chrome's address field, one name
    on = value.strip().lower() in ("1", "1.0", "true")            # a check box, a radio button, a tab: 1 is "this one"
    checked = on if kind in (W.T_CHECK, W.T_RADIO) else (True if kind == W.T_TAB and on else None)
    return {"type": kind, "name": name, "value": value if kind in (W.T_EDIT, W.T_COMBO) else "",
            "rect": (fr[0], fr[1], fr[0] + fr[2], fr[1] + fr[3]), "offscreen": False,
            "enabled": node.get("enabled") is not False, "password": sub == "AXSecureTextField",
            "focus": bool(node.get("focused")), "checked": checked, "el": node.get("el")}


def walk(root, read, frame: tuple, *, limit: int = 1600, budget_s: float = 2.5, clock=time.time, convert=None,
         is_page=None) -> tuple[list[dict], dict]:
    """The window as a list in its own order (a thing, then what is inside it), for see_win.arrange().

    read(el) -> (node, children) or None. `frame` is the window on the screen (left, top, right, bottom). A thing
    that is wholly off the screen (or that says it is hidden) is skipped with everything inside it, which is what
    keeps a long web page quick: only the part that shows is read. Stops at `limit` things or after `budget_s`
    and says so. `convert` and `is_page` are this system's own (the Linux part passes its own)."""
    convert = convert or to_raw
    is_page = is_page or (lambda node: node.get("role") == "AXWebArea")
    fl, ft, fr_, fb = frame
    out: list[dict] = []
    info = {"top": None, "page": False, "nodes": 0, "cut": False}
    t_end = clock() + budget_s
    stack = [root]
    while stack:
        if info["nodes"] >= limit or clock() > t_end:
            info["cut"] = True
            break
        got = read(stack.pop())
        if got is None:
            continue
        node, children = got
        info["nodes"] += 1
        x, y, w, h = node.get("frame") or (0, 0, 0, 0)
        if node.get("hidden") or (w > 0 and h > 0 and (x + w < fl or x > fr_ or y + h < ft or y > fb)):
            continue                                              # off the screen: nothing inside it shows either
        if is_page(node) and w * h > 0.2 * max(1, (fr_ - fl) * (fb - ft)):
            info["page"] = True                                   # the page itself (not a small frame inside one)
            info["top"] = y if info["top"] is None else min(info["top"], y)
        item = convert(node)
        if item is not None and item["type"] != W.T_DOCUMENT:
            out.append(item)
        stack.extend(reversed(list(children or [])))
    return out, info


class Sight:
    """macOS: looks at the window in front through the Accessibility API and acts in it with real input."""

    def __init__(self, backend=None):
        if backend is None:
            if sys.platform != "darwin":
                raise RuntimeError("see_mac.Sight is the macOS part; this system has its own")
            from .agents.mac_ax import PyObjCBackend
            backend = PyObjCBackend()
        self.b = backend
        self.last: dict | None = None
        self.own_tab = False
        self.last_at = None
        self._slow_page: str | None = None        # a page whose below-read took over half a second: not again

    # ---- eyes ----
    def front(self) -> dict | None:
        pid = self.b.front_pid()
        if pid is None:
            return None
        return {"hwnd": int(pid), "pid": int(pid), "exe": self._bundle(pid)}

    def _bundle(self, pid: int) -> str:
        try:
            return str(self.b.bundle_id(pid) or "")
        except Exception:  # noqa: BLE001
            return ""

    def _app_name(self, pid: int) -> str:
        try:
            app = self.b.AppKit.NSRunningApplication.runningApplicationWithProcessIdentifier_(pid)
            return str(app.localizedName() or "") if app is not None else ""
        except Exception:  # noqa: BLE001
            return ""

    def _read(self, el):
        """One thing and its children, in one call to the system where it allows that."""
        b = self.b
        vals = None
        try:
            err, got = b.AS.AXUIElementCopyMultipleAttributeValues(el, ATTRS, 0, None)
            if err == 0 and got is not None and len(got) == len(ATTRS):
                vals = list(got)
        except Exception:  # noqa: BLE001
            vals = None
        if vals is None:
            vals = [b.attr(el, name) for name in ATTRS]

        def text(v) -> str:
            # AXValue of a radio button, a check box or a tab is a number or a boolean (an NSNumber: OC_PythonLong
            # 1 / 0 on this Mac, 21 Dec 2026), not a string. Without this the chosen address read "(not selected)".
            if isinstance(v, str):
                return v
            if isinstance(v, bool):
                return "1" if v else "0"
            if isinstance(v, (int, float)):
                return str(int(v)) if float(v).is_integer() else str(v)
            return ""

        role = text(vals[0])
        if not role:
            return None
        frame = self._frame(vals[7], vals[8])
        node = {"el": el, "role": role, "subrole": text(vals[1]), "title": text(vals[2]), "desc": text(vals[3]),
                "value": text(vals[4]), "enabled": (bool(vals[5]) if isinstance(vals[5], (bool, int)) else True),
                "focused": bool(vals[6]) if isinstance(vals[6], (bool, int)) else False, "frame": frame, "id": text(vals[9])}
        kids = b.attr(el, "AXVisibleChildren" if role in ONLY_VISIBLE else "AXChildren")
        if kids is None and role in ONLY_VISIBLE:
            kids = b.attr(el, "AXChildren")
        children = list(kids)[:400] if kids is not None else []
        if role in NAMED_BY_CONTENT and not (node["title"] or node["desc"]):
            node["inner"] = self._inner_text(children)
        return node, children

    def _frame(self, pos, size) -> tuple:
        b = self.b
        try:
            ok1, pt = b.AS.AXValueGetValue(pos, b.AS.kAXValueCGPointType, None)
            ok2, sz = b.AS.AXValueGetValue(size, b.AS.kAXValueCGSizeType, None)
            if ok1 and ok2:
                return (float(pt.x), float(pt.y), float(sz.width), float(sz.height))
        except Exception:  # noqa: BLE001
            pass
        return (0.0, 0.0, 0.0, 0.0)

    def _inner_text(self, children, depth: int = 0) -> str:
        """The words inside a link or a button that has no name of its own."""
        words: list[str] = []
        for c in list(children)[:6]:
            role = self.b.attr(c, "AXRole")
            if role == "AXStaticText":
                v = self.b.attr(c, "AXValue")
                if isinstance(v, str) and v.strip():
                    words.append(v.strip())
            elif depth < 2:
                kids = self.b.attr(c, "AXChildren")
                if kids is not None:
                    inner = self._inner_text(list(kids), depth + 1)
                    if inner:
                        words.append(inner)
            if sum(len(w) for w in words) > 90:
                break
        return " ".join(words)

    def look(self, tries: int = 3) -> dict:
        """One look at the window in front. Never raises."""
        t0 = time.perf_counter()
        b = self.b
        empty = {"app": "Desktop", "exe": "", "title": "", "hwnd": 0, "browser": False, "address": "", "things": [],
                 "lines": [], "private": [], "raw": [], "ms": 0, "frame": (0, 0, 0, 0), "view": (0, 0, 0, 0)}
        if not b.trusted():
            self.last = {**empty, "blocked": "Mirx may not read the screen on this Mac yet. Allow it in System Settings, "
                                             "Privacy & Security, Accessibility, then ask again."}
            return self.last
        pid = b.front_pid()
        if pid is None:
            self.last = empty
            return empty
        bundle, name = self._bundle(pid), self._app_name(pid)
        browser = bundle in BROWSERS
        app_el = b.app_element(pid)
        if bundle in NEEDS_ASKING and getattr(self, "_asked", None) != pid:
            if not b.set_attr(app_el, "AXManualAccessibility", True):   # Chrome's own switch for programs like this
                b.set_attr(app_el, "AXEnhancedUserInterface", True)     # the older, broader one
            self._asked = pid
        look: dict = dict(empty)
        for attempt in range(max(1, tries)):
            win = b.attr(app_el, "AXFocusedWindow") or b.attr(app_el, "AXMainWindow")
            if win is None:
                wins = b.windows(pid)
                win = wins[0] if wins else None
            if win is None:
                look = {**empty, "app": name or "an app", "exe": name.lower(), "hwnd": int(pid), "browser": browser}
                break
            x, y, w, h = b.frame(win) or (0, 0, 0, 0)
            frame = (x, y, x + w, y + h)
            title = b.attr(win, "AXTitle")
            raw, info = walk(win, self._read, frame, limit=WALK_LIMIT)
            top = info["top"] if browser else None
            got = W.arrange(raw, frame, top=top)
            view = (frame[0], top if top is not None else frame[1], frame[2], frame[3])
            look = {"app": BROWSERS.get(bundle) or name or "an app", "exe": (name or bundle).lower(), "bundle": bundle,
                    "title": str(title) if isinstance(title, str) else "", "hwnd": int(pid), "pid": int(pid),
                    "browser": browser, "frame": frame, "view": view, "raw": raw, "page": bool(info["page"]),
                    "loading": bool(browser and not info["page"]), "scroll": None, "scale": 1.0, "cut": info["cut"], **got}
            if not look["loading"] or attempt == tries - 1:
                break
            time.sleep(0.4)                                       # the browser has been asked: its list comes a moment later
        look["ms"] = int((time.perf_counter() - t0) * 1000)
        self.last = look
        return look

    # ---- what is just under the screen (M-79) ----
    def below(self, look: dict, screens: float = 1.5, max_things: int = 70, max_lines: int = 110) -> dict:
        """Add to a look what is just under the screen on a web page (about the next screen and a half), so the
        model can choose a thing there without scrolling first; a click on one scrolls it into view (`click`).
        Once per look (`look["deep"]`), only for a browser page, never while it is loading; a page whose
        below-read took over half a second is not read below again at every step.

        On this Mac Chrome clamps the frame of everything under the view to one pixel at the bottom edge of the
        view (measured 21 Dec 2026: "Place your order" at (141, 978, 136, 1) until it is scrolled to), so what is
        below is chosen by its place in the page's own Accessibility order, not by its y: the things that come
        after the screen, in order, each given a place just under the view so the list keeps its numbering."""
        if look.get("deep") or not look.get("browser") or not look.get("page") or look.get("loading"):
            return look
        look["deep"] = True
        page = str(look.get("address") or "").split("#")[0]
        if self.last is not look or (page and self._slow_page == page):
            return look
        t0 = time.perf_counter()
        vl, vt, vr, vb = look["view"]
        reach = max(200.0, (vb - vt) * float(screens))
        try:
            under = self._below_walk(vb, reach, time.perf_counter() + 0.7)
        except Exception:  # noqa: BLE001 - the page changed under the read: the screen's own list stands
            return look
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
        look["below_ms"] = int((time.perf_counter() - t0) * 1000)
        if look["below_ms"] > 500 and page:
            self._slow_page = page
        return look

    def _below_walk(self, vb: float, reach: float, deadline: float, limit: int = 6000) -> list[dict]:
        """The page's things under the view, in the page's own order. Only subtrees that reach the bottom of the
        view are opened (a container wholly on the screen holds nothing below it, and the browser's own toolbar
        and tabs lie above the page). Time-bounded, so a long page never costs more than the budget."""
        b = self.b
        pid = b.front_pid()
        if pid is None:
            return []
        app = b.app_element(pid)
        win = b.attr(app, "AXFocusedWindow") or b.attr(app, "AXMainWindow")
        if win is None:
            wins = b.windows(pid)
            win = wins[0] if wins else None
        if win is None:
            return []
        out: list[dict] = []
        stack = [win]
        seen = 0
        while stack and time.perf_counter() < deadline and seen < limit:
            el = stack.pop()
            seen += 1
            got = self._read(el)
            if got is None:
                continue
            node, children = got
            x, y, w, h = node.get("frame") or (0, 0, 0, 0)
            if w <= 0 or h <= 0:
                continue
            if y + h < vb - 1:                              # wholly above the bottom of the view: nothing below it
                continue
            if node.get("role") in ONLY_VISIBLE:            # a table lists only its rows on the screen: ask for all
                kids = b.attr(el, "AXChildren")
                if kids is not None:
                    children = list(kids)[:400]
            item = to_raw(node)
            is_below = (h < 3 and y + h >= vb - 1) or (y + h / 2) > vb   # clamped at the bottom edge, or past it
            if item is not None and item["type"] != W.T_DOCUMENT and not _container(node.get("role")) and is_below:
                if item["name"] or item["type"] == W.T_TEXT:
                    l, t, r, b_ = item["rect"]
                    sy = vb + 20.0 + 24.0 * len(out)        # a place under the view, in the page's own order
                    item["rect"] = (l, sy, max(r, l + 8.0), sy + 18.0)
                    out.append(item)
            stack.extend(reversed(list(children or [])))
        return out

    def _into_view(self, thing: dict) -> str:
        """Bring a thing that is below the screen into view: the page is asked to scroll to it
        (AXScrollToVisible), or the wheel is turned by its distance. '' once its frame is inside the view and
        holding still; otherwise why it was not clicked."""
        look = self.last or {}
        try:
            el = look["raw"][thing["raw"]]["el"]
        except Exception:  # noqa: BLE001
            return "it is not there any more"
        why = self._front_still()
        if why:
            return why
        asked = False
        try:
            asked = self.b.AS.AXUIElementPerformAction(el, "AXScrollToVisible") == 0
        except Exception:  # noqa: BLE001 - this element does not offer it: the wheel then
            asked = False
        if not asked:
            l, t, r, b_ = thing.get("rect") or (0, 0, 0, 0)
            vl, vt, vr, vb = look.get("view") or look.get("frame") or (0, 0, 0, 0)
            if b_ - t < 3:                                   # clamped at the bottom edge: its real place is unknown
                amount = 0.5
            else:
                distance = (t + b_) / 2 - (vt + vb) / 2
                amount = min(2.0, max(0.25, abs(distance) / max(200.0, float(vb - vt)) / 0.85))
            why = self.scroll("down" if amount >= 0 else "up", abs(amount))
            if why:
                return why
        vl, vt, vr, vb = look.get("view") or look.get("frame") or (0, 0, 0, 0)
        was, t_end = None, time.time() + 1.6
        while time.time() < t_end:                            # pictures arriving above it move it: wait until
            time.sleep(0.16)                                  # two looks at its place agree and it is in view
            fr = self.b.frame(el)
            if fr is None:
                return "it is not there any more"
            x, y, w, h = fr
            now = (x, y, w, h)
            inside = w >= 3 and h >= 3 and vt <= y + h / 2 <= vb and vl <= x + w / 2 <= vr
            if now == was and inside:
                return ""
            was = now
        if not inside:
            return "it did not come onto the screen (scroll to it and look again)"
        return ""

    def begin(self) -> None:
        self.own_tab = False
        self.last_at = None
        self.hands_back()

    def hands_back(self) -> None:
        """The person had the mouse and keyboard for a moment the task gave them (answering a question, signing
        in) and the task goes on: what they did meanwhile is not a takeover."""
        try:
            self.b.takeover.clear()
        except Exception:  # noqa: BLE001
            pass

    def touched(self) -> bool:
        """The person has taken the mouse or the keyboard: the task ends at once (the hands-off rule)."""
        try:
            return bool(self.b.human_detected())
        except Exception:  # noqa: BLE001
            return False

    # ---- hands ----
    def _pid(self) -> int:
        return int((self.last or {}).get("pid") or 0)

    def _front_still(self) -> str:
        pid = self._pid()
        if not pid:
            return "there is no window in front"
        if self.b.front_pid() != pid:
            return "another app came to the front, so nothing was sent to it"
        return ""

    def _xywh(self) -> tuple:
        l, t, r, b_ = (self.last or {}).get("frame") or (0, 0, 0, 0)
        return (l, t, r - l, b_ - t)

    def _safely(self, fn) -> str:
        """Run one piece of input. '' when it went out, or why not (the person has the mouse, a refusal)."""
        from .agents.mac_ax import HumanTakeover
        try:
            fn()
            return ""
        except HumanTakeover:
            return "you have the mouse or keyboard"
        except RuntimeError as exc:
            return str(exc)[:160]

    def click(self, thing: dict) -> str:
        why = self._front_still()
        if why:
            return why
        if thing.get("below"):
            why = self._into_view(thing)
            if why:
                return why
        try:
            el = (self.last or {})["raw"][thing["raw"]]["el"]
            got = self._read(el)
        except Exception:  # noqa: BLE001
            got = None
        if got is None:
            return "it is not there any more"
        item = to_raw(got[0])
        if item is None or W.clean(item["name"]) != thing["name"]:
            return "it is not there any more"
        l, t, r, b_ = item["rect"]
        x, y = (l + r) / 2, (t + b_) / 2
        vl, vt, vr, vb = (self.last or {}).get("view") or (l, t, r, b_)
        if r - l < 3 or b_ - t < 3 or not (vl <= x <= vr and vt <= y <= vb):
            return "it moved off the screen"
        why = self._safely(lambda: self.b.hardware_click(self._pid(), x, y, frame=self._xywh(), owned=True))
        if not why:
            self.last_at = (int(x), int(y))
        return why

    def _secure_focus(self) -> bool:
        el = self.b.attr(self.b.app_element(self._pid()), "AXFocusedUIElement")
        return el is not None and self.b.attr(el, "AXSubrole") == "AXSecureTextField"

    def _press(self, chord: str) -> str:
        from .agents.mac_ax import chord_key
        key = chord_key(mac_chord(chord))
        if key is None:
            return f"no such key here: {chord}"
        return self._safely(lambda: self.b.hardware_key(self._pid(), key[0], key[1], owned=True))

    def _type(self, text: str) -> str:
        """Text as a keyboard sends it, a few characters at a time, to the app that was read and is in front."""
        b = self.b

        def go() -> None:
            b.guard_input()
            Q = b.Q
            for i in range(0, len(text), 12):
                chunk = text[i:i + 12]
                for down in (True, False):
                    ev = Q.CGEventCreateKeyboardEvent(None, 0, down)
                    if ev is not None:
                        Q.CGEventKeyboardSetUnicodeString(ev, len(chunk), chunk)
                        b._tag(ev)
                        Q.CGEventPost(Q.kCGHIDEventTap, ev)
                time.sleep(0.012)
        return self._safely(go)

    def type_into(self, thing: dict, text: str, enter: bool = False, replace: bool = True) -> str:
        why = self.click(thing)
        if why:
            return why
        time.sleep(0.2)
        why = self._front_still()
        if why:
            return why
        if self._secure_focus():
            return "the keyboard is in a password field: nothing is typed there"
        if replace:
            why = self._press("ctrl+a")
            if why:
                return why
            time.sleep(0.05)
        why = self._type(text)
        if why:
            return why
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
        l, t, r, b_ = (self.last or {}).get("view") or (self.last or {}).get("frame") or (0, 0, 0, 0)
        if r - l < 10 or b_ - t < 10:
            return "there is nothing to scroll"
        total = max(40, int(float(amount) * 0.85 * (b_ - t)))
        steps = 8
        dy = (1 if direction == "up" else -1) * total
        return self._safely(lambda: self.b.hardware_scroll(self._pid(), (l + r) / 2, (t + b_) / 2, dy, frame=self._xywh(),
                                                           owned=True, steps=steps, step_dy=max(5, total // steps)))

    def back(self) -> str:
        return self._front_still() or self._press("alt+left")

    def open(self, app: str) -> str:
        """Open an app by name, or the Mac's own browser for "Browser". '' once it is in front."""
        b = self.b
        before = b.front_pid()
        try:
            if app.strip().lower() == "browser":
                url = b.AppKit.NSURL.URLWithString_("https://example.com")
                where = b.AppKit.NSWorkspace.sharedWorkspace().URLForApplicationToOpenURL_(url)
                if where is None:
                    return "this Mac has no browser set"
                cfg = b.AppKit.NSWorkspaceOpenConfiguration.configuration()
                b.AppKit.NSWorkspace.sharedWorkspace().openApplicationAtURL_configuration_completionHandler_(where, cfg, None)
            else:
                done = subprocess.run(["/usr/bin/open", "-a", app], capture_output=True, timeout=15)
                if done.returncode != 0:
                    return f"there is no app called {app} here"
        except Exception as exc:  # noqa: BLE001
            return f"{app} did not open ({type(exc).__name__})"
        t_end = time.time() + 7.0
        while time.time() < t_end:
            time.sleep(0.25)
            pid = b.front_pid()
            if pid is not None and (pid != before or self._matches(pid, app)):
                self.last = None
                return ""
        return f"{app} did not come to the front"

    def _matches(self, pid: int, app: str) -> bool:
        want = app.strip().lower()
        if want == "browser":
            return self._bundle(pid) in BROWSERS
        return want in self._app_name(pid).lower()

    def goto(self, url: str) -> str:
        """Go to an address in the browser: in a new tab the first time in a task, in that tab afterwards. The
        address is typed only into a browser that is in front."""
        b = self.b
        pid = b.front_pid()
        if pid is None or self._bundle(pid) not in BROWSERS:
            why = self.open("Browser")
            if why:
                return why
            pid = b.front_pid()
            if pid is None or self._bundle(pid) not in BROWSERS:
                return "the browser did not come to the front, so nothing was typed"
            time.sleep(0.5)
            self.own_tab = False
        self.last = {**(self.last or {}), "pid": int(pid), "hwnd": int(pid)}
        blank = re.match(r"(?i)^(about:blank|favorites://|chrome://newtab/?|)$", str((self.last or {}).get("address") or "x"))
        if blank and (self.last or {}).get("browser"):
            self.own_tab = True
        why = self._press("ctrl+t" if not self.own_tab else "ctrl+l")
        if why:
            return why
        self.own_tab = True
        time.sleep(0.5)
        if b.front_pid() != pid:
            return "the browser is not in front any more, so nothing was typed"
        why = self._type(url if "://" in url else "https://" + url)
        if why:
            return why
        time.sleep(0.12)
        self._safely(lambda: b.hardware_key(int(pid), 117, 0, owned=True))    # forward delete: drops what the field
        time.sleep(0.05)                                                      # filled in by itself after the text
        return self._press("enter")
