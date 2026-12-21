"""see_linux: pure helpers and the hands-off watch (no X server, no AT-SPI needed)."""
from __future__ import annotations

from mirx import see_linux as L


def test_human_source_is_anything_but_xtest():
    assert L.is_human_source(7, {4, 5}) is True
    assert L.is_human_source(4, {4, 5}) is False
    assert L.is_human_source(0, {4, 5}) is False          # unknown source is not counted as a person


def test_key_codes_cover_the_loop_keys():
    assert L.key_codes("enter") == ([], 36)
    assert L.key_codes("ctrl+a") == ([37], 38)
    assert L.key_codes("alt+left") == ([64], 113)
    assert L.key_codes("ctrl+alt+x") is None and L.key_codes("nope") is None


def test_to_raw_maps_roles_and_text():
    node = {"role": "push button", "name": "Add to cart", "frame": (10, 20, 30, 40), "enabled": True}
    raw = L.to_raw(node)
    assert raw["type"] and raw["name"] == "Add to cart" and raw["rect"] == (10, 20, 40, 60)
    assert L.to_raw({"role": "text", "name": "", "value": "hello", "editable": False})["name"] == "hello"
    assert L.to_raw({"role": "password text", "name": "Password"})["password"] is True
    assert L.to_raw({"role": "unknown thing"}) is None


def test_touched_is_false_when_no_watch_can_be_made(monkeypatch):
    s = L.Sight(atspi=object())
    def boom():
        raise RuntimeError("no display")
    monkeypatch.setattr(L, "_RawWatch", boom)
    assert s.touched() is False


def test_touched_asks_the_raw_watch(monkeypatch):
    class W:
        def __init__(self):
            self.v = False
        def human(self):
            return self.v
    s = L.Sight(atspi=object())
    monkeypatch.setattr(L, "_RawWatch", W)
    assert s.touched() is False
    s._raw.v = True
    assert s.touched() is True


def test_a_new_task_and_an_answered_question_forget_what_the_person_did_before(monkeypatch):
    class W:
        def __init__(self):
            self.pending = True                               # the click that started the request

        def human(self):
            got, self.pending = self.pending, False           # reading the events takes them off the queue
            return got
    monkeypatch.setattr(L, "_RawWatch", W)
    s = L.Sight(atspi=object())
    s.begin()
    assert s.touched() is False                               # that click was before the task
    s._raw.pending = True                                     # they typed their sign-in when asked to
    s.hands_back()
    assert s.touched() is False
    s._raw.pending = True                                     # and this is a takeover
    assert s.touched() is True


# ---------- below the screen, with a stand-in for AT-SPI (like tests/test_see_win.py) ----------

class _States:
    def __init__(self, showing=True, defunct=False):
        self.s = {"ENABLED", "SENSITIVE"}
        if showing:
            self.s |= {"SHOWING", "VISIBLE"}
        if defunct:
            self.s.add("DEFUNCT")

    def contains(self, kind):
        return kind in self.s


class _Ext:
    def __init__(self, r):
        self.x, self.y, self.width, self.height = r[0], r[1], r[2] - r[0], r[3] - r[1]


class _Comp:
    def __init__(self, el):
        self.el = el

    def scrollTo(self, where):
        self.el.scrolls += 1
        if self.el.can_show:
            r = self.el.rect
            h = r[3] - r[1]
            self.el.rect = (r[0], 300.0, r[2], 300.0 + h)       # comes onto the screen (view y 100..800)
            self.el.showing = True


class _El:
    def __init__(self, role, name, rect, showing=True, can_show=True):
        self.role, self.name, self.rect, self.showing, self.can_show = role, name, rect, showing, can_show
        self.kids = []
        self.scrolls = 0

    def get_role_name(self):
        return self.role

    def get_name(self):
        return self.name

    def get_state_set(self):
        return _States(self.showing)

    def get_extents(self, ct):
        return _Ext(self.rect)

    def get_child_count(self):
        return len(self.kids)

    def get_child_at_index(self, i):
        return self.kids[i]

    def get_process_id(self):
        return 5

    def scroll_to(self, where):                                   # the call as GObject introspection has it
        _Comp(self).scrollTo(where)
        return True

    def queryText(self):
        raise RuntimeError("no text")


class _A:
    class StateType:
        DEFUNCT, EDITABLE, ENABLED, SENSITIVE, FOCUSED, FOCUSED, SHOWING, VISIBLE = (
            "DEFUNCT", "EDITABLE", "ENABLED", "SENSITIVE", "FOCUSED", "FOCUSED", "SHOWING", "VISIBLE")

    class CoordType:
        SCREEN = "SCREEN"

    class ScrollType:
        ANYWHERE = "ANYWHERE"

    def __init__(self):
        self.clicks = []
        self.wheel = []

    def generate_mouse_event(self, x, y, kind):
        if kind == "b1c":
            self.clicks.append((x, y))
        else:
            self.wheel.append((x, y, kind))


