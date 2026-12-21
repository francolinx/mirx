"""The Mac and Linux eyes: the parts that are plain functions, and a whole look and click through stand-ins for
the systems' own calls. (Neither part has run on its own system yet; these tests hold the logic still.)"""
import types

from mirx import see_linux as L
from mirx import see_mac as M
from mirx import see_win as W

WIN = (0, 0, 1000, 800)


def node(role, frame, **kw):
    return {"role": role, "subrole": kw.pop("subrole", ""), "title": kw.pop("title", ""), "desc": kw.pop("desc", ""),
            "value": kw.pop("value", ""), "enabled": kw.pop("enabled", True), "focused": kw.pop("focused", False),
            "frame": frame, "id": kw.pop("id", ""), **kw}


def tree():
    """A Safari-like window: a toolbar, then a page with a search box, two results and something below the screen."""
    t = {"win": (node("AXWindow", (0, 0, 1000, 800)), ["bar", "web"]),
         "bar": (node("AXToolbar", (0, 0, 1000, 60)), ["addr", "backbtn"]),
         "addr": (node("AXTextField", (200, 15, 600, 30), value="shop.example/s?k=towels", id="WEB_BROWSER_ADDRESS_AND_SEARCH_FIELD"), []),
         "backbtn": (node("AXButton", (10, 15, 30, 30), desc="Back"), []),
         "web": (node("AXWebArea", (0, 60, 1000, 740)), ["search", "r1", "r2", "far"]),
         "search": (node("AXTextField", (200, 80, 400, 30), desc="Search Shop", value="towels"), []),
         "r1": (node("AXGroup", (100, 150, 800, 200)), ["r1link", "r1price", "r1add"]),
         "r1link": (node("AXLink", (120, 160, 500, 30), inner="Paper towels, 12 rolls"), []),
         "r1price": (node("AXStaticText", (120, 200, 80, 20), value="$19.99"), []),
         "r1add": (node("AXButton", (120, 300, 120, 30), title="Add to cart"), []),
         "r2": (node("AXGroup", (100, 400, 800, 200)), ["pw"]),
         "pw": (node("AXTextField", (120, 420, 200, 30), subrole="AXSecureTextField", desc="Password"), []),
         "far": (node("AXGroup", (100, 2000, 800, 400)), ["farlink"]),          # below the screen: never read
         "farlink": (node("AXLink", (120, 2010, 300, 30), title="Footer link"), [])}
    read_log = []

    def read(key):
        read_log.append(key)
        n, kids = t[key]
        return {**n, "el": key}, kids
    return read, read_log


def test_the_window_is_read_in_its_own_order_and_what_is_off_the_screen_is_never_asked_for():
    read, log = tree()
    raw, info = M.walk("win", read, WIN)
    assert "farlink" not in log and "far" in log                  # the far group was seen to be off the screen, not opened
    assert info["page"] is True and info["top"] == 60 and info["cut"] is False
    got = W.arrange(raw, WIN, top=info["top"])
    assert got["address"] == "shop.example/s?k=towels"
    assert got["lines"] == ['1 Textbox "Search Shop" = "towels"', '2 Link "Paper towels, 12 rolls"', "  · $19.99",
                            '3 Button "Add to cart"']
    assert got["private"] == ["Password"]                          # a secure field is the person's own
    raw, info = M.walk("win", read, WIN, limit=3)
    assert info["cut"] is True and info["nodes"] == 3


def test_the_macs_kinds_names_and_keys():
    assert M.to_raw(node("AXRadioButton", (0, 0, 50, 20), subrole="AXTabButton", title="Inbox"))["type"] == W.T_TAB
    assert M.to_raw(node("AXGroup", (0, 0, 50, 20))) is None
    assert M.to_raw(node("AXTextField", (0, 0, 50, 20), desc="Address and search bar", value="x.example"))["name"] == "Address and search bar"
    assert M.to_raw(node("AXStaticText", (0, 0, 50, 20), value="$4.03"))["name"] == "$4.03"
    assert M.to_raw(node("AXButton", (0, 0, 50, 20), title="Buy", enabled=False))["enabled"] is False
    assert M.mac_chord("ctrl+l") == "cmd+l" and M.mac_chord("alt+left") == "cmd+[" and M.mac_chord("f5") == "cmd+r"
    assert M.mac_chord("enter") == "enter" and M.mac_chord("ctrl+tab") == "ctrl+tab" and M.mac_chord("backspace") == "delete"


