"""What Mirx is shown of a window: only what is on the screen, in reading order, and never a private field."""
from mirx import see_win as S

FRAME = (0, 0, 1000, 800)


def it(kind, name, rect, **kw):
    return {"type": kind, "name": name, "value": kw.pop("value", ""), "rect": rect, "offscreen": kw.pop("offscreen", False),
            "enabled": kw.pop("enabled", True), "password": kw.pop("password", False), "focus": kw.pop("focus", False)}


def test_the_pages_own_order_is_kept_with_numbers_for_things_and_text_beside_its_thing():
    raw = [it(S.T_EDIT, "Search Amazon", (200, 100, 700, 130), value="towels", focus=True), it(S.T_BUTTON, "Go", (705, 100, 740, 130)),
           it(S.T_LINK, "Filter: 12 rolls", (10, 262, 100, 288)),                # a side column comes as its own block,
           it(S.T_LINK, "Filter: 24 rolls", (10, 300, 100, 326)),                # not mixed into the results beside it
           it(S.T_LINK, "Paper towels, 12 rolls", (120, 260, 600, 290)),
           it(S.T_TEXT, "Paper towels, 12 rolls", (120, 262, 598, 288)),         # the link's own words: not said twice
           it(S.T_TEXT, "$19.99", (120, 300, 180, 320)), it(S.T_BUTTON, "Add to cart", (120, 330, 240, 360)),
           it(S.T_LINK, "Below the screen", (120, 900, 300, 930)),
           it(S.T_BUTTON, "Hidden", (10, 10, 60, 40), offscreen=True), it(S.T_BUTTON, "", (300, 300, 340, 340)),
           it(S.T_BUTTON, "Greyed out", (400, 400, 500, 430), enabled=False)]
    got = S.arrange(raw, FRAME)
    assert got["lines"] == ['1 Textbox "Search Amazon" = "towels" (has the keyboard)', '2 Button "Go"',
                            '3 Link "Filter: 12 rolls"', '4 Link "Filter: 24 rolls"',
                            '5 Link "Paper towels, 12 rolls"', '  · $19.99', '6 Button "Add to cart"',
                            '7 Button "(no name)"', '8 Button "Greyed out" (greyed out)']
    assert [t["id"] for t in got["things"]] == [1, 2, 3, 4, 5, 6, 7, 8] and got["things"][4]["raw"] == 4 and got["things"][7]["off"]


def test_the_same_words_at_another_place_are_another_fact_and_stay():
    """21 Dec: a checkout that says "Shipping $0.00" and "Tax $0.00" was read as "Shipping $0.00" and "Tax"."""
    raw = [it(S.T_TEXT, "Items", (100, 100, 160, 120)), it(S.T_TEXT, "$24.00", (300, 100, 360, 120)),
           it(S.T_TEXT, "Shipping", (100, 130, 170, 150)), it(S.T_TEXT, "$0.00", (300, 130, 360, 150)),
           it(S.T_TEXT, "Tax", (100, 160, 130, 180)), it(S.T_TEXT, "$0.00", (300, 160, 360, 180)),
           it(S.T_TEXT, "Total", (100, 190, 150, 210)), it(S.T_TEXT, "$24.00", (300, 190, 360, 210)),
           it(S.T_TEXT, "Ordered", (100, 240, 160, 260)), it(S.T_TEXT, "2", (300, 240, 310, 260)), it(S.T_TEXT, "2", (400, 240, 410, 260)),
           it(S.T_TEXT, "2", (400, 240, 410, 260)), it(S.T_TEXT, "|", (420, 240, 424, 260)),               # the same text listed twice; a bar
           it(S.T_CHECK, "We can send samples", (100, 300, 116, 316)), it(S.T_TEXT, "We can send samples", (124, 300, 300, 316)),   # its label
           it(S.T_BUTTON, "Save", (100, 340, 160, 370)), it(S.T_TEXT, "Save", (115, 345, 145, 365))]
    got = S.arrange(raw, FRAME)
    assert [ln.strip(" ·") for ln in got["lines"]] == ["Items | $24.00", "Shipping | $0.00", "Tax | $0.00", "Total | $24.00", "Ordered | 2 | 2",
                                                      '1 CheckBox "We can send samples"', '2 Button "Save"']


def test_what_stands_side_by_side_is_on_one_line_and_a_bar_of_buttons_is_not():
    raw = [it(S.T_TEXT, "Chat", (0, -30, 40, -10)), it(S.T_EDIT, "Search messages", (50, -30, 200, -10)), it(S.T_LINK, "All apps", (210, -30, 300, -10)),   # a bar
           it(S.T_BUTTON, "New", (0, 0, 40, 20)), it(S.T_BUTTON, "Export", (50, 0, 100, 20)),                             # another
           it(S.T_LINK, "#1042", (0, 40, 50, 60)), it(S.T_TEXT, "Dana Webb", (100, 41, 170, 59)), it(S.T_TEXT, "Paid", (200, 41, 230, 59)),   # a table of boxes
           it(S.T_BUTTON, "More", (300, 40, 330, 60)),
           it(S.T_LINK, "#1043", (0, 70, 50, 90)), it(S.T_TEXT, "Lena Ortiz", (100, 71, 170, 89)), it(S.T_TEXT, "Paid", (200, 71, 230, 89)),
           it(S.T_TEXT, "Second column", (500, 0, 600, 20)), it(S.T_TEXT, "Net 30", (500, 24, 560, 44)), it(S.T_TEXT, "Left again", (0, 24, 80, 44))]
    got = S.arrange(raw, (0, -40, 1000, 800))
    assert got["lines"] == ["  · Chat", '1 Textbox "Search messages"', '2 Link "All apps"',                # the box was taken for number 2 when these shared a line
                            '3 Button "New"', '4 Button "Export"', '5 Link "#1042" | Dana Webb | Paid | 6 Button "More"', '7 Link "#1043" | Lena Ortiz | Paid',
                            "  · Second column", "  · Net 30", "  · Left again"]
    assert S.words_of_page(got)[5:7] == ['#1042 | Dana Webb | Paid | Button "More"', "#1043 | Lena Ortiz | Paid"]


