"""Local pixel reads for the hands: the shop-open check before typing an item name."""
from __future__ import annotations

import io

from PIL import Image

from mirx.dota.hands import buy_events
from mirx.dota.pixels import shop_is_open


def _png(color, patch_color=None):
    im = Image.new("RGB", (1600, 900), color)
    if patch_color is not None:
        for x in range(1010, 1070):
            for y in range(90, 120):
                im.putpixel((x, y), patch_color)
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return buf.getvalue()


def test_shop_open_is_a_dark_panel_where_the_world_is_bright():
    assert shop_is_open(_png((120, 160, 90), (30, 30, 30)))            # game world with the shop panel
    assert not shop_is_open(_png((120, 160, 90)))                      # bright world, shop closed
    assert not shop_is_open(b"not a png")                              # garbage: fail closed


def test_buy_events_skip_the_tab_when_the_shop_is_already_open():
    closed = buy_events("Iron Branch", {})
    opened = buy_events("Iron Branch", {}, shop_open=True)
    assert closed[0] == {"key": "tab"} and opened[0] == {"key": "i"}
    assert opened[-1] == {"key": "tab"} and closed[-1] == {"key": "tab"}
    assert {"key": "enter"} in opened