class FakeBackend:
    """Stands in for agents/mac_ax.PyObjCBackend: the calls see_mac makes, recorded."""
    def __init__(self, read):
        self.sent, self.pid, self._read, self.human = [], 77, read, False
        self.AppKit = types.SimpleNamespace(NSRunningApplication=types.SimpleNamespace(
            runningApplicationWithProcessIdentifier_=lambda pid: types.SimpleNamespace(localizedName=lambda: "Safari")))
        self.takeover = types.SimpleNamespace(clear=lambda: None)
    def trusted(self): return True
    def front_pid(self): return self.pid
    def bundle_id(self, pid): return "com.apple.Safari"
    def app_element(self, pid): return "app"
    def set_attr(self, el, name, value): self.sent.append(("set", name)); return True
    def attr(self, el, name):
        if el == "app":
            return {"AXFocusedWindow": "win", "AXFocusedUIElement": "search"}.get(name)
        if el == "win" and name == "AXTitle":
            return "Shop: towels"
        if name == "AXSubrole":
            return self._read(el)[0].get("subrole")
        return None
    def windows(self, pid): return ["win"]
    def frame(self, el): return (0.0, 0.0, 1000.0, 800.0)
    def human_detected(self): return self.human
    def hardware_click(self, pid, x, y, frame=None, owned=True): self.sent.append(("click", pid, round(x), round(y)))
    def hardware_key(self, pid, keycode, flags=0, owned=True): self.sent.append(("key", keycode, flags))
    def hardware_scroll(self, pid, x, y, dy, frame=None, owned=True, steps=6, step_dy=40): self.sent.append(("scroll", dy, steps))


def test_a_look_and_a_click_on_the_mac_through_a_stand_in_for_the_system():
    read, _ = tree()
    b = FakeBackend(read)
    s = M.Sight(b)
    s._read = read                                                 # the stand-in tree instead of the Accessibility API
    look = s.look()
    assert look["app"] == "Safari" and look["browser"] and look["address"] == "shop.example/s?k=towels" and not look["loading"]
    assert look["title"] == "Shop: towels" and [t["name"] for t in look["things"]] == ["Search Shop", "Paper towels, 12 rolls", "Add to cart"]
    assert ("set", "AXManualAccessibility") not in b.sent          # Safari needs no asking
    assert s.click(look["things"][2]) == "" and b.sent[-1] == ("click", 77, 180, 315)
    assert s.keys("ctrl+l") == "" and b.sent[-1] == ("key", 37, 0x100000)          # Command-L
    assert s.scroll("down", 1) == "" and b.sent[-1][0] == "scroll" and b.sent[-1][1] < 0
    b.pid = 99                                                     # another app came to the front: nothing is sent
    n = len(b.sent)
    assert "another app" in s.click(look["things"][2]) and "another app" in s.keys("enter") and len(b.sent) == n
    b.human = True
    assert s.touched() is True


