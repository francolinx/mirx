"""The window in front, read fast and whole: what can be clicked, what can be typed into, what it says.

Voice mode's goal loop (src/mirx/go_task.py) needs to see a real page of a real program many times a task: a
shop's search results, a settings window, a form. The system's accessibility list has all of it, by name, with
no picture and no guessing. Reading it one property at a time takes seconds on a web page, so this module asks
UI Automation for everything in ONE cached call (name, kind, place on the screen, whether it is off the screen,
a password field or disabled) and arranges the answer:

- only what is on the screen now, in reading order (top to bottom, left to right);
- the things a person could use get a number (Link, Button, Textbox, ...); plain text that sits between them
  (a price, a rating, a heading) is kept as text, without a number, so a price stays beside its product;
- a field for a password or for payment details is NEVER offered: it is counted and named as the person's own;
- in a browser, the browser's own toolbar is left out and the address is given as the address.

`arrange()` is the pure part (tested on every system). `Sight` is the Windows part: `look()` and the hands
(`click`, `type_into`), which use real input at the place the thing is, after checking that it is still there.
"""

from __future__ import annotations

import re
import sys
import time

# UI Automation numbers (UIAutomationClient.h)
P_RECT, P_TYPE, P_NAME, P_FOCUS, P_ENABLED, P_AID, P_CLASS, P_PASSWORD, P_OFFSCREEN, P_VALUE = (
    30001, 30003, 30005, 30008, 30010, 30011, 30012, 30019, 30022, 30045)
T_BUTTON, T_CHECK, T_COMBO, T_EDIT, T_LINK, T_IMAGE, T_LISTITEM, T_MENUITEM, T_RADIO, T_SLIDER, T_SPINNER = (
    50000, 50002, 50003, 50004, 50005, 50006, 50007, 50011, 50013, 50015, 50016)
T_TAB, T_TEXT, T_TREEITEM, T_DATAITEM, T_DOCUMENT, T_SPLIT = 50019, 50020, 50024, 50029, 50030, 50031
ROLES = {T_BUTTON: "Button", T_SPLIT: "Button", T_EDIT: "Textbox", T_LINK: "Link", T_CHECK: "CheckBox",
         T_RADIO: "RadioButton", T_COMBO: "ComboBox", T_TAB: "Tab", T_MENUITEM: "MenuItem", T_LISTITEM: "ListItem",
         T_TREEITEM: "TreeItem", T_DATAITEM: "DataItem", T_SLIDER: "Slider", T_SPINNER: "Spinner"}
BROWSERS = ("chrome.exe", "msedge.exe", "brave.exe", "firefox.exe", "opera.exe", "vivaldi.exe", "arc.exe")

# A field whose label says one of these is the person's own to fill in. It is never offered to the model.
PRIVATE_FIELD = re.compile(
    r"(?i)\b(pass ?word|passcode|pass ?phrase|card ?number|credit ?card|debit ?card|cvv|cvc|csc|security ?code|"
    r"expir\w*|exp\.? ?date|routing|account ?number|iban|ssn|social ?security|one[- ]?time ?(?:code|password)|otp|"
    r"verification ?code|2fa|pin)\b")
ADDRESS_BAR = re.compile(r"(?i)^(address and search bar|search or enter (?:web )?address|search with \w+ or enter address"
                         r"|search or type (?:a )?(?:url|web address))")


def clean(text, limit: int = 90) -> str:
    """One line, no control characters, cut to `limit`."""
    t = " ".join(str(text or "").replace("\u200b", "").split())
    return t if len(t) <= limit else t[: limit - 1].rstrip() + "…"


