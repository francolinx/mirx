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
                            '5 Link "Paper towels, 12 rolls"', '  · $19.99', '6 Button "Add to cart"']
    assert [t["id"] for t in got["things"]] == [1, 2, 3, 4, 5, 6] and got["things"][4]["raw"] == 4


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
    assert got["lines"] == [S.ITEM, '1 Link "AA batteries 48 pack"', "  · $15.99", '2 Button "Add to cart"',
                            S.ITEM, '3 Link "AAA batteries 20 pack"', "  · $9.49", '4 Button "Add to cart"',
                            S.END, '5 Link "Next page"', '6 ListItem "report.docx"', '7 Textbox "Name" = "report.docx"',
                            S.ITEM, '8 Link "Holiday deals Up to 45% off"', S.END, '9 ListItem "Option A"', '10 ListItem "Option B"']
    text = S.describe({**got, "app": "Chrome", "title": "t", "browser": True, "address": "a"})
    assert "starts one row of a list" in text and text.count(S.ITEM) == 4
    assert S.describe({"app": "Chrome", "title": "t", "browser": True, "address": "a", "loading": True, "lines": []}).endswith(
        "The page cannot be read yet: it is still loading.")
    assert not S.readable({"browser": True, "loading": True}) and not S.readable({"browser": True, "lines": [], "address": "https://x.example"})
    assert S.readable({"browser": True, "lines": [], "address": "about:blank"}) and S.readable({"browser": False, "lines": []})
    assert S.readable({"browser": True, "lines": ["1 Link"], "address": "https://x.example"})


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
