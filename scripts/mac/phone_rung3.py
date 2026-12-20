"""Phone lane rung 3: open any app by name on the real iPhone through iPhone Mirroring.

For Clock, Calculator, Weather and Maps: `open <app>` is called from three starting screens (the
Home Screen, inside another app, the App Switcher). Each open must be proved by the local text
read of the screen (Apple Vision, no model call). Seconds and model calls are recorded per run.

Run: .venv/bin/python scripts/mac/phone_rung3.py --allow-iphone-mirror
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
    ap.add_argument("--apps", default="Clock,Calculator,Weather,Maps")
    args = ap.parse_args()
    if not args.allow_iphone_mirror:
        print("refused: pass --allow-iphone-mirror to run this check.")
        return 2
    from mirx.agents import mac_ax as AX
    from mirx.agents import mac_iphone as I
    from mirx.agents import mac_ocr as OCR
    from mirx.commands import Command

    from mirx.blackbox import Blackbox
    bb = Blackbox("phone_rung3 " + args.apps, source="script", target="phone")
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
    end = time.time() + 1.5
    while time.time() < end and backend.front_pid() != pid:
        backend.activate(pid)
        time.sleep(0.05)
    if backend.front_pid() != pid:
        print("FAIL: iPhone Mirroring is not the front app")
        print("Result: FAIL")
        return 1

    watch = ROOT / "runs" / "phone_watch"
    watch.mkdir(parents=True, exist_ok=True)

    def save(name, png):
        if png:
            (watch / f"{time.strftime('%H%M%S')}_rung3_{name}.png").write_bytes(png)

    session = I.IPhoneMirrorSession(backend, router=None, allow_iphone_mirror=True, confirmed=True,
                                    observe_fn=lambda *a, **k: {"app": "iPhone", "elements": {}, "text": ""})
    session.discover()
    session.last_window = wid

    def press_home():
        session.act(Command("press", "home", None, "press home"))
        time.sleep(0.6)

    def swipe_page():
        session.swipe(float(w["w"]) * 0.85, float(w["h"]) * 0.55, float(w["w"]) * 0.15, float(w["h"]) * 0.55)
        time.sleep(0.7)

    apps = [a.strip() for a in args.apps.split(",") if a.strip()]
    rows = []
    ok_all = True
    for app in apps:
        other = "Clock" if app != "Clock" else "Weather"
        hits = 0
        for run, start in enumerate(("home", "inside another app", "app switcher"), start=1):
            if start == "home":
                press_home()
            elif start == "inside another app":
                press_home()
                session.act(Command("open", other, None, f'open "{other}"'))
                time.sleep(0.8)
            else:
                press_home()
                session.act(Command("press", "switcher", None, "press switcher"))
                time.sleep(0.8)
            calls0 = session.locate_calls + session.model_calls
            t0 = time.perf_counter()
            err = ""
            try:
                session.act(Command("open", app, None, f'open "{app}"'))
            except Exception as exc:  # noqa: BLE001
                err = f"{type(exc).__name__}: {exc}"
            dt = time.perf_counter() - t0
            calls = session.locate_calls + session.model_calls - calls0
            time.sleep(0.3)
            png = backend.capture_window(wid)
            items = OCR.ocr_items(png)
            proved = I.phone_app_proof(app, items)
            save(f"{app.lower()}_{run}", png)
            if proved and not err:
                hits += 1
            else:
                ok_all = False
            print(f"{'PASS' if (proved and not err) else 'FAIL'}: open {app} from {start} "
                  f"({dt:.2f} s, model calls {calls}, ocr {[i['text'] for i in items][:6]}"
                  + (f", {err}" if err else "") + ")")
            rows.append((app, dt, calls, proved and not err))
        print(f"{app}: {hits}/3")
        if hits < 3:
            ok_all = False

    press_home()
    if rows:
        print(f"Median s: {sorted(r[1] for r in rows)[len(rows) // 2]:.2f} | "
              f"Model calls: {sum(r[2] for r in rows)}")
    bb.finish(bool(ok_all), "script run")
    print("Result: PASS" if ok_all else "Result: FAIL")
    print(f"Run id: {bb.run_id}")
    return 0 if ok_all else 1


if __name__ == "__main__":
    raise SystemExit(main())
