"""What Mirx is shown of a window: only what is on the screen, in reading order, and never a private field."""
from mirx import see_win as S

FRAME = (0, 0, 1000, 800)


def it(kind, name, rect, **kw):
    return {"type": kind, "name": name, "value": kw.pop("value", ""), "rect": rect, "offscreen": kw.pop("offscreen", False),
            "enabled": kw.pop("enabled", True), "password": kw.pop("password", False), "focus": kw.pop("focus", False)}


def test_reading_order_numbers_and_text_beside_its_thing():
    raw = [it(S.T_TEXT, "$19.99", (120, 300, 180, 320)), it(S.T_LINK, "Paper towels, 12 rolls", (120, 260, 600, 290)),
           it(S.T_EDIT, "Search Amazon", (200, 100, 700, 130), value="towels", focus=True), it(S.T_BUTTON, "Go", (705, 100, 740, 130)),
           it(S.T_TEXT, "Paper towels, 12 rolls", (120, 262, 598, 288)),      # the link's own words: not said twice
           it(S.T_BUTTON, "Add to cart", (120, 330, 240, 360)), it(S.T_LINK, "Below the screen", (120, 900, 300, 930)),
           it(S.T_BUTTON, "Hidden", (10, 10, 60, 40), offscreen=True), it(S.T_BUTTON, "", (300, 300, 340, 340)),
           it(S.T_BUTTON, "Greyed out", (400, 400, 500, 430), enabled=False)]
    got = S.arrange(raw, FRAME)
    assert got["lines"] == ['1 Textbox "Search Amazon" = "towels" (has the keyboard)', '2 Button "Go"',
                            '3 Link "Paper towels, 12 rolls"', '  · $19.99', '4 Button "Add to cart"']
    assert [t["id"] for t in got["things"]] == [1, 2, 3, 4] and got["things"][2]["raw"] == 1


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
    assert len(got["things"]) == 50 and got["things"][0]["name"] == "Result 0" and got["things"][1]["name"] == "More 0"
    a = S.fingerprint({"title": "t", "address": "a", "things": got["things"]})
    b = S.fingerprint({"title": "t", "address": "a/2", "things": got["things"]})
    assert a != b and a == S.fingerprint({"title": "t", "address": "a", "things": list(got["things"])})
    assert S.clean("a  b\n c" + "x" * 200, 10) == "a b cxxxx…"
