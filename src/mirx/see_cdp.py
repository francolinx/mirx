"""Eyes and hands for Mirx's own Chrome (src/mirx/cdp.py): the same numbered list, with no pointer and no screen.

The goal loop (src/mirx/go_task.py) works through a body: look, click, type_into, choose, keys, scroll, goto, back.
On Windows that body reads the window in front and uses the real mouse (src/mirx/see_win.py). This one reads the
same accessibility list from Chrome itself and sends the clicks and keys to the page, so it runs in the
background, on any system, while the person goes on using the computer. The benchmark uses it.

What the model is shown is arranged by the very same code (`see_win.arrange`), so a score made here says
something about the loop on the real desktop. What it does not test is the real mouse and the Windows list: the
desktop part of the benchmark does that.
"""

from __future__ import annotations

import re
import sys
import time

from . import see_win as W
from .cdp import CDPError, OwnChrome, Page

ROLE = {"button": W.T_BUTTON, "toggleButton": W.T_BUTTON, "popUpButton": W.T_BUTTON, "switch": W.T_BUTTON,
        "disclosureTriangle": W.T_BUTTON, "DisclosureTriangle": W.T_BUTTON, "link": W.T_LINK,
        "textbox": W.T_EDIT, "searchbox": W.T_EDIT, "textField": W.T_EDIT,
        "checkbox": W.T_CHECK, "menuitemcheckbox": W.T_CHECK, "radio": W.T_RADIO, "menuitemradio": W.T_RADIO,
        "combobox": W.T_COMBO, "ComboBoxSelect": W.T_COMBO, "listbox": 0, "option": W.T_LISTITEM,
        "MenuListOption": 0, "MenuListPopup": 0, "tab": W.T_TAB, "menuitem": W.T_MENUITEM,
        "listitem": W.T_LISTITEM, "treeitem": W.T_TREEITEM, "row": W.T_DATAITEM, "gridcell": W.T_DATAITEM,
        "cell": W.T_DATAITEM, "slider": W.T_SLIDER, "spinbutton": W.T_SPINNER, "StaticText": W.T_TEXT,
        "Date": W.T_EDIT, "DateTime": W.T_EDIT, "InputTime": W.T_EDIT, "ColorWell": W.T_BUTTON}
FROM_WITHIN = ("listitem", "row", "gridcell", "cell", "option", "treeitem")   # named by what is in them
VK = {"enter": (13, "Enter", "\r"), "tab": (9, "Tab", ""), "escape": (27, "Escape", ""), "backspace": (8, "Backspace", ""),
      "space": (32, " ", " "), "left": (37, "ArrowLeft", ""), "up": (38, "ArrowUp", ""), "right": (39, "ArrowRight", ""),
      "down": (40, "ArrowDown", ""), "home": (36, "Home", ""), "end": (35, "End", ""), "pageup": (33, "PageUp", ""),
      "pagedown": (34, "PageDown", ""), "delete": (46, "Delete", ""), "f2": (113, "F2", "")}
MOD = {"alt": 1, "ctrl": 2, "shift": 8}