def test_a_price_that_is_drawn_in_pieces_is_read_from_the_text_kept_for_screen_readers():
    """Four offers, each with its price far off the left edge and the old price crossed out on the screen: only the old one was shown."""
    raw = [it(S.T_LINK, "AA batteries, 48 pack", (40, 260, 200, 290)), it(S.T_TEXT, "$15.99", (-15000, 294, -14935, 318), offscreen=True),
           it(S.T_TEXT, " ", (94, 298, 101, 322)), it(S.T_TEXT, "$20.99", (100, 298, 165, 322)), it(S.T_BUTTON, "Add to cart", (40, 383, 173, 425)),
           it(S.T_LINK, "Read more about freight", (40, 500, 160, 520)), it(S.T_TEXT, "about freight", (-15000, 500, -14900, 520), offscreen=True),   # said by the link
           it(S.T_TEXT, "Below the screen", (-15000, 1500, -14900, 1520), offscreen=True)]
    got = S.arrange(raw, FRAME)
    assert got["lines"] == ['1 Link "AA batteries, 48 pack"', "  · $15.99 | $20.99", '2 Button "Add to cart"', '3 Link "Read more about freight"']


def test_what_is_greyed_out_is_told_with_what_it_says():
    raw = [it(S.T_EDIT, "Vendor", (0, 0, 200, 20), value="Marlow Software", enabled=False), it(S.T_COMBO, "Status", (0, 30, 200, 50), value="Waiting for approval", enabled=False),
           {**it(S.T_CHECK, "Tax included", (0, 60, 16, 76), enabled=False), "checked": True}, it(S.T_BUTTON, "Approve", (0, 90, 80, 110), enabled=False),
           it(S.T_TEXT, "Approve", (10, 92, 70, 108)), it(S.T_LISTITEM, "Size 11", (0, 150, 80, 170), enabled=False), it(S.T_TEXT, "Size 11", (4, 152, 60, 168)), it(S.T_SPINNER, "Quantity", (0, 120, 80, 140), value="12"), it(S.T_BUTTON, "Comment", (100, 90, 180, 110))]
    got = S.arrange(raw, FRAME)
    assert got["lines"] == ['1 Textbox "Vendor" = "Marlow Software" (greyed out)', '2 ComboBox "Status" = "Waiting for approval" (greyed out)',
                            '3 CheckBox "Tax included" (checked, greyed out)', '4 Button "Approve" (greyed out)', '5 ListItem "Size 11" (greyed out)',
                            '6 Spinner "Quantity" = "12"', '7 Button "Comment"']
    assert [t["name"] for t in got["things"] if not t.get("off")] == ["Quantity", "Comment"]


def test_a_button_without_a_name_is_told_by_what_its_page_calls_it_and_a_box_by_the_words_beside_it():
    raw = [it(S.T_TEXT, "Tote", (0, 0, 40, 20)), {**it(S.T_BUTTON, "", (100, 0, 120, 20)), "hint": "pencil"}, {**it(S.T_BUTTON, "", (130, 0, 150, 20)), "hint": "remove line"},
           it(S.T_CHECK, "", (0, 40, 16, 56)), it(S.T_TEXT, "Gift wrap", (22, 40, 90, 56)),
           it(S.T_RADIO, "", (0, 70, 16, 86)), it(S.T_TEXT, "Ground", (20, 70, 70, 86)), it(S.T_RADIO, "", (90, 70, 106, 86)), it(S.T_TEXT, "Air", (110, 70, 140, 86)),
           {**it(S.T_BUTTON, "B", (0, 100, 20, 120)), "hint": "Bold"}, it(S.T_LINK, "", (0, 130, 40, 170)), it(S.T_BUTTON, "", (50, 130, 90, 170))]
    got = S.arrange(raw, FRAME)
    assert got["lines"] == ["  · Tote", '1 Button "(no name: pencil)"', '2 Button "(no name: remove line)"', '3 CheckBox "Gift wrap"', '4 RadioButton "Ground"', '5 RadioButton "Air"',
                            '6 Button "B" (Bold)', '7 Button "(no name)"']
    assert got["things"][0]["unnamed"] and got["things"][2]["unnamed"] and not got["things"][5].get("unnamed")


def test_a_row_that_keeps_its_words_to_itself_is_noticed():
    row, tick = it(S.T_DATAITEM, "", (0, 0, 900, 40)), it(S.T_CHECK, "Select", (0, 0, 200, 40))
    assert S.silent_rows([row, tick]) and not S.silent_rows([row, tick, it(S.T_TEXT, "Omar Haddad", (210, 10, 300, 30))])
    assert not S.silent_rows([it(S.T_DATAITEM, "Omar Haddad Wholesale", (0, 0, 900, 40)), tick]) and not S.silent_rows([tick]) and not S.silent_rows([])
    assert not S.silent_rows([row, it(S.T_LINK, "#1042", (10, 10, 60, 30))]) and S.silent_rows([row, it(S.T_TEXT, "Inbox", (0, 60, 60, 80))])


def test_what_a_page_calls_a_button_in_words():
    assert S.hint_of("", "", "btn icon-pencil") == "pencil" and S.hint_of("", "remove-line-0", "") == "remove line" and S.hint_of("Bold", "x", "y") == "Bold"
    assert S.hint_of("", "", "fa fa-trash") == "trash" and S.hint_of("", "", "sc-bdVaJa css-1x2y3z") == "" and S.hint_of("", ":r1:", "MuiButton-root") == ""
    assert S.hint_of("", "", "btn btn-primary") == "" and S.hint_of("", "btnDeleteRow", "") == "delete"


def test_what_two_pages_both_say_is_kept_in_mind_of_each_but_not_the_sites_own_menu():
    raw = [it(S.T_LINK, "Vendors", (10, 10, 80, 30)), it(S.T_EDIT, "Search", (100, 10, 300, 30)), it(S.T_EDIT, "Status", (100, 40, 300, 60), value="Open"),
           it(S.T_TEXT, "Payment terms: Net 30", (100, 100, 300, 120)), it(S.T_DATAITEM, "Net 30", (100, 200, 200, 220)), it(S.T_DATAITEM, "7%", (200, 200, 300, 220))]
    look = S.arrange(raw, FRAME)
    assert S.words_of_page(look) == ["Vendors", 'Textbox "Search"', 'Textbox "Status" = "Open"', "Payment terms: Net 30", "Net 30 | 7%"]
    assert S.furniture(look) == {"Vendors", 'Textbox "Search"'}