def _page():
    win = _El("frame", "Shop", (0, 0, 1000, 800))
    doc = _El("document web", "Shop page", (0, 100, 1000, 5000))
    win.kids = [doc]
    doc.kids = [
        _El("link", "First result", (100, 200, 600, 230)),
        _El("push button", "Add to cart", (100, 240, 220, 270)),
        _El("push button", "Half under the taskbar", (100, 790, 300, 830), showing=False),
        _El("link", "Fourth result", (100, 900, 600, 930), showing=False),
        _El("push button", "Add to cart", (100, 970, 220, 1000), showing=False),
        _El("link", "In a closed menu", (100, 1100, 300, 1130), showing=False, can_show=False),
        _El("link", "Far down the page", (100, 5000, 600, 5030), showing=False),
    ]
    return win, doc


def _sight():
    from mirx import see_win as W
    a = _A()
    s = L.Sight(atspi=a)
    s.wayland = False
    s.read_below = True                                           # off unless asked for on Linux (MIRX_BELOW=1)
    win, doc = _page()
    s._active = lambda: (type("App", (), {"get_name": lambda self: "Firefox"})(), win)
    s.front = lambda: {"pid": 5}
    view = (0, 100, 1000, 800)
    raw = [L.to_raw({"role": "link", "name": "First result", "frame": (100, 200, 600, 230), "el": doc.kids[0]}),
           L.to_raw({"role": "push button", "name": "Add to cart", "frame": (100, 240, 220, 270), "el": doc.kids[1]})]
    look = {"app": "Firefox", "exe": "firefox", "title": "Shop", "hwnd": 5, "pid": 5, "browser": True, "page": True,
            "loading": False, "view": view, "frame": (0, 0, 1000, 800), "raw": raw, "scroll": None, "scale": 1.0,
            **W.arrange(raw, (0, 0, 1000, 800), top=100), "address": "https://shop.example/s"}
    s.last = look
    return s, look, doc, a


def test_below_lists_what_is_under_the_screen_by_its_place_and_numbers_on():
    from mirx import see_win as W
    s, look, doc, a = _sight()
    assert [t["name"] for t in look["things"]] == ["First result", "Add to cart"]
    got = s.below(look)
    assert got is look and look["deep"] and W.BELOW in look["lines"]
    under = [t for t in look["things"] if t.get("below")]
    assert [(t["id"], t["name"]) for t in under] == [(3, "Half under the taskbar"), (4, "Fourth result"),
                                                     (5, "Add to cart"), (6, "In a closed menu")]
    assert all(look["raw"][t["raw"]]["el"].name == t["name"] for t in look["things"])
    assert "below_ms" in look
    n = len(look["things"])
    s.below(look)
    assert len(look["things"]) == n                               # once per look


def test_a_click_on_a_thing_below_scrolls_to_it_and_lands_on_it():
    s, look, doc, a = _sight()
    s.below(look)
    cart = next(t for t in look["things"] if t["id"] == 5)
    assert s.click(cart) == ""
    el = look["raw"][cart["raw"]]["el"]
    assert el.scrolls == 1 and a.clicks
    x, y = a.clicks[0]
    assert el.rect[0] <= x <= el.rect[2] and el.rect[1] <= y <= el.rect[3]
    assert 100 <= y <= 800


def test_a_thing_that_never_comes_onto_the_screen_is_not_clicked():
    s, look, doc, a = _sight()
    s.below(look)
    hidden = next(t for t in look["things"] if t["name"] == "In a closed menu")
    assert "did not come onto the screen" in s.click(hidden) and a.clicks == []


def test_not_for_a_non_browser_or_a_slow_page():
    s, look, doc, a = _sight()
    look["browser"] = False
    s.below(look)
    assert not any(t.get("below") for t in look["things"])
    s2, look2, _, _ = _sight()
    s2._slow_page = "https://shop.example/s"
    s2.below(look2)
    assert not any(t.get("below") for t in look2["things"])


def test_what_is_below_comes_in_the_pages_own_order_so_a_result_keeps_its_parts_together():
    """Two results below the screen, each a row with a title and a button inside it. Read a level at a time the
    rows would come first and their parts after, and no part would sit under its own row."""
    from mirx import see_win as W
    s, look, doc, a = _sight()
    rows = []
    for k, top in enumerate((900.0, 1100.0)):
        row = _El("list item", "", (100, top, 900, top + 150), showing=False)
        title = _El("section", "", (120, top + 10, 600, top + 40), showing=False)       # the title sits one level deeper
        title.kids = [_El("link", f"Result {k + 1}", (120, top + 10, 600, top + 40), showing=False)]
        row.kids = [title, _El("push button", "Add to cart", (120, top + 100, 240, top + 130), showing=False)]
        rows.append(row)
    doc.kids = doc.kids[:2] + rows
    s.below(look)
    names = [t["name"] for t in look["things"] if t.get("below")]
    assert names == ["Result 1", "Add to cart", "Result 2", "Add to cart"]


