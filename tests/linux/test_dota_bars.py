"""S-19 local pixel read: creep health bars in a frame."""
from __future__ import annotations

import io

from PIL import Image

from mirx.dota.bars import find_bars, pick_target


def _frame(bars):
    im = Image.new("RGB", (1600, 900), (60, 90, 60))
    for (x0, y, w, color) in bars:
        for xx in range(x0, x0 + w):
            for yy in range(y, y + 2):
                im.putpixel((xx, yy), color)
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return buf.getvalue()


def test_finds_enemy_red_bars_and_ignores_ally_green_ones():
    png = _frame([(1158, 174, 59, (180, 40, 30)), (1204, 240, 59, (170, 35, 25)),
                  (600, 500, 50, (60, 170, 60))])
    enemy = find_bars(png, "enemy")
    ally = find_bars(png, "ally")
    assert sorted((b["x"], b["y"]) for b in enemy) == [(1187, 174), (1233, 240)]
    assert len(ally) == 1 and ally[0]["x"] == 625
    # the body point sits under the bar
    assert enemy[0]["body_y"] == enemy[0]["y"] + 28


def test_bar_fill_and_background_merge_into_one_bar_and_tiny_runs_are_ignored():
    png = _frame([(1158, 174, 40, (200, 50, 40)), (1198, 175, 19, (140, 35, 30)),
                  (100, 200, 5, (200, 40, 30))])
    bars = find_bars(png, "enemy")
    assert len(bars) == 1 and bars[0]["w"] >= 55


def test_pick_target_takes_the_bar_nearest_the_predicted_point():
    bars = [{"body_x": 300, "body_y": 400}, {"body_x": 500, "body_y": 420}]
    assert pick_target(bars, [(505, 425)], max_dist=70) == bars[1]
    assert pick_target(bars, [(900, 900)], max_dist=70) is None