def test_a_password_or_payment_field_is_never_offered_and_is_named_as_the_persons():
    raw = [it(S.T_EDIT, "Email", (100, 100, 400, 130)), it(S.T_EDIT, "Password", (100, 150, 400, 180)),
           it(S.T_EDIT, "", (100, 200, 400, 230), password=True), it(S.T_EDIT, "Card number", (100, 250, 400, 280)),
           it(S.T_EDIT, "Security code (CVV)", (100, 300, 200, 330)), it(S.T_EDIT, "Expiration date", (220, 300, 400, 330)),
           it(S.T_EDIT, "Gift message", (100, 350, 400, 380)), it(S.T_BUTTON, "Sign in", (100, 400, 200, 430))]
    got = S.arrange(raw, FRAME)
    assert [t["name"] for t in got["things"]] == ["Email", "Gift message", "Sign in"]
    assert len(got["private"]) == 5 and "Card number" in got["private"]
    text = S.describe({**got, "app": "Chrome", "title": "Sign in", "browser": True, "address": "amazon.com/ap/signin"})
    assert "only the person may fill in" in text and "Card number" in text and "Address: amazon.com/ap/signin" in text


def test_in_a_browser_the_toolbar_is_left_out_and_the_address_is_read():
    raw = [it(S.T_EDIT, "Address and search bar", (200, 50, 900, 80), value="amazon.com/s?k=towels"),
           it(S.T_BUTTON, "Back", (10, 50, 40, 80)), it(S.T_TAB, "Amazon.com", (10, 5, 200, 35)),
           it(S.T_LINK, "Cart", (900, 130, 980, 160))]
    got = S.arrange(raw, FRAME, top=100)
    assert got["address"] == "amazon.com/s?k=towels" and [t["name"] for t in got["things"]] == ["Cart"]


def test_the_list_has_a_limit_and_the_fingerprint_follows_the_page():
    raw = [it(S.T_LINK, f"Result {i}", (10, 10 + 20 * i, 300, 26 + 20 * i)) for i in range(39)] \
        + [it(S.T_LINK, f"More {i}", (500, 10 + 20 * i, 800, 26 + 20 * i)) for i in range(39)]
    got = S.arrange(raw, FRAME, max_things=50)
    assert len(got["things"]) == 50 and got["things"][0]["name"] == "Result 0" and got["things"][49]["name"] == "More 10"
    a = S.fingerprint({"title": "t", "address": "a", "things": got["things"]})
    b = S.fingerprint({"title": "t", "address": "a/2", "things": got["things"]})
    assert a != b and a == S.fingerprint({"title": "t", "address": "a", "things": list(got["things"])})
    assert S.clean("a  b\n c" + "x" * 200, 10) == "a b cxxxx…"


def test_a_dense_table_is_shown_whole_and_a_list_is_never_cut_without_a_word():
    """21 Dec: thirty orders of ten columns were shown as seventeen, and nothing said that there were more."""
    def table(rows):
        return [it(S.T_DATAITEM, f"r{r}c{c}", (100 * c, 10 * r, 100 * c + 98, 10 * r + 9)) for r in range(rows) for c in range(10)]
    got = S.arrange(table(30), FRAME)
    assert len(got["lines"]) == 30 and got["lines"][-1].endswith('"r29c9"')
    got = S.arrange(table(60), FRAME)
    assert len(got["things"]) == 400 and got["lines"][-1] == S.MORE and got["lines"][-2].endswith('"r39c9"')
    box = [{**it(0, "", (200, 200, 800, 600)), "dialog": True}, it(S.T_BUTTON, "Close", (700, 210, 780, 240))]
    got = S.arrange(table(60) + box, FRAME)                                                        # what lies behind a box may be cut
    assert got["lines"][:3] == [S.BOX, '1 Button "Close"', S.BEHIND] and got["lines"][-1] != S.MORE


def test_a_row_that_only_holds_other_things_becomes_a_heading_and_a_plain_row_stays_a_thing():
    raw = [it(S.T_LISTITEM, "Best SellerAA batteries 48 pack$15.99Add to cart", (100, 200, 900, 420)),   # a search result
           it(S.T_LINK, "AA batteries 48 pack", (260, 210, 700, 240)), it(S.T_TEXT, "$15.99", (260, 250, 330, 270)),
           it(S.T_BUTTON, "Add to cart", (260, 380, 380, 410)),
           it(S.T_LISTITEM, "AAA batteries 20 pack$9.49Add to cart", (100, 430, 900, 490)),                 # the next result
           it(S.T_LINK, "AAA batteries 20 pack", (260, 435, 700, 455)), it(S.T_TEXT, "$9.49", (260, 458, 330, 472)),
           it(S.T_BUTTON, "Add to cart", (260, 474, 380, 488)),
           it(S.T_LINK, "Next page", (400, 495, 500, 499)),
           it(S.T_LISTITEM, "report.docx", (100, 500, 900, 530)),                                           # a file in a list
           it(S.T_EDIT, "Name", (140, 502, 400, 528), value="report.docx"),
           it(S.T_LISTITEM, "Holiday dealsUp to 45% off", (100, 600, 500, 700)),                            # a card that is one link
           it(S.T_LINK, "Holiday deals Up to 45% off", (100, 600, 500, 700)),
           it(S.T_LISTITEM, "Option A", (600, 600, 900, 640)), it(S.T_LISTITEM, "Option B", (600, 640, 900, 680))]
    got = S.arrange(raw, FRAME)
    assert got["lines"] == ['— 1 Link "AA batteries 48 pack" | $15.99 | 2 Button "Add to cart"',
                            '— 3 Link "AAA batteries 20 pack" | $9.49 | 4 Button "Add to cart"',
                            '5 Link "Next page"', '6 ListItem "report.docx"', '7 Textbox "Name" = "report.docx"',
                            '— 8 Link "Holiday deals Up to 45% off"', '9 ListItem "Option A"', '10 ListItem "Option B"']
    text = S.describe({**got, "app": "Chrome", "title": "t", "browser": True, "address": "a"})
    assert "is one row of a list or a table" in text and text.count("\n— ") == 3
    assert S.describe({"app": "Chrome", "title": "t", "browser": True, "address": "a", "loading": True, "lines": []}).endswith(
        "The page cannot be read yet: it is still loading.")
    assert not S.readable({"browser": True, "loading": True}) and not S.readable({"browser": True, "lines": [], "address": "https://x.example"})
    assert S.readable({"browser": True, "lines": [], "address": "about:blank"}) and S.readable({"browser": False, "lines": []})
    assert S.readable({"browser": True, "lines": ["1 Link"], "address": "https://x.example"})


