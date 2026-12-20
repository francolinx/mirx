"""Pick Morphling with certainty in the Dota hero-select screen (S-17 item 2).

LOCAL BOT LOBBIES ONLY. Needs MIRX_DOTA_LOCAL_LOBBY=1 and the coach running (for the game state
check). Clicks the Morphling portrait in the 6-row pick layout, reads the name panel with a local
pixel comparison against a verified template (no model), clicks LOCK IN only when the name reads
MORPHLING, then checks the game state (`/status` hero_live) says npc_dota_hero_morphling. If it
does not, prints FAIL and exits 1 so the caller can leave and pick again.

    MIRX_DOTA_LOCAL_LOBBY=1 .venv/bin/python scripts/linux/dota_pick_morphling.py
"""

from __future__ import annotations

import io
import json
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from mirx.dota.live import make_dota_sender  # noqa: E402

TPL = ROOT / "src" / "mirx" / "dota" / "templates"
PORTRAIT = (615, 345)          # Morphling in the 6-row pick layout (1600x900)
NAME_BOX = (1110, 140, 1450, 260)
LOCK_BUTTON = (1220, 705)
BATTLE_BOX = (100, 80, 700, 200)


def mean_diff(png_a: bytes, png_b: bytes) -> float:
    from PIL import Image, ImageChops
    a = Image.open(io.BytesIO(png_a)).convert("L")
    b = Image.open(io.BytesIO(png_b)).convert("L")
    if a.size != b.size:
        b = b.resize(a.size)
    diff = ImageChops.difference(a, b)
    data = list(diff.getdata())
    return sum(data) / max(1, len(data))


def crop(png: bytes, box: tuple[int, int, int, int]) -> bytes:
    from PIL import Image
    im = Image.open(io.BytesIO(png)).crop(box)
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return buf.getvalue()


def hero_live() -> str | None:
    try:
        d = json.load(urllib.request.urlopen("http://127.0.0.1:8780/status", timeout=3))
        return d.get("hero_live")
    except Exception:  # noqa: BLE001
        return None


def main() -> int:
    send = make_dota_sender(gap_ms=20)
    from mirx.agents import linux_dota as ld
    w = ld.find_dota_window()
    if w is None:
        print("no Dota window")
        return 1
    target = ld.DotaTarget(xid=w["xid"], pid=w["pid"], x=w["x"], y=w["y"], w=w["w"], h=w["h"])
    name_tpl = (TPL / "pick_name_morphling.png").read_bytes()
    battle_tpl = (TPL / "pick_battle_morphling.png").read_bytes()
    send([{"click": [PORTRAIT[0], PORTRAIT[1]], "button": 1}])
    time.sleep(0.8)
    shot = target.capture_png()
    d_name = mean_diff(crop(shot, NAME_BOX), name_tpl)
    print(f"name panel diff {d_name:.1f}")
    if d_name > 14:
        print("FAIL: name panel does not read MORPHLING")
        return 1
    send([{"click": [LOCK_BUTTON[0], LOCK_BUTTON[1]], "button": 1}])
    time.sleep(1.5)
    shot = target.capture_png()
    d_battle = mean_diff(crop(shot, BATTLE_BOX), battle_tpl)
    print(f"battle banner diff {d_battle:.1f}")
    if d_battle > 14:
        print("FAIL: strategy screen does not read ENTERING BATTLE AS MORPHLING")
        return 1
    for _ in range(20):
        live = hero_live()
        if live:
            if live == "npc_dota_hero_morphling":
                print("OK: game state hero is npc_dota_hero_morphling")
                return 0
            print(f"FAIL: game state hero is {live}")
            return 1
        time.sleep(1.0)
    print("FAIL: game state never reported the hero")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
