"""Programs that are not web pages: what their lists come to, the text being worked on, what a step changed, and text
that arrives whole. The numbers and names are those File Explorer and Notepad gave on 21 December 2026."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from mirx import see_win as W  # noqa: E402

FRAME = (0, 0, 1200, 800)


def it(kind, name, rect, value="", **kw):
    return {"type": kind, "name": name, "value": value, "rect": rect, "offscreen": False, "enabled": True, "password": False,
            "focus": False, "checked": None, "el": None, **kw}


def folder():
    """Two files and a heading, the way Explorer lists them."""
    def file(name, y, kind, **kw):
        return [it(W.T_LISTITEM, name, (300, y, 1100, y + 30), **kw),
                it(W.T_EDIT, "Name", (340, y, 600, y + 30), name),                                  # can be renamed: not read-only
                it(W.T_EDIT, "Date modified", (600, y, 850, y + 30), "\u200e12/\u200e21/\u200e2026 \u200f\u200e7:27 PM", readonly=True),
                it(W.T_EDIT, "Type", (850, y, 1100, y + 30), kind, readonly=True)]
    return [it(W.T_BUTTON, "Line up", (1180, 100, 1195, 115)), it(W.T_BUTTON, "Page down", (1180, 130, 1195, 700)),
            it(W.T_BUTTON, "Name", (340, 170, 600, 195)),
            it(W.T_EDIT, "Name", (300, 200, 1100, 225), "Today", readonly=True),
            *file("invoice 1042", 230, "Text Document", focus=True), *file("photo quay low", 262, "PNG File"),
            it(W.T_EDIT, "Search Shop papers", (900, 60, 1100, 90)),
            it(W.T_MENUITEM, "System", (0, 0, 30, 30)), it(W.T_BUTTON, "Minimize", (1050, 0, 1100, 30)), it(W.T_BUTTON, "Close", (1150, 0, 1200, 30))]


def test_a_row_of_a_folder_is_one_line_and_its_columns_are_what_it_says():
    raw = W.of_a_program(folder(), FRAME)
    got = W.arrange(raw, FRAME)
    assert got["lines"] == ['1 Button "Name"', "  · Today",
                            '2 ListItem "invoice 1042" (has the keyboard) | 12/21/2026 7:27 PM | Text Document',
                            '3 ListItem "photo quay low" | 12/21/2026 7:27 PM | PNG File',
                            '4 Textbox "Search Shop papers"', '5 Button "Close"']
    quay = next(t for t in got["things"] if t["name"] == "photo quay low")
    assert raw[quay["raw"]]["name"] == "photo quay low" and "says" not in quay                    # the thing still points at itself


def test_a_box_one_can_type_into_stays_a_box():
    raw = W.of_a_program([it(W.T_EDIT, "File name:", (100, 100, 500, 130), "notes.txt"), it(W.T_EDIT, "Location", (100, 140, 500, 170), "C:\\Work", readonly=True)], FRAME)
    assert W.arrange(raw, FRAME)["lines"] == ['1 Textbox "File name:" = "notes.txt"', "  · C:\\Work"]


def test_the_text_being_worked_on_is_shown_around_the_cursor():
    assert W.paper_lines("The pallets come on Thursday at 2 PM.\rCall Dana.\r▮", 49, 2600) == \
        ["  | The pallets come on Thursday at 2 PM.", "  | Call Dana.", "  | ▮"]
    long = "\r".join(f"line {i}" for i in range(2000))
    got = W.paper_lines(long, len(long), 300)
    assert got[0].startswith("  | …") and got[-1] == "  | line 1999" and sum(len(x) for x in got) < 600
    assert W.PAPER not in W.words_of_page({"lines": [W.PAPER, "  | ▮hello"]}) and W.words_of_page({"lines": ["  | ▮hello"]}) == ["▮hello"]


def test_what_a_step_changed_in_the_same_window_is_kept():
    before = ["  · photo pier 9", "  · Size", "  · 4.79 KB", '1 Button "Share"', "  · 1 item selected 4.79 KB", '— 7 "A" | 8 "B"']
    after = {"lines": ["  · photo quay low", "  · Size", "  · 198 KB", '1 Button "Copy"', "  · 1 item selected 198 KB", '— 9 "A" | 10 "B"', '— 11 "C" | 12 "D"']}
    assert W.news(before, after) == "photo quay low | 198 KB | 1 item selected 198 KB | \"C\" | \"D\""
    assert W.news(before, {"lines": before}) == ""
    menu = {"lines": [*before, '22 MenuItem "Rename"', '23 MenuItem "Move to"', '— 4 "scan.pdf" | 5 Button "More" (has the keyboard)']}
    assert W.news([*before, '— 4 "scan.pdf" | 5 Button "More"'], menu) == "a menu opened: Rename, Move to"      # the row only got the keyboard
    assert len(W.news([], {"lines": [f"  · something new number {i}" for i in range(50)]})) <= 220


def test_the_loop_tells_the_model_what_was_new():
    import test_go_task as T
    from mirx import go_task

    class Files(T.Page if hasattr(T, "Page") else object):
        """A folder that shows the size of the file that is chosen."""
        SIZE = {"a.png": "4.79 KB", "b.png": "198 KB"}

        def __init__(self):
            self.chosen = ""

        def look(self):
            lines = ([f"  · {self.chosen}", f"  · {self.SIZE[self.chosen]}"] if self.chosen else []) + ['1 ListItem "a.png"', '2 ListItem "b.png"']
            things = [{"id": i + 1, "role": "ListItem", "name": n, "value": "", "state": "selected" if n == self.chosen else "", "rect": (0, 0, 9, 9), "raw": i} for i, n in enumerate(self.SIZE)]
            return {"app": "File Explorer", "exe": "explorer.exe", "title": "Pictures", "browser": False, "address": "", "things": things, "lines": lines, "raw": []}

        def click(self, thing, **_):
            self.chosen = thing["name"]
            return ""
    shown = []

    def model(messages):
        shown.append(messages[-1]["content"])
        return ['{"do":"click","id":1}', '{"do":"click","id":2}', '{"do":"done","say":"b.png"}'][len(shown) - 1]
    t = [0.0]
    res = go_task.run("which one is bigger", Files(), model, clock=lambda: t[0], sleep=lambda s: t.__setitem__(0, t[0] + s))
    assert res["state"] == "done" and "new on it: a.png | 4.79 KB" in shown[2] and "new on it: b.png | 198 KB" in shown[2]


# ---- text that arrives whole ----------------------------------------------------------------------------------------------

class Board:
    """The person's clipboard."""
    def __init__(self, keeps=True):
        self.on, self.keeps, self.log = "mine", keeps, []

    def save(self): return ["mine"] if self.keeps else None
    def offer(self, text): self.on = text; self.log.append("offer"); return True
    def put_back(self, kept): self.on = kept[0]; self.log.append("back")