def test_a_long_row_is_a_block_and_a_short_one_a_line_with_all_its_cells():
    """21 Dec: a table of orders took one line per cell, and what belonged to which order had to be worked out."""
    words = [f"{n} " + "word " * 18 for n in range(5)]
    long = [it(S.T_LISTITEM, "A" * 80 + "".join(words), (0, 0, 900, 200)), it(S.T_LINK, "A" * 80, (10, 10, 800, 30)),
            *(it(S.T_TEXT, w, (10, 40 + 30 * n, 800, 60 + 30 * n)) for n, w in enumerate(words))]
    row = [it(S.T_DATAITEM, "#1055 Dana Webb $235.40", (0, 210, 900, 240)), it(S.T_DATAITEM, "#1055", (0, 210, 100, 240)),
           it(S.T_LINK, "#1055", (5, 215, 60, 235)), it(S.T_DATAITEM, "Dana Webb", (100, 210, 300, 240)), it(S.T_DATAITEM, "$235.40", (300, 210, 400, 240))]
    lines = S.arrange(long + [it(S.T_BUTTON, "More", (10, 202, 60, 208))] + row, FRAME)["lines"]
    assert lines[0] == S.ITEM and lines[1].startswith("1 Link") and lines[7] == S.END and lines[8] == '2 Button "More"'
    assert lines[9] == '— 3 Link "#1055" | 4 "Dana Webb" | 5 "$235.40"'
    # a table inside a table cell (the layout of an old page) keeps its own rows
    whole = " ".join(f"{n + 1}. Story {n}" for n in range(3))
    old = [it(S.T_DATAITEM, whole, (0, 0, 900, 600)), it(S.T_DATAITEM, whole, (0, 0, 900, 600))]
    for n in range(3):
        y = 20 + 40 * n
        old += [it(S.T_DATAITEM, f"{n + 1}. Story {n}", (10, y, 800, y + 20)), it(S.T_DATAITEM, f"{n + 1}.", (10, y, 40, y + 20)), it(S.T_LINK, f"Story {n}", (50, y, 400, y + 20))]
    assert S.arrange(old, FRAME)["lines"] == [f'— {2 * n + 1} "{n + 1}." | {2 * n + 2} Link "Story {n}"' for n in range(3)]


def test_where_on_the_page_and_how_far_one_screen_of_scrolling_is():
    assert S.page_position({"at": 0.0, "view": 16.0}) == "This page is about 6 screens long; the screen shows screen 1 (the top)."
    assert S.page_position({"at": 50.0, "view": 20.0}) == "This page is about 5 screens long; the screen shows screen 3."
    assert S.page_position({"at": 100.0, "view": 25.0}).endswith("screen 4 (the bottom).")
    assert S.page_position(None) == "" and S.page_position({"at": 0, "view": 100}) == ""
    text = S.describe({"app": "Chrome", "title": "t", "browser": True, "address": "a", "lines": ['1 Link "x"'],
                       "scroll": {"at": 0.0, "view": 50.0}})
    assert "about 2 screens long" in text
    assert S.notches_for(1, 1000, 1.0) == 8 and S.notches_for(1, 1000, 1.5) == 5      # a little less than a screen
    assert S.notches_for(0.5, 1000, 1.0) == 4 and S.notches_for(5, 4000, 1.0) == 40 and S.notches_for(0.25, 300, 2.0) == 1


def test_the_windows_part_has_every_piece_the_look_calls():
    """A look is only as good as its helpers: each one it calls by name must exist (one was once cut by an edit)."""
    import inspect
    import re
    src = inspect.getsource(S.Sight)
    called = set(re.findall(r"self\.(_[a-z_0-9]+)\(", src))
    set_at_run_time = set(re.findall(r"self\.(_[a-z_0-9]+) = ", src))
    missing = sorted(n for n in called - set_at_run_time if not hasattr(S.Sight, n))
    assert not missing, missing


def test_what_is_below_the_screen_is_numbered_on_from_the_screens_own_list_and_does_not_change_the_fingerprint():
    on = S.arrange([it(S.T_LINK, "First result", (100, 200, 600, 230)), it(S.T_BUTTON, "Add to cart", (100, 240, 220, 270))], FRAME)
    under = S.arrange([it(S.T_LINK, "Fourth result", (100, 900, 600, 930)), it(S.T_TEXT, "$7.49", (100, 940, 160, 960)),
                       it(S.T_BUTTON, "Add to cart", (100, 970, 220, 1000))], (0, 796, 1000, 2000), first_id=len(on["things"]) + 1)
    assert [t["id"] for t in under["things"]] == [3, 4] and under["lines"] == ['3 Link "Fourth result"', "  · $7.49", '4 Button "Add to cart"']
    for t in under["things"]:
        t["below"] = True
    look = {"title": "t", "address": "a", "things": on["things"] + under["things"]}
    assert S.fingerprint(look) == S.fingerprint({"title": "t", "address": "a", "things": on["things"]})   # the screen's own
    assert "scrolls there by itself" in S.BELOW


# ---- what is below the screen: read by place, clicked only once it is on the screen --------------------------
class _Rect:
    def __init__(self, l, t, r, b):
        self.left, self.top, self.right, self.bottom = l, t, r, b