def test_what_is_chosen_comes_from_the_states_on_linux():
    assert L.checked_of("radio button", lambda name: name == "CHECKED") is True
    assert L.checked_of("radio button", lambda name: False) is False
    assert L.checked_of("toggle button", lambda name: name == "PRESSED") is True
    assert L.checked_of("page tab", lambda name: name == "SELECTED") is True
    assert L.checked_of("page tab", lambda name: False) is None and L.checked_of("link", lambda name: True) is None
    raw = L.to_raw({"role": "check box", "name": "Gift receipt", "frame": (0, 0, 20, 20), "checked": False})
    assert raw["checked"] is False


def test_slow_page_is_remembered_by_title_when_there_is_no_address(monkeypatch):
    s, look, doc, a = _sight()
    look["address"] = ""                                  # Firefox on AT-SPI: no address field
    look["title"] = "Shop"
    t = {"v": 0.0}
    def slow():
        t["v"] += 0.3
        return t["v"]
    monkeypatch.setattr(L.time, "perf_counter", slow)
    s.below(look)
    assert s._slow_page == "title:Shop"
    s2, look2, _, _ = _sight()
    look2["address"] = ""
    look2["title"] = "Shop"
    s2._slow_page = "title:Shop"
    s2.below(look2)
    assert not any(t.get("below") for t in look2["things"])


def test_the_read_below_the_screen_is_off_on_linux_unless_asked_for(monkeypatch):
    monkeypatch.delenv("MIRX_BELOW", raising=False)
    assert L.Sight(atspi=_A()).read_below is False
    s, look, doc, a = _sight()
    s.read_below = False
    s.below(look)
    assert not look.get("deep") and not any(t.get("below") for t in look["things"])
    monkeypatch.setenv("MIRX_BELOW", "1")
    assert L.Sight(atspi=_A()).read_below is True


# ---------- the address in Firefox (S-99) ----------

class _Bar(_El):
    def __init__(self, role, name, parent=None):
        super().__init__(role, name, (0, 0, 100, 20))
        self.parent = parent

    def get_parent(self):
        return self.parent


def test_firefox_address_is_read_from_the_navigation_toolbar_combo_box():
    """Firefox on Linux lists the address bar as an editable combo box inside the "Navigation" tool bar. Its
    label follows the placeholder ("Search with Google or enter address"); when the label is in another
    language or names another search engine, the tool bar says where it is."""
    bar = _Bar("tool bar", "Navigation")
    nav = _Bar("combo box", "Search with Google or enter address", parent=bar)
    raw = [L.to_raw({"role": "combo box", "name": "Search with Google or enter address",
                     "value": "http://127.0.0.1:8765/index.html", "editable": True, "frame": (10, 10, 400, 30),
                     "el": nav})]
    assert L.address_from(raw) == "http://127.0.0.1:8765/index.html"
    other = _Bar("combo box", "Suchbegriff eingeben oder Adresse", parent=bar)
    raw = [L.to_raw({"role": "combo box", "name": "Suchbegriff eingeben oder Adresse",
                     "value": "https://example.org/x", "editable": True, "frame": (10, 10, 400, 30), "el": other})]
    assert L.address_from(raw) == "https://example.org/x"


def test_the_address_comes_from_the_address_bar_not_a_page_box():
    bar = _Bar("tool bar", "Navigation")
    page = _Bar("document web", "Page", parent=_Bar("frame", "Window"))
    raw = [L.to_raw({"role": "combo box", "name": "Language", "value": "English", "editable": True,
                     "frame": (10, 300, 200, 330), "el": _Bar("combo box", "Language", parent=page)}),
           L.to_raw({"role": "combo box", "name": "Search with Google or enter address", "value": "https://shop.example/",
                     "editable": True, "frame": (10, 10, 400, 30), "el": _Bar("combo box", "Search with Google or enter address", parent=bar)})]
    assert L.address_from(raw) == "https://shop.example/"
    raw = [raw[0]]
    assert L.address_from(raw) == ""


def test_chrome_entry_address_still_wins_in_arrange():
    from mirx import see_win as W
    raw = [L.to_raw({"role": "entry", "name": "Address and search bar", "value": "https://example.org/a",
                     "editable": True, "frame": (10, 10, 400, 30)})]
    got = W.arrange(raw, (0, 0, 800, 600), top=100)
    assert got["address"] == "https://example.org/a"
    assert L.address_from(raw) == "https://example.org/a"