def arrange(raw: list[dict], frame: tuple, *, max_things: int = 130, max_lines: int = 210, top: int | None = None) -> dict:
    """Turn what UI Automation returned into what the model is shown.

    raw item: {"type": int, "name": str, "value": str, "rect": (l, t, r, b), "offscreen": bool, "enabled": bool,
               "password": bool, "focus": bool}; `frame` is the window's rectangle; `top` is where the page starts
    in a browser (everything above it is the browser's own toolbar).

    Returns {"things": [{"id", "role", "name", "value", "rect", "raw", "focus"}], "lines": [str], "private": [str],
             "address": str}. `lines` is the whole list in reading order, things with their number, text without.
    """
    fl, ft, fr, fb = frame
    ft = max(ft, top) if top is not None else ft
    address, private, seen = "", [], []
    for i, it in enumerate(raw):
        l, t, r, b = it.get("rect") or (0, 0, 0, 0)
        kind = it.get("type")
        name = clean(it.get("name"))
        if kind == T_EDIT and ADDRESS_BAR.match(name or ""):
            address = clean(it.get("value"), 300)
            continue
        if it.get("offscreen") or r - l < 3 or b - t < 3:
            continue
        cx, cy = (l + r) / 2, (t + b) / 2
        if not (fl <= cx <= fr and ft <= cy <= fb):
            continue                                              # outside the window, or in the browser's toolbar
        if kind == T_EDIT and (it.get("password") or PRIVATE_FIELD.search(name or "")):
            private.append(name or "a password field")
            continue
        role = ROLES.get(kind)
        if role:
            if not name and role != "Textbox":
                continue
            if it.get("enabled") is False:
                continue
            seen.append({"role": role, "name": name, "value": clean(it.get("value"), 60) if kind in (T_EDIT, T_COMBO) else "",
                         "rect": (int(l), int(t), int(r), int(b)), "raw": i, "focus": bool(it.get("focus"))})
        elif kind == T_TEXT and name:
            seen.append({"role": "", "name": name, "value": "", "rect": (int(l), int(t), int(r), int(b)), "raw": i,
                         "focus": False})
    seen.sort(key=lambda e: (e["rect"][1] // 14, e["rect"][0]))

    # Text that only repeats the thing it sits in (a link's own words) is dropped; so is a thing listed twice.
    things, lines, last_names = [], [], []
    for e in seen:
        key = e["name"].lower()
        if not e["role"]:
            if any(key and (key in n or n in key) for n in last_names[-6:]) or len(key) < 2:
                continue
            if len(lines) < max_lines:
                lines.append(f'  · {e["name"]}')
            last_names.append(key)
            continue
        dup = next((x for x in things[-8:] if x["role"] == e["role"] and x["name"] == e["name"]
                    and abs(x["rect"][0] - e["rect"][0]) < 6 and abs(x["rect"][1] - e["rect"][1]) < 6), None)
        if dup or len(things) >= max_things:
            continue
        e["id"] = len(things) + 1
        things.append(e)
        if len(lines) < max_lines:
            lines.append(f'{e["id"]} {e["role"]} "{e["name"]}"' + (f' = "{e["value"]}"' if e["value"] else "")
                         + (" (has the keyboard)" if e["focus"] else ""))
        last_names.append(key)
    return {"things": things, "lines": lines, "private": private, "address": address}


def fingerprint(look: dict) -> str:
    """Changes when the page changes: the title, the address and the names on it (not their numbers)."""
    import hashlib
    body = "|".join([str(look.get("title")), str(look.get("address"))] + [f'{t["role"]}:{t["name"]}:{t["value"]}'
                                                                       for t in look.get("things") or []])
    return hashlib.sha1(body.encode("utf-8", "replace")).hexdigest()[:16]


def describe(look: dict) -> str:
    """The text the model reads for one look."""
    out = [f'Program in front: {look.get("app") or "unknown"}', f'Window title: {clean(look.get("title"), 120)}']
    if look.get("browser"):
        out.append(f'Address: {look.get("address") or "(not readable)"}')
    if look.get("private"):
        out.append("Fields here that only the person may fill in (not offered to you): "
                   + "; ".join(sorted(set(look["private"]))[:6]))
    out.append("On the screen now, top to bottom (a number is a thing you can use; a line with · is text):")
    out += look.get("lines") or ["(nothing readable)"]
    return "\n".join(out)


class Sight:
    """Windows: looks at the window in front through UI Automation and acts in it with real input."""

    def __init__(self, api=None):
        if sys.platform != "win32":
            raise RuntimeError("see_win.Sight is the Windows part; this system has its own")
        import comtypes
        from pywinauto.uia_defines import IUIA          # pywinauto sets the process's COM mode (multithreaded)
        try:
            comtypes.CoInitializeEx(comtypes.COINIT_MULTITHREADED)
        except OSError:
            pass
        from . import desktop_cmd
        self.api = api or desktop_cmd.DeskApi()
        self.uia = IUIA().iuia
        self.cache = self.uia.CreateCacheRequest()
        for p in (P_RECT, P_TYPE, P_NAME, P_FOCUS, P_ENABLED, P_PASSWORD, P_OFFSCREEN, P_VALUE):
            self.cache.AddProperty(p)
        self.on_screen = self.uia.CreatePropertyCondition(P_OFFSCREEN, False)
        self.is_document = self.uia.CreatePropertyCondition(P_TYPE, T_DOCUMENT)
        self.last: dict | None = None

    # ---- eyes ----
    def front(self) -> dict | None:
        return self.api.front()

    def _raw(self, el) -> dict:
        def prop(pid, default=None):
            try:
                v = el.GetCachedPropertyValue(pid)
                return default if v is None else v
            except Exception:  # noqa: BLE001
                return default
        try:
            rc = el.CachedBoundingRectangle
            rect = (rc.left, rc.top, rc.right, rc.bottom)
        except Exception:  # noqa: BLE001
            rect = (0, 0, 0, 0)
        value = prop(P_VALUE, "")
        return {"type": int(prop(P_TYPE, 0) or 0), "name": str(prop(P_NAME, "") or ""),
                "value": value if isinstance(value, str) else "", "rect": rect, "offscreen": bool(prop(P_OFFSCREEN, False)),
                "enabled": bool(prop(P_ENABLED, True)), "password": bool(prop(P_PASSWORD, False)),
                "focus": bool(prop(P_FOCUS, False)), "el": el}

    def _all(self, root, scope: int = 4) -> list[dict]:
        arr = root.FindAllBuildCache(scope, self.on_screen, self.cache)
        return [self._raw(arr.GetElement(i)) for i in range(arr.Length)]

    def look(self, tries: int = 3) -> dict:
        """One look at the window in front. Never raises: a window that cannot be read gives an empty list."""
        t0 = time.perf_counter()
        w = self.front()
        if w is None:
            self.last = {"app": "Desktop", "title": "", "hwnd": 0, "browser": False, "address": "", "things": [],
                         "lines": [], "private": [], "raw": [], "ms": 0, "frame": (0, 0, 0, 0)}
            return self.last
        from .desktop_cmd import exe_base
        exe = exe_base(w.get("exe") or "") + ".exe"
        browser = exe in BROWSERS
        title = ""
        try:
            title = self.api.title_of(int(w["hwnd"]))
        except Exception:  # noqa: BLE001
            pass
        look: dict = {}
        for attempt in range(max(1, tries)):
            raw, top, frame = [], None, (0, 0, 0, 0)
            try:
                root = self.uia.ElementFromHandleBuildCache(int(w["hwnd"]), self.cache)
                rc = root.CachedBoundingRectangle
                frame = (rc.left, rc.top, rc.right, rc.bottom)
                if browser:
                    doc = self._page(root)
                    raw = self._toolbar(root)
                    if doc is not None:                           # the page itself; the browser's toolbar is left out
                        top = doc.CachedBoundingRectangle.top
                        raw = raw + self._all(doc, 4)
                    else:                                         # no page found: the whole window, toolbar and all
                        raw = self._all(root, 4)
                else:
                    raw = self._all(root, 4)
            except Exception as exc:  # noqa: BLE001 - a window mid-change: look again
                look = {"error": f"{type(exc).__name__}"}
                time.sleep(0.25)
                continue
            got = arrange(raw, frame, top=top)
            look = {"app": self.api.label(w) or exe_base(exe) or "a window", "exe": exe, "title": title,
                    "hwnd": int(w["hwnd"]), "browser": browser, "frame": frame, "raw": raw, **got}
            if got["things"] or not browser or attempt == tries - 1:
                break
            time.sleep(0.45)                                      # a browser turns its page list on at the first ask
        look.setdefault("things", []); look.setdefault("lines", []); look.setdefault("private", [])
        look.setdefault("address", ""); look.setdefault("raw", []); look.setdefault("app", "a window")
        look.setdefault("title", ""); look.setdefault("browser", browser); look.setdefault("hwnd", int(w["hwnd"]))
        look["ms"] = int((time.perf_counter() - t0) * 1000)
        self.last = look
        return look

    def _page(self, root):
        """The web page of a browser window: the largest document on the screen. A browser has other documents
        too (a side panel, a bubble of its own, frames inside the page); the page is the biggest of them."""
        try:
            arr = root.FindAllBuildCache(4, self.is_document, self.cache)
        except Exception:  # noqa: BLE001
            return None
        best, area = None, 0
        for i in range(arr.Length):
            el = arr.GetElement(i)
            try:
                if el.GetCachedPropertyValue(P_OFFSCREEN):
                    continue
                rc = el.CachedBoundingRectangle
                a = max(0, rc.right - rc.left) * max(0, rc.bottom - rc.top)
            except Exception:  # noqa: BLE001
                continue
            if a > area:
                best, area = el, a
        return best

    def _toolbar(self, root) -> list[dict]:
        """The browser's address bar only (its value is the address); the rest of the toolbar is not listed."""
        try:
            cond = self.uia.CreatePropertyCondition(P_TYPE, T_EDIT)
            arr = root.FindAllBuildCache(4, cond, self.cache)
            out = []
            for i in range(min(arr.Length, 12)):
                r = self._raw(arr.GetElement(i))
                if ADDRESS_BAR.match(clean(r["name"])):
                    out.append(r)
                    break
            return out
        except Exception:  # noqa: BLE001
            return []

    # ---- hands ----
    def _still(self, thing: dict) -> tuple | None:
        """The thing's place now, or None when it is gone or is something else (the page changed)."""
        look = self.last or {}
        try:
            el = look["raw"][thing["raw"]]["el"]
            name = clean(el.CurrentName)
            rc = el.CurrentBoundingRectangle
        except Exception:  # noqa: BLE001
            return None
        if name != thing["name"] or rc.right - rc.left < 3 or rc.bottom - rc.top < 3:
            return None
        return (rc.left, rc.top, rc.right, rc.bottom)

    def click_at(self, x: int, y: int) -> None:
        api = self.api
        api.u.SetCursorPos(int(x), int(y))
        time.sleep(0.06)
        down, up = api.INPUT(), api.INPUT()
        down.type = up.type = 0                                          # INPUT_MOUSE
        down.u.mi = api.MI(0, 0, 0, 0x0002, 0, 0)                        # MOUSEEVENTF_LEFTDOWN
        up.u.mi = api.MI(0, 0, 0, 0x0004, 0, 0)                          # MOUSEEVENTF_LEFTUP
        api._send([down])
        time.sleep(0.04)
        api._send([up])

    def click(self, thing: dict) -> str:
        """Click the thing where it is now. '' when done, or why not."""
        rect = self._still(thing)
        if rect is None:
            return "it is not there any more"
        l, t, r, b = rect
        fl, ft, fr, fb = (self.last or {}).get("frame") or (l, t, r, b)
        x = int(min(max((l + r) / 2, fl + 2), fr - 2))
        y = int(min(max((t + b) / 2, ft + 2), fb - 2))
        self.click_at(x, y)
        return ""

    def type_into(self, thing: dict, text: str, enter: bool = False, replace: bool = True) -> str:
        why = self.click(thing)
        if why:
            return why
        time.sleep(0.18)
        if self.api.password_field():
            return "the keyboard is in a password field: nothing is typed there"
        if replace:
            self.api.press("ctrl+a")
            time.sleep(0.05)
        self.api.type_text(text)
        if enter:
            time.sleep(0.12)
            self.api.press("enter")
        return ""

    def keys(self, chord: str) -> str:
        self.api.press(chord)
        return ""

    def scroll(self, direction: str, amount: int = 3) -> str:
        frame = (self.last or {}).get("frame")
        self.api.wheel((1 if direction == "up" else -1) * max(1, min(10, int(amount))),
                       frame if frame and frame[2] > frame[0] else None)
        return ""

    def back(self) -> str:
        self.api.press("alt+left")
        return ""

    def open(self, app: str) -> str:
        from . import desktop_cmd
        from .policy import Policy
        res = desktop_cmd.run_steps([{"do": "open", "app": app}], Policy.load(), api=self.api)
        return "" if res.get("ok") else str(res.get("why") or res.get("said") or "it did not open")

    def goto(self, url: str) -> str:
        """Go to an address in the browser: in a new tab the first time in a task (the page the person had open
        is left as it was), in that same tab afterwards. Opens the computer's own browser when none is in front."""
        from .desktop_cmd import exe_base
        w = self.front()
        if w is None or exe_base(w.get("exe") or "") + ".exe" not in BROWSERS:
            why = self.open("Browser")
            if why:
                return why
            time.sleep(0.9)
            self.own_tab = False
        if not getattr(self, "own_tab", False):
            self.api.press("ctrl+t")
            self.own_tab = True
            time.sleep(0.5)
        else:
            self.api.press("ctrl+l")
            time.sleep(0.25)
        address = url if "://" in url else "https://" + url
        self.api.type_text(address)
        time.sleep(0.12)
        self.api._send([self.api._key(0x2E, 0, 0x0001), self.api._key(0x2E, 0, 0x0001 | 0x0002)])   # Delete: drops what the
        time.sleep(0.05)                                                  # address bar filled in by itself after the text
        self.api.press("enter")
        return ""