class _El:
    """A stand-in for one UI Automation element of a page."""
    def __init__(self, kind, name, rect, off=False, shows=True):
        self.kind, self.name, self.rect, self.off, self.shows = kind, name, tuple(rect), off, shows

    CachedBoundingRectangle = property(lambda self: _Rect(*self.rect))
    CachedControlType = property(lambda self: self.kind)
    CurrentBoundingRectangle = property(lambda self: _Rect(*self.rect))
    CurrentName = property(lambda self: self.name)
    CurrentIsOffscreen = property(lambda self: self.off)

    def GetCachedPropertyValue(self, pid):
        return {S.P_TYPE: self.kind, S.P_NAME: self.name, S.P_OFFSCREEN: self.off, S.P_ENABLED: True,
                S.P_PASSWORD: False, S.P_FOCUS: False, S.P_VALUE: ""}.get(pid)

    def GetCurrentPattern(self, pid):
        return None                                               # this page offers no "scroll to me": the wheel


class _Page:
    def __init__(self, els):
        self.els, self.reads = els, 0

    def FindAllBuildCache(self, scope, cond, cache):
        self.reads += 1
        page = self

        class Arr:
            Length = len(page.els)
            GetElement = staticmethod(lambda i: page.els[i])
        return Arr()


class _Hands:
    """The wheel moves the page: 100 points a notch. What is then inside the view is on the screen."""
    def __init__(self, els, view):
        self.els, self.view, self.turned = els, view, 0

    def front(self):
        return {"hwnd": 5}

    def wheel(self, notches, rect=None):
        self.turned += notches
        for e in self.els:
            l, t, r, b = e.rect
            e.rect = (l, t + notches * 100, r, b + notches * 100)
            e.off = not (e.shows and self.view[1] <= (e.rect[1] + e.rect[3]) / 2 <= self.view[3])


VIEW = (0, 100, 1000, 800)


def _sight(els, scroll=None):
    s = S.Sight.__new__(S.Sight)
    s.uia = type("U", (), {"CreateTrueCondition": lambda self: None})()
    s.cache, s._doc, s._slow_page, s.last_at = None, _Page(els), "", None
    s.api = _Hands(els, VIEW)
    s.clicked = []
    s.click_at = lambda x, y: s.clicked.append((x, y))
    raw = [s._raw(e) for e in els if not e.off]
    look = {"browser": True, "page": True, "view": VIEW, "frame": (0, 0, 1000, 800), "raw": raw, "scale": 1.0,
            "hwnd": 5, "address": "https://shop.example/s", "scroll": scroll or {"at": 0.0, "view": 20.0},
            **S.arrange(raw, (0, 0, 1000, 800), top=100)}
    s.last = look
    return s, look


def _page_els():
    return [_El(S.T_LINK, "First result", (100, 200, 600, 230)),
            _El(S.T_BUTTON, "Add to cart", (100, 240, 220, 270)),
            _El(S.T_BUTTON, "Half under the taskbar", (100, 790, 300, 830)),          # "on the screen" to the system
            _El(S.T_LINK, "Fourth result", (100, 900, 600, 930), off=True),
            _El(S.T_BUTTON, "Add to cart", (100, 970, 220, 1000), off=True),
            _El(S.T_LINK, "In a closed menu", (100, 1100, 300, 1130), off=True, shows=False),
            _El(S.T_LINK, "Far down the page", (100, 5000, 600, 5030), off=True)]


def test_below_lists_what_is_under_the_screen_by_its_place_and_numbers_on_from_the_screen():
    s, look = _sight(_page_els())
    assert [t["name"] for t in look["things"]] == ["First result", "Add to cart"]
    got = s.below(look)
    assert got is look and look["deep"] and S.BELOW in look["lines"]
    under = [t for t in look["things"] if t.get("below")]
    assert [(t["id"], t["name"]) for t in under] == [(3, "Half under the taskbar"), (4, "Fourth result"),
                                                     (5, "Add to cart"), (6, "In a closed menu")]
    assert all(look["raw"][t["raw"]]["el"].name == t["name"] for t in look["things"])     # each number, its own element
    assert s.below(look) is look and s._doc.reads == 1                                    # once for a look, not twice


def test_a_click_on_a_thing_below_the_screen_scrolls_to_it_and_lands_on_it():
    s, look = _sight(_page_els())
    s.below(look)
    cart = next(t for t in look["things"] if t["id"] == 5)
    assert s.click(cart) == ""
    (x, y), el = s.clicked[0], look["raw"][cart["raw"]]["el"]
    assert s.api.turned < 0 and el.rect[0] <= x <= el.rect[2] and el.rect[1] <= y <= el.rect[3]
    assert VIEW[1] <= y <= VIEW[3]                                                        # inside the view, not beside


def test_a_thing_that_shows_only_its_edge_is_brought_all_the_way_in():
    """21 Dec: Chrome was asked to scroll to a row whose upper edge showed. It counted the row as shown and did nothing;
    "it moved off the screen", and the same click again, three times."""
    s, look = _sight(_page_els())
    s.below(look)
    edge = next(t for t in look["things"] if t["name"] == "Half under the taskbar")
    look["raw"][edge["raw"]]["el"].asked = 0
    look["raw"][edge["raw"]]["el"].GetCurrentPattern = lambda pid: Shown(look["raw"][edge["raw"]]["el"])
    assert s.click(edge) == "" and s.api.turned < 0
    (x, y), el = s.clicked[0], look["raw"][edge["raw"]]["el"]
    assert VIEW[1] <= y <= VIEW[3] and el.rect[1] <= y <= el.rect[3]


class Shown:
    """The page's own "scroll to this", which does nothing for a thing it counts as shown."""
    def __init__(self, el):
        self.el = el

    def QueryInterface(self, _which):
        return self

    def ScrollIntoView(self):
        self.el.asked += 1


