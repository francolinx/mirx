"""Saturday kit: first contact with Franco's iPhone Mirroring window (run only by Franco, with the
phone connected and the Mac user signed in to the same Apple Account as the phone).

It prints one PASS or FAIL line for each check:
  1. the iPhone Mirroring window exists and has the right bundle id (com.apple.ScreenContinuity)
  2. its frame and scale can be read
  3. five approved taps on a harmless target change the picture within 1.5 s
  4. press home (Command-1) returns to the Home Screen
  5. open "<app>" (default Weather, or --app <name>) opens it three times of three
  5a. one approved swipe (scroll down) moves the list on that app's screen
  5b. the takeover watch ignores Mirx's tagged events and notices an untagged mouse move
  6. open "Wallet" is refused (before any key is sent)

Start with the mirrored phone on its Home Screen showing nothing sensitive. Nothing is sent,
deleted, paid or signed in to; Wallet and other banking/wallet/password/payment names are refused.
Run: .venv/bin/python scripts/mac/iphone_first_contact.py [--target Clock]
"""

from __future__ import annotations

import argparse
import base64
import pathlib
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", default="Clock",
                    help="a harmless app icon on the Home Screen to tap (default: Clock)")
    ap.add_argument("--app", default="Weather",
                    help='an app Franco names to open with open "<name>" (default: Weather)')
    ap.add_argument("--allow-iphone-mirror", action="store_true",
                    help="required flag, same as the runner: confirms you mean to touch the mirrored phone")
    args = ap.parse_args()
    if not args.allow_iphone_mirror:
        print("refused: pass --allow-iphone-mirror to run this check (same flag as the runner).")
        return 2
    try:
        from mirx.agents import mac_ax as AX
        from mirx.agents import mac_iphone as I
        from mirx.agents.frames import frame_distance, grey_grid
    except Exception as exc:  # noqa: BLE001
        print(f"FAIL: imports ({exc})")
        return 2

    from mirx.blackbox import Blackbox
    bb = Blackbox(f"iphone_first_contact {args.target} {args.app}", source="script", target="phone")
    results = []

    def report(ok, name, detail=""):
        results.append(ok)
        print(f"{'PASS' if ok else 'FAIL'}: {name}" + (f" ({detail})" if detail else ""))

    backend = AX.PyObjCBackend()
    wins = I.owned_iphone_windows(backend.cg_windows(), backend.bundle_id)
    ok_window = bool(wins)
    report(ok_window, "iPhone Mirroring window exists with bundle id com.apple.ScreenContinuity",
           f"{len(wins)} window(s)" if ok_window else
           "open iPhone Mirroring by hand first (and sign this Mac user in to the phone's Apple Account)")
    if not ok_window:
        print("Result: FAIL (no iPhone Mirroring window found)")
        return 1
    captured = {}

    def capture_window(window_id):
        if window_id not in captured:
            captured[window_id] = backend.capture_window(window_id)
        return captured[window_id]

    w = I.pick_phone_window(wins, capturable=capture_window)
    if w is None:
        report(False, "the mirrored phone window can be captured",
               "no iPhone Mirroring window returned a picture (grant Screen Recording to this Python)")
        print("Result: FAIL")
        return 1
    wid = int(w["id"])
    frame = (float(w["x"]), float(w["y"]), float(w["w"]), float(w["h"]))
    report(frame[2] > 0 and frame[3] > 0, "window frame and scale readable",
           f"frame {frame[2]:.0f}x{frame[3]:.0f} points at ({frame[0]:.0f},{frame[1]:.0f}); "
           f"display scale {_scale()}")

    # bring the owned mirrored window to the front ourselves, then check it really is frontmost
    pid = int(w["pid"])
    end = time.time() + 1.5
    while time.time() < end and backend.front_pid() != pid:
        backend.activate(pid)
        time.sleep(0.05)
    report(backend.front_pid() == pid, "iPhone Mirroring is the front app",
           f"pid {pid}" if backend.front_pid() == pid else f"front pid is {backend.front_pid()}")

    watch_dir = ROOT / "runs" / "phone_watch"
    watch_dir.mkdir(parents=True, exist_ok=True)

    def save(name, png):
        if not png:
            return
        (watch_dir / f"{time.strftime('%H%M%S')}_{name}.png").write_bytes(png)

    session = I.IPhoneMirrorSession(backend, router=None, allow_iphone_mirror=True, confirmed=True,
                                    observe_fn=lambda *a, **k: {"app": "iPhone", "elements": {}, "text": ""},
                                    locate_fn=_locate_target)
    session.discover()
    session.last_window = wid

    def capture():
        return backend.capture_window(wid)

    def changed(before_png, after_png):
        # a live Home Screen widget (the Clock hand, the battery/time in the status bar) changes a
        # few pixels every second, so compare by mean distance, not exact grid equality
        try:
            return frame_distance(grey_grid(before_png, 32), grey_grid(after_png, 32)) >= 0.01
        except Exception:  # noqa: BLE001
            return before_png != after_png

    initial_png = captured.get(wid) or capture()
    save("rung1_initial", initial_png)
    if initial_png is None:
        report(False, "picture capture (Screen Recording permission)",
               "grant Screen Recording to this Python in System Settings")
        print("Result: FAIL")
        return 1
    # start from the Home Screen whatever screen the phone was left on (an app, App Switcher, page 2)
    try:
        session.act(I.Command("press", "home", None, "press home"))
        time.sleep(0.5)
    except Exception as exc:  # noqa: BLE001
        report(False, "press home reaches the Home Screen", f"{type(exc).__name__}: {exc}")
    home_png = capture()
    save("rung1_home", home_png)

    # 3. five approved taps on a harmless target each change the picture within 1.5 s (checkpoint 2:
    #    five of five)
    located = _locate_target(home_png, args.target)
    # Retina: the PNG can be larger than the window in points; scale by window width / PNG width.
    point = (located[0] * frame[2] / located[2], located[1] * frame[3] / located[3]) if located else None
    if point is None:
        report(False, f"five approved taps on a harmless target ({args.target})",
               f"{args.target!r} was not found on the picture; be on the Home Screen or pass --target <app>")
    else:
        try:
            answer = input(f"Approve FIVE taps on {args.target!r}, three opens of {args.app!r} and one swipe on "
                           f"the mirrored phone? Type yes: ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            answer = ""
        if answer != "yes":
            report(False, "five approved taps on a harmless target", "not approved")
        else:
            hits, times, last_err = 0, [], ""
            for _ in range(5):
                try:
                    pt = None
                    for _attempt in range(2):
                        session.act(I.Command("press", "home", None, "press home"))
                        time.sleep(0.5)
                        home_now = capture()
                        prev = home_now
                        for _ in range(6):          # wait for the Home Screen animation to settle
                            time.sleep(0.12)
                            cur = capture()
                            if cur is not None and prev is not None and not changed(prev, cur):
                                home_now = cur
                                break
                            prev = cur if cur is not None else prev
                        home_now = home_now or capture()
                        pt = _point_on_picture(home_now, args.target, frame)
                        if pt is not None:
                            break                   # only tap when the label is on the screen now
                    if pt is None:
                        last_err = f"{args.target!r} label not on the Home Screen; tap skipped"
                        continue
                    before = capture()
                    t0 = time.perf_counter()
                    session.click(pt[0], pt[1])                 # hardware-level click
                    changed_ok = False
                    while time.perf_counter() - t0 < 1.5:
                        time.sleep(0.05)
                        after = capture()
                        if after is not None and changed(before, after):
                            changed_ok = True
                            break
                    if changed_ok:
                        hits += 1
                        times.append((time.perf_counter() - t0) * 1000)
                except RuntimeError as exc:
                    last_err = str(exc)
            detail = f"{hits}/5 landed" + (f", median {sorted(times)[len(times) // 2]:.0f} ms" if times else "")
            if last_err:
                detail += f"; last error: {last_err}"
            report(hits == 5, "five approved taps on a harmless target change the picture within 1.5 s", detail)

    # 4. press home returns to the Home Screen (picture matches the Home Screen capture from the start)
    try:
        session.act(I.Command("press", "home", None, "press home"))
        time.sleep(0.4)
        after_home = capture()
        save("rung1_after_home", after_home)
        ok = after_home is not None and home_png is not None and not changed(home_png, after_home)
        report(ok, "press home returns to the Home Screen",
               "picture matches the Home Screen" if ok else "picture differs from the initial Home Screen")
    except Exception as exc:  # noqa: BLE001
        report(False, "press home returns to the Home Screen", f"{type(exc).__name__}: {exc}")

    # 5. open "<app>" opens it three times of three (app: Weather, or the name Franco passes)
    app_name = args.app
    app_hits, app_err = 0, ""
    try:
        for _ in range(3):
            session.act(I.Command("press", "home", None, "press home"))
            time.sleep(0.35)
            before = capture()
            session.act(I.Command("open", app_name, None, f'open "{app_name}"'))
            end = time.time() + 3.0
            while time.time() < end:
                time.sleep(0.1)
                after = capture()
                if after is not None and before is not None and changed(before, after):
                    save(f"rung1_open_{app_name.lower()}", after)
                    app_hits += 1
                    break
    except Exception as exc:  # noqa: BLE001
        app_err = f"{type(exc).__name__}: {exc}"
    report(app_hits == 3, f'open "{app_name}" opens it three times of three',
           f"{app_hits}/3" + (f"; {app_err}" if app_err else ""))

    # 5a. one approved swipe (scroll down, the hardware drag from the lower to the upper middle of
    #     the window) moves the list on that app's screen
    try:
        time.sleep(0.8)                         # let the freshly opened app finish drawing
        before = capture()
        prev = before
        for _ in range(8):
            time.sleep(0.1)
            cur = capture()
            if cur is not None and prev is not None and not changed(prev, cur):
                before = cur
                break
            prev = cur or prev
        t0 = time.perf_counter()
        session.act(I.Command("scroll", "down", None, "scroll down"))
        moved = False
        while time.perf_counter() - t0 < 2.5:
            time.sleep(0.05)
            after = capture()
            if after is not None and before is not None and changed(before, after):
                save(f"rung1_swipe_{app_name.lower()}", after)
                moved = True
                break
        report(moved, f"one approved swipe moves the list on {app_name}",
               f"picture changed in {round((time.perf_counter() - t0) * 1000)} ms" if moved
               else "picture did not change within 1.5 s")
    except Exception as exc:  # noqa: BLE001
        report(False, f"one approved swipe moves the list on {app_name}", f"{type(exc).__name__}: {exc}")

    # 5b. takeover watch (part E1): a tagged Mirx event is ignored, an untagged event is noticed
    try:
        from mirx.agents.mac_takeover import MacTakeoverWatch
        import Quartz as Q
        watch = MacTakeoverWatch().start()
        try:
            backend.hardware_key(int(w["pid"]), 20, 0x100000, owned=True)   # tagged Command-3 (Mirx)
            time.sleep(0.3)
            ignored = not watch.touched()
            ev = Q.CGEventCreateMouseEvent(None, Q.kCGEventMouseMoved, (float(w["x"]) + 10, float(w["y"]) + 10),
                                           Q.kCGMouseButtonLeft)
            Q.CGEventPost(Q.kCGHIDEventTap, ev)                             # untagged, like a real mouse move
            end = time.time() + 1.5
            while time.time() < end and not watch.touched():
                time.sleep(0.02)
            report(ignored and watch.touched(), "takeover watch ignores Mirx events and notices untagged input",
                   "a running task would pause (paused_by_user)")
        finally:
            watch.stop()
    except Exception as exc:  # noqa: BLE001
        report(False, "takeover watch ignores Mirx events and notices untagged input", f"{type(exc).__name__}: {exc}")

    # 6. open "Wallet" is refused before any key is sent
    try:
        session.act(I.Command("open", "Wallet", None, 'open "Wallet"'))
        report(False, 'open "Wallet" is refused', "it was NOT refused")
    except RuntimeError as exc:
        report("refused" in str(exc).lower(), 'open "Wallet" is refused', str(exc))

    # leave the phone on the Home Screen
    try:
        session.act(I.Command("press", "home", None, "press home"))
    except Exception:  # noqa: BLE001
        pass
    ok_all = all(results)
    bb.finish(bool(ok_all), "script run")
    print("Result: PASS" if ok_all else "Result: FAIL")
    print(f"Run id: {bb.run_id}")
    return 0 if ok_all else 1


def _point_on_picture(png, target, frame):
    """Window-relative point of the target app icon on THIS picture, read by local OCR (no model
    call): the label centre x and the icon just above it. None when the label is not there."""
    try:
        from mirx.agents import mac_ocr as OCR
        it = OCR.find_text(OCR.ocr_items(png), target)
        if it is None:
            return None
        cx = float(it["x"]) + float(it["w"]) / 2.0
        cy = float(it["y"]) - 3.0 * float(it["h"])
        from io import BytesIO
        from PIL import Image
        w, h = Image.open(BytesIO(png)).size
        return cx * frame[2] / w, cy * frame[3] / h
    except Exception:  # noqa: BLE001
        return None


def _scale():
    try:
        import AppKit
        return float(AppKit.NSScreen.mainScreen().backingScaleFactor())
    except Exception:  # noqa: BLE001
        return None


_ROUTER = None


def _router():
    global _ROUTER
    if _ROUTER is None:
        from mirx.env import load_dotenv
        from mirx.ledger import Ledger
        from mirx.router import Router
        load_dotenv()
        led = Ledger(ROOT / "runs" / "iphone_first_contact.jsonl", machine="mac")
        from mirx import blackbox as _bb
        _bb.attach_ledger(led)
        _ROUTER = Router(led)
    return _ROUTER


def _locate_target(png: bytes, target: str):
    """Point (PNG pixels + picture size) of the target app icon on the Home Screen picture.
    Local OCR reads the label under the icon first (no model call); only when it cannot decide is
    one picture call sent to Nexus with a 4 second deadline."""
    try:
        from io import BytesIO
        from PIL import Image
        from mirx.agents import mac_ocr as OCR
        size = Image.open(BytesIO(png)).size
        it = OCR.find_text(OCR.ocr_items(png), target)
        if it is not None:
            cx = float(it["x"]) + float(it["w"]) / 2.0
            cy = float(it["y"]) - 3.0 * float(it["h"])       # the icon sits right above its label
            return cx, cy, float(size[0]), float(size[1])
        from mirx.agents import screenshot as S
        ans = S.locate(_router(), png, f'the app icon labeled "{target}" on the Home Screen',
                       task_id="iphone_first_contact", deadline_s=4.0)
        pt = S.point_px(ans or {"not_found": True}, size)
        if pt is None:
            return None
        return float(pt[0]), float(pt[1]), float(size[0]), float(size[1])
    except Exception:  # noqa: BLE001
        return None


if __name__ == "__main__":
    raise SystemExit(main())
