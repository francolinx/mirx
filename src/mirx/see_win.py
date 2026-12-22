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
P_RECT, P_TYPE, P_NAME, P_FOCUS, P_ENABLED, P_AID, P_CLASS, P_HELP, P_PASSWORD, P_OFFSCREEN, P_VALUE = (
    30001, 30003, 30005, 30008, 30010, 30011, 30012, 30013, 30019, 30022, 30045)
P_SELECTED, P_TOGGLE = 30079, 30086                               # is this one chosen; is this box ticked
P_DIALOG, P_HEADING = 30174, 30173                                # a box over the page; a heading (80051 is level 1)
P_ABOUT = 30159                                                   # a longer description (a browser's Reload button has one)
P_READONLY = 30046                                                # a box that only shows something
P_SCROLL_AT, P_SCROLL_VIEW, P_SCROLLS = 30055, 30056, 30058       # percent scrolled, percent of it that shows, up and down at all
T_BUTTON, T_CHECK, T_COMBO, T_EDIT, T_LINK, T_IMAGE, T_LISTITEM, T_MENUITEM, T_RADIO, T_SLIDER, T_SPINNER = (
    50000, 50002, 50003, 50004, 50005, 50006, 50007, 50011, 50013, 50015, 50016)
T_TAB, T_TEXT, T_TREEITEM, T_DATAITEM, T_DOCUMENT, T_SPLIT = 50019, 50020, 50024, 50029, 50030, 50031
ROLES = {T_BUTTON: "Button", T_SPLIT: "Button", T_EDIT: "Textbox", T_LINK: "Link", T_CHECK: "CheckBox",
         T_RADIO: "RadioButton", T_COMBO: "ComboBox", T_TAB: "Tab", T_MENUITEM: "MenuItem", T_LISTITEM: "ListItem",
         T_TREEITEM: "TreeItem", T_DATAITEM: "DataItem", T_SLIDER: "Slider", T_SPINNER: "Spinner"}
ROWS = ("ListItem", "DataItem", "TreeItem")                       # kinds that are often only a row around other things
INNER = ("Link", "Button", "CheckBox", "RadioButton", "ComboBox", "Tab", "MenuItem", "ListItem", "DataItem", "TreeItem")
LABELLED = ("CheckBox", "RadioButton", "ComboBox", "Textbox", "Slider", "Spinner")      # kinds whose name stands beside them as a text
ITEM, END = "— item —", "—"                                      # where a long row of a list begins, and where the list ends
ROW, ROW_LINE = "— ", 420                                         # a row that is short enough stands on one line of its own
BELOW = "— below the screen: the page scrolls there by itself when you click or type into one of these —"
ABOVE = "— above the screen, already scrolled past: the page scrolls back there by itself when you click or type into one of these —"
MORE = "  · (the list goes on: read finds what is not named here)"           # never cut without a word: 30 rows of 10 cells were 17
BOX, BEHIND = "— a box is open over the page: deal with it first —", "— behind the box —"
PAPER = "— the text in it, as far as the screen shows it; the keyboard writes at ▮, and what stands between two ▮ is chosen and would be replaced —"
BROWSERS = ("chrome.exe", "msedge.exe", "brave.exe", "firefox.exe", "opera.exe", "vivaldi.exe", "arc.exe")

# A field whose label says one of these is the person's own to fill in. It is never offered to the model.
PRIVATE_FIELD = re.compile(
    r"(?i)\b(pass ?word|passcode|pass ?phrase|card ?number|credit ?card|debit ?card|cvv|cvc|csc|security ?code|"
    r"expir\w*|exp\.? ?date|routing|account ?number|iban|ssn|social ?security|one[- ]?time ?(?:code|password)|otp|"
    r"verification ?code|2fa|pin)\b")
ADDRESS_BAR = re.compile(r"(?i)^(address and search bar|search or enter (?:web )?address|search with \w+ or enter address"
                         r"|search or type (?:a )?(?:url|web address))")


def state_of(role: str, checked) -> str:
    """Whether a thing is chosen, in the word its kind uses; "" for a thing that cannot be. Measured on a test
    shop's checkout: two addresses, one of them selected, and with nothing to say which, the model had to ask."""
    if checked is None:
        return ""
    if role == "RadioButton":
        return "selected" if checked else "not selected"
    if role == "CheckBox":
        return "checked" if checked else "not checked"
    if role == "Button":
        return "on" if checked else "off"
    return "selected" if checked else ""


UNSEEN = re.compile("[\u200b\u200e\u200f\u202a-\u202e\u2060\u2066-\u2069\ufeff]")      # marks that are not text (Explorer puts them into every date)
NO_NAME = "(no name)"                                             # a button that is only a picture and says nothing about it
NO_PICTURE = re.compile(r"(?i)^(?:to get missing image descriptions|unlabeled (?:image|graphic|button))")      # Chrome's own words for one
GENERIC = {"btn", "button", "icon", "icons", "ico", "fa", "fas", "far", "fab", "fal", "svg", "img", "image", "link", "a", "wrapper", "container", "content", "inner",
           "outer", "primary", "secondary", "default", "small", "large", "medium", "sm", "md", "lg", "xs", "xl", "css", "sc", "js", "mui", "ant", "root", "base",
           "is", "has", "no", "with", "and", "flex", "grid", "row", "col", "item", "items", "active", "disabled", "hover", "focus", "left", "right", "top", "bottom",
           "center", "round", "rounded", "circle", "square", "ghost", "outline", "outlined", "text", "white", "black", "gray", "grey", "blue", "bg", "px", "py", "mr",
           "ml", "mt", "mb", "pa", "ma", "action", "toolbar", "tool", "ui", "material", "symbols", "glyph", "glyphicon", "bi", "mdi", "feather", "lucide", "s"}
PLAIN_ID = {"input", "text", "field", "textbox", "box", "edit", "id", "ui", "the", "form", "control", "value", "combobox", "element"}


def words_of_id(name: str) -> str:
    """What a text box without a name may be called by: the words in its id. The box of a Google sheet that says which
    cell is chosen has no name at all, and the id "t-name-box". "" for an id that says nothing (":r1:", "input-4839")."""
    words = [w.lower() for w in re.findall(r"[A-Z]?[a-z]+|[A-Z]+(?![a-z])", str(name or "")) if len(w) > 1]
    if re.search(r"\d{3,}|[0-9a-f]{8,}", str(name or "")) or not any(len(w) > 2 and w not in PLAIN_ID for w in words):
        return ""
    return " ".join(words[:5])


def hint_of(*said: str) -> str:
    """What a button without a name may be, from what its page calls it: "btn icon-pencil" is a pencil, "remove-line-0" removes
    a line. Its tooltip, when it has one, is the first thing asked. "" when nothing says anything."""
    for i, text in enumerate(said):
        text = str(text or "").strip()
        if i == 0 and re.search(r"[A-Za-z]{2}", text):            # the tooltip: words for people
            return clean(text, 40)
        words, seen = [], set()
        for piece in text.split():
            if re.search(r"\d{4,}|[0-9a-f]{6,}|__|--[a-z0-9]{5}", piece) or (re.search(r"[a-z][A-Z]|\d", piece) and not re.search(r"[-_]", piece) and len(piece) <= 7):
                continue                                          # a name a machine made ("css-1x2y3z", "sc-bdVaJa")
            for w in re.findall(r"[A-Z]?[a-z]+|[A-Z]+(?![a-z])", piece):
                w = w.lower()
                if len(w) > 2 and w not in GENERIC and w not in PLAIN_ID and w not in seen:
                    seen.add(w)
                    words.append(w)
        if words:
            return " ".join(words[:4])
    return ""


def limit_of(role: str) -> int:
    """How much of a thing's name is shown: a row's name is its whole contents, a product's link its whole title."""
    return 240 if role in ROWS else 160 if role == "Link" else 90


def same_name(now: str, thing: dict) -> bool:
    """The thing is still called what it was called when it was read (so it is that thing, and not another one in its place)."""
    name = clean(now, limit_of(thing["role"]))
    return (not name or bool(NO_PICTURE.match(name))) if thing.get("unnamed") else name == thing["name"]


def clean(text, limit: int = 90) -> str:
    """One line, no control characters, cut to `limit`."""
    t = " ".join(UNSEEN.sub("", str(text or "")).split())
    return t if len(t) <= limit else t[: limit - 1].rstrip() + "…"


def squeezed(text) -> str:
    """The letters, digits and signs of a text, to tell whether two are the same but for their spaces and line ends."""
    return re.sub(r"\s+", "", UNSEEN.sub("", str(text or ""))).casefold()


def pick_option(words: str, have: list[str]) -> str:
    """The entry of a drop-down list the words mean: the same words, else the only entry that starts with them or
    holds them, else a near miss. "" when none or several fit."""
    import difflib

    def n(x):
        return " ".join(re.sub(r"[^a-z0-9%$.]+", " ", str(x).lower()).split())
    want = n(words)
    if not want:
        return ""
    same = [h for h in have if n(h) == want]
    if same:
        return same[0]
    for fits in ([h for h in have if n(h).startswith(want)], [h for h in have if re.search(rf"\b{re.escape(want)}\b", n(h))],
                 [h for h in have if n(h) and re.search(rf"\b{re.escape(n(h))}\b", want)]):
        if len(fits) == 1:
            return fits[0]
        if fits:
            return ""
    near = difflib.get_close_matches(want, [n(h) for h in have], n=1, cutoff=0.86)
    return next((h for h in have if near and n(h) == near[0]), "")


_MONTHS = {m: i + 1 for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split())}