def test_a_thing_the_page_has_pushed_out_since_it_was_read_is_brought_back():
    s, look = _sight(_page_els())
    first = look["things"][0]
    for e in s.api.els:
        l, t, r, b = e.rect
        e.rect = (l, t + 700, r, b + 700)                          # something large came in above it
    assert s.click(first) == ""
    el = look["raw"][first["raw"]]["el"]
    assert s.api.turned < 0 and VIEW[1] <= s.clicked[0][1] <= VIEW[3] and el.rect[1] <= s.clicked[0][1] <= el.rect[3]


def test_what_a_scrolled_page_has_above_the_screen_is_offered_too():
    """21 Dec: five mails ticked down the list, and the bar with "Archive" had gone up out of the screen. The model took
    the folder of that name in the menu, and the ticks were lost."""
    bar = [_El(S.T_TEXT, "5 selected", (100, -300, 200, -280), off=True), _El(S.T_BUTTON, "Archive", (210, -300, 300, -270), off=True),
           _El(S.T_BUTTON, "Far up", (100, -3000, 200, -2970), off=True)]
    s, look = _sight(bar + _page_els(), scroll={"at": 100.0, "view": 45.0})
    s.below(look)
    at = look["lines"].index(S.ABOVE)
    assert look["lines"][at + 1:] == ['  · 5 selected | 3 Button "Archive"'] and S.BELOW not in look["lines"]
    archive = next(t for t in look["things"] if t["name"] == "Archive")
    assert archive["below"] and look["raw"][archive["raw"]]["el"].name == "Archive"
    assert s.click(archive) == "" and s.api.turned > 0                                     # the wheel goes back up
    (x, y), el = s.clicked[0], look["raw"][archive["raw"]]["el"]
    assert VIEW[1] <= y <= VIEW[3] and el.rect[1] <= y <= el.rect[3]
    assert S.fingerprint(look) == S.fingerprint({**look, "things": look["things"][:2], "lines": look["lines"][:at]})


def test_only_the_part_that_scrolls_has_a_below_and_an_above():
    """A page that stands still with a list in it: what lies beside the list, or stands above and below it, is on the
    screen already; the rows out of the list's sight are offered, and the wheel turns over the list."""
    pane = (200, 200, 900, 600)
    els = [_El(S.T_BUTTON, "Compose", (10, 120, 150, 150)), _El(S.T_LINK, "Row 1", (210, 210, 800, 240)), _El(S.T_LINK, "Row 9", (210, 590, 800, 630)),
           _El(S.T_LINK, "Row 10", (210, 640, 800, 670), off=True), _El(S.T_BUTTON, "Send", (700, 700, 800, 740)),
           _El(S.T_LINK, "Row 0", (210, 160, 800, 190), off=True), _El(S.T_LINK, "Old folder", (10, 900, 150, 930), off=True)]
    s, look = _sight(els, scroll={"at": 40.0, "view": 30.0})
    look["pane"] = pane
    assert S.cut_off((210, 590, 800, 630), pane) and not S.cut_off((210, 210, 800, 240), pane) and not S.cut_off((10, 590, 150, 630), pane)
    s.below(look)
    names = [t["name"] for t in look["things"] if t.get("below")]
    assert names == ["Row 9", "Row 10", "Row 0"]                       # not Send, not Compose, not the folder in the other list
    turned = []
    s.api.wheel = lambda n, rect=None: turned.append((n, rect)) or [setattr(e, "rect", (e.rect[0], e.rect[1] + n * 100, e.rect[2], e.rect[3] + n * 100)) for e in els[1:4]]
    row = next(t for t in look["things"] if t["name"] == "Row 10")
    look["raw"][row["raw"]]["el"].off = False
    assert s.click(row) == "" and turned and turned[0][1] == pane
    assert pane[1] <= s.clicked[0][1] <= pane[3]


class _Folder:
    """A folder in a program with one row per file, thirteen of them on the screen: the program tells of the others only
    their names, and gives them a place once they have been scrolled to."""
    ROW, PANE = 40, (200, 100, 900, 620)

    def __init__(self, names):
        self.names, self.first = names, 0
        self.els = [_El(S.T_LISTITEM, n, (0, 0, 0, 0)) for n in names]
        self.place()

    def place(self):
        for i, e in enumerate(self.els):
            y = 100 + (i - self.first) * self.ROW
            e.off = not 0 <= i - self.first < 13
            e.rect = (0, 0, 0, 0) if e.off else (210, y, 890, y + self.ROW)

    def look(self, s):
        raw = [s._raw(e) for e in self.els if not e.off]
        for r in raw:
            r["says"] = ["Text Document"]
        most = max(1, len(self.els) - 13)
        look = {"browser": False, "view": (0, 0, 1000, 700), "frame": (0, 0, 1000, 700), "pane": self.PANE, "raw": raw, "hwnd": 5, "scale": 1.0,
                "scroll": {"at": 100.0 * self.first / most, "view": 100.0 * 13 / len(self.els)}, **S.arrange(raw, (0, 0, 1000, 700))}
        s.last = look
        return look


def _folder(names):
    f = _Folder(names)
    s, _ = _sight([])
    s._pane_kept = ("x", object(), 0.0)
    s._entries = lambda most=700, seconds=0.6: ([(e, e.name, e.rect) for e in f.els[:most]], len(f.els) > most)
    return f, s, f.look(s)


def test_the_files_that_a_folder_has_not_drawn_are_named_and_can_be_clicked():
    names = [f"invoice {i}" for i in range(60)] + ["October"]
    f, s, look = _folder(names)
    assert len(look["things"]) == 13 and s.below(look) is look
    assert [t["name"] for t in look["things"]] == names and look["lines"].count(S.BELOW) == 1 and S.ABOVE not in look["lines"]
    october = next(t for t in look["things"] if t["name"] == "October")
    el = look["raw"][october["raw"]]["el"]

    def wheel(notches, rect=None):
        f.first = len(names) - 13
        f.place()
    s.api.wheel = wheel
    assert october.get("below") and el.rect == (0, 0, 0, 0) and s.click(october) == "" and s.clicked[0][1] == (el.rect[1] + el.rect[3]) // 2
    look = s.below(f.look(s))                                                     # now it is at the end: the others are above
    assert S.ABOVE in look["lines"] and S.BELOW not in look["lines"] and look["things"][13]["name"] == "invoice 0"


