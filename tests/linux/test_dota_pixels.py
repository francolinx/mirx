"""Local pixel reads for the hands: the shop-open check before typing an item name."""
from __future__ import annotations

import io

from PIL import Image

from mirx.dota.hands import buy_events
from mirx.dota.pixels import shop_is_open


def _png(color, patch_color=None):
    im = Image.new("RGB", (1600, 900), color)
    if patch_color is not None:                                    # the shop search box region
        for x in range(1200, 1440):
            for y in range(45, 65):
                im.putpixel((x, y), patch_color)
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return buf.getvalue()


def test_shop_open_is_a_dark_panel_where_the_world_is_bright():
    assert shop_is_open(_png((120, 160, 90), (16, 16, 16)))            # shop search box near-black
    assert not shop_is_open(_png((120, 160, 90)))                      # bright world, shop closed
    assert not shop_is_open(_png((120, 160, 90), (81, 81, 81)))        # dark paused screen is not the shop
    assert not shop_is_open(b"not a png")                              # garbage: fail closed


def test_buy_events_skip_the_tab_when_the_shop_is_already_open():
    closed = buy_events("Iron Branch", {})
    opened = buy_events("Iron Branch", {}, shop_open=True)
    assert {"key": "tab"} in closed[:4] and {"key": "tab"} not in opened[:4]
    assert opened[4] == {"key": "i"}                                    # Escape, wait, click search, type
    assert opened[-1] == {"key": "escape"} and closed[-1] == {"key": "escape"}
    assert {"key": "enter"} in opened


def test_console_open_is_a_dark_overlay_on_the_upper_left():
    from mirx.dota.pixels import console_is_open
    im = Image.new("RGB", (1600, 900), (120, 160, 90))
    for x in range(40, 760):
        for y in range(40, 460):
            im.putpixel((x, y), (18, 18, 18))                           # console overlay
    buf = io.BytesIO(); im.save(buf, format="PNG")
    assert console_is_open(buf.getvalue())
    assert not console_is_open(_png((120, 160, 90)))                    # bright game world
    assert not console_is_open(b"garbage")                              # fail closed


def test_buy_events_escape_click_the_search_box_and_type():
    ev = buy_events("Boots", {}, shop_open=True)
    assert ev[0] == {"key": "escape"} and ev[1] == {"wait_ms": 120}
    assert {"click": [1320, 55], "button": 1} in ev
    assert {"key": "tab"} not in ev[:4]                                 # already open: no leading Tab
    ev2 = buy_events("Boots", {})
    assert ev2[2] == {"key": "tab"}                                     # closed: open it after Escape