def date_value(kind: str, text: str) -> str:
    """Words for a date or a time, in the one form a browser's own date or time box takes: "Dec 31, 2026",
    "12/31/2026" and "2026-12-31" are 2026-12-31; "2:30 pm" is 14:30. "" when they are neither."""
    t = " ".join(str(text or "").lower().replace(",", " ").split())
    date = time_ = ""
    m = re.search(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b", t)
    if m:
        date = f"{int(m[1]):04d}-{int(m[2]):02d}-{int(m[3]):02d}"
    else:
        m = re.search(r"\b(\d{1,2})[/.](\d{1,2})[/.](\d{4})\b", t)
        if m:
            date = f"{int(m[3]):04d}-{int(m[1]):02d}-{int(m[2]):02d}"
        else:
            m = re.search(r"\b([a-z]{3})[a-z]*\.? (\d{1,2})(?:st|nd|rd|th)? (\d{4})\b", t)
            d = re.search(r"\b(\d{1,2})(?:st|nd|rd|th)? (?:of )?([a-z]{3})[a-z]*\.? (\d{4})\b", t)
            if m and m[1] in _MONTHS:
                date = f"{int(m[3]):04d}-{_MONTHS[m[1]]:02d}-{int(m[2]):02d}"
            elif d and d[2] in _MONTHS:
                date = f"{int(d[3]):04d}-{_MONTHS[d[2]]:02d}-{int(d[1]):02d}"
    m = re.search(r"\b(\d{1,2})(?::(\d{2}))?(?::\d{2})?\s*(am|pm|a\.m\.|p\.m\.)(?![a-z])", t) or \
        re.search(r"(?:^|[ t])(\d{1,2}):(\d{2})(?::\d{2})?()(?!\d)", t)
    if m:
        h, half = int(m[1]), (m[3] or "")[:1]
        h = h % 12 + 12 if half == "p" else h % 12 if half == "a" else h
        if h < 24:
            time_ = f"{h:02d}:{int(m[2] or 0):02d}"
    if kind == "date":
        return date
    if kind == "time":
        return time_
    if kind == "datetime-local":
        return f"{date}T{time_}" if date and time_ else ""
    if kind == "month":
        return date[:7]
    return ""


DATE_PARTS = ("Month", "Day", "Year", "Week", "Hours", "Minutes", "Seconds", "AM/PM")


def date_parts(raw: list[dict], name: str) -> list[tuple[str, dict]]:
    """The little boxes a browser's own date or time field is made of on Windows ("Month Ship by", "Day Ship by", ...),
    in their order: [("Month", item), ...]; [] for a field that is not one."""
    out = []
    for it in raw:
        if it.get("type") == T_SPINNER:
            part, _, rest = str(it.get("name") or "").partition(" ")
            if part in DATE_PARTS and " ".join(rest.split()) == " ".join(str(name or "").split()):
                out.append((part, it))
    return out


def date_shown(parts: list[tuple[str, dict]]) -> str:
    """What those little boxes say together: "2026-12-31", "14:30", "2026-12-31 14:30", or "" while one is empty."""
    v = {}
    for part, it in parts:
        t = str(it.get("value") or "").strip()
        v[part] = t if part == "AM/PM" else (int(float(t)) if re.fullmatch(r"\d+(\.0+)?", t) else 0)
    date = f"{v['Year']:04d}-{v['Month']:02d}-{v['Day']:02d}" if v.get("Year") and v.get("Month") and v.get("Day") else ""
    clock = ""
    if v.get("Hours"):
        half = str(v.get("AM/PM") or "").upper()
        clock = f"{v['Hours']:02d}:{v.get('Minutes') or 0:02d}" + (f" {'PM' if half in ('PM', '1') else 'AM'}" if "AM/PM" in v else "")
    return " ".join(x for x in (date, clock) if x)


def date_keys(parts: list[str], value: str) -> list[str]:
    """What is typed into the little boxes for a value in the browser's form ("2026-12-31", "14:30", "2026-12-31T14:30"):
    one string of keys for each box, in the boxes' own order."""
    m = re.match(r"^(?:(\d{4})-(\d{2})(?:-(\d{2}))?)?T?(?:(\d{2}):(\d{2}))?$", value)
    if not m or not value:
        return []
    y, mo, d, h, mi = m.groups()
    twelve = "AM/PM" in parts
    hour = int(h) if h else 0
    say = {"Month": mo, "Day": d, "Year": y, "Hours": f"{(hour % 12 or 12) if twelve else hour:02d}" if h else None, "Minutes": mi,
           "Seconds": "00", "AM/PM": ("P" if hour >= 12 else "A") if h else None}
    out = [say.get(p) for p in parts]
    return [] if any(x is None for x in out) else [str(x) for x in out]


def rows_on_lines(lines: list[str], marks: list[int], limit: int = ROW_LINE) -> list[str]:
    """A short row of a list or a table on one line, its parts with | between them ("— 7 Link "#1055" | Dana Webb |
    $235.40"), so what belongs together cannot be mixed up; a long one (a search result with much to say) as a block
    from "— item —" on. `marks` says which row each line is of; below 0: no row, but the lines with the same number stand
    side by side on the page ("· Shipping | $0.00", "· #1042 | Dana Webb | Paid" in a table made of plain boxes) and go on one
    line too when most of them are texts. A bar with a search box and two links stays one to a line: in "Chat | 1 Textbox | 2 Link"
    the box was twice taken for number 2 (21 Dec)."""
    out, i, block = [], 0, False
    while i < len(lines):
        j = i + 1
        while marks[i] and j < len(lines) and marks[j] == marks[i]:
            j += 1
        parts = [x for x in lines[i:j] if x != ITEM]
        if marks[i] <= 0:
            if block:
                out.append(END)
            one = " | ".join([parts[0], *(re.sub(r"^  [·#] ", "", x) for x in parts[1:])]) if parts else ""
            texts = sum(x.startswith("  ") for x in parts)
            out += [one] if len(parts) > 1 and len(one) <= limit and texts * 2 >= len(parts) else parts
            block = False
        elif parts:
            one = " | ".join(re.sub(r"^(\d+) DataItem ", r"\1 ", re.sub(r"^  [·#] ", "", x)) for x in parts)
            block = len(one) > limit
            out += [ITEM, *parts] if block else [ROW + one]
        i = j
    return out


def label_beside(raw: list[dict], i: int, role: str) -> str:
    """The words next to a box to tick that has no name of its own: the text on its line, right of it before left of it."""
    l, t, r, b = raw[i]["rect"]
    best = ("", 1e9)
    for k in range(max(0, i - 8), min(len(raw), i + 9)):
        it = raw[k]
        if k == i or it.get("type") != T_TEXT or it.get("offscreen") or not re.search(r"\w", str(it.get("name") or "")):
            continue
        kl, kt, kr, kb = it["rect"]
        if kt <= (t + b) / 2 <= kb or t <= (kt + kb) / 2 <= b:
            far = kl - r if kl >= r - 4 else 40 + (l - kr) if kr <= l + 4 else 1e9
            if far < min(best[1], 110):
                best = (clean(it["name"]), far)
    return best[0]


SCROLLING = {"line up", "line down", "page up", "page down", "line left", "line right", "page left", "page right", "column left", "column right"}


def paper_lines(text: str, at: int | None, most: int) -> list[str]:
    """A document's text as lines of the list; of a long one the part around the cursor."""
    if len(text) > most:
        start = max(0, min((at or 0) - most * 2 // 3, len(text) - most))
        text = ("… " if start else "") + text[start:start + most] + (" …" if start + most < len(text) else "")
    return ["  | " + UNSEEN.sub("", ln).replace("\t", "    ").rstrip()[:400] for ln in re.split(r"\r\n|[\r\n\x0b\x0c]", text)][:60]


def of_a_program(raw: list[dict], frame: tuple) -> list[dict]:
    """The list of a window that is not a browser's, without what only stands in the way: the arrows of a scroll bar, the
    window's own Minimize and Maximize. The columns of a row in File Explorer and its like are text boxes to the system
    ("Date modified" = "12/21/2026 7:27 PM"); nobody types there: they are what the row says (`says`)."""
    out, row = [], None
    for it in raw:
        kind, name, (l, t, r, b) = it.get("type"), clean(it.get("name")), it.get("rect") or (0, 0, 0, 0)
        if kind == T_BUTTON and name.lower() in SCROLLING:
            continue
        if kind in (T_BUTTON, T_MENUITEM) and t <= frame[1] + 64 and re.match(r"^(Minimize|Maximize|Restore|System)( \w+)?$", name):
            continue
        if kind in (T_LISTITEM, T_DATAITEM, T_TREEITEM):
            row = it
        elif kind == T_EDIT and (it.get("readonly") or row is not None):
            if row is not None:
                rl, rt, rr, rb = row["rect"]
                if rl <= (l + r) / 2 <= rr and rt <= (t + b) / 2 <= rb:
                    v = clean(it.get("value"))
                    if v and v != clean(row.get("name")):
                        row.setdefault("says", []).append(v)
                    continue
            if it.get("readonly"):                                 # a heading between the rows ("Today")
                it = {**it, "type": T_TEXT, "name": it.get("value") or it.get("name"), "value": ""}
        out.append(it)
    return out


def arrange(raw: list[dict], frame: tuple, *, max_things: int = 400, max_lines: int = 700, top: int | None = None,
            first_id: int = 1) -> dict:
    """Turn what UI Automation returned into what the model is shown.

    raw item: {"type": int, "name": str, "value": str, "rect": (l, t, r, b), "offscreen": bool, "enabled": bool,
               "password": bool, "focus": bool, "checked": True | False | None (a radio button, a check box, a
               switch, a tab: is it the chosen one)}, in the order the window itself lists them (the order a page is
    built in: a search result's title, price and button come one after the other, a side column comes as one
    block). That order is kept. `frame` is the part of the window that is on the screen; `top` is where the page
    starts in a browser (everything above it is the browser's own toolbar).

    Returns {"things": [{"id", "role", "name", "value", "rect", "raw", "focus"}], "lines": [str], "private": [str],
             "address": str}. `lines` is the whole list: things with their number, text without, and each row of a list
    or a table (a search result, a message, an order) kept together: see `rows_on_lines`.
    """
    fl, ft, fr, fb = frame
    ft = max(ft, top) if top is not None else ft
    address, private, seen = "", [], []
    folded: dict[str, str] = {}                                   # a date field's name -> what its little boxes say
    if any(it.get("type") == T_SPINNER for it in raw):
        for it in raw:
            if it.get("type") == T_EDIT and date_parts(raw, it.get("name")):
                folded[" ".join(str(it["name"]).split())] = date_shown(date_parts(raw, it["name"]))
    box = None                                                    # a dialog that is open over the page: (its place in
    for i, it in enumerate(raw):                                  # the list, its rectangle); the last one is on top
        if it.get("dialog") and not it.get("offscreen"):
            l, t, r, b = it.get("rect") or (0, 0, 0, 0)
            if (r - l) * (b - t) >= 0.01 * max(1, (fr - fl) * (fb - ft)) and fl <= (l + r) / 2 <= fr and ft <= (t + b) / 2 <= fb:
                box = (i, (l, t, r, b))

    def beside_it(i: int, t: float, b: float) -> float | None:
        """Where on its line a text belongs that only a screen reader gets: at the thing its page lists next to it."""
        found = None
        for k in (*range(i + 1, i + 7), *range(i - 1, i - 7, -1)):
            if 0 <= k < len(raw) and not raw[k].get("offscreen") and (raw[k].get("type") == T_TEXT or raw[k].get("type") in ROLES):
                kl, kt, kr, kb = raw[k].get("rect") or (0, 0, 0, 0)
                if kr - kl >= 3 and fl <= (kl + kr) / 2 <= fr:
                    if min(b, kb) - max(t, kt) > 0:
                        return kl - 1 if k > i else kr + 1
                    found = kl if found is None else found
        return found

    for i, it in enumerate(raw):
        l, t, r, b = it.get("rect") or (0, 0, 0, 0)
        kind = it.get("type")
        name = clean(it.get("name"), 600 if kind == T_TEXT else limit_of(ROLES.get(kind, "")))
        if kind == T_EDIT and ADDRESS_BAR.match(name or ""):
            address = clean(it.get("value"), 300)
            continue
        if kind == T_TEXT and name and r < fl - 1000 and ft <= (t + b) / 2 <= fb:
            # A price is often drawn in pieces that are hidden from a screen reader, which gets it whole from a text far
            # off the page's left edge, on the same line. Without it the only price of an offer was the one crossed out.
            x = beside_it(i, t, b)
            near = " ".join(clean(raw[k].get("name"), 240) for k in range(max(0, i - 2), min(len(raw), i + 3)) if k != i).lower()
            if x is None or squeezed(name) in squeezed(near):
                continue
            it = {**it, "offscreen": False}
            l, r = x, x + 3
        if it.get("offscreen") or r - l < 3 or b - t < 3:
            continue
        if folded and kind in (T_SPINNER, T_BUTTON):              # the parts of a date field: the field itself is listed
            m = re.match(r"^(?:Show (?:local )?(?:date and time|date|time|month|week) picker|" + "|".join(DATE_PARTS) + r") (.+)$", name)
            if m and m[1] in folded:
                continue
        cx, cy = (l + r) / 2, (t + b) / 2
        if not (fl <= cx <= fr and ft <= cy <= fb):
            continue                                              # off the screen, or in the browser's toolbar
        if kind == T_EDIT and (it.get("password") or PRIVATE_FIELD.search(name or "")):
            private.append(name or "a password field")
            continue
        role = ROLES.get(kind)
        if role:
            unnamed = not name and role not in ROWS and role != "Textbox"      # a row without a name still holds things together
            if unnamed:
                name = label_beside(raw, i, role) if role in ("CheckBox", "RadioButton") else ""
                name = name or (f"(no name: {it['hint']})" if it.get("hint") else NO_NAME)
                if name == NO_NAME and role == "Link":
                    continue                                      # a picture that leads somewhere, and nothing says where
            value = folded.get(name) if kind == T_EDIT and name in folded else it.get("value")
            value = clean(value, 500 if kind == T_EDIT else 60) if kind in (T_EDIT, T_COMBO, T_SPINNER, T_SLIDER) else ""      # a draft is seen whole
            state = state_of(role, it.get("checked"))
            off = it.get("enabled") is False                      # greyed out: it is there, says something, and may wake up once the
            if off:                                               # form is filled in ("type 7, click Save" is one answer then)
                if unnamed or not name:
                    continue
                state = (state + ", " if state else "") + "greyed out"
            seen.append({"role": role, "name": name, "value": value, "says": it.get("says"),
                         "rect": (int(l), int(t), int(r), int(b)), "raw": i, "focus": bool(it.get("focus")),
                         "state": state, "full": clean(it.get("name"), 600), **({"unnamed": True} if unnamed else {}), **({"off": True} if off else {}),
                         **({"tip": it["hint"]} if it.get("hint") and not unnamed and sum(c.isalnum() for c in name) <= 2 else {}),
                         **({"options": it["options"]} if it.get("options") else {})})
        elif kind == T_TEXT and name:
            seen.append({"role": "", "name": name, "value": "", "rect": (int(l), int(t), int(r), int(b)), "raw": i,
                         "focus": False, "full": clean(it.get("name"), 600), "head": bool(it.get("head"))})

    inside: list[dict] = []
    if box is not None:                                           # what is in the box comes first, the page after it
        marked = any("in_dialog" in it for it in raw)

        def in_box(e: dict) -> bool:
            if marked:
                return bool(raw[e["raw"]].get("in_dialog"))
            x, y = (e["rect"][0] + e["rect"][2]) / 2, (e["rect"][1] + e["rect"][3]) / 2
            return e["raw"] > box[0] and box[1][0] <= x <= box[1][2] and box[1][1] <= y <= box[1][3]
        inside = [e for e in seen if in_box(e)]
        if inside:
            ids = {id(e) for e in inside}
            seen = inside + [e for e in seen if id(e) not in ids]

    # Cells that stand side by side are one row of a table, whether the system lists the row itself or, like Chrome on
    # Windows, only its cells (measured 21 Dec: every order came as three separate lines).
    beside: dict[int, tuple] = {}                                 # a cell's place in `seen` -> the rectangle of its row
    cells = [i for i, e in enumerate(seen) if e["role"] == "DataItem"]
    k = 0
    while k < len(cells):
        run = [cells[k]]
        for c in cells[k + 1:]:
            a, b = seen[run[-1]]["rect"], seen[c]["rect"]
            if abs(a[1] - b[1]) > 4 or abs(a[3] - b[3]) > 4 or b[0] < a[2] - 6:
                break
            run.append(c)
        if len(run) > 1:
            whole = (seen[run[0]]["rect"][0], min(seen[c]["rect"][1] for c in run), seen[run[-1]]["rect"][2], max(seen[c]["rect"][3] for c in run))
            beside.update({c: whole for c in run})
        k += len(run)

    # A row that holds things of its own (a search result with its links and buttons) is not the thing to click:
    # what is inside it is. A row with nothing usable inside (a file in a list, an option in a menu) stays.
    inner = [e for e in seen if e["role"] in INNER]

    def holds_another(e: dict) -> bool:
        l, t, r, b = e["rect"]
        area = (r - l) * (b - t)
        for o in inner:
            if o is e:
                continue
            ol, ot, o_r, ob = o["rect"]
            inside = l <= (ol + o_r) / 2 <= r and t <= (ot + ob) / 2 <= b
            smaller = (o_r - ol) * (ob - ot) < area or (o["role"] not in ROWS and (o_r - ol) * (ob - ot) <= area * 1.05)
            if inside and smaller:                             # a link as large as its row: the link is the thing
                return True
        return False

    def say(line: str, of: int = 0, at: tuple | None = None) -> None:
        nonlocal cut, side
        if len(lines) < max_lines:
            if not of:                                            # not in a row: what stands to the right of the one before it on
                b4 = run_at.get("at")                             # the same line, or inside it, belongs with it ("Tax", "$0.00")
                near = b4 and at and min(b4[3], at[3]) - max(b4[1], at[1]) >= 0.6 * min(b4[3] - b4[1], at[3] - at[1])
                if near and (at[0] >= b4[2] - 4 or at[2] <= b4[2] + 4 and at[0] >= b4[0] - 4 and line.startswith("  ")):
                    at = (b4[0], at[1], max(b4[2], at[2]), at[3])
                else:
                    side -= 1
            run_at["at"] = at
            lines.append(line)
            marks.append(of or side)
        else:
            cut = True

    def own_words(i: int, e: dict) -> str:
        """What a row says that nothing listed inside it says. A row's name is its contents run together; a
        search result's is said again by its links, its prices and its buttons, but a table cell that holds
        only a footnote link ("8,980 ft (2,737.1 m) [2]") says its value nowhere else. Returned only when most
        of the row's words are like that, so a list that already reads well stays as it is."""
        rest = e.get("full") or ""
        idx = [k for k, ch in enumerate(rest) if not ch.isspace()]
        sq = "".join(rest[k] for k in idx)
        total = sum(ch.isalnum() for ch in sq)
        if total < 2:
            return ""
        l, t, r, b = e["rect"]
        covered, pos = bytearray(len(sq)), 0
        for o in seen[i + 1: i + 81]:                             # what is inside the row, in the page's order
            ol, ot, o_r, ob = o["rect"]
            if not (l <= (ol + o_r) / 2 <= r and t <= (ot + ob) / 2 <= b):
                continue
            n = "".join((o.get("full") or "").split())
            if not n:
                continue
            free, said, k = -1, False, sq.find(n)
            while k >= 0:
                taken = sum(covered[k:k + len(n)])
                if taken == 0 and (free < 0 or (free < pos <= k)):
                    free = k                                      # the first free place, or better the first after
                said = said or taken == len(n)                    # the one before it
                k = sq.find(n, k + 1)
            if free >= 0 and not (said and free < pos):
                covered[free:free + len(n)] = b"\x01" * len(n)
                pos = free + len(n)
        parts, a, left = [], None, 0
        for k in range(len(sq) + 1):
            is_free = k < len(sq) and not covered[k]
            if is_free and a is None:
                a = k
            if not is_free and a is not None:
                piece = rest[idx[a]: idx[k - 1] + 1].strip(" ,;:|·•-–—")
                count = sum(ch.isalnum() for ch in piece)
                if count >= 2:
                    parts.append(piece)
                    left += count
                a = None
        return clean(" … ".join(parts), 140) if left * 2 >= total else ""

    # Text that only repeats the thing it sits in (a link's own words) is dropped; so is a thing listed twice. The same words
    # at another place are another fact: "Shipping $0.00, Tax $0.00" had lost its second price (21 Dec).
    things, lines, last = [], [], []                              # `last`: (what was said, where, the kind of thing) of late

    def again(key: str, e: dict) -> bool:
        x, y = (e["rect"][0] + e["rect"][2]) / 2, (e["rect"][1] + e["rect"][3]) / 2
        for n, (l, t, r, b), role in last[-6:]:
            if (n == key if len(n) < 3 or len(key) < 3 else key in n or (n in key and len(n) * 5 >= len(key) * 4)) and \
                    ((l - 4 <= x <= r + 4 and t - 4 <= y <= b + 4) or (role in LABELLED and n == key)):
                return True
        return False
    marks: list[int] = []                                         # for each line, the row it is of (0: none)
    side, run_at = 0, {}                                      # the lines of the page that are no rows, counted down from -1
    row, rows, cut, boxed = None, 0, False, None                  # the row being listed; how many there were; is the list cut,
    if inside:                                                    # and was that of the box itself
        say(BOX)
    for at, e in enumerate(seen):
        if inside and at == len(inside):
            boxed = cut
            say(BEHIND)
            row, last = None, []
            max_lines, max_things = min(max_lines, len(lines) + 70), min(max_things, len(things) + 50)
        if row is not None:
            l, t, r, b = row["rect"]
            if not (l <= (e["rect"][0] + e["rect"][2]) / 2 <= r and t <= (e["rect"][1] + e["rect"][3]) / 2 <= b):
                row = None                                        # past the end of that row
        if row is None and at in beside:
            row, rows = {"rect": beside[at], "role": "DataItem"}, rows + 1
            say(ITEM, rows)
        if e["role"] in ROWS and holds_another(e):
            cell = row is not None and e["role"] == row["role"] == "DataItem" and \
                (e["rect"][3] - e["rect"][1]) * 2 >= row["rect"][3] - row["rect"][1]
            if not cell:                                          # a cell with a link in it is a part of its row; a table
                row, rows = e, rows + 1                           # inside a table (an old page's layout) has its own rows
                say(ITEM, rows)
            own = own_words(at, e)                                # a cell's value that only the cell itself says
            if own and not again(own.lower(), e):
                say(f"  · {own}", rows, e["rect"])
                last.append((own.lower(), e["rect"], ""))
            continue
        if e["role"] in ROWS and not e["name"]:                   # nothing in it and nothing to call it by
            continue
        of = rows if row is not None else 0
        key = e["name"].lower()
        if not e["role"]:
            if again(key, e) or (len(key) < 3 and not key.isalnum()):     # "2" in a quantity column says something, "|" does not;
                continue                                          # a longer text that only holds a name listed before
                #                                                   ("Orders", "Seven orders are waiting.") says more
            say(f'  # {e["name"]}' if e.get("head") else f'  · {e["name"]}', of, e["rect"])
            last.append((key, e["rect"], ""))
            continue
        dup = next((x for x in things[-8:] if x["role"] == e["role"] and x["name"] == e["name"]
                    and abs(x["rect"][0] - e["rect"][0]) < 6 and abs(x["rect"][1] - e["rect"][1]) < 6), None)
        if dup or len(things) >= max_things or len(lines) >= max_lines:
            cut = cut or not dup
            continue                                              # a thing whose line is not shown gets no number
        e["id"] = first_id + len(things)
        if inside and at >= len(inside):
            e["behind"] = True                                    # behind the box that is open over the page
        things.append(e)
        say(f'{e["id"]} {e["role"]} "{e["name"]}"' + (f' = "{e["value"]}"' if e["value"] else "")
            + (f' ({e["state"]})' if e.get("state") else "") + (f' ({e.pop("tip")})' if e.get("tip") else "") + (" (has the keyboard)" if e["focus"] else "")
            + (f' (choices: {clean(" / ".join(e["options"]), 200)})' if e.get("options") else "")
            + "".join(f" | {clean(v)}" for v in (e.pop("says", None) or [])[:8]), of, e["rect"])
        last.append((key, e["rect"], e["role"]))
        if e["value"]:
            last.append((e["value"].lower(), e["rect"], ""))      # a drawn list says its choice again as a text inside it
    lines = rows_on_lines(lines, marks)
    while lines and lines[-1] == BEHIND:
        lines.pop()
    if cut if boxed is None else boxed:
        lines.append(MORE)
    for e in things:
        e.pop("full", None)
    return {"things": things, "lines": lines, "private": private, "address": address}


DRAWN = ["docs.google.com/spreadsheets/", "docs.google.com/document/", "excel.cloud.microsoft/"]


def drawn(look: dict) -> bool:
    """A document whose cells or text are drawn as a picture, or listed by their place only: no list says what is in it."""
    at = re.sub(r"(?i)^https?://(?:www\.)?", "", str(look.get("address") or "")).lower()
    return look.get("exe") == "excel.exe" or bool(look.get("browser") and at.startswith(tuple(DRAWN)))


def chrome_default() -> bool:
    """True when the person's default browser for web addresses is Chrome (Windows' own setting)."""
    try:
        import winreg
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                             r"Software\Microsoft\Windows\Shell\Associations\UrlAssociations\https\UserChoice")
        prog = str(winreg.QueryValueEx(key, "ProgId")[0] or "")
    except Exception:  # noqa: BLE001 - not known: the computer's own way of opening the browser is used
        return False
    return prog.lower().startswith("chromehtml")


HERE = re.compile(r"(?i)^(localhost|\d{1,3}(\.\d{1,3}){3}|\[[0-9a-f:]+\]|[a-z0-9-]+|.*\.(test|local|localhost|lan|home|internal))$")


def full_address(url: str) -> str:
    """The address as it is typed: a site on the internet with https, one in the house (this computer, a router, a
    printer, a server being built: localhost:3000, 192.168.1.1) with http, which is all most of them speak. One bare
    word is left as it is: the browser looks it up."""
    url = str(url or "").strip()
    if "://" in url or (re.fullmatch(r"[\w-]+", url) and url.lower() != "localhost"):
        return url
    place = re.split(r"[/?#]", url, maxsplit=1)[0]
    host = re.sub(r":\d+$", "", place)
    return ("http://" if HERE.match(host) and not place.endswith(":443") else "https://") + url


def plain_address(address: str) -> tuple[str, str] | None:
    """(the site, the path) of a web address, the same for what the address bar shows (no https, no www) and for what
    the page says of itself. None for anything else: words being typed there, a page of the browser's own, a file."""
    from urllib.parse import unquote, urlparse
    a = str(address or "").strip()
    if not a or re.search(r"\s", a) or (not re.match(r"(?i)https?://", a) and re.match(r"(?i)[a-z][a-z0-9+.-]*:(?!\d)", a)):
        return None
    try:
        u = urlparse(a if "://" in a else "https://" + a)
        host, port = (u.hostname or "").lower(), u.port
    except ValueError:
        return None
    host = host[4:] if host.startswith("www.") else host
    if not host or ("." not in host and host != "localhost"):
        return None
    return host + (f":{port}" if port else ""), unquote(u.path).rstrip("/")


def another_page(address: str, own: str) -> bool:
    """The address bar names one page and the page that can be read says it is another. A typed address stands in the bar
    at once, and until its page has come the one before it is still there to be read (21 Dec: it was read as the new
    page, and the clicks went nowhere)."""
    a, b = plain_address(address), plain_address(own)
    if b is None:                                                 # the empty page a new tab opens with
        return a is not None and bool(re.match(r"(?i)^(about:blank$|[a-z]+:/*new-?tab)", str(own or "")))
    return a is not None and a != b


def page_in_front(pages: list[dict], address: str, title: str) -> dict | None:
    """Which of the pages a browser window offers for reading is the one in front: {"area", "own" (its address), "name"}.
    The largest, unless there are several of about that size (two tabs side by side, or one that is only just
    leaving): then the one the address bar names, or the one the window is titled after."""
    if not pages:
        return None
    big = [p for p in pages if p["area"] >= 0.3 * max(x["area"] for x in pages)]
    if len(big) > 1:
        at = plain_address(address)
        for p in big:
            if at is not None and plain_address(p["own"]) == at:
                return p
        for p in big:
            if p["name"] and str(title or "").startswith(p["name"]):
                return p
    return max(big, key=lambda p: p["area"])


def chrome_at(address: str, *, popen=None, local_app_data: str | None = None, is_default=None) -> bool:
    """Start the person's Chrome straight into the profile they used last, at `address`. With several profiles
    Chrome otherwise opens its profile picker first (21 Dec, Franco's order: two steps and 9 s lost picking the
    profile and loading the page again). Reads only which profile was used last from Chrome's "Local State".
    False, and nothing started, when Chrome is not the default browser or the profile is not known."""
    import json
    import os
    import subprocess
    from pathlib import Path
    is_default = is_default or chrome_default
    if not is_default():
        return False
    base = Path(local_app_data if local_app_data is not None else os.environ.get("LOCALAPPDATA", ""))
    data = base / "Google" / "Chrome" / "User Data"
    exe = next((p for p in (Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Google/Chrome/Application/chrome.exe",
                            Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Google/Chrome/Application/chrome.exe",
                            base / "Google/Chrome/Application/chrome.exe") if p.is_file()), None)
    try:
        state = json.loads((data / "Local State").read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return False
    prof = state.get("profile") or {}
    last = prof.get("last_used") or next(iter(prof.get("last_active_profiles") or []), None)
    if not exe or not last or not re.match(r"^[\w .-]{1,60}$", str(last)) or not (data / str(last)).is_dir():
        return False
    try:
        (popen or subprocess.Popen)([str(exe), f"--profile-directory={last}", address], close_fds=True)
    except Exception:  # noqa: BLE001
        return False
    return True


def fingerprint(look: dict) -> str:
    """Changes when the page changes: the title, the address and the names on it (not their numbers)."""
    import hashlib
    body = "|".join([str(look.get("title")), str(look.get("address"))]
                    + [f'{t["role"]}:{t["name"]}:{t["value"]}:{t.get("state") or ""}'      # a box that gets ticked
                       for t in look.get("things") or [] if not t.get("below")])           # is a change too
    return hashlib.sha1(body.encode("utf-8", "replace")).hexdigest()[:16]


def describe(look: dict) -> str:
    """The text the model reads for one look."""
    out = [f'Program in front: {look.get("app") or "unknown"}', f'Window title: {clean(look.get("title"), 120)}']
    if look.get("browser"):
        out.append(f'Address: {clean(look.get("address"), 180) or "(not readable)"}')
    if look.get("private"):
        out.append("Fields here that only the person may fill in (not offered to you): "
                   + "; ".join(sorted(set(look["private"]))[:6]))
    if look.get("hidden"):
        out.append("The browser is not showing its page (its window is covered, or the screen is off), so it cannot be read.")
        return "\n".join(out)
    if look.get("loading"):
        out.append("The page cannot be read yet: it is still loading.")
        return "\n".join(out)
    where = page_position(look.get("scroll"), "This page" if not look.get("pane") else
                          "The main part of this page" if look.get("browser") else "The main part of this window")
    if where:
        out.append(where)
    if look.get("windows"):
        out.append("Other programs open now: " + ", ".join(look["windows"][:12]))
    out.append("On the screen now, in the page's own order (a number is a thing you can use; a line with · is text, # a heading; what stands side by side "
               "is on one line with | between; a line that starts with — is one row of a list or a table; a longer row is a block that starts with "
               f'"{ITEM}"):')
    out += look.get("lines") or ["(nothing readable)"]
    return "\n".join(out)


def _said(ln: str) -> str:
    """One line of a look as it is kept in mind: without the numbers, and without the kinds that only say "this can be clicked"."""
    def part(x: str) -> str:
        m = re.match(r'^(?:\d+ )?(?:([A-Z]\w+) )?"(.*)"(.*)$', x)
        if not m:
            return re.sub(r"^[·] ", "", x)
        return m[2] + m[3] if m[1] in (None, "Link", "DataItem", "ListItem", "Tab", "MenuItem", "TreeItem") else f'{m[1]} "{m[2]}"{m[3]}'
    return " | ".join(part(x) for x in re.sub(r"^(?:— |\| )", "", ln.strip()).split(" | "))


def words_of_page(look: dict) -> list[str]:
    """The lines of a look, in short: what stays in mind of a page once another one is shown."""
    return [_said(ln) for ln in look.get("lines") or [] if ln not in (ITEM, END, BOX, BEHIND, BELOW, ABOVE, PAPER)]


def furniture(look: dict) -> set[str]:
    """The plain links, buttons and empty boxes of a look, as `words_of_page` gives them. When two pages both have one, it is
    the site's own menu and tells nothing about either. A text, a row or a field with something in it is never that: the
    "Payment terms: Net 30" of one vendor was dropped because the next vendor's page said the same, and the vendor went into
    the sheet without terms (21 Dec)."""
    return {_said(ln) for ln in look.get("lines") or []
            if re.match(r'^\d+ (?:Link|Button|SplitButton|Tab|MenuItem|Textbox|ComboBox|Image) "[^"]*"$', ln.strip())}


def news(before: list[str], look: dict, limit: int = 220) -> str:
    """What stands on the screen now and did not before a step, in few words: texts and what rows say, not the buttons.
    A window goes on showing the same title while what it says changes (a file's size once it is chosen, "Saved",
    a total), and without this it was forgotten with the next click (21 Dec). A menu that opened is told with its entries:
    one stood there twice, unnoticed, while the model looked for a way to choose several files at once."""
    def plain(ln: str) -> str:                                    # without the numbers, which change with every look
        return clean(re.sub(r'(?<![\w"])\d+ (?:[A-Z]\w+ )?(?=")', "", re.sub(r"^\s*(?:[·#|]|—) ", "", ln)).replace(" (has the keyboard)", ""), 90)

    def entries(lines) -> list[str]:
        return [m[1] for ln in lines for m in [re.match(r'\d+ MenuItem "([^"]+)"', ln)] if m]
    was, out, room = {plain(x) for x in before}, [], limit
    menu = [n for n in entries(look.get("lines") or []) if n not in entries(before)]
    if menu:
        out = [clean("a menu opened: " + ", ".join(menu[:9]), 150)]
        room -= len(out[0]) + 3
    for ln in look.get("lines") or []:
        if ln in (ITEM, END, BOX, BEHIND, BELOW, ABOVE, PAPER) or not re.match(r"^\s*(?:[·#|]|—) ", ln):
            continue
        words = plain(ln)
        if words and words not in was and words not in out and len(words) + 3 <= room:
            out.append(words)
            room -= len(words) + 3
    return " | ".join(out)


def broken(look: dict) -> str:
    """What the browser itself says when a page could not be opened ("This site can't be reached (DNS_PROBE_FINISHED_NXDOMAIN)"),
    or "" for any other page."""
    if not look.get("browser") or not re.match(r"(?i)^(?:(?:chrome|edge)-error:|chromewebdata|about:(?:net|cert)error)",
                                               str(look.get("own") or "") or str(look.get("address") or "")):
        return ""
    lines = [ln.strip(" ·#") for ln in look.get("lines") or []]
    code = next((m[0] for ln in lines for m in [re.search(r"\b(?:ERR|DNS)_[A-Z_]{4,}\b", ln)] if m), "")
    says = next((ln for ln in lines if ln and not ln.startswith("—") and not ln[0].isdigit()), "The page did not open")
    return clean(says, 80) + (f" ({code})" if code else "")


def cut_off(rect: tuple, pane: tuple) -> bool:
    """The edge of the part that scrolls cuts through this thing, and its middle lies on the far side of it."""
    l, t, r, b = rect
    if not pane[0] <= (l + r) / 2 <= pane[2]:
        return False
    mid = (t + b) / 2
    return (t < pane[3] - 1 < b - 1 and mid > pane[3]) or (t + 1 < pane[1] + 1 < b and mid < pane[1])


def joined(rows: list[str], new: list[str]) -> list[str]:
    """The next screen of a list put after what was read of it: the rows at its top that were the last ones before are not
    taken twice, while two rows that say the same both stay."""
    for n in range(min(len(rows), len(new)), 0, -1):
        if rows[-n:] == new[:n]:
            return rows + new[n:]
    last = rows[-60:]
    return rows + [r for r in new if r not in last]


def silent_rows(raw: list[dict]) -> bool:
    """A row of a table that has no name, no cells and no words in it: Chrome on Windows leaves out what stands in a row that is not
    made of cells, unless its whole tree is asked for (a list of mails came as "Select, Select, Select")."""
    rows = [it for it in raw if it.get("type") in (T_DATAITEM, T_LISTITEM, T_TREEITEM) and not str(it.get("name") or "").strip() and not it.get("offscreen")][:12]
    for row in rows:
        l, t, r, b = row["rect"]
        if b - t < 8 or r - l < 40:
            continue
        if not any(it is not row and it.get("type") in (T_TEXT, T_DATAITEM, T_LISTITEM, T_LINK) and str(it.get("name") or "").strip()
                   and l <= (it["rect"][0] + it["rect"][2]) / 2 <= r and t <= (it["rect"][1] + it["rect"][3]) / 2 <= b for it in raw):
            return True
    return False


def near_above(raw: list[dict], top: float, back: float, most: int = 160) -> list[dict]:
    """Of what lies above the screen, the part nearest to it: a list that has been scrolled for long does not come along
    whole each time."""
    while len(raw) > most and back > 60:
        back *= 0.6
        raw = [r for r in raw if r["rect"][1] > top - back]
    return raw


def add_part(look: dict, raw: list[dict], frame: tuple, mark: str, max_things: int, max_lines: int) -> None:
    """What lies outside the screen, arranged and added to a look: its numbers go on from those of the screen."""
    if not raw:
        return
    got = arrange(raw, frame, max_things=max_things, max_lines=max_lines, first_id=len(look["things"]) + 1)
    if not got["things"]:
        return
    base = len(look["raw"])
    for t in got["things"]:
        t["raw"] += base
        t["below"] = True                                         # off the screen, whichever way: a click scrolls first
    look["raw"] = look["raw"] + raw
    look["things"] = look["things"] + got["things"]
    look["lines"] = look["lines"] + [mark] + got["lines"]
    look["private"] = look["private"] + got["private"]


def readable(look: dict) -> bool:
    """False while a browser page is still arriving (no page yet, or a page with nothing on it that is not a
    blank page by its address)."""
    if look.get("loading"):
        return False
    if not look.get("browser") or look.get("lines"):
        return True
    return bool(re.match(r"(?i)^(about:|chrome://newtab|edge://newtab|$)", str(look.get("address") or "")))


def page_position(scroll: dict | None, what: str = "This page") -> str:
    """"This page is about 6 screens long; the screen shows screen 2." from what the page says about its own
    scrolling ({"at": percent scrolled, "view": percent of the page that fits on the screen}), or "" when unknown."""
    try:
        view, at = float(scroll["view"]), float(scroll["at"])
    except (TypeError, KeyError, ValueError):
        return ""
    if not (0 < view < 99.5) or not (0 <= at <= 100):
        return ""
    screens = 100.0 / view
    total = max(2, round(screens))
    now = 1 if at < 1 else total if at > 99 else max(1, round(1 + at / 100.0 * (screens - 1)))
    return (f"{what} is about {total} screens long; the screen shows screen {now}"
            + (" (the top)." if at < 1 else " (the bottom)." if at > 99 else "."))


def notches_for(amount: float, view_height: float, scale: float = 1.0, browser: bool = True) -> int:
    """How many wheel notches move the page by `amount` screenfuls, a little less than a whole screen each so
    nothing is skipped. One notch moves a web page 100 points; other windows about three lines."""
    per_notch = (100.0 if browser else 60.0) * max(0.5, float(scale or 1.0))
    return max(1, min(40, int(max(0.1, float(amount)) * 0.85 * max(200.0, float(view_height)) / per_notch)))


_COM = __import__("threading").local()


def com_here() -> bool:
    """UI Automation is COM, and COM has to be switched on in every thread that uses it. Voice mode runs each
    request in a thread of its own, so every look begins with this (it costs nothing the second time). Call it
    once from the program's main thread as well: the thread that lives longest keeps COM alive for the others."""
    if getattr(_COM, "on", False):
        return True
    if sys.platform != "win32":
        return False
    try:
        if "comtypes" not in sys.modules and not hasattr(sys, "coinit_flags"):
            sys.coinit_flags = 0                         # multithreaded: read by comtypes when it is first imported
        import warnings
        warnings.filterwarnings("ignore", message="Apply externally defined coinit_flags", category=UserWarning)
        import comtypes
        try:
            comtypes.CoInitializeEx(comtypes.COINIT_MULTITHREADED)
        except OSError:
            pass                                         # this thread already has COM in another mode: it works
        _COM.on = True
        return True
    except Exception:  # noqa: BLE001
        return False


class Sight:
    """Windows: looks at the window in front through UI Automation and acts in it with real input."""

    def __init__(self, api=None):
        if sys.platform != "win32":
            raise RuntimeError("see_win.Sight is the Windows part; this system has its own")
        com_here()                                       # before pywinauto: importing it already makes a COM object, in this
        from pywinauto.uia_defines import IUIA           # very thread (21 Dec: every typed request failed on that, and a spoken
        from . import desktop_cmd                        # one worked only because the open microphone keeps COM alive)
        self.api = api or desktop_cmd.DeskApi()
        self.uia = IUIA().iuia
        self.cache = self.uia.CreateCacheRequest()
        for p in (P_RECT, P_TYPE, P_NAME, P_FOCUS, P_ENABLED, P_AID, P_CLASS, P_HELP, P_PASSWORD, P_OFFSCREEN, P_VALUE, P_SELECTED, P_TOGGLE, P_READONLY):
            self.cache.AddProperty(p)
        self.newer = []
        for p in (P_DIALOG, P_HEADING):                           # newer Windows only
            try:
                self.cache.AddProperty(p)
                self.newer.append(p)
            except Exception:  # noqa: BLE001
                pass
        self.whole = self.cache.Clone()                           # the same, with the parts a page's own roles hide (`silent_rows`)
        self.whole.TreeFilter = self.uia.RawViewCondition
        self.on_screen = self.uia.CreatePropertyCondition(P_OFFSCREEN, False)
        self.is_document = self.uia.CreatePropertyCondition(P_TYPE, T_DOCUMENT)
        self.is_reload = self.uia.CreatePropertyCondition(P_CLASS, "ReloadButton")
        self._reload: dict = {}                                   # a browser window's Reload button, once found
        self.last: dict | None = None
        self._doc = None                                          # the page of the last look (a browser's document)
        self._slow_page = ""                                      # a page whose whole list took too long to read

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
        kind = int(prop(P_TYPE, 0) or 0)

        def has(pid):
            """The property only where the thing really has it (a plain button has no "on" or "off")."""
            try:
                v = el.GetCachedPropertyValueEx(pid, True)
            except Exception:  # noqa: BLE001
                return None
            return v if isinstance(v, (bool, int)) else None

        checked = None
        if kind in (T_RADIO, T_CHECK, T_BUTTON, T_TAB, T_LISTITEM, T_TREEITEM, T_DATAITEM, T_MENUITEM):
            chosen, ticked = has(P_SELECTED), has(P_TOGGLE)
            if kind == T_RADIO:
                checked = bool(chosen) if chosen is not None else (ticked == 1 if ticked is not None else None)
            elif kind in (T_CHECK, T_BUTTON):
                checked = (ticked == 1) if ticked is not None else None
            elif chosen:
                checked = True
        more = {}
        newer = getattr(self, "newer", ())
        if P_DIALOG in newer and prop(P_DIALOG, False) is True:
            more["dialog"] = True
        if P_HEADING in newer and kind == T_TEXT and isinstance(prop(P_HEADING, 0), int) and 80051 <= prop(P_HEADING, 0) <= 80059:
            more["head"] = True
        name = str(prop(P_NAME, "") or "")
        if NO_PICTURE.match(name):
            name = ""
        if not name.strip() and kind in (T_EDIT, T_COMBO):
            name = words_of_id(prop(P_AID, ""))
        if kind in ROLES and kind not in (T_EDIT, T_LISTITEM, T_DATAITEM, T_TREEITEM) and sum(c.isalnum() for c in name) <= 2:
            more["hint"] = hint_of(prop(P_HELP, ""), prop(P_AID, ""), prop(P_CLASS, ""))
        if kind == T_EDIT and prop(P_READONLY, False) is True:
            more["readonly"] = True
        return {**more, "type": kind, "name": name,
                "value": value if isinstance(value, str) else "", "rect": rect, "offscreen": bool(prop(P_OFFSCREEN, False)),
                "enabled": bool(prop(P_ENABLED, True)), "password": bool(prop(P_PASSWORD, False)),
                "focus": bool(prop(P_FOCUS, False)), "checked": checked, "el": el}

    def _all(self, root, scope: int = 4, whole: bool = False) -> list[dict]:
        arr = root.FindAllBuildCache(scope, self.on_screen, self.whole if whole else self.cache)
        return [self._raw(arr.GetElement(i)) for i in range(arr.Length)]

    def _pictures(self, raw: list[dict], most: int = 14) -> None:
        """Buttons that say nothing at all: the picture in them may have a telling name in the page ("icon-trash")."""
        for it in raw:
            if most and it["type"] in (T_BUTTON, T_SPLIT, T_MENUITEM) and not it["name"].strip() and not it.get("hint") and not it["offscreen"]:
                most -= 1
                try:
                    kid = self.uia.RawViewWalker.GetFirstChildElementBuildCache(it["el"], self.cache)
                    if kid:
                        it["hint"] = hint_of(kid.GetCachedPropertyValue(P_HELP), str(kid.GetCachedPropertyValue(P_NAME) or ""), str(kid.GetCachedPropertyValue(P_CLASS) or ""))
                except Exception:  # noqa: BLE001 - it stays a button without a name
                    pass

    def look(self, tries: int = 4) -> dict:
        """One look at the window in front. Never raises: a window that cannot be read gives an empty list."""
        t0 = time.perf_counter()
        com_here()
        w = self.front()
        if w is None:
            self.last = {"app": "Desktop", "title": "", "hwnd": 0, "browser": False, "address": "", "things": [],
                         "lines": [], "private": [], "raw": [], "ms": 0, "frame": (0, 0, 0, 0)}
            return self.last
        from .desktop_cmd import exe_base
        exe = exe_base(w.get("exe") or "") + ".exe"
        browser = exe in BROWSERS
        title = ""
        look: dict = {}
        for attempt in range(max(1, tries)):
            raw, top, frame, pane, paper, boxed, whole = [], None, (0, 0, 0, 0), None, [], False, False
            self._doc = None
            try:
                title = self.api.title_of(int(w["hwnd"]))
            except Exception:  # noqa: BLE001
                pass
            try:
                root = self.uia.ElementFromHandleBuildCache(int(w["hwnd"]), self.cache)
                rc = root.CachedBoundingRectangle
                frame = (rc.left, rc.top, rc.right, rc.bottom)
                work = self._work_area(int(w["hwnd"]))            # what is under the taskbar or off the monitor
                if work:                                          # cannot be clicked, so it is not offered
                    frame = (max(frame[0], work[0]), max(frame[1], work[1]), min(frame[2], work[2]), min(frame[3], work[3]))
                doc, scroll, busy, own, coming = None, None, False, "", False
                if browser:
                    raw = self._toolbar(root)                     # the address; the browser's own buttons and tabs
                    at = clean(raw[0]["value"], 300) if raw else ""      # are never listed: the page is worked in
                    busy = self._busy(root, int(w["hwnd"]))
                    doc, own, name = self._page(root, int(w["hwnd"]), at, title)
                    if doc is not None and another_page(at, own):       # what can be read is still the page before it
                        if busy:
                            doc, coming = None, True
                        elif attempt < tries - 1 and not (name and title.startswith(name)):
                            time.sleep(0.3)                       # the new one has come and is not listed yet
                            continue
                    elif doc is None and attempt < (1 if busy else tries - 1):   # a browser lists a page's contents only
                        self._wake(int(w["hwnd"]))                # once an assistive program has asked: ask, and look
                        time.sleep(0.4)                           # again
                        continue
                    self._doc = doc
                    if doc is not None:
                        top = doc.CachedBoundingRectangle.top
                        seen = self._all(doc, 4)
                        whole = silent_rows(seen)
                        raw = raw + (self._all(doc, 4, whole=True) if whole else seen)
                        self._pictures(raw)
                        scroll = self._scroll_info(doc)
                        if scroll is None:                        # the page stands still: does a part of it scroll?
                            pane = self._pane(doc, (frame[0], max(frame[1], top), frame[2], frame[3]), f"{w['hwnd']} {at}")
                else:
                    raw = self._inside(int(w["hwnd"]))
                    if raw is None:
                        raw = of_a_program(self._all(root, 4), frame)
                        paper = self._paper(raw, frame)
                        pane = self._pane(root, frame, f"{w['hwnd']} {title}") if not paper else None
                for h in reversed(self._boxes_over(int(w["hwnd"]), "#32770" if browser else "")):      # the one on top last
                    raw, frame, box, at_box = self._with_box(h, raw, frame, work)
                    if box is not None:
                        boxed, top, pane = True, None, self._pane(box, at_box, f"box {h}")
            except Exception as exc:  # noqa: BLE001 - a window mid-change: look again
                look = {"error": f"{type(exc).__name__}"}
                time.sleep(0.25)
                continue
            if pane:
                scroll = {"at": pane["at"], "view": pane["view"]}
                for it in raw:                                    # a row the pane's edge cuts through the middle is not on
                    if cut_off(it["rect"], pane["rect"]):         # the screen: a click there would hit what lies beside it
                        it["offscreen"] = True
            got = arrange(raw, frame, top=top)
            view = (frame[0], max(frame[1], top) if top is not None else frame[1], frame[2], frame[3])
            look = {"app": self.api.label(w) or exe_base(exe) or "a window", "exe": exe, "title": title,
                    "hwnd": int(w["hwnd"]), "browser": browser, "frame": frame, "view": view, "raw": raw,
                    "page": doc is not None, "loading": bool(browser and doc is None), "scroll": scroll,
                    "busy": busy, "own": own, "scale": self._scale(int(w["hwnd"])), **({"pane": pane["rect"]} if pane else {}),
                    **({"boxed": True} if boxed else {}), **({"whole": True} if whole else {}), **got}
            if not browser and paper:
                look["lines"] = look["lines"] + [PAPER] + paper
            if coming:
                break
            if browser and doc is None and not busy:              # a browser stops listing a page it is not
                pages = self._page_windows(int(w["hwnd"]), visible_only=False)   # showing: covered, or the screen is off
                look["hidden"] = bool(pages) and not self._page_windows(int(w["hwnd"]))
            if got["things"] or not browser or attempt >= min(2, tries - 1):
                break
            time.sleep(0.35)                                      # the page is there, its list is still being made
        look.setdefault("things", []); look.setdefault("lines", []); look.setdefault("private", [])
        look.setdefault("address", ""); look.setdefault("raw", []); look.setdefault("app", "a window")
        look.setdefault("title", ""); look.setdefault("browser", browser); look.setdefault("hwnd", int(w["hwnd"]))
        look["ms"] = int((time.perf_counter() - t0) * 1000)
        self.last = look
        return look

    def _boxes_over(self, hwnd: int, cls: str = "") -> list[int]:
        """The boxes of its own that are open over a window, the one with the keyboard first: a message over "Save as" over
        Notepad. `cls`: only boxes of that kind (for a browser the system's own ones: the file to attach to a mail)."""
        out: list[int] = []
        try:
            at = int(self.api.foreground() or 0)
            for _ in range(6):
                if at == hwnd:
                    return out
                it = (self.api.describe(at) if at and hasattr(self.api, "describe") else None) or {}
                if not it.get("owner"):
                    return []                                     # what has the keyboard is not this window's
                if not cls or it.get("cls") == cls:
                    out.append(at)
                at = int(it["owner"])
        except Exception:  # noqa: BLE001
            pass
        return []

    def _with_box(self, h: int, raw: list[dict], frame: tuple, work: tuple | None) -> tuple:
        """The list with a box that is open over the window. Most are in the window's own list already, but reach beyond its
        edges (the "Open" button of a file box was left out: it lies to the right of a small Notepad); some are not in it
        (21 Dec: "Are you sure you want to cancel all transfers?" over File Explorer's box; nine clicks went into it unseen).
        Returns (list, the frame around both, the box, its rectangle); the box is None when it shows nothing."""
        root = self.uia.ElementFromHandleBuildCache(h, self.cache)
        rc = root.CachedBoundingRectangle
        rect = whole = (rc.left, rc.top, rc.right, rc.bottom)
        if work:
            rect = (max(rect[0], work[0]), max(rect[1], work[1]), min(rect[2], work[2]), min(rect[3], work[3]))
        if rect[2] - rect[0] < 20 or rect[3] - rect[1] < 20:
            return raw, frame, None, None
        listed = any(r.get("dialog") and all(abs(x - y) <= 12 for x, y in zip(r["rect"], whole)) for r in raw)
        own = [] if listed else of_a_program(self._all(root, 4), rect)      # read once: a file box takes half a second
        have = {(r["type"], r["name"], tuple(r["rect"])) for r in raw}
        if own and 2 * sum((r["type"], r["name"], tuple(r["rect"])) in have for r in own) < len(own):
            raw = raw + [{**self._raw(root), "rect": rect, "dialog": True, "offscreen": False}] + own
        return raw, (min(frame[0], rect[0]), min(frame[1], rect[1]), max(frame[2], rect[2]), max(frame[3], rect[3])), root, rect

    def _paper(self, raw: list[dict], frame: tuple, most: int = 2600) -> list[str]:
        """What stands in the document in front (Notepad, Word) as far as the screen shows it, with the cursor in its place.
        Without it the model wrote blind: a word that arrived wrong was saved, a line was put after an empty one
        (21 Dec). 2 ms in Notepad."""
        def area(r):
            return max(0, r["rect"][2] - r["rect"][0]) * max(0, r["rect"][3] - r["rect"][1])
        docs = [r for r in raw if r["type"] in (T_DOCUMENT, T_EDIT) and not r.get("password") and r.get("el") is not None
                and area(r) >= 0.25 * max(1, (frame[2] - frame[0]) * (frame[3] - frame[1]))]
        if not docs:
            return []
        try:
            from pywinauto.uia_defines import IUIA
            pat = max(docs, key=area)["el"].GetCurrentPattern(10014)  # UIA_TextPatternId
            if not pat:
                return []
            tp = pat.QueryInterface(IUIA().ui_automation_client.IUIAutomationTextPattern)
            parts, sel = tp.GetVisibleRanges(), tp.GetSelection()
            if not parts.Length:
                return []
            seen = parts.GetElement(0).Clone()
            seen.MoveEndpointByRange(1, parts.GetElement(parts.Length - 1), 1)      # from the first letter shown to the last
            text, at = str(seen.GetText(20000) or ""), None
            if sel.Length:
                c = sel.GetElement(0)
                if c.CompareEndpoints(0, seen, 0) >= 0 and c.CompareEndpoints(0, seen, 1) <= 0:
                    before = seen.Clone()
                    before.MoveEndpointByRange(1, c, 0)
                    at = len(str(before.GetText(20000) or ""))
                    chosen = len(str(c.GetText(20000) or "")) if c.CompareEndpoints(0, c, 1) != 0 else 0
                    text = text[:at] + "▮" + (text[at:at + chosen] + "▮" if chosen else "") + text[at + chosen:]
            return paper_lines(text, at, most)
        except Exception:  # noqa: BLE001 - this one does not say
            return []

    def _inside(self, hwnd: int) -> list[dict] | None:
        """What a program that is built on a browser shows (Slack, Teams, Discord, many editors): read from the page's own
        window inside it. Measured on one such editor (21 Dec): 37 ms, where the list of the whole window took 500 to
        740 and said the same but for the window's own three buttons. None when the program is not of that kind,
        when a page is only a part of its window (a side pane of Excel's), or when nothing is listed there yet."""
        out: list[dict] = []
        try:
            import ctypes
            from ctypes import wintypes
            u, whole, one = self._user32(), wintypes.RECT(), wintypes.RECT()
            pages = self._page_windows(hwnd)[:6]
            if not pages or not u.GetWindowRect(wintypes.HWND(hwnd), ctypes.byref(whole)):
                return None
            size = max(1, (whole.right - whole.left) * (whole.bottom - whole.top))
            most = 0
            for child in pages:
                if u.GetWindowRect(wintypes.HWND(child), ctypes.byref(one)):
                    most = max(most, (one.right - one.left) * (one.bottom - one.top))
            if most < 0.7 * size:
                return None
            for child in pages:
                out += self._all(self.uia.ElementFromHandleBuildCache(child, self.cache), 4)
        except Exception:  # noqa: BLE001 - the window's whole list then
            return None
        if sum(1 for r in out if r["name"] and r["type"] != T_DOCUMENT) >= 5:
            return out
        self._wake(hwnd)
        return None

    def _busy(self, root, hwnd: int) -> bool:
        """The browser itself says that a page is on its way: its Reload button has turned into Stop. Measured on Chrome
        159: from the moment a link is clicked or an address is entered until the page has come (0.3 ms to ask once the
        button has been found). False in a browser whose button is made another way."""
        el = self._reload.get(hwnd)
        try:
            if el is None:
                el = root.FindFirst(4, self.is_reload) or False
                self._reload[hwnd] = el
            return bool(el) and bool(re.search(r"(?i)\bstop\b", str(el.GetCurrentPropertyValue(P_ABOUT) or "")))
        except Exception:  # noqa: BLE001 - the window was made anew: look for the button again next time
            self._reload.pop(hwnd, None)
            return False

    def _page(self, root, hwnd: int = 0, address: str = "", title: str = "") -> tuple:
        """The web page of a browser window, the address it gives itself, and its name. A browser has other documents too (a side
        panel, a bubble of its own, frames inside the page); the page is the biggest of them, and with two of that
        size it is the one the address bar names (`page_in_front`). Edge lists its page under the window; Chrome
        lists it only under the page's own window inside it, so that is asked as well."""
        found: list[dict] = []

        def consider(el) -> None:
            try:
                if el.GetCachedPropertyValue(P_OFFSCREEN):
                    return
                rc = el.CachedBoundingRectangle
                area = max(0, rc.right - rc.left) * max(0, rc.bottom - rc.top)
                if area:
                    found.append({"el": el, "area": area, "own": str(el.GetCachedPropertyValue(P_VALUE) or ""),
                                  "name": clean(el.GetCachedPropertyValue(P_NAME))})
            except Exception:  # noqa: BLE001
                return

        try:
            arr = root.FindAllBuildCache(4, self.is_document, self.cache)
            for i in range(arr.Length):
                consider(arr.GetElement(i))
        except Exception:  # noqa: BLE001
            pass
        if not found and hwnd:
            for child in self._page_windows(hwnd)[:8]:
                try:
                    el = self.uia.ElementFromHandleBuildCache(child, self.cache)
                    if int(el.GetCachedPropertyValue(P_TYPE) or 0) == T_DOCUMENT:
                        consider(el)
                    arr = el.FindAllBuildCache(4, self.is_document, self.cache)
                    for i in range(arr.Length):
                        consider(arr.GetElement(i))
                except Exception:  # noqa: BLE001
                    continue
        page = page_in_front(found, address, title)
        return (page["el"], page["own"], page["name"]) if page else (None, "", "")

    def _user32(self):
        if getattr(self, "_u32", None) is None:
            import ctypes
            from ctypes import wintypes
            u = ctypes.WinDLL("user32", use_last_error=True)       # a handle of its own: its argument types are ours
            u.MonitorFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD]
            u.MonitorFromWindow.restype = ctypes.c_void_p
            u.GetMonitorInfoW.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
            u.GetMonitorInfoW.restype = wintypes.BOOL
            try:
                u.GetDpiForWindow.argtypes = [wintypes.HWND]
                u.GetDpiForWindow.restype = wintypes.UINT
            except AttributeError:
                pass
            self._enum_proc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
            u.EnumChildWindows.argtypes = [wintypes.HWND, self._enum_proc, wintypes.LPARAM]
            u.EnumChildWindows.restype = wintypes.BOOL
            u.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
            u.GetClassNameW.restype = ctypes.c_int
            u.SendMessageTimeoutW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM,
                                              wintypes.UINT, wintypes.UINT, ctypes.c_void_p]
            u.SendMessageTimeoutW.restype = ctypes.c_ssize_t
            u.IsWindowVisible.argtypes = [wintypes.HWND]
            u.IsWindowVisible.restype = wintypes.BOOL
            self._u32 = u
        return self._u32

    def _page_windows(self, hwnd: int, visible_only: bool = True) -> list[int]:
        """The windows inside a Chrome-family browser window that hold a web page (one per open page; the one
        that shows is visible)."""
        try:
            import ctypes
            u = self._user32()
            found: list[int] = []

            def each(child, _lparam):
                buf = ctypes.create_unicode_buffer(80)
                u.GetClassNameW(child, buf, 80)
                if child and buf.value.startswith("Chrome_RenderWidgetHostHWND") and (
                        not visible_only or u.IsWindowVisible(child)):
                    found.append(int(child))
                return True

            u.EnumChildWindows(hwnd, self._enum_proc(each), 0)
            return found
        except Exception:  # noqa: BLE001
            return []

    def _wake(self, hwnd: int) -> bool:
        """A nudge for a Chrome-family browser that has not listed its page yet: one WM_GETOBJECT to the page's
        own window and a read of that window's name, which is how programs that read the screen make themselves
        known. Measured on Chrome 159 and Edge 159: both list the page for the plain questions `look` asks, so
        this is only for the moment before that has happened. Nothing on the page is touched."""
        now = time.time()
        woke = getattr(self, "_woke", {})
        if now - woke.get(hwnd, 0.0) < 1.5:
            return False
        woke[hwnd] = now
        self._woke = woke
        try:
            import ctypes
            u = self._user32()
            found = self._page_windows(hwnd, visible_only=False)
            for child in found[:4]:
                res = ctypes.c_size_t(0)
                u.SendMessageTimeoutW(child, 0x003D, 0, 1, 0x0002, 300, ctypes.byref(res))   # WM_GETOBJECT, id 1
                try:
                    _ = self.uia.ElementFromHandle(child).CurrentName
                except Exception:  # noqa: BLE001
                    pass
            return bool(found)
        except Exception:  # noqa: BLE001
            return False

    def _work_area(self, hwnd: int) -> tuple | None:
        """The part of the window's monitor that windows can show on (the taskbar is not in it)."""
        try:
            import ctypes
            from ctypes import wintypes

            class MONITORINFO(ctypes.Structure):
                _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT), ("rcWork", wintypes.RECT),
                            ("dwFlags", wintypes.DWORD)]
            u = self._user32()
            mon = u.MonitorFromWindow(hwnd, 2)                      # MONITOR_DEFAULTTONEAREST
            mi = MONITORINFO()
            mi.cbSize = ctypes.sizeof(MONITORINFO)
            if not mon or not u.GetMonitorInfoW(mon, ctypes.byref(mi)):
                return None
            wk = mi.rcWork
            return (wk.left, wk.top, wk.right, wk.bottom) if wk.right > wk.left and wk.bottom > wk.top else None
        except Exception:  # noqa: BLE001
            return None

    def _scale(self, hwnd: int) -> float:
        try:
            dpi = int(self._user32().GetDpiForWindow(hwnd))
            return dpi / 96.0 if dpi >= 96 else 1.0
        except Exception:  # noqa: BLE001
            return 1.0

    def _scroll_info(self, doc) -> dict | None:
        """How far down the page is scrolled and how much of it fits on the screen, when the page says."""
        try:
            pat = doc.GetCurrentPattern(10004)                      # UIA_ScrollPatternId
            if not pat:
                return None
            from pywinauto.uia_defines import IUIA
            sp = pat.QueryInterface(IUIA().ui_automation_client.IUIAutomationScrollPattern)
            if not sp.CurrentVerticallyScrollable:
                return None
            return {"at": float(sp.CurrentVerticalScrollPercent), "view": float(sp.CurrentVerticalViewSize)}
        except Exception:  # noqa: BLE001
            return None

    def _pane(self, root, view: tuple, key: str) -> dict | None:
        """The part of a window that scrolls while the rest stands still (the mails in Gmail, the messages in Slack, the files of
        a folder): {"rect", "at", "view"} of the largest one, or None. Without it the model took the rows it saw for all
        there were. Finding it walks the whole page (12 ms on a small one), so the one found is asked again first."""
        whole = max(1, (view[2] - view[0]) * (view[3] - view[1]))

        def told(el) -> dict | None:
            if el.GetCurrentPropertyValue(P_SCROLLS) is not True:
                return None
            rc = el.CurrentBoundingRectangle
            rect = (max(rc.left, view[0]), max(rc.top, view[1]), min(rc.right, view[2]), min(rc.bottom, view[3]))
            wide, high = rect[2] - rect[0], rect[3] - rect[1]
            shows = float(el.GetCurrentPropertyValue(P_SCROLL_VIEW) or 0)
            if wide <= 0 or high <= 60 or wide * high < 0.2 * whole or not 0.3 < shows < 98:
                return None
            return {"rect": rect, "at": max(0.0, float(el.GetCurrentPropertyValue(P_SCROLL_AT) or 0)), "view": shows, "size": wide * high}
        kept = getattr(self, "_pane_kept", None)
        if kept and kept[0] == key:
            try:
                got = told(kept[1]) if kept[1] is not None else None
            except Exception:  # noqa: BLE001 - that part of the page is gone
                got = None
            if got or (kept[1] is None and time.time() - kept[2] < 2.0):
                return got
        best, best_el = None, None
        try:
            arr = root.FindAllBuildCache(4, self.uia.CreatePropertyCondition(P_SCROLLS, True), self.cache)
            for i in range(min(arr.Length, 30)):
                el = arr.GetElement(i)
                try:
                    got = told(el)
                except Exception:  # noqa: BLE001
                    got = None
                if got and (best is None or got["size"] > best["size"]):
                    best, best_el = got, el
        except Exception:  # noqa: BLE001 - it cannot be told: as before
            return None
        self._pane_kept = (key, best_el, time.time())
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
                    out.append({**r, "bar": True})
                    break
            return out
        except Exception:  # noqa: BLE001
            return []

    def below(self, look: dict, screens: float = 1.5, max_things: int = 120, max_lines: int = 200) -> dict:
        """Add to a look what is just under the screen on a web page (the next screen and a half), so the model
        can choose a thing there without scrolling first; a click on one scrolls it into view (`click`). On a page that
        has been scrolled, also what is just above it: the bar with "5 selected, Archive, Delete" is up there once five
        mails down the list have been ticked (21 Dec: the model took the folder of that name instead). Reading
        a whole page costs several times what the screen costs (measured: 1,587 things in about 450 ms against
        153 in 64 ms on an Amazon results page 22 screens long), so this is done once per step, for the look the
        model is shown, and never while waiting for a page to settle. On a page where it took over half a second
        it is done once and not again: the screen's own list is then all there is, as before."""
        if not look.get("deep") and look.get("pane") and (look.get("boxed") or not look.get("browser")):
            return self._rest_of_list(look)
        if look.get("deep") or not look.get("browser") or not look.get("page") or look.get("loading"):
            return look
        look["deep"] = True
        doc = self._doc
        sc = look.get("scroll") or {}
        view_pct, at = float(sc.get("view") or 0), float(sc.get("at") or 0)
        if doc is None or self.last is not look:
            return look
        whole = view_pct >= 95 or (at >= 99.5 and view_pct <= 0)  # nothing of the page lies above or below the screen
        page = str(look.get("address") or "").split("#")[0]
        if (0 < view_pct < 1.6) or (self._slow_page and self._slow_page == page):
            return look                                           # too long a page to read whole at every step
        t0 = time.perf_counter()
        pane = look.get("pane")
        vl, vt, vr, vb = pane or look["view"]
        reach = max(200.0, (vb - vt) * float(screens)) if at < 99.5 and not whole else 0.0
        back = max(200.0, (vb - vt) * min(1.2, float(screens))) if at > 0.5 and not whole else 0.0
        raw, far, k = look["raw"], [], 0                          # `far`: words kept for screen readers off the left edge (`arrange`)
        while k < len(raw) and raw[k].get("bar"):
            k += 1
        sl, st, _sr, sb = look["view"]
        try:
            arr = doc.FindAllBuildCache(4, self.uia.CreateTrueCondition(), self.whole if look.get("whole") else self.cache)
            under, over = [], []
            for i in range(arr.Length):
                el = arr.GetElement(i)
                try:                                              # by its place, not by what it calls itself: a
                    rc = el.CachedBoundingRectangle               # button half under the taskbar is "on the screen"
                    if k < len(raw) and (rc.left, rc.top, rc.right, rc.bottom) == raw[k]["rect"] and el.CachedControlType == raw[k]["type"]:
                        k += 1                                    # the next one of the screen's own list
                    if rc.right - rc.left < 3 or rc.bottom - rc.top < 3:      # to the system, and was not offered above
                        continue
                    mid = (rc.top + rc.bottom) / 2
                    if rc.right < sl - 1000 and st <= mid <= sb and el.CachedControlType == T_TEXT:
                        far.append((k, self._raw(el)))
                        continue
                    part = under if reach and mid > vb and rc.top < vb + reach else over if back and mid < vt and rc.top > vt - back else None
                    if part is None or (pane and not vl <= (rc.left + rc.right) / 2 <= vr):
                        continue                                  # beside the part that scrolls
                except Exception:  # noqa: BLE001
                    continue
                item = self._raw(el)
                if pane and not item["offscreen"] and not cut_off(item["rect"], pane):
                    continue                                      # it stands above or below that part and is in sight
                item["offscreen"] = False                         # for the arranging: it is listed, as "below" or "above"
                part.append(item)
        except Exception:  # noqa: BLE001 - the page changed under the read: the screen's own list stands
            return look
        if far:
            for n, (k, item) in enumerate(far):
                raw.insert(k + n, item)
            got = arrange(raw, look["frame"], top=st)
            look.update(things=got["things"], lines=got["lines"], private=got["private"])
        add_part(look, under, (vl, vb, vr, vb + reach + 4000), BELOW, max_things, max_lines)
        add_part(look, near_above(over, vt, back), (vl, vt - back - 4000, vr, vt), ABOVE, 45, 60)
        look["below_ms"] = int((time.perf_counter() - t0) * 1000)
        if look["below_ms"] > 500:                                # measured: 80 to 310 ms on shop pages, 650 ms and
            self._slow_page = page                                # more on a long article, at every step: once is
        return look                                               # enough there

    def _entries(self, most: int = 700, seconds: float = 0.6) -> tuple[list[tuple], bool]:
        """Every entry of the list in front as (element, name, place), in its order, also those the program has not drawn:
        File Explorer tells only of the files that are on the screen, and names the others when its list is asked for
        "the next one" (61 files in 36 ms). The flag says that the list goes on after these."""
        el = (getattr(self, "_pane_kept", None) or (None, None))[1]
        if el is None:
            return [], False
        out, t_end = [], time.perf_counter() + seconds

        def place(rc):
            return (rc.left, rc.top, rc.right, rc.bottom)
        try:
            pat = el.GetCurrentPattern(10019)                     # UIA_ItemContainerPatternId
            if pat:
                from comtypes.automation import VARIANT
                from pywinauto.uia_defines import IUIA
                box, at = pat.QueryInterface(IUIA().ui_automation_client.IUIAutomationItemContainerPattern), None
                while len(out) < most and time.perf_counter() < t_end:
                    at = box.FindItemByProperty(at, 0, VARIANT.empty)       # 0 and nothing: any entry
                    if not at:
                        return out, False
                    out.append((at, clean(at.CurrentName), place(at.CurrentBoundingRectangle)))
                return out, True
        except Exception:  # noqa: BLE001 - it cannot say: then what is in its tree
            out = []
        try:
            arr = el.FindAllBuildCache(4, self.uia.CreateTrueCondition(), self.cache)
            for i in range(arr.Length):
                e = arr.GetElement(i)
                if int(e.GetCachedPropertyValue(P_TYPE) or 0) in (T_LISTITEM, T_DATAITEM, T_TREEITEM):
                    if len(out) >= most or time.perf_counter() > t_end:
                        return out, True
                    out.append((e, clean(str(e.GetCachedPropertyValue(P_NAME) or "")), place(e.CachedBoundingRectangle)))
            return out, False
        except Exception:  # noqa: BLE001
            return [], False

    def _rest_of_list(self, look: dict, most: int = 110) -> dict:
        """What `below` does for a page, for a list in a program: the names of the files, mails or rows that come after and
        before those on the screen. 21 Dec: of a folder with sixty invoices the model saw thirteen, looked for the
        folder October in them, and gave up; it was the last of the list."""
        look["deep"] = True
        if self.last is not look:
            return look
        t0 = time.perf_counter()
        l, t, r, b = look["pane"]
        got, more = self._entries()
        shown = [i for i, (_e, _n, p) in enumerate(got) if p[3] - p[1] > 2 and t <= (p[1] + p[3]) / 2 <= b and l <= (p[0] + p[2]) / 2]
        if not shown or (shown[0] == 0 and shown[-1] == len(got) - 1):
            return look
        name, place = got[shown[0]][1:]
        kind = next((it["type"] for it in look["raw"] if it["type"] in (T_LISTITEM, T_DATAITEM, T_TREEITEM) and clean(it["name"]) == name), T_LISTITEM)
        high = max(14, int(place[3] - place[1]))

        def rows(part, top):                                      # one under the other: the place only gives the order
            return [{"type": kind, "name": n, "value": "", "rect": (l, top + high * i, r, top + high * (i + 1) - 2), "offscreen": False,
                     "enabled": True, "password": False, "focus": False, "checked": None, "el": e} for i, (e, n, _p) in enumerate(part) if n]
        after, before = got[shown[-1] + 1:], got[max(0, shown[0] - most // 2):shown[0]]
        add_part(look, rows(after[:most], b + 4), (l, b, r, b + high * (most + 2)), BELOW, most, most + 10)
        if after[:most] and (more or len(after) > most):
            look["lines"] = look["lines"] + [MORE]
        add_part(look, rows(before, t - high * len(before) - 4), (l, t - high * (most + 2), r, t), ABOVE, most, most + 10)
        look["below_ms"] = int((time.perf_counter() - t0) * 1000)
        return look

    def _read_list(self, limit: int, seconds: float = 7.0) -> str:
        """A long list in a program, read by scrolling through it: every row once, with all its columns. Of a list longer
        than fourteen screens the rows on the screen, then the names of all. It is left where it was."""
        look = self.last or {}
        el = (getattr(self, "_pane_kept", None) or (None, None))[1]
        if el is None or not look.get("pane"):
            return ""

        def now(lk) -> list[str]:
            p = lk.get("pane") or (0, 0, 0, 0)
            inside = [it for it in lk.get("raw") or [] if not it.get("offscreen") and p[0] <= (it["rect"][0] + it["rect"][2]) / 2 <= p[2]
                      and p[1] <= (it["rect"][1] + it["rect"][3]) / 2 <= p[3]]
            return [re.sub(r" \(has the keyboard\)", "", re.sub(r'^\d+ [A-Z]\w+ (?=")', "", ln)).strip(" ·") for ln in arrange(inside, p)["lines"] if ln != MORE]
        rows, t_end = now(look), time.perf_counter() + seconds
        if float((look.get("scroll") or {}).get("view") or 0) < 7:
            got, more = self._entries(4000, 2.0)
            return "\n".join([*rows, "The names of all entries, in the list's own order:", *(n for _e, n, _p in got if n),
                              *(["(the list goes on)"] if more else [])])[:int(limit)] if got else ""
        try:
            from pywinauto.uia_defines import IUIA
            bar = el.GetCurrentPattern(10004).QueryInterface(IUIA().ui_automation_client.IUIAutomationScrollPattern)
            was = float(bar.CurrentVerticalScrollPercent)
            if was > 0.5:
                bar.SetScrollPercent(-1, 0)
                time.sleep(0.12)
                rows = now(self.look())
            while float(bar.CurrentVerticalScrollPercent) < 99.5 and time.perf_counter() < t_end:
                bar.Scroll(2, 3)                                  # across: not at all; down: a page
                time.sleep(0.12)
                lk = self.look()
                if lk.get("hwnd") != look.get("hwnd"):            # another window came to the front
                    return "\n".join(rows)[:int(limit)]
                rows = joined(rows, now(lk))
            whole = float(bar.CurrentVerticalScrollPercent) >= 99.5
            bar.SetScrollPercent(-1, was)
            time.sleep(0.12)
            self.look()
            return "\n".join(rows + ([] if whole else ["(the list goes on)"]))[:int(limit)]
        except Exception:  # noqa: BLE001 - it cannot be scrolled this way: the names at least
            got, _more = self._entries(4000, 2.0)
            return "\n".join(n for _e, n, _p in got if n)[:int(limit)]

    def _into_view(self, thing: dict) -> str:
        """Bring a thing that is below the screen into view: the page is asked to scroll to it (which puts it in
        the middle), and when that did not bring its middle into view, the wheel is turned by its distance. '' once it is
        on the screen and holding still; otherwise why it was not clicked (a thing inside a closed menu has a place on
        the page and never shows). 21 Dec: a row that shows only its upper edge counts as shown to Chrome, so it did
        not scroll, and the click found the middle of the row off the screen, three times over."""
        look = self.last or {}
        try:
            el = look["raw"][thing["raw"]]["el"]
            rc = el.CurrentBoundingRectangle
        except Exception:  # noqa: BLE001
            return "it is not there any more"
        view = look.get("pane") or look.get("view") or look.get("frame")
        place = (rc.left, rc.top, rc.right, rc.bottom)
        if place[3] - place[1] < 3 and (look.get("boxed") or not look.get("browser")):     # an entry that is only a name so far
            try:
                pat = el.GetCurrentPattern(10020)                 # UIA_VirtualizedItemPatternId
                if pat:
                    from pywinauto.uia_defines import IUIA
                    pat.QueryInterface(IUIA().ui_automation_client.IUIAutomationVirtualizedItemPattern).Realize()
            except Exception:  # noqa: BLE001 - it may be there already
                pass
        for way in ("ask the page", "turn the wheel"):
            if way == "ask the page":
                try:
                    pat = el.GetCurrentPattern(10017)             # UIA_ScrollItemPatternId
                    if not pat:
                        continue                                  # this page does not offer it: the wheel then
                    from pywinauto.uia_defines import IUIA
                    pat.QueryInterface(IUIA().ui_automation_client.IUIAutomationScrollItemPattern).ScrollIntoView()
                except Exception:  # noqa: BLE001
                    continue
            else:
                why = self._moved()
                if why:
                    return why
                distance = (place[1] + place[3]) / 2 - (view[1] + view[3]) / 2
                height = max(200.0, float(view[3] - view[1]))
                n = notches_for(abs(distance) / height / 0.85, height, look.get("scale") or 1.0, True)
                self.api.wheel((-1 if distance > 0 else 1) * n, view)
            was, t_end = None, time.time() + 1.6
            while time.time() < t_end:                            # pictures arriving above it move it: wait until
                time.sleep(0.16 if look.get("browser") else 0.07)      # two looks at its place agree
                try:
                    rc = el.CurrentBoundingRectangle
                    place = (rc.left, rc.top, rc.right, rc.bottom)
                except Exception:  # noqa: BLE001
                    return "it is not there any more"
                if place == was:
                    break
                was = place
            try:
                if not el.CurrentIsOffscreen and view[1] <= (place[1] + place[3]) / 2 <= view[3]:
                    return ""
            except Exception:  # noqa: BLE001
                return "it is not there any more"
        return "it did not come onto the screen (scroll to it and look again)"

    def begin(self) -> None:
        """A new task starts: the first address it goes to opens in a tab of its own."""
        self.own_tab = False
        self.last_at = None

    # ---- hands ----
    @staticmethod
    def _name_now(el, role) -> str:
        """What the thing is called now, in the way it was called when it was read (`_raw`)."""
        name = str(el.CurrentName or "")
        return name if clean(name) else (words_of_id(el.GetCurrentPropertyValue(P_AID)) if role in ("Textbox", "ComboBox") else "")

    def _still(self, thing: dict) -> tuple | None:
        """The thing's place now, or None when it is gone or is something else (the page changed)."""
        look = self.last or {}
        try:
            el = look["raw"][thing["raw"]]["el"]
            name = self._name_now(el, thing["role"])
            rc = el.CurrentBoundingRectangle
        except Exception:  # noqa: BLE001
            return None
        if not same_name(name, thing) or rc.right - rc.left < 3 or rc.bottom - rc.top < 3:
            return None
        return (rc.left, rc.top, rc.right, rc.bottom)

    def click_at(self, x: int, y: int, count: int = 1, button: str = "left", hold: str = "") -> None:
        api = self.api
        api.u.SetCursorPos(int(x), int(y))
        time.sleep(0.06)
        if hold:                                                         # Ctrl or Shift stays down for this one click
            vk = {"ctrl": 0x11, "shift": 0x10}[hold]
            api._send([api._key(vk, 0, 0)])
            time.sleep(0.03)
            try:
                return self.click_at(x, y, count, button)
            finally:
                time.sleep(0.03)
                api._send([api._key(vk, 0, 0x0002)])
        for n in range(max(1, count)):
            down, up = api.INPUT(), api.INPUT()
            down.type = up.type = 0                                      # INPUT_MOUSE
            down.u.mi = api.MI(0, 0, 0, 0x0008 if button == "right" else 0x0002, 0, 0)   # MOUSEEVENTF_LEFTDOWN / RIGHTDOWN
            up.u.mi = api.MI(0, 0, 0, 0x0010 if button == "right" else 0x0004, 0, 0)     # MOUSEEVENTF_LEFTUP / RIGHTUP
            api._send([down])
            time.sleep(0.04)
            api._send([up])
            if n + 1 < count:
                time.sleep(0.06)

    def click(self, thing: dict, count: int = 1, button: str = "left", hold: str = "") -> str:
        """Click the thing where it is now (a thing below the screen is scrolled to first), once or twice, with the
        left or the right button, alone or with Ctrl or Shift down. '' when done, or why not."""
        if thing.get("below"):
            why = self._into_view(thing)
            if why:
                return why
        rect = self._still(thing)
        if rect is None:
            return "it is not there any more"
        l, t, r, b = rect
        fl, ft, fr, fb = (self.last or {}).get("view") or (self.last or {}).get("frame") or (l, t, r, b)
        if (self.last or {}).get("page") and not thing.get("below") and not ft <= (t + b) / 2 <= fb:
            why = self._into_view(thing)                          # the page moved since it was read (a picture came in, a
            rect = None if why else self._still(thing)            # bar opened above it): brought back rather than given up
            if rect is None:
                return why or "it is not there any more"
            l, t, r, b = rect
        x, y = int((l + r) / 2), int((t + b) / 2)
        if not (fl <= x <= fr and ft <= y <= fb):                 # never a click beside the thing
            return "it moved off the screen"
        self.click_at(x, y, **({"count": count} if count != 1 else {}), **({"button": button} if button != "left" else {}), **({"hold": hold} if hold else {}))
        self.last_at = (x, y)
        return ""

    def type_into(self, thing: dict, text: str, enter: bool = False, replace: bool = True) -> str:
        why = self.click(thing)
        if why:
            return why
        time.sleep(0.18)
        why = self._focus()                                              # the click gave it the keyboard; make sure
        if why:
            return why
        if self.api.password_field():
            return "the keyboard is in a password field: nothing is typed there"
        parts = date_parts((self.last or {}).get("raw") or [], thing.get("name"))
        if parts:
            return self._type_date([p for p, _ in parts], parts[0][1], text)
        self.api.press("ctrl+a" if replace else "ctrl+end")
        time.sleep(0.05)
        if self._pasted():                                               # a program that is not a browser: all of it at once
            why = self.api.put_text(text)
            if why:
                return why
        else:
            for part in re.split(r"(\n)", text):                          # a new line inside a box is Shift+Enter: plain
                if part == "\n":                                          # Enter would send it in a chat
                    self.api.press("shift+enter")
                    time.sleep(0.03)
                elif part:
                    self.api.type_text(part)
        if enter:
            time.sleep(0.12)
            self.api.press("enter")
        return ""

    def _pasted(self) -> bool:
        """The program in front does not take typing surely, so text is pasted there (`DeskApi.put_text`)."""
        return hasattr(self.api, "put_text") and not self.api.takes_typing()

    def _type_date(self, parts: list[str], first: dict, text: str) -> str:
        """A browser's own date or time field takes its parts one by one ("12", "31", "2026"), not a date in words."""
        kind = ("datetime-local" if "Hours" in parts else "date") if "Year" in parts else "time"
        keys = date_keys(parts, date_value(kind, text))
        if not keys:
            return f"that is not a {'time' if kind == 'time' else 'date'} this box can take (write it like {'14:30' if kind == 'time' else '2026-12-31'})"
        l, t, r, b = first["rect"]
        self.click_at((l + r) // 2, (t + b) // 2)
        time.sleep(0.12)
        for i, k in enumerate(keys):
            self.api.type_text(k)
            time.sleep(0.05)
            if parts[i] == "Year" and i + 1 < len(keys):              # a year does not know when it is complete
                self.api.press("right")
        return ""

    def type_here(self, text: str, enter: bool = False) -> str:
        """Type where the keyboard is (a cell of a sheet, a drawn document): a tab moves right, a new line moves down."""
        why = self._focus()
        if why:
            return why
        if self.api.password_field():
            return "the keyboard is in a password field: nothing is typed there"
        pasted = self._pasted()                                          # in Excel the cells are filled by one paste too; in
        whole = pasted and ((self.last or {}).get("exe") == "excel.exe" or "\t" not in text)      # a form a tab goes on
        for part in [text] if whole else re.split(r"(\t)" if pasted else r"([\t\n])", text):
            if part in ("\t", "\n") and not whole:
                self.api.press("tab" if part == "\t" else "enter")
                time.sleep(0.04)
            elif part:
                why = self.api.put_text(part) if pasted else self.api.type_text(part)
                if why:
                    return why
        if enter:
            time.sleep(0.12)
            self.api.press("enter")
        return ""

    def choose(self, thing: dict, option: str) -> str:
        """Pick an entry of a drop-down list of the browser's or the system's own by its words, through UI Automation:
        open it, find the entry, select it (measured on Chrome 159: the page hears of it like of a person's choice).
        A list the page draws itself has no entries to select this way: that is said, and the loop clicks through it."""
        com_here()
        try:
            el = (self.last or {})["raw"][thing["raw"]]["el"]
            name = self._name_now(el, thing.get("role"))
        except Exception:  # noqa: BLE001
            return "it is not there any more"
        if name != thing["name"]:
            return "it is not there any more"
        from pywinauto.uia_defines import IUIA
        U = IUIA().ui_automation_client

        def pattern(e, number: int, kind: str):
            try:
                got = e.GetCurrentPattern(number)
                return got.QueryInterface(getattr(U, kind)) if got else None
            except Exception:  # noqa: BLE001
                return None
        # A button's menu, and a box one can type into, are the page's own work: said at once (asking them to open through
        # UI Automation took five seconds, 21 Dec).
        box = pattern(el, 10005, "IUIAutomationExpandCollapsePattern") if thing.get("role") == "ComboBox" else None
        try:
            typed_into = bool(el.GetCurrentPattern(10014))            # UIA_TextPatternId
        except Exception:  # noqa: BLE001
            typed_into = False
        if box is None or typed_into:
            return "not a list of the system's own"
        try:
            box.Expand()
        except Exception:  # noqa: BLE001
            return "not a list of the system's own"
        have: list[tuple[str, object]] = []
        t_end = time.time() + 0.8
        while time.time() < t_end and not have:
            time.sleep(0.06)
            try:
                arr = el.FindAllBuildCache(4, self.uia.CreatePropertyCondition(P_TYPE, T_LISTITEM), self.cache)
                have = [(clean(arr.GetElement(i).CachedName, 200), arr.GetElement(i)) for i in range(arr.Length)]
            except Exception:  # noqa: BLE001
                break
        hit = pick_option(option, [n for n, _ in have])
        entry = next((e for n, e in have if n == hit), None) if hit else None
        chosen = pattern(entry, 10010, "IUIAutomationSelectionItemPattern") if entry is not None else None
        why = ""
        if chosen is not None:
            try:
                chosen.Select()
                time.sleep(0.15)
            except Exception:  # noqa: BLE001
                why = "not a list of the system's own"
        else:
            why = f"no such choice; the list has: {', '.join(n for n, _ in have[:12])}" if have and not hit else "not a list of the system's own"
        try:
            if why or box.CurrentExpandCollapseState == 1:                # 1: open; an entry that was taken closes it
                box.Collapse()
        except Exception:  # noqa: BLE001
            pass
        return why

    def read_page(self, limit: int = 60000) -> str:
        """All the text of the page or the document in front, also what is off the screen."""
        com_here()
        if drawn(self.last or {}):
            text = self._copied()
            if text.strip():
                return text[:int(limit)]
        spots = [self._doc] if self._doc is not None else []
        if not spots:
            for it in (self.last or {}).get("raw") or []:                 # the largest text area of another program
                if it.get("type") in (T_DOCUMENT, T_EDIT) and it.get("el") is not None:
                    spots.append(it["el"])
            spots.sort(key=lambda e: -self._area(e))
            pane = (self.last or {}).get("pane")                         # a folder, a list of mails: the list is what is
            if pane and not (spots and self._area(spots[0]) > 0.5 * (pane[2] - pane[0]) * (pane[3] - pane[1])):    # read, not
                text = self._read_list(int(limit))                       # the search box over it
                if text.strip():
                    return text
        for el in spots[:3]:
            try:
                pat = el.GetCurrentPattern(10014)                         # UIA_TextPatternId
                if pat:
                    from pywinauto.uia_defines import IUIA
                    tp = pat.QueryInterface(IUIA().ui_automation_client.IUIAutomationTextPattern)
                    text = str(tp.DocumentRange.GetText(int(limit)) or "")
                    if text.strip():
                        return text.replace("\r\n", "\n").replace("\r", "\n")
            except Exception:  # noqa: BLE001 - this one gives no text: the next, then the list
                continue
        return ""

    def _copied(self, wait: float = 5.0) -> str:
        """The whole sheet or text in front, by choosing all of it and copying it; "" when that brought nothing. The
        person's clipboard is put back, and the cursor is left at the start with nothing chosen: with everything
        still chosen, the next letter typed would take its place."""
        from .clip_win import Clip, sheet_text
        why = self._focus()
        if why:
            return ""
        clip = self.clip = getattr(self, "clip", None) or Clip()
        kept = clip.save()
        if kept is None:                                          # what is on it cannot be kept: it is left alone
            return ""
        text, was, chosen = "", clip.count(), False
        at = next((t for t in (self.last or {}).get("things") or [] if t.get("focus") and t["role"] in ("Textbox", "ComboBox")), None)
        try:
            if at and at["name"].lower() != "document content":   # the keyboard is in a box of the toolbar: back to the
                self.api.press("enter" if re.match(r"(?i)(name box|formula bar)", at["name"]) else "escape")    # cells
                time.sleep(0.25)
            self.api.press("ctrl+home")
            time.sleep(0.12)
            chosen = True                                         # from here to the next ctrl+home everything is chosen, and
            for chord in ("ctrl+a", "ctrl+a", "ctrl+c"):          # a key the person presses would take its place: about
                self.api.press(chord)                             # 0.3 s on a real Google sheet and doc (21 Dec)
                time.sleep(0.08)
            t_end = time.time() + wait
            while time.time() < t_end and not text.strip():
                time.sleep(0.03)
                if clip.count() != was:                           # something is there; its text may come a moment later
                    t_end = min(t_end, time.time() + 1.5)
                    text = clip.text()
            self.api.press("ctrl+home")
            time.sleep(0.12)
            self.api.press("ctrl+home")                           # twice, for a program that was still busy
            chosen = False
        finally:
            if chosen:
                self.api.press("ctrl+home")
            if (self.last or {}).get("exe") == "excel.exe":
                self.api.press("escape")                          # Excel goes on showing what is being copied
            if clip.count() != was:
                clip.put(kept)
        return sheet_text(text)

    def _area(self, el) -> int:
        try:
            rc = el.CachedBoundingRectangle
            return max(0, rc.right - rc.left) * max(0, rc.bottom - rc.top)
        except Exception:  # noqa: BLE001
            return 0

    def others(self) -> list[str]:
        """The names of the other programs with an open window: a job may go back and forth between two."""
        here, out = int((self.last or {}).get("hwnd") or 0), []
        for w in self.api.app_windows():
            name = self.api.label(w)
            if name and int(w.get("hwnd") or 0) != here and name not in out:
                out.append(name)
        return out

    def _moved(self) -> str:
        """'' when the window that was read is still the one in front; otherwise why nothing is sent. The wheel
        goes to whatever is under the pointer, so this is asked before it."""
        want = int((self.last or {}).get("hwnd") or 0)
        w = self.front()
        if want and w is not None and int(w.get("hwnd") or 0) != want:
            return "another window came to the front, so nothing was sent to it"
        return ""

    def _has_keyboard(self, target: int) -> bool:
        """The window that was read has the keyboard, or a box of its own that is open over it does (Open, Save as,
        Print, a message): keys belong into that box. 21 Dec: the window under the box was brought to the front before every
        text, so a file name never arrived and Enter did nothing."""
        return int(self.api.foreground() or 0) == target or bool(self._boxes_over(target))

    def _focus(self, hwnd: int = 0) -> str:
        """Keys go to the window that has the keyboard, which is not always the one in front (Mirx's own pill
        holds it when it first appears). This gives the keyboard to the window that was read (or to `hwnd`) and
        says '' when that window has it; otherwise why nothing is typed."""
        why = "" if hwnd else self._moved()
        if why:
            return why
        target = int(hwnd or (self.last or {}).get("hwnd") or 0)
        if not target:
            w = self.front()
            target = int(w.get("hwnd") or 0) if w else 0
        if not target:
            return "there is no window in front to type into"
        try:
            if not self._has_keyboard(target):
                self.api.bring(target)
                time.sleep(0.18)
            if not self._has_keyboard(target):
                return "the window in front did not take the keyboard, so nothing was typed"
        except Exception as exc:  # noqa: BLE001
            return f"could not give the window the keyboard ({type(exc).__name__})"
        return ""

    def keys(self, chord: str) -> str:
        why = self._focus()
        if why:
            return why
        self.api.press(chord)
        return ""

    def scroll(self, direction: str, amount: float = 1.0) -> str:
        """Turn the wheel over the page by `amount` screenfuls."""
        look = self.last or {}
        view = look.get("pane") or look.get("view") or look.get("frame")
        ok = bool(view and view[2] > view[0] and view[3] > view[1])
        why = self._moved()
        if why:
            return why
        n = notches_for(amount, (view[3] - view[1]) if ok else 800, look.get("scale") or 1.0, bool(look.get("browser")))
        self.api.wheel((1 if direction == "up" else -1) * n, view if ok else None)
        return ""

    def back(self) -> str:
        why = self._focus()
        if why:
            return why
        self.api.press("alt+left")
        return ""

    def open(self, app: str) -> str:
        from . import desktop_cmd
        from .policy import Policy
        res = desktop_cmd.run_steps([{"do": "open", "app": app}], Policy.load(), api=self.api)
        return "" if res.get("ok") else str(res.get("why") or res.get("said") or "it did not open")

    def _browser_in_front(self) -> bool:
        from .desktop_cmd import exe_base
        w = self.front()
        return w is not None and exe_base(w.get("exe") or "") + ".exe" in BROWSERS

    def goto(self, url: str) -> str:
        """Go to an address in the browser: in a new tab the first time in a task (the page the person had open
        is left as it was), in that same tab afterwards. Opens the computer's own browser when none is in front,
        and types the address only once a browser IS in front: an address typed into another program would be
        text sent somewhere it was never meant to go."""
        if not self._browser_in_front():
            address = full_address(url)
            if chrome_at(address):                                        # the page opens in the person's own
                t_end = time.time() + 8.0                                 # profile: nothing to type
                while time.time() < t_end and not self._browser_in_front():
                    time.sleep(0.2)
                if self._browser_in_front():
                    self.own_tab, self.last = True, None
                    return ""
            why = self.open("Browser")
            if why:
                return why
            t_end = time.time() + 7.0
            while time.time() < t_end and not self._browser_in_front():
                time.sleep(0.25)
            if not self._browser_in_front():
                return "the browser did not come to the front, so nothing was typed"
            time.sleep(0.5)
            self.own_tab = False
            self.last = None
        blank = re.match(r"(?i)^(about:blank|chrome://newtab/?|edge://newtab/?|)$", str((self.last or {}).get("address") or "x"))
        if blank and (self.last or {}).get("browser"):
            self.own_tab = True                                           # an empty tab is in front: it is used
        w = self.front()
        why = self._focus(int(w.get("hwnd") or 0) if w else 0)            # the browser has the keyboard, or nothing is typed
        if why:
            return why
        if not getattr(self, "own_tab", False):
            self.api.press("ctrl+t")
            self.own_tab = True
            time.sleep(0.5)
        else:
            self.api.press("ctrl+l")
            time.sleep(0.25)
        if not self._browser_in_front() or int(self.api.foreground() or 0) != int(w.get("hwnd") or 0):
            return "the browser is not in front any more, so nothing was typed"
        address = full_address(url)
        self.api.type_text(address)
        time.sleep(0.12)
        self.api._send([self.api._key(0x2E, 0, 0x0001), self.api._key(0x2E, 0, 0x0001 | 0x0002)])   # Delete: drops what the
        time.sleep(0.05)                                                  # address bar filled in by itself after the text
        self.api.press("enter")
        return ""