def test_of_a_folder_with_a_thousand_files_the_nearest_are_named_and_it_says_that_there_are_more():
    _f, s, look = _folder([f"photo {i}" for i in range(1000)])
    s.below(look)
    assert 100 < len(look["things"]) < 130 and look["lines"][-1] == S.MORE


def test_the_next_screen_of_a_list_is_put_after_the_last_one_and_twins_stay():
    assert S.joined(["a", "b", "c"], ["c", "d"]) == ["a", "b", "c", "d"] and S.joined(["a", "a"], ["b", "a"]) == ["a", "a", "b"]
    assert S.joined(["Standup | 9:00", "Standup | 9:00"], ["Standup | 9:00", "Lunch"]) == ["Standup | 9:00", "Standup | 9:00", "Lunch"]


def test_keys_go_into_the_box_that_is_open_over_the_window_and_the_window_is_not_brought_back_over_it():
    s, _ = _sight([])
    owner, front, brought = {70: 60, 60: 5, 5: 0, 99: 0}, [70], []
    s.api.foreground = lambda: front[0]
    s.api.describe = lambda h: {"owner": owner.get(h, 0)}
    s.api.bring = lambda h: brought.append(h) or front.__setitem__(0, h)
    assert s._focus() == "" and brought == []                            # a message over the box over the window (5)
    front[0] = 99                                                        # something else holds the keyboard: then as before
    assert s._focus() == "" and brought == [5]


def test_a_long_way_back_up_a_list_is_not_carried_along_whole():
    raw = [{"rect": (0, y, 100, y + 20)} for y in range(-6000, 0, 20)]
    got = S.near_above(raw, 0, 6100)
    assert len(got) <= 160 and got[-1] == raw[-1] and got == raw[-len(got):]


def test_a_thing_that_never_comes_onto_the_screen_is_not_clicked():
    s, look = _sight(_page_els())
    s.below(look)
    hidden = next(t for t in look["things"] if t["name"] == "In a closed menu")
    assert "did not come onto the screen" in s.click(hidden) and s.clicked == []


def test_a_page_too_long_to_read_every_step_and_the_bottom_of_a_page_are_left_alone():
    for scroll, reads in (({"at": 0.0, "view": 1.0}, 0), ({"at": 0.0, "view": 100.0}, 1)):         # a page of one screen is read whole once,
        s, look = _sight(_page_els(), scroll=scroll)                                              # for the words kept for screen readers
        s.below(look)
        assert s._doc.reads == reads and not any(t.get("below") for t in look["things"])
    s, look = _sight(_page_els(), scroll={"at": 100.0, "view": 20.0})
    s.below(look)                                                  # the bottom: nothing below is offered any more
    assert S.BELOW not in look["lines"] and not any(t.get("below") for t in look["things"])
    s, look = _sight(_page_els())
    s._slow_page = "https://shop.example/s"                        # this page's whole list took too long once
    look["address"] = "https://shop.example/s#reviews"             # the same page, further down
    s.below(look)
    assert s._doc.reads == 0


def test_the_windows_eyes_find_the_price_that_is_kept_for_screen_readers():
    """The screen's own list leaves out what is off the screen, and these words are, far to the left: they come with the whole page, in its order."""
    els = [_El(S.T_LINK, "AA batteries", (40, 200, 200, 220)), _El(S.T_TEXT, "$15.99", (-15000, 230, -14935, 250), off=True), _El(S.T_TEXT, "$20.99", (100, 230, 165, 250)),
           _El(S.T_LINK, "9V batteries", (40, 300, 200, 320)), _El(S.T_TEXT, "$13.99", (-15000, 330, -14935, 350), off=True), _El(S.T_TEXT, "$18.99", (100, 330, 165, 350)),
           _El(S.T_TEXT, "$99.99", (-15000, 2000, -14935, 2020), off=True)]
    s, look = _sight(els, scroll={"at": 0.0, "view": 100.0})
    assert look["lines"] == ['1 Link "AA batteries"', "  · $20.99", '2 Link "9V batteries"', "  · $18.99"]
    s.below(look)
    assert look["lines"] == ['1 Link "AA batteries"', "  · $15.99 | $20.99", '2 Link "9V batteries"', "  · $13.99 | $18.99"]
    assert look["raw"][look["things"][1]["raw"]]["name"] == "9V batteries"                         # a number still leads to its thing


def test_a_table_cell_that_holds_only_a_footnote_link_still_says_its_value():
    """Measured on a Wikipedia article: the row "Total length" showed its label and the link "[2]" and never the
    length itself, and the model needed thirteen steps to find the number elsewhere on the page."""
    raw = [it(S.T_DATAITEM, "Material", (700, 200, 800, 220)), it(S.T_DATAITEM, "Steel", (800, 200, 950, 220)),
           it(S.T_DATAITEM, "Total length", (700, 222, 800, 242)),
           it(S.T_DATAITEM, "8,980 ft (2,737.1 m), about 1.7 mi (2.7 km)[2]", (800, 222, 950, 242)),
           it(S.T_LINK, "[2]", (930, 224, 946, 236)),
           it(S.T_DATAITEM, "Width", (700, 244, 800, 264)), it(S.T_DATAITEM, "90 ft (27.4 m)", (800, 244, 950, 264))]
    got = S.arrange(raw, FRAME)
    assert got["lines"] == ['— 1 "Material" | 2 "Steel"',
                            '— 3 "Total length" | 8,980 ft (2,737.1 m), about 1.7 mi (2.7 km) | 4 Link "[2]"',
                            '— 5 "Width" | 6 "90 ft (27.4 m)"']
    assert all("full" not in t for t in got["things"])