def test_linux_kinds_and_keys():
    item = L.to_raw({"role": "push button", "name": "Add to cart", "frame": (10, 20, 100, 30), "enabled": True})
    assert item["type"] == W.T_BUTTON and item["rect"] == (10, 20, 110, 50)
    assert L.to_raw({"role": "password text", "name": "Password", "frame": (0, 0, 9, 9)})["password"] is True
    assert L.to_raw({"role": "text", "name": "", "value": "hello", "editable": True, "frame": (0, 0, 9, 9)})["type"] == W.T_EDIT
    assert L.to_raw({"role": "text", "name": "", "value": "hello", "editable": False, "frame": (0, 0, 9, 9)})["name"] == "hello"
    assert L.to_raw({"role": "section", "name": "x", "frame": (0, 0, 9, 9)}) is None
    assert L.key_codes("ctrl+l") == ([37], 46) and L.key_codes("enter") == ([], 36) and L.key_codes("ctrl+shift+q") is None
    raw, info = M.walk("w", lambda k: {"w": ({"role": "frame", "frame": (0, 0, 1000, 800)}, ["d"]),
                                       "d": ({"role": "document web", "frame": (0, 100, 1000, 700)}, ["a", "h"]),
                                       "a": ({"role": "link", "name": "Cart", "frame": (10, 120, 50, 20)}, []),
                                       "h": ({"role": "link", "name": "Hidden", "frame": (10, 150, 50, 20), "hidden": True}, [])}[k],
                       WIN, convert=L.to_raw, is_page=lambda n: n.get("role") == "document web")
    assert [r["name"] for r in raw] == ["Cart"] and info["top"] == 100 and info["page"] is True


def test_what_is_chosen_comes_from_the_value_on_the_mac():
    from mirx import see_mac as M
    on = M.to_raw({"role": "AXRadioButton", "title": "1 Example Street", "value": 1, "frame": (0, 0, 200, 20)})
    off = M.to_raw({"role": "AXRadioButton", "title": "9 Sample Road", "value": 0, "frame": (0, 30, 200, 20)})
    box = M.to_raw({"role": "AXCheckBox", "title": "Gift receipt", "value": 0, "frame": (0, 60, 200, 20)})
    link = M.to_raw({"role": "AXLink", "title": "Help", "frame": (0, 90, 50, 20)})
    assert (on["checked"], off["checked"], box["checked"], link["checked"]) == (True, False, False, None)


def test_a_number_from_the_accessibility_api_is_read_as_the_value():
    """On the Mac the value of a radio button is an NSNumber (1 / 0), not text; the chosen address must say so."""
    class One:
        """The radio element: AXUIElementCopyMultipleAttributeValues hands back a number for AXValue."""
        def __init__(self, value):
            self.value = value

    class FakeAS:
        kAXValueCGPointType = 1
        kAXValueCGSizeType = 2
        @staticmethod
        def AXUIElementCopyMultipleAttributeValues(el, names, flag, out):
            vals = [names.index(n) for n in names]
            row = ["AXRadioButton", "", "1 Example Street", "", el.value, True, False, (0, 0), (200, 20), ""]
            return 0, [row[i] for i in vals]
        @staticmethod
        def AXValueGetValue(v, kind, out):
            if kind == 1:
                return True, types.SimpleNamespace(x=v[0], y=v[1])
            return True, types.SimpleNamespace(width=v[0], height=v[1])

    class B:
        AS = FakeAS
        def attr(self, el, name):
            return [] if name in ("AXChildren", "AXVisibleChildren") else None

    s = M.Sight(B())
    s.b = B()
    on = M.to_raw(s._read(One(1))[0])
    off = M.to_raw(s._read(One(0))[0])
    box = M.to_raw(s._read(One(True))[0])
    assert (on["checked"], off["checked"], box["checked"]) == (True, False, True)
    assert W.state_of("RadioButton", on["checked"]) == "selected" and W.state_of("RadioButton", off["checked"]) == "not selected"


