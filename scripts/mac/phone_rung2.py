"""Phone lane rung 2: "Home, always" on the real iPhone through iPhone Mirroring.

From any screen (inside an app, the App Switcher, a second Home Screen page), one call gets back
to the first Home Screen page and proves it by the picture. The shortcuts are read from the iPhone
Mirroring app's own View menu through Accessibility (Home Screen, App Switcher, Spotlight); the
menu's real keys are compared with the keys this script sends.

Run: .venv/bin/python scripts/mac/phone_rung2.py --allow-iphone-mirror
"""

from __future__ import annotations

import argparse
import pathlib
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--allow-iphone-mirror", action="store_true",
                    help="required flag: confirms you mean to touch the mirrored phone")
    args = ap.parse_args()
    if not args.allow_iphone_mirror:
        print("refused: pass --allow-iphone-mirror to run this check.")
        return 2
    from mirx.agents import mac_ax as AX
    from mirx.agents import mac_iphone as I
    from mirx.commands import Command

    from mirx.blackbox import Blackbox
    bb = Blackbox("phone_rung2", source="script", target="phone")
    results = []
    t_start = time.perf_counter()

    def report(ok, name, detail=""):
        results.append(ok)
        print(f"{'PASS' if ok else 'FAIL'}: {name}" + (f" ({detail})" if detail else ""))

    backend = AX.PyObjCBackend()
    wins = I.owned_iphone_windows(backend.cg_windows(), backend.bundle_id)
    if not wins:
        print("FAIL: no iPhone Mirroring window found")
        print("Result: FAIL")
        return 1
    w = I.pick_phone_window(wins, capturable=backend.capture_window)
    if w is None:
        print("FAIL: the mirrored phone window cannot be captured")
        print("Result: FAIL")
        return 1
    wid, pid = int(w["id"]), int(w["pid"])
    frame = (float(w["x"]), float(w["y"]), float(w["w"]), float(w["h"]))
    end = time.time() + 1.5
    while time.time() < end and backend.front_pid() != pid:
        backend.activate(pid)
        time.sleep(0.05)
    report(backend.front_pid() == pid, "iPhone Mirroring is the front app",
           f"frame {frame[2]:.0f}x{frame[3]:.0f} at ({frame[0]:.0f},{frame[1]:.0f})")

    watch = ROOT / "runs" / "phone_watch"
    watch.mkdir(parents=True, exist_ok=True)

    def save(name, png):
        if png:
            (watch / f"{time.strftime('%H%M%S')}_rung2_{name}.png").write_bytes(png)

    def capture():
        return backend.capture_window(wid)

    def settle(timeout=1.5):
        prev = capture()
        if prev is None:
            return None
        end = time.time() + timeout
        while time.time() < end:
            time.sleep(0.12)
            cur = capture()
            if cur is not None and I.same_screen(prev, cur, 0.005):
                return cur
            prev = cur or prev
        return prev

    session = I.IPhoneMirrorSession(backend, router=None, allow_iphone_mirror=True, confirmed=True,
                                    observe_fn=lambda *a, **k: {"app": "iPhone", "elements": {}, "text": ""})
    session.discover()
    session.last_window = wid

    def press(name):
        session.act(Command("press", name, None, f"press {name}"))
        if name == "home":
            # cmd+1 from inside an app goes to the page its icon lives on; from any Home Screen
            # page a second cmd+1 goes to the first page (and on page 1 it is a no-op)
            time.sleep(0.2)
            session.act(Command("press", "home", None, "press home"))
        return settle()

    # 1. the real shortcuts from the app's own View menu
    menu = I.phone_view_menu_shortcuts(pid)
    want = {"Home Screen": "1", "App Switcher": "2", "Spotlight": "3"}
    ok_menu = all(menu.get(k) == v for k, v in want.items())
    report(ok_menu, "View menu shortcuts read through Accessibility",
           ", ".join(f"{k}=Cmd-{v}" for k, v in menu.items()) or "View menu not readable")

    # reference: the first Home Screen page
    ref = press("home")
    save("ref_home", ref)
    report(ref is not None, "first Home Screen page captured")

    def check_back(name, setup_png):
        save(f"{name}_start", setup_png)
        started_elsewhere = setup_png is not None and not I.same_screen(ref, setup_png)
        t0 = time.perf_counter()
        after = press("home")
        dt = time.perf_counter() - t0
        save(f"{name}_after_home", after)
        ok = started_elsewhere and I.same_screen(ref, after)
        report(ok, f"home from {name} returns to the first Home Screen page",
               f"{dt:.2f} s; " + ("picture matches the Home Screen" if ok else
                                 ("setup screen looked like Home" if not started_elsewhere
                                  else "picture differs from the Home Screen")))
        return ok

    # 2a. inside an app: Weather icon on page 1 (known position on this phone's Home Screen)
    session.click(358.0, 370.0)
    time.sleep(1.2)
    check_back("inside Weather", settle())

    # 2b. the App Switcher
    press("home")
    session.act(Command("press", "switcher", None, "press switcher"))
    time.sleep(0.8)
    check_back("the App Switcher", settle())

    # 2c. a second Home Screen page: swipe left from page 1
    press("home")
    session.swipe(frame[2] * 0.85, frame[3] * 0.55, frame[2] * 0.15, frame[3] * 0.55)
    time.sleep(0.8)
    check_back("a second Home Screen page", settle())

    # leave the phone on the first Home Screen page
    press("home")
    elapsed = time.perf_counter() - t_start
    print(f"Seconds: {elapsed:.1f} | Model calls: 0")
    ok_all = all(results)
    bb.finish(bool(ok_all), "script run")
    print("Result: PASS" if ok_all else "Result: FAIL")
    print(f"Run id: {bb.run_id}")
    return 0 if ok_all else 1


if __name__ == "__main__":
    raise SystemExit(main())