def test_what_is_chosen_is_said_and_choosing_something_else_is_a_change():
    def radio(name, top, checked):
        item = it(S.T_RADIO, name, (100, top, 600, top + 24))
        item["checked"] = checked
        return item
    box = it(S.T_CHECK, "Gift receipt", (100, 300, 300, 324)); box["checked"] = False
    switch = it(S.T_BUTTON, "Dark mode", (100, 340, 300, 364)); switch["checked"] = True
    plain = it(S.T_BUTTON, "Deliver to this address", (100, 380, 400, 410))
    raw = [radio("1 Example Street", 200, True), radio("9 Sample Road", 230, False), box, switch, plain]
    got = S.arrange(raw, FRAME)
    assert got["lines"] == ['1 RadioButton "1 Example Street" (selected)', '2 RadioButton "9 Sample Road" (not selected)',
                            '3 CheckBox "Gift receipt" (not checked)', '4 Button "Dark mode" (on)',
                            '5 Button "Deliver to this address"']
    before = S.fingerprint({"title": "t", "address": "a", **got})
    raw[0]["checked"], raw[1]["checked"] = False, True                  # the other address is picked
    assert S.fingerprint({"title": "t", "address": "a", **S.arrange(raw, FRAME)}) != before


def test_chrome_opens_in_the_last_used_profile_at_the_address_instead_of_the_profile_picker(tmp_path):
    """Franco's order, 21 Dec: Chrome was closed, so it opened on its profile picker, and two steps and 9 s went
    on picking the profile and loading the page again."""
    from mirx import see_win as SW
    data = tmp_path / "Google" / "Chrome" / "User Data"
    (data / "Profile 3").mkdir(parents=True)
    (data / "Local State").write_text('{"profile": {"last_used": "Profile 3", "info_cache": {}}}', encoding="utf-8")
    exe = tmp_path / "Google" / "Chrome" / "Application" / "chrome.exe"
    exe.parent.mkdir(parents=True)
    exe.write_bytes(b"")
    started = []
    ok = SW.chrome_at("https://www.amazon.com/s?k=x", popen=lambda args, **kw: started.append(args),
                      local_app_data=str(tmp_path), is_default=lambda: True)
    assert ok and len(started) == 1 and started[0][0].lower().endswith("chrome.exe")       # the installed Chrome
    assert started[0][1:] == ["--profile-directory=Profile 3", "https://www.amazon.com/s?k=x"]       # on Windows
    started.clear()
    assert not SW.chrome_at("https://x.example", popen=lambda a, **k: started.append(a), local_app_data=str(tmp_path),
                            is_default=lambda: False) and started == []          # another default browser: not Chrome
    (data / "Local State").write_text('{"profile": {"last_used": "../../evil"}}', encoding="utf-8")
    assert not SW.chrome_at("https://x.example", popen=lambda a, **k: started.append(a), local_app_data=str(tmp_path),
                            is_default=lambda: True) and started == []          # only a plain profile folder name
    (data / "Local State").unlink()
    assert not SW.chrome_at("https://x.example", popen=lambda a, **k: started.append(a), local_app_data=str(tmp_path),
                            is_default=lambda: True) and started == []


def test_a_longer_text_after_a_shorter_name_is_kept():
    """21 Dec, read on Windows: under the heading "Orders" the line "Seven orders are waiting." was left out, because the
    word was there already."""
    raw = [it(S.T_TEXT, "Orders", (0, 0, 80, 20)), it(S.T_TEXT, "Seven orders are waiting.", (0, 30, 300, 50)),
           it(S.T_LINK, "AA batteries, 48 pack", (0, 60, 300, 80)), it(S.T_TEXT, "AA batteries, 48 pack", (0, 60, 300, 80)), it(S.T_TEXT, "48 pack", (200, 60, 300, 80))]
    assert S.arrange(raw, FRAME)["lines"] == ["  · Orders", "  · Seven orders are waiting.", '1 Link "AA batteries, 48 pack"']


def test_a_date_field_is_one_thing_with_its_value_and_takes_its_parts():
    """Measured on Chrome 159 for Windows, 21 Dec: a date field comes as an empty text box, three little number boxes and
    a button; words typed into it do nothing."""
    parts = [it(S.T_SPINNER, "Month Ship by", (5, 5, 30, 25), value="12"), it(S.T_SPINNER, "Day Ship by", (35, 5, 60, 25), value="31"),
             it(S.T_SPINNER, "Year Ship by", (65, 5, 110, 25), value="2026"), it(S.T_BUTTON, "Show date picker Ship by", (170, 5, 195, 25))]
    raw = [it(S.T_EDIT, "Ship by", (0, 0, 200, 30)), *parts, it(S.T_SPINNER, "Quantity", (0, 40, 60, 60)), it(S.T_BUTTON, "Day view", (0, 70, 60, 90)), it(S.T_BUTTON, "Ship by", (0, 100, 60, 120))]
    assert S.arrange(raw, FRAME)["lines"] == ['1 Textbox "Ship by" = "2026-12-31"', '2 Spinner "Quantity"', '3 Button "Day view"', '4 Button "Ship by"']
    assert S.date_shown([("Month", {"value": "0"}), ("Day", {"value": "0"}), ("Year", {"value": "0"})]) == ""
    assert S.date_shown([("Hours", {"value": "2"}), ("Minutes", {"value": "30"}), ("AM/PM", {"value": "PM"})]) == "02:30 PM"
    assert S.date_keys(["Month", "Day", "Year"], "2026-12-31") == ["12", "31", "2026"]
    assert S.date_keys(["Month", "Day", "Year", "Hours", "Minutes", "AM/PM"], "2026-12-31T14:30") == ["12", "31", "2026", "02", "30", "P"]
    assert S.date_keys(["Hours", "Minutes"], "14:05") == ["14", "05"] and S.date_keys(["Month", "Day", "Year"], "") == []


def test_a_row_without_a_name_still_keeps_its_things_together():
    raw = [it(S.T_LISTITEM, "", (0, 100, 900, 130)), it(S.T_LINK, "Paper towels", (5, 102, 100, 128)), it(S.T_TEXT, "$19.99", (110, 102, 160, 128)),
           it(S.T_LISTITEM, "", (0, 135, 900, 160)), it(S.T_BUTTON, "More", (0, 170, 60, 190))]
    assert S.arrange(raw, FRAME)["lines"] == ['— 1 Link "Paper towels" | $19.99', '2 Button "More"']
