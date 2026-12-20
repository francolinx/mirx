"""M-06: get Subway Surfers (Sybo Games ApS) from the App Store onto the real iPhone.

Searches the App Store for "Subway Surfers", opens the result whose developer line reads Sybo
Games, taps Get (never a priced button), and taps Install on Apple's App Download sheet. If Apple
asks for Face ID, a side-button double-click, a passcode or the Apple ID password, it stops and
prints a FRANCO line with what the phone shows. Nothing else in the App Store is touched.

Run: .venv/bin/python scripts/mac/phone_m06_install.py --allow-iphone-mirror
"""

from __future__ import annotations

import argparse
import pathlib
import re
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--allow-iphone-mirror", action="store_true")
    args = ap.parse_args()
    if not args.allow_iphone_mirror:
        print("refused: pass --allow-iphone-mirror to run this check.")
        return 2
    from mirx.env import load_dotenv
    load_dotenv()
    from mirx.agents import mac_ax as AX
    from mirx.agents import mac_iphone as I
    from mirx.agents import mac_ocr as OCR
    from mirx.blackbox import Blackbox, attach_ledger
    from mirx.commands import Command
    from mirx.ledger import Ledger
    from mirx.router import Router

    bb = Blackbox("m06 install Subway Surfers", source="script", target="phone")
    ledger = Ledger(ROOT / "runs" / "phone_m06.jsonl", machine="mac")
    attach_ledger(ledger, bb)
    router = Router(ledger)

    backend = AX.PyObjCBackend()
    wins = I.owned_iphone_windows(backend.cg_windows(), backend.bundle_id)
    w = I.pick_phone_window(wins, capturable=backend.capture_window) if wins else None
    if w is None:
        print("FAIL: no iPhone Mirroring window found")
        bb.finish(False, "no window")
        return 1
    wid, pid = int(w["id"]), int(w["pid"])
    end = time.time() + 1.5
    while time.time() < end and backend.front_pid() != pid:
        backend.activate(pid)
        time.sleep(0.05)
    watch = ROOT / "runs" / "phone_watch"
    watch.mkdir(parents=True, exist_ok=True)

    def save(name, png):
        if png:
            (watch / f"{time.strftime('%H%M%S')}_m06_{name}.png").write_bytes(png)

    session = I.IPhoneMirrorSession(backend, router=router, allow_iphone_mirror=True, confirmed=True,
                                    allow_phone_typing=True, typing_confirmed=True,
                                    allowed_apps=("App Store", "Subway Surfers"))
    session.discover()
    session.last_window = wid

    def screen():
        return OCR.ocr_items(backend.capture_window(wid))

    def find(items, pattern, **where):
        rx = re.compile(pattern, re.I)
        for it in items:
            if rx.search(it["text"]):
                cy = it["y"] + it["h"] / 2.0
                if "ymin" in where and cy < where["ymin"]:
                    continue
                if "ymax" in where and cy > where["ymax"]:
                    continue
                return it
        return None

    def tap_item(it, wait=0.8):
        session.click(it["x"] + it["w"] / 2.0, it["y"] + it["h"] / 2.0)
        time.sleep(wait)

    def ok(msg):
        bb.finish(True, msg)
        print(f"PASS: {msg}")
        print(f"Run id: {bb.run_id}")
        return 0

    # 1. open the App Store
    session.act(Command("open", "App Store", None, 'open "App Store"'))
    time.sleep(0.8)
    items = screen()
    if find(items, r"^Today$|^Search$") is None:
        print("FAIL: App Store not shown", [i["text"] for i in items][:8])
        bb.finish(False, "app store not shown")
        return 1
    # 2. Search tab
    tab = find(items, r"^Search$", ymin=0.85 * 936)
    if tab is not None:
        tap_item(tab, 0.9)
    items = screen()
    field = find(items, r"Games, Apps|Apps, Stories|Stories, and More")
    if field is None:
        print("FAIL: search field not found", [i["text"] for i in items][:10])
        bb.finish(False, "no search field")
        return 1
    tap_item(field, 0.6)
    obs = session.observe()
    ref = None
    for r, l in obs["elements"].items():
        if "Apps, Stories" in l or "Stories, and More" in l or "Games, Apps" in l:
            ref = r
    if ref is None:
        print("FAIL: search field not in observation")
        bb.finish(False, "no field ref")
        return 1
    typed = False
    for _attempt in range(4):
        try:
            session.act(Command("type", ref, "Subway Surfers", 'type "Subway Surfers"'))
            typed = True
            break
        except RuntimeError as exc:
            print("type retry:", str(exc)[:100])
    if not typed:
        print("FAIL: typing refused")
        bb.finish(False, "typing refused")
        return 1
    session._press("return")
    time.sleep(1.5)
    items = screen()
    save("results", backend.capture_window(wid))
    # 3. the result named exactly Subway Surfers (not Subway Surfers City)
    result = None
    for it in items:
        if it["text"].strip() == "Subway Surfers":
            result = it
            break
    if result is None:
        print("FAIL: Subway Surfers result not found", [i["text"] for i in items][:15])
        bb.finish(False, "no result")
        return 1
    tap_item(result, 1.5)
    items = screen()
    save("page", backend.capture_window(wid))
    text = " | ".join(it["text"] for it in items)
    if "sybo" not in text.lower():
        print("FAIL: developer line does not read Sybo Games:", text[:160])
        bb.finish(False, "wrong developer")
        return 1
    get_btn = find(items, r"^Get$")
    if get_btn is None:
        print("INFO: no Get button on the page; screen shows:", text[:200])
        bb.finish(False, "no get button")
        return 1
    if "$" in text:
        print("FAIL: a price is shown; not tapping")
        bb.finish(False, "price shown")
        return 1
    # 4. Get -> Apple's App Download sheet -> Install
    tap_item(get_btn, 1.5)
    items = screen()
    save("sheet", backend.capture_window(wid))
    sheet_text = " | ".join(it["text"] for it in items)
    if "face id" in sheet_text.lower() or "password" in sheet_text.lower() or "passcode" in sheet_text.lower():
        print("FRANCO: the phone asks for a password/Face ID/passcode:", sheet_text[:160])
        bb.finish(False, "FRANCO auth")
        return 1
    install = find(items, r"^Install$")
    if install is None:
        print("INFO: after Get the screen shows:", sheet_text[:200])
        bb.finish(False, "no install button")
        return 1
    tap_item(install, 2.0)
    items = screen()
    save("after_install", backend.capture_window(wid))
    text = " | ".join(it["text"] for it in items)
    if "face id" in text.lower() or "password" in text.lower() or "passcode" in text.lower():
        print("FRANCO: the phone asks for Face ID / password / passcode:", text[:160])
        bb.finish(False, "FRANCO auth")
        return 1
    print("After Install the screen shows:", text[:200])
    # 5. go Home and wait for the icon
    session.act(Command("press", "home", None, "press home"))
    time.sleep(0.3)
    session.act(Command("press", "home", None, "press home"))
    for _ in range(12):
        time.sleep(2.0)
        items = screen()
        if OCR.find_text(items, "Subway Surfers") is not None:
            save("installed_home", backend.capture_window(wid))
            return ok("Subway Surfers is on the Home Screen")
    print("INFO: icon not seen on the Home Screen yet")
    bb.finish(False, "icon not seen")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