class BelowBackend:
    """Chrome on the Mac as measured 21 Dec 2026: the toolbar above the page, and everything under the view
    clamped to one pixel at the bottom edge of the view until AXScrollToVisible is performed on it."""
    def __init__(self):
        self.scrolled = []
        self.AS = types.SimpleNamespace(
            AXUIElementPerformAction=lambda el, action: self._scroll(el, action),
            AXValueGetValue=lambda v, kind, out: (True, types.SimpleNamespace(x=v[0], y=v[1]) if kind == 1
                                                  else types.SimpleNamespace(width=v[0], height=v[1])))
        self.tree = {
            "win": ({"role": "AXWindow", "frame": (0, 0, 1200, 927)}, ["bar", "web"]),
            "bar": ({"role": "AXToolbar", "frame": (0, 40, 1200, 46)}, ["reload"]),
            "reload": ({"role": "AXButton", "title": "Reload", "frame": (5, 45, 30, 30)}, []),
            "web": ({"role": "AXWebArea", "frame": (0, 86, 1200, 841)}, ["main"]),
            "main": ({"role": "AXGroup", "frame": (100, 200, 1000, 727)}, ["h1", "pay", "terms", "more"]),
            "h1": ({"role": "AXHeading", "title": "Review your order", "frame": (120, 220, 300, 36)}, []),
            "pay": ({"role": "AXButton", "title": "Place your order", "frame": (120, 926, 136, 1)}, []),
            "terms": ({"role": "AXStaticText", "value": "By placing your order you agree", "frame": (120, 926, 300, 1)}, []),
            "more": ({"role": "AXLink", "title": "Battery tester", "frame": (120, 926, 90, 1)}, []),
        }
        self.positions = {"pay": (120, 926, 136, 1), "terms": (120, 926, 300, 1), "more": (120, 926, 90, 1)}

    def _scroll(self, el, action):
        if action != "AXScrollToVisible" or el not in self.positions:
            return -25205
        x, y, w, h = self.positions[el]
        self.positions[el] = (x, 500, w, 32)
        self.scrolled.append(el)
        return 0

    trusted = lambda self: True
    def front_pid(self): return 77
    def bundle_id(self, pid): return "com.google.Chrome"
    def app_element(self, pid): return "app"
    def attr(self, el, name):
        if el == "app":
            return {"AXFocusedWindow": "win", "AXFocusedUIElement": None}.get(name)
        if el == "win" and name == "AXTitle":
            return "Review your order"
        node = self.tree.get(el, ({}, []))[0]
        if name == "AXChildren":
            return self.tree[el][1] if el in self.tree else None
        if name in ("AXRole", "AXSubrole", "AXTitle", "AXDescription", "AXValue", "AXIdentifier"):
            key = {"AXRole": "role", "AXSubrole": "subrole", "AXTitle": "title", "AXDescription": "desc",
                   "AXValue": "value", "AXIdentifier": "id"}[name]
            return node.get(key, "")
        if name in ("AXEnabled", "AXFocused"):
            return True if name == "AXEnabled" else False
        return None
    def windows(self, pid): return ["win"]
    def frame(self, el):
        x, y, w, h = self.positions.get(el) or self.tree[el][0]["frame"]
        return (float(x), float(y), float(w), float(h))
    def set_attr(self, el, name, value): return True
    def human_detected(self): return False
    def hardware_click(self, pid, x, y, frame=None, owned=True): self.clicked = (pid, x, y)
    def hardware_key(self, pid, keycode, flags=0, owned=True): pass
    def hardware_scroll(self, pid, x, y, dy, frame=None, owned=True, steps=6, step_dy=40): self.scrolled.append(("wheel", dy))


def test_what_is_under_the_screen_is_listed_below_and_a_click_scrolls_it_into_view_first():
    b = BelowBackend()
    s = M.Sight(b)
    s._read = lambda el: (dict(b.tree[el][0], el=el, frame=b.frame(el)), b.tree[el][1]) if el in b.tree else None
    look = s.look()
    assert look["things"] == [] and "  · Review your order" in look["lines"]      # the toolbar is above the page
    look = s.below(look)
    assert look["deep"] is True and "below_ms" in look
    names = [(t["name"], bool(t.get("below"))) for t in look["things"]]
    assert names == [("Place your order", True), ("Battery tester", True)]
    assert W.BELOW in look["lines"]
    pay = next(t for t in look["things"] if t["name"] == "Place your order")
    assert pay["rect"][1] > look["view"][3]                      # given a place under the view
    assert s.click(pay) == ""
    assert b.scrolled == ["pay"]                                  # scrolled to before the click
    assert b.clicked[0] == 77 and 500 < b.clicked[2] < 532        # clicked where it now is, inside the view
    assert s.below(look) is look and "deep" in look               # once per look only