class ChromeSight:
    """One tab of Mirx's own Chrome as a body for the goal loop."""

    app = "Google Chrome"

    def __init__(self, chrome: OwnChrome, page: Page | None = None, context: str | None = None,
                 size: tuple[int, int] | None = (1280, 720)):
        self.chrome, self.context, self.size, self.fit = chrome, context, size or (1280, 720), size is not None
        self.tabs: list[Page] = [page or chrome.new_page(context=context)]
        self.last: dict | None = None
        self.last_at = None
        self.api = None
        self._fit()

    # ---- the tab in front ----
    @property
    def page(self) -> Page:
        return self.tabs[-1]

    def _fit(self) -> None:
        if not self.fit:                                         # a real window keeps its own size
            return
        try:
            self.page.send("Emulation.setDeviceMetricsOverride",
                           {"width": self.size[0], "height": self.size[1], "deviceScaleFactor": 1, "mobile": False})
        except CDPError:
            pass

    def _follow(self) -> None:
        """A link that opened a new tab: work goes on there, as it does in a browser a person uses."""
        for target in self.page.opened[:]:
            self.page.opened.remove(target)
            try:
                self.tabs.append(Page(self.chrome, target, self.context))
                self._fit()
            except CDPError:
                pass

    def front(self) -> dict:
        return {"hwnd": 0, "exe": "chrome.exe", "title": ""}

    def begin(self) -> None:
        self.last_at = None

    def close(self) -> None:
        for p in reversed(self.tabs):
            p.close()

    # ---- eyes ----
    def _raw(self) -> tuple[list[dict], dict]:
        """Chrome's own accessibility tree, joined to where each thing is on the screen, in the page's order."""
        page = self.page
        slots = [page.call("DOMSnapshot.captureSnapshot",
                           {"computedStyles": ["overflow-x", "overflow-y", "position", "visibility"], "includeDOMRects": True}),
                 page.call("Page.getFrameTree"), page.call("Page.getLayoutMetrics")]
        snap, frames, metrics = (page.cdp.result(s, 20) for s in slots)
        strings, docs = snap["strings"], snap["documents"]
        dense = 1.0 if self.fit else float(page.js("window.devicePixelRatio", 5) or 1.0)     # a real window's snapshot counts the
        #                                                                                      screen's own points, not the page's
        vw = metrics["cssLayoutViewport"]["clientWidth"]
        vh = metrics["cssLayoutViewport"]["clientHeight"]
        place: dict[int, tuple] = {}                           # backend id -> (rect on the screen, seen part)
        kind_of: dict[int, str] = {}                           # backend id -> an input's type
        ids_of: dict[int, str] = {}                            # backend id -> the id of a box one types into
        hints: dict[int, str] = {}                             # backend id -> what the page calls a button (`W.hint_of`)
        choices: dict[int, list] = {}                          # backend id of a <select> -> its options
        panes: list[tuple] = []                                # parts of the page that scroll by themselves: (size, rect, at, view)

        def s(i):
            return strings[i] if isinstance(i, int) and 0 <= i < len(strings) else ""

        def walk(di: int, ox: float, oy: float, clip: tuple) -> None:
            doc = docs[di]
            nodes, lay = doc["nodes"], doc["layout"]
            backend, parent, names, attrs = nodes["backendNodeId"], nodes["parentIndex"], nodes["nodeName"], nodes["attributes"]
            sx, sy = doc.get("scrollOffsetX") or 0, doc.get("scrollOffsetY") or 0
            box, style = {}, {}
            for k, ni in enumerate(lay["nodeIndex"]):
                x, y, w, h = (v / dense for v in lay["bounds"][k])
                box[ni] = (x - sx + ox, y - sy + oy, x - sx + ox + w, y - sy + oy + h)
                style[ni] = [s(v) for v in lay["styles"][k]]
            seen: dict[int, tuple] = {}

            def cut(ni: int) -> tuple:
                """The part of the screen this node's own scrolling boxes leave visible."""
                chain = []
                while ni not in seen and ni is not None and ni >= 0:
                    chain.append(ni)
                    ni = parent[ni] if parent[ni] is not None else -1
                got = seen.get(ni, clip)
                for n in reversed(chain):
                    st = style.get(n)
                    if st and st[2] == "fixed":
                        got = clip
                    if st and n in box and (st[0] in ("auto", "scroll", "hidden", "clip") or st[1] in ("auto", "scroll", "hidden", "clip")) \
                            and s(names[n]) not in ("HTML", "BODY"):
                        b = box[n]
                        got = (max(got[0], b[0]), max(got[1], b[1]), min(got[2], b[2]), min(got[3], b[3]))
                    seen[n] = got
                return got

            rolled, shown = lay.get("scrollRects") or [], lay.get("clientRects") or []
            for k, ni in enumerate(lay["nodeIndex"]):
                if k < len(rolled) and k < len(shown) and len(rolled[k]) == 4 and len(shown[k]) == 4 and style[ni][1] in ("auto", "scroll") \
                        and s(names[ni]) not in ("HTML", "BODY") and rolled[k][3] > shown[k][3] * 1.02 + 2 and shown[k][3] > 60:
                    c, b = cut(ni), box[ni]
                    r = (max(c[0], b[0]), max(c[1], b[1]), min(c[2], b[2]), min(c[3], b[3]))
                    if r[2] > r[0] and r[3] > r[1]:
                        full, high = float(rolled[k][3]), float(shown[k][3])
                        panes.append(((r[2] - r[0]) * (r[3] - r[1]), r, 100.0 * rolled[k][1] / max(1.0, full - high), 100.0 * high / full))
            for ni, b in box.items():
                st = style.get(ni) or ["", "", "", ""]
                place[backend[ni]] = (b, cut(parent[ni]) if parent[ni] is not None and parent[ni] >= 0 and st[2] != "fixed" else clip,
                                      st[3] == "hidden")
            def pairs_of(ni: int) -> dict:
                a = attrs[ni]
                return {s(a[j]).lower(): s(a[j + 1]) for j in range(0, len(a), 2)}

            for ni, nm in enumerate(names):
                name = s(nm)
                if name in ("BUTTON", "A", "SUMMARY"):
                    has, kid = pairs_of(ni), next((j for j in range(ni + 1, min(ni + 4, len(names))) if parent[j] == ni and s(names[j]) in ("I", "svg", "SPAN", "IMG")), None)
                    hints[backend[ni]] = W.hint_of(has.get("title", ""), has.get("id", ""), has.get("class", ""), pairs_of(kid).get("class", "") if kid is not None else "")
                if name in ("INPUT", "TEXTAREA"):
                    pairs = pairs_of(ni)
                    ids_of[backend[ni]] = pairs.get("id", "")
                    if name == "INPUT":
                        kind_of[backend[ni]] = pairs.get("type", "text").lower()
                elif name == "OPTION":
                    p = parent[ni]
                    while p is not None and p >= 0 and s(names[p]) not in ("SELECT", "BODY"):
                        p = parent[p]
                    if p is not None and p >= 0 and s(names[p]) == "SELECT":
                        kid = next((j for j in range(ni + 1, min(ni + 3, len(names))) if parent[j] == ni), None)
                        text = " ".join(s(nodes["nodeValue"][kid]).split()) if kid is not None else ""
                        if text:
                            choices.setdefault(backend[p], []).append(text)
            inner = nodes.get("contentDocumentIndex") or {}
            for ni, child in zip(inner.get("index") or [], inner.get("value") or []):
                if ni in box and 0 <= child < len(docs) and child != di:
                    b, c = box[ni], cut(ni)
                    walk(child, b[0], b[1], (max(c[0], b[0]), max(c[1], b[1]), min(c[2], b[2]), min(c[3], b[3])))

        walk(0, 0.0, 0.0, (0, 0, vw, vh))

        def frame_ids(tree):
            yield tree["frame"]["id"]
            for c in tree.get("childFrames") or []:
                yield from frame_ids(c)

        ids = list(frame_ids(frames["frameTree"]))
        trees = []
        for slot in [page.call("Accessibility.getFullAXTree", {"frameId": f}) for f in ids[:12]]:
            try:
                trees.append(page.cdp.result(slot, 20)["nodes"])
            except CDPError:                                     # a frame that left meanwhile, or another site's
                trees.append([])
        raw: list[dict] = []
        for nodes in trees:
            by = {n["nodeId"]: n for n in nodes}
            roots = [n for n in nodes if n.get("parentId") not in by]

            def text_in(n, deep=0) -> str:
                if deep > 12:
                    return ""
                role = (n.get("role") or {}).get("value")
                if role == "StaticText":
                    return str((n.get("name") or {}).get("value") or "")
                name = str((n.get("name") or {}).get("value") or "")
                if role in ("button", "link", "image", "img") and name and not n.get("ignored"):
                    return name
                return " ".join(t for t in (text_in(by[c], deep + 1) for c in n.get("childIds") or [] if c in by) if t)

            stack = [(r, False, False) for r in reversed(roots)]
            while stack:
                n, boxed, head = stack.pop()
                role = (n.get("role") or {}).get("value") or ""
                if role in ("InlineTextBox", "MenuListPopup"):
                    continue
                dialog = role in ("dialog", "alertdialog") and not n.get("ignored")
                stack.extend((by[c], boxed or dialog, head or role == "heading") for c in reversed(n.get("childIds") or []) if c in by)
                if n.get("ignored"):
                    continue
                kind = ROLE.get(role)
                bid = n.get("backendDOMNodeId")
                if dialog and bid in place and not place[bid][2]:
                    raw.append({"type": 0, "name": str((n.get("name") or {}).get("value") or ""), "value": "", "dialog": True,
                                "rect": tuple(int(round(v)) for v in place[bid][0]), "offscreen": False, "enabled": True, "password": False,
                                "focus": False, "checked": None, "bid": bid, "clip": place[bid][1], "native": "", "in_dialog": True})
                if not kind:
                    continue
                got = place.get(bid)
                if got is None or got[2]:
                    continue
                b, c, _hidden = got
                name = str((n.get("name") or {}).get("value") or "")
                if not name and role in FROM_WITHIN:
                    name = " ".join(text_in(n).split())
                if not name and kind in (W.T_EDIT, W.T_COMBO):
                    name = W.words_of_id(ids_of.get(bid, ""))
                props = {p["name"]: (p.get("value") or {}).get("value") for p in n.get("properties") or []}
                checked = None
                if role in ("checkbox", "radio", "switch", "menuitemcheckbox", "menuitemradio") or "checked" in props:
                    checked = props.get("checked") in ("true", True)
                elif "pressed" in props:
                    checked = props.get("pressed") in ("true", True)
                elif props.get("selected") is True and role in ("tab", "option", "listitem", "row", "gridcell", "treeitem"):
                    checked = True
                x, y = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
                shown = c[0] - 1 <= x <= c[2] + 1 and c[1] - 1 <= y <= c[3] + 1
                if kind == W.T_TEXT and not shown and 0 < c[2] - c[0] <= 2 and 0 < c[3] - c[1] <= 2:
                    shown = 0 <= c[0] <= vw and 0 <= c[1] <= vh       # words for a screen reader, in a box of one point at their place
                item = {"type": kind, "name": name, "value": str((n.get("value") or {}).get("value") or ""),
                        "rect": tuple(int(round(v)) for v in b), "offscreen": not shown,
                        "enabled": not props.get("disabled"), "password": kind_of.get(bid) == "password",
                        "focus": bool(props.get("focused")) and role != "RootWebArea", "checked": checked, "bid": bid,
                        "clip": c, "native": kind_of.get(bid, ""), "in_dialog": boxed, "head": head}
                if bid in choices:
                    item["options"] = choices[bid]
                if hints.get(bid) and sum(ch.isalnum() for ch in name) <= 2:
                    item["hint"] = hints[bid]
                raw.append(item)
        size = metrics.get("cssContentSize") or {}
        top = (metrics.get("cssVisualViewport") or metrics["cssLayoutViewport"]).get("pageY") or 0
        full = float(size.get("height") or vh)
        info = {"vw": vw, "vh": vh, "scroll": {"at": 100.0 * top / max(1.0, full - vh), "view": 100.0 * vh / full}
                if full > vh * 1.02 else None}
        most = max(panes, default=None)
        if info["scroll"] is None and most and most[0] >= 0.2 * vw * vh:      # the page stands still and a part of it scrolls
            info["pane"], info["scroll"] = most[1], {"at": min(100.0, most[2]), "view": most[3]}
        return raw, info

    def look(self, tries: int = 4) -> dict:
        t0 = time.perf_counter()
        base = {"app": self.app, "exe": "chrome.exe", "hwnd": 0, "browser": True, "scale": 1.0, "things": [], "lines": [],
                "private": [], "raw": [], "address": "", "title": "", "page": False, "loading": True, "scroll": None,
                "frame": (0, 0, *self.size), "view": (0, 0, *self.size)}
        self._follow()
        if self.page.dialog:                                     # an alert or a question box of the page's own
            d = self.page.dialog
            buttons = ["OK"] if d["kind"] == "alert" else ["OK", "Cancel"]
            things = [{"id": i + 1, "role": "Button", "name": b, "value": "", "rect": (0, 0, 9, 9), "raw": -1, "focus": i == 0,
                       "state": "", "dialog": b} for i, b in enumerate(buttons)]
            self.last = {**base, "title": "A message from the page", "page": True, "loading": False, "things": things,
                         "lines": [f'  · {W.clean(d["text"], 300)}'] + [f'{t["id"]} Button "{t["name"]}"' for t in things],
                         "dialog": True, "address": (self.last or {}).get("address", "")}
            self.last["ms"] = int((time.perf_counter() - t0) * 1000)
            return self.last
        look = base
        for attempt in range(max(1, tries)):
            try:
                raw, info = self._raw()
                where = self.page.js("({u: location.href, t: document.title, r: document.readyState})", 5) or {}
            except CDPError as exc:                              # the page is changing under the read: look again
                if self.page.dialog:
                    return self.look(tries)
                look = {**base, "error": str(exc)[:120]}
                if self.chrome.cdp.closed:
                    break
                time.sleep(0.15)
                continue
            frame = (0, 0, int(info["vw"]), int(info["vh"]))
            got = W.arrange(raw, frame)
            got["address"] = re.sub(r"^https?://", "", str(where.get("u") or ""))
            look = {**base, **got, "raw": raw, "title": str(where.get("t") or ""), "page": True, "frame": frame, "view": frame,
                    "loading": where.get("r") == "loading" and not got["lines"], "scroll": info["scroll"],
                    **({"pane": info["pane"]} if info.get("pane") else {})}
            if got["things"] or got["lines"] or attempt >= 1:
                break
            time.sleep(0.15)
        look["ms"] = int((time.perf_counter() - t0) * 1000)
        self.last = look
        return look

    def below(self, look: dict, screens: float = 1.5, max_things: int = 120, max_lines: int = 200) -> dict:
        """What is just under the screen, and just above it on a page that has been scrolled, from the same read (nothing
        more is asked of the page)."""
        if look.get("deep") or look.get("dialog") or not look.get("page"):
            return look
        look["deep"] = True
        vl, vt, vr, vb = look.get("pane") or look["view"]
        reach, back = (vb - vt) * float(screens), (vb - vt) * min(1.2, float(screens))
        raw = look["raw"]
        if look.get("pane"):                                     # only what lies in the part that scrolls
            raw = [r if all(abs(r["clip"][k] - look["pane"][k]) < 3 for k in range(4)) else {**r, "rect": (0, 0, 0, 0)} for r in raw]
        for mark, frame, most, wanted in (
                (W.BELOW, (vl, vb, vr, vb + reach + 4000), (max_things, max_lines),
                 lambda r, mid: mid > vb and r["rect"][1] < vb + reach and r["clip"][3] >= vb - 1),
                (W.ABOVE, (vl, vt - back - 4000, vr, vt), (45, 60),
                 lambda r, mid: mid < vt and r["rect"][1] > vt - back and r["clip"][1] <= vt + 1)):
            part = [{**r, "offscreen": False, "at": i} for i, r in enumerate(raw) if wanted(r, (r["rect"][1] + r["rect"][3]) / 2)]
            part = W.near_above(part, vt, back) if mark == W.ABOVE else part
            if not part:
                continue
            got = W.arrange(part, frame, max_things=most[0], max_lines=most[1], first_id=len(look["things"]) + 1)
            for t in got["things"]:
                t["raw"] = part[t["raw"]]["at"]
                t["below"] = True
            if got["things"]:
                look["things"] = look["things"] + got["things"]
                look["lines"] = look["lines"] + [mark] + got["lines"]
                look["private"] = look["private"] + got["private"]
        look["below_ms"] = 0
        return look

    def read_page(self, limit: int = 60000) -> str:
        """All the text of the page, top to bottom, whatever the screen shows of it."""
        if W.drawn(self.last or {}):
            text = self._copied()
            if text.strip():
                return text[:int(limit)]
        try:
            return str(self.page.js("document.body ? document.body.innerText : ''", 10) or "")[:limit]
        except CDPError:
            return ""

    def _copied(self) -> str:
        """The whole of a sheet that is drawn: choose all of it, and ask the page for what it would put on the clipboard.
        The clipboard itself, which is the person's, is not touched."""
        from .clip_win import sheet_text
        try:
            for chord in ("ctrl+home", "ctrl+a", "ctrl+a"):
                self.keys(chord)
                time.sleep(0.05)
            got = self.page.js("(() => { const d = new DataTransfer(); (document.activeElement || document.body).dispatchEvent("
                               "new ClipboardEvent('copy', { clipboardData: d, bubbles: true, cancelable: true })); return d.getData('text/plain'); })()", 10)
            self.keys("ctrl+home")
            return sheet_text(str(got or ""))
        except CDPError:
            return ""

    # ---- hands ----
    def _spot(self, thing: dict) -> tuple[int, int] | str:
        """The middle of the thing where it is now, scrolled to when it is not on the screen; or why not."""
        try:
            bid = self.last["raw"][thing["raw"]]["bid"]
        except Exception:  # noqa: BLE001
            return "it is not there any more"
        page = self.page
        try:
            page.send("DOM.scrollIntoViewIfNeeded", {"backendNodeId": bid}, 5)
            quads = page.send("DOM.getContentQuads", {"backendNodeId": bid}, 5).get("quads") or []
        except CDPError:
            return "it is not there any more"
        vw, vh = self.last["view"][2], self.last["view"][3]
        for q in quads:
            xs, ys = q[0::2], q[1::2]
            l, r, t, b = max(0, min(xs)), min(vw, max(xs)), max(0, min(ys)), min(vh, max(ys))
            if r - l >= 2 and b - t >= 2:
                return int((l + r) / 2), int((t + b) / 2)
        return "it did not come onto the screen (scroll to it and look again)"

    def click(self, thing: dict, count: int = 1, button: str = "left", hold: str = "") -> str:
        if thing.get("dialog"):
            self.page.send("Page.handleJavaScriptDialog", {"accept": thing["dialog"] == "OK"})
            time.sleep(0.05)
            return ""
        at = self._spot(thing)
        if isinstance(at, str):
            return at
        x, y = at
        mouse = {"x": x, "y": y, "button": button, "clickCount": 1, **({"modifiers": MOD[hold]} if hold else {})}
        self.page.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y})
        for n in range(1, count + 1):
            for kind in ("mousePressed", "mouseReleased"):
                slot = self.page.call("Input.dispatchMouseEvent", {**mouse, "type": kind, "clickCount": n})
                self._done(slot)
        self.last_at = (x, y)
        return ""

    def _done(self, slot: dict, seconds: float = 4.0) -> None:
        """Wait for an input to be taken; one that put up a dialog is only answered when the dialog is."""
        t_end = time.time() + seconds
        while time.time() < t_end and not slot["event"].wait(0.02):
            if self.page.dialog:
                return
        if slot["event"].is_set() and slot["msg"] and "error" in slot["msg"]:
            raise CDPError(slot["msg"]["error"].get("message") or "input refused")

    def type_into(self, thing: dict, text: str, enter: bool = False, replace: bool = True) -> str:
        if thing.get("raw", -1) >= 0 and (self.last["raw"][thing["raw"]] or {}).get("options"):
            return self.choose(thing, text)                      # words for a drop-down list pick from it
        why = self.click(thing)
        if why:
            return why
        native = str((self.last["raw"][thing["raw"]] or {}).get("native") or "") if thing.get("raw", -1) >= 0 else ""
        if native in ("date", "time", "datetime-local", "month", "week"):
            return self._set_value(thing, native, text)
        self.keys("ctrl+a" if replace else "ctrl+end")
        for part in re.split(r"(\n)", text):
            if part == "\n":
                self.keys("shift+enter")
            elif part:
                self.page.send("Input.insertText", {"text": part})
        if enter:
            time.sleep(0.05)
            self.keys("enter")
        return ""

    def type_here(self, text: str, enter: bool = False) -> str:
        """Type where the keyboard is: a tab moves right and a new line moves down, as they do in a table."""
        for part in re.split(r"([\t\n])", text):
            if part in ("\t", "\n"):
                self.keys("tab" if part == "\t" else "enter")
                time.sleep(0.02)
            elif part:
                self.page.send("Input.insertText", {"text": part})
        if enter:
            time.sleep(0.05)
            self.keys("enter")
        return ""

    def _set_value(self, thing: dict, kind: str, text: str) -> str:
        """A native date or time box takes one fixed form; the words are turned into it."""
        value = W.date_value(kind, text)
        if not value:
            return f"that is not a {kind} this box can take (write it like {'2026-12-31' if kind == 'date' else '14:30'})"
        return self._in_page(thing, "function(v){const s=Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set;"
                             "s.call(this,v);this.dispatchEvent(new Event('input',{bubbles:true}));"
                             "this.dispatchEvent(new Event('change',{bubbles:true}));return this.value===v?'':'the box did not take it';}", value)

    def _in_page(self, thing: dict, function: str, *args) -> str:
        try:
            bid = self.last["raw"][thing["raw"]]["bid"]
            obj = self.page.send("DOM.resolveNode", {"backendNodeId": bid}, 5)["object"]["objectId"]
            r = self.page.send("Runtime.callFunctionOn", {"functionDeclaration": function, "objectId": obj, "returnByValue": True,
                                                          "arguments": [{"value": a} for a in args]}, 5)
        except CDPError as exc:
            return f"it is not there any more ({exc})"[:120]
        if r.get("exceptionDetails"):
            return "the page refused it"
        return str((r.get("result") or {}).get("value") or "")

    def choose(self, thing: dict, option: str) -> str:
        """Pick one entry of a drop-down list by its words."""
        have = (self.last["raw"][thing["raw"]] or {}).get("options") or []
        hit = W.pick_option(option, have)
        if not hit:
            return f"no such choice; the list has: {', '.join(have[:12])}" if have else "it is not a list with choices: click it to open it"
        return self._in_page(thing, "function(t){const n=s=>s.replace(/\\s+/g,' ').trim();"
                             "const o=[...this.options].find(o=>n(o.textContent)===t);if(!o)return 'no such choice';"
                             "this.focus();this.value=o.value;this.dispatchEvent(new Event('input',{bubbles:true}));"
                             "this.dispatchEvent(new Event('change',{bubbles:true}));return '';}", hit)

    def keys(self, chord: str) -> str:
        parts = chord.split("+")
        if chord in ("alt+left", "alt+right"):
            return self._history(-1 if chord.endswith("left") else 1)
        if chord == "f5":
            self.page.send("Page.reload")
            return ""
        if chord == "ctrl+t":
            self.tabs.append(self.chrome.new_page(context=self.context))
            self._fit()
            return ""
        if chord == "ctrl+w":
            if len(self.tabs) > 1:
                self.tabs.pop().close()
                self._to_front()
            return ""
        if chord == "ctrl+tab":
            self.tabs.insert(0, self.tabs.pop())
            self._to_front()
            return ""
        if chord == "ctrl+l":
            return "use goto with the address"
        mods = sum(MOD.get(p, 0) for p in parts[:-1])
        key = parts[-1]
        code, name, text = VK.get(key) or (ord(key.upper()), key, key) if len(key) == 1 or key in VK else (0, key, "")
        if mods & 2 or mods & 1:
            text = ""
        ev = {"modifiers": mods, "windowsVirtualKeyCode": code, "nativeVirtualKeyCode": code, "key": name if not mods & 8 or len(name) > 1 else name.upper(),
              "code": ("Key" + key.upper()) if len(key) == 1 and key.isalpha() else name if len(name) > 1 else "Space" if key == "space" else ""}
        if sys.platform == "darwin" and chord == "ctrl+a":
            ev["commands"] = ["selectAll"]
        self._done(self.page.call("Input.dispatchKeyEvent", {**ev, "type": "keyDown" if text else "rawKeyDown", **({"text": text} if text else {})}))
        self._done(self.page.call("Input.dispatchKeyEvent", {**ev, "type": "keyUp"}))
        return ""

    def _to_front(self) -> None:
        """The tab the hands work in is the one the window shows: other eyes may be reading the window."""
        try:
            self.page.send("Page.bringToFront")
        except CDPError:
            pass

    def scroll(self, direction: str, amount: float = 1.0) -> str:
        w, h = self.size
        pane = (self.last or {}).get("pane")
        dy = (1 if direction == "down" else -1) * max(0.25, float(amount)) * (pane[3] - pane[1] if pane else h) * 0.85
        x, y = ((pane[0] + pane[2]) // 2, (pane[1] + pane[3]) // 2) if pane else self.last_at or (w // 2, h // 2)
        self._done(self.page.call("Input.dispatchMouseEvent", {"type": "mouseWheel", "x": x, "y": y, "deltaX": 0, "deltaY": dy}))
        time.sleep(0.1)
        return ""

    def _history(self, by: int) -> str:
        h = self.page.send("Page.getNavigationHistory")
        at = h["currentIndex"] + by
        if not 0 <= at < len(h["entries"]):
            return "there is no page before this one" if by < 0 else "there is no page after this one"
        self.page.send("Page.navigateToHistoryEntry", {"entryId": h["entries"][at]["id"]})
        return ""

    def back(self) -> str:
        return self._history(-1)

    def goto(self, url: str) -> str:
        address = W.full_address(url)
        try:
            r = self.page.send("Page.navigate", {"url": address}, 20)
        except CDPError as exc:
            return str(exc)[:120]
        return f"the page did not open ({r['errorText']})" if r.get("errorText") else ""

    def open(self, app: str) -> str:
        if re.search(r"(?i)\b(browser|chrome)\b", app):
            return ""
        return "only web pages can be opened here: use goto with an address"