def desk(program, board, arrives=True):
    """DeskApi without Windows: `program` is what is in front."""
    from mirx.desktop_cmd import DeskApi
    d = object.__new__(DeskApi)
    d.clip, d.got, d.typed = board, "", []
    d.foreground_exe = lambda: program
    d.takes_typing = lambda: program == "chrome.exe"
    d.type_text = lambda t: d.typed.append(t)
    d.press = lambda k: setattr(d, "got", board.on) if k == "ctrl+v" and arrives is not False else None
    d._arrived = lambda text, limit: arrives
    return d


def test_text_is_typed_into_a_browser_and_pasted_elsewhere(monkeypatch):
    import mirx.desktop_cmd as D
    monkeypatch.setattr(D.time, "sleep", lambda s: None)
    b = Board()
    d = desk("chrome.exe", b)
    assert d.put_text("hello there") == "" and d.typed == ["hello there"] and b.log == []
    b = Board()
    d = desk("notepad.exe", b)
    assert d.put_text("order more tape\nand boxes") == "" and d.got == "order more tape\nand boxes" and d.typed == []
    assert b.on == "mine" and b.log == ["offer", "back"]                                            # theirs is back
    d = desk("notepad.exe", Board(keeps=False))                                                    # too much on it to keep: typed then
    assert d.put_text("hello") == "" and d.typed == ["hello"]
    b = Board()
    d = desk("notepad.exe", b, arrives=False)
    assert "did not arrive" in d.put_text("hello") and b.on == "mine"


def test_in_a_form_a_tab_goes_on_and_in_excel_the_cells_are_pasted_at_once():
    class Api:
        def __init__(self): self.log = []
        def foreground(self): return 7
        def front(self): return {"hwnd": 7, "exe": "x"}
        def password_field(self): return False
        def takes_typing(self): return False
        def put_text(self, t): self.log.append(t); return ""
        def press(self, k): self.log.append(f"<{k}>")

    def write(exe, text, enter=False):
        eyes = object.__new__(W.Sight)
        eyes.api, eyes.last = Api(), {"hwnd": 7, "exe": exe}
        assert eyes.type_here(text, enter) == ""
        return eyes.api.log
    assert write("notepad.exe", "one\ntwo") == ["one\ntwo"]
    assert write("setup.exe", "Dana\tDayton") == ["Dana", "<tab>", "Dayton"]
    assert write("excel.exe", "a\tb\nc\td", True) == ["a\tb\nc\td", "<enter>"]


def test_a_text_and_the_same_text_on_paper_are_the_same():
    assert W.squeezed("Order more\r\n tape ") == W.squeezed("order\u200e more tape")
    assert W.squeezed("aape") not in W.squeezed("order more tape")


def test_an_error_page_is_no_place_to_keep_notes_about():
    from mirx.know import place_of
    assert place_of({"browser": True, "address": "chrome-error://chromewebdata/"}) == ""
    assert place_of({"browser": True, "address": "chrome://newtab/"}) == "" and place_of({"browser": True, "address": "www.example.com/x"}) == "example.com"
    assert place_of({"exe": "notepad.exe"}) == "notepad"
