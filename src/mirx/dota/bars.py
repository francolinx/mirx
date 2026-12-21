"""Local pixel read of unit health bars in a Dota frame (S-19: the near-hero screen map).

Enemy creeps show a red bar above them, allied creeps a green bar. A bar is a horizontal run of
saturated colour 1-2 px tall, BAR_MIN_W to BAR_MAX_W px wide (18-140). Returns, per bar, its centre
x and top y (screen pixels, the frame's own size) plus w and the body point (body_x, body_y). No
model, no saved picture.
"""

from __future__ import annotations

import io

BAR_MIN_W = 18
BAR_MAX_W = 140
BAR_TO_BODY = 28          # the unit's body sits this many pixels under the bar's top edge


def _runs(im, is_bar, y0: int, y1: int) -> list[tuple[int, int, int]]:
    w, _ = im.size
    out = []
    for y in range(y0, y1):
        x = 0
        while x < w:
            px = im.getpixel((x, y))
            if is_bar(px):
                x0 = x
                while x < w and is_bar(im.getpixel((x, y))):
                    x += 1
                if BAR_MIN_W <= x - x0 <= BAR_MAX_W:
                    out.append((x0, y, x - x0))
            else:
                x += 1
    return out


def _group(runs: list[tuple[int, int, int]]) -> list[dict]:
    """Merge the 1-2 px tall runs of one bar (fill + background) into one bar record."""
    groups: list[dict] = []
    for x0, y, ln in sorted(runs, key=lambda r: (r[1], r[0])):
        for g in groups:
            if abs(g["y1"] - y) <= 3 and x0 < g["x1"] + 12 and x0 + ln > g["x0"] - 12:
                g["x0"] = min(g["x0"], x0)
                g["x1"] = max(g["x1"], x0 + ln)
                g["y1"] = max(g["y1"], y)
                g["y0"] = min(g["y0"], y)
                break
        else:
            groups.append({"x0": x0, "x1": x0 + ln, "y0": y, "y1": y})
    bars = []
    for g in groups:
        width = g["x1"] - g["x0"]
        if width < BAR_MIN_W:
            continue
        bars.append({"x": (g["x0"] + g["x1"]) // 2, "y": g["y0"], "w": width,
                     "body_x": (g["x0"] + g["x1"]) // 2, "body_y": g["y0"] + BAR_TO_BODY})
    return bars


def _enemy(px) -> bool:
    r, g, b = px[0], px[1], px[2]
    return r >= 130 and g <= 80 and b <= 80 and r - g >= 75


def _ally(px) -> bool:
    r, g, b = px[0], px[1], px[2]
    return g >= 110 and g - r >= 40 and g - b >= 30


def find_bars(png_bytes: bytes, kind: str = "enemy", y0: int = 60, y1: int | None = None) -> list[dict]:
    """Health bars of one side in the frame: kind 'enemy' (red) or 'ally' (green)."""
    try:
        from PIL import Image
        im = Image.open(io.BytesIO(png_bytes)).convert("RGB")
    except Exception:  # noqa: BLE001
        return []
    w, h = im.size
    y1 = h - 120 if y1 is None else y1          # skip the HUD strip at the bottom
    y0 = int(y0 * h / 900)
    return _group(_runs(im, _enemy if kind == "enemy" else _ally, y0, y1))


def pick_target(bars: list[dict], targets: list[tuple[float, float]], max_dist: float = 70.0) -> dict | None:
    """Nearest bar to the predicted screen point (body point) within max_dist pixels."""
    best = None
    for b in bars:
        for (tx, ty) in targets:
            d = ((b["body_x"] - tx) ** 2 + (b["body_y"] - ty) ** 2) ** 0.5
            if d <= max_dist and (best is None or d < best[0]):
                best = (d, b)
    return best[1] if best else None
