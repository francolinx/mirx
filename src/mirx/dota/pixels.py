"""Local pixel reads on the Dota window for the hands (no model, no saved picture; S-08 item 2).

Used before typing an item name into the shop: the letters are hotkeys when the search box does
not have focus, so the hands confirm the shop is open first. The shop panel is dark; the game
world behind it is bright."""
from __future__ import annotations

import io

# the shop's search input box (top right of the shop panel): near-black when the shop is open
# (measured 16), bright game world when it is closed (155) or the screen is dark-paused (81)
SHOP_PATCH = (1200, 45, 1440, 65)
SHOP_LUMA_MAX = 40.0


def _mean_luma(png_bytes: bytes, box: tuple[int, int, int, int]) -> float | None:
    try:
        from PIL import Image
        im = Image.open(io.BytesIO(png_bytes)).convert("L")
        w, h = im.size
        x0, y0, x1, y1 = box
        if w != 1600 or h != 900:                       # scale the patch for another window size
            sx, sy = w / 1600.0, h / 900.0
            x0, y0, x1, y1 = int(x0 * sx), int(y0 * sy), int(x1 * sx), int(y1 * sy)
        px = im.crop((x0, y0, x1, y1))
        data = list(px.getdata())
        return sum(data) / max(1, len(data))
    except Exception:  # noqa: BLE001
        return None


def shop_is_open(png_bytes: bytes) -> bool:
    """True when the shop panel is on screen (dark patch where the game world would be bright)."""
    luma = _mean_luma(png_bytes, SHOP_PATCH)
    return luma is not None and luma <= SHOP_LUMA_MAX


CONSOLE_PATCH = (60, 60, 700, 420)     # the console covers the upper-left with a dark overlay
CONSOLE_LUMA_MAX = 45.0


def console_is_open(png_bytes: bytes) -> bool:
    """True when the Dota console overlay is on screen (dark over the bright game world)."""
    luma = _mean_luma(png_bytes, CONSOLE_PATCH)
    return luma is not None and luma <= CONSOLE_LUMA_MAX
