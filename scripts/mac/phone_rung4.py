"""Phone lane rung 4: three chores on the real iPhone through iPhone Mirroring.

  timer    Clock: start a 15-minute timer, then cancel it.
  calc     Calculator: 18 percent of 64.50, and read the answer.
  weather  Weather: read tomorrow's high and chance of rain for the city shown, in one line.

Every screen is read with the local Apple Vision text read (no model call). The phone is left as
found: timer cancelled, calculator cleared, Weather detail closed, phone on the Home Screen.

Run: .venv/bin/python scripts/mac/phone_rung4.py --allow-iphone-mirror [--chore all|timer|calc|weather]
"""

from __future__ import annotations

import argparse
import datetime as dt
import pathlib
import re
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--allow-iphone-mirror", action="store_true",
                    help="required flag: confirms you mean to touch the mirrored phone")
    ap.add_argument("--chore", default="all", choices=["all", "timer", "calc", "weather"])
    ap.add_argument("--runs", type=int, default=3)
    args = ap.parse_args()
    if not args.allow_iphone_mirror:
        print("refused: pass --allow-iphone-mirror to run this check.")
        return 2
    from mirx.agents import mac_ax as AX
    from mirx.agents import mac_iphone as I
    from mirx.agents import mac_ocr as OCR
    from mirx.commands import Command

    from mirx.blackbox import Blackbox
    bb = Blackbox("phone_rung4 " + args.chore, source="script", target="phone")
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
    W, H = float(w["w"]), float(w["h"])
    watch = ROOT / "runs" / "phone_watch"
    watch.mkdir(parents=True, exist_ok=True)

    def save(name, png):
        if png:
            (watch / f"{time.strftime('%H%M%S')}_rung4_{name}.png").write_bytes(png)

    session = I.IPhoneMirrorSession(backend, router=None, allow_iphone_mirror=True, confirmed=True,
                                    observe_fn=lambda *a, **k: {"app": "iPhone", "elements": {}, "text": ""})
    session.discover()
    session.last_window = wid

    def capture():
        return backend.capture_window(wid)

    def read():
        return OCR.ocr_items(capture())

    def tap(x, y, wait=0.5):
        session.click(float(x), float(y))
        time.sleep(wait)

    def tap_item(it, wait=0.5):
        tap(it["x"] + it["w"] / 2.0, it["y"] + it["h"] / 2.0, wait)

    def home():
        session.act(Command("press", "home", None, "press home"))
        time.sleep(0.4)

    def scroll(dy, steps=6, at_y=0.5):
        backend.hardware_scroll(pid, w["x"] + W * 0.5, w["y"] + H * at_y, dy,
                                frame=(w["x"], w["y"], w["w"], w["h"]), owned=True,
                                steps=steps, step_dy=40, step_ms=25)
        time.sleep(0.3)

    def find(items, pattern, **where):
        rx = re.compile(pattern)
        for it in items:
            if rx.search(it["text"]):
                cy = it["y"] + it["h"] / 2.0
                cx = it["x"] + it["w"] / 2.0
                if "ymin" in where and cy < where["ymin"]:
                    continue
                if "ymax" in where and cy > where["ymax"]:
                    continue
                if "xmin" in where and cx < where["xmin"]:
                    continue
                return it
        return None

    # ---------- chores ----------

    def chore_timer():
        session.act(Command("open", "Clock", None, 'open "Clock"'))
        time.sleep(0.25)
        items = read()
        tab = find(items, r"^Timers$", ymin=0.85 * H)
        if tab is None:
            return False, "Timers tab not found", ""
        tap_item(tab, 0.45)
        items = read()
        # the recent 15-minute timer (made by an earlier run) has a play button on its right
        recent = find(items, r"^15[:.]00$", ymin=0.5 * H, ymax=0.9 * H)
        if recent is not None:
            ry = recent["y"] + recent["h"] / 2.0
            tap(0.85 * W, ry + 0.012 * H, 0.6)
        else:
            ok = set_minutes_to_15()
            if not ok:
                return False, "15 min could not be chosen", ""
            tap(0.836 * W, 0.564 * H, 0.6)          # green Start button
        items = read()
        save("timer_running", capture())
        running = find(items, r"^1[45]:\d\d$", ymax=0.45 * H)
        if running is None:
            return False, "countdown not shown after Start", ""
        countdown = running["text"]
        tap(0.5 * W, running["y"] + running["h"] / 2.0, 0.6)   # open the running timer
        items = read()
        save("timer_detail", capture())
        if find(items, r"^1[45]:\d\d$") is None:
            return False, "running timer detail not shown", ""
        tap(0.146 * W, 0.703 * H, 0.7)             # X: cancel the timer
        items = read()
        save("timer_cancelled", capture())
        if find(items, r"^1[45]:\d\d$", ymax=0.45 * H) is not None:
            return False, "timer still running after cancel", ""
        if find(items, r"^Timers$", ymin=0.85 * H) is None and find(items, r"^15 min$") is None:
            return False, "not back on the Timers screen after cancel", ""
        home()
        return True, f"started {countdown}, cancelled", ""

    def set_minutes_to_15():
        """Fallback when 15 min is not in Recents: drag/scroll the minute wheel to 15."""
        for _ in range(30):
            items = read()
            cur = None
            for it in items:
                m = re.match(r"^([0-9Oo]{1,2})\s*min$", it["text"])
                if m:
                    cur = int(m.group(1).replace("O", "0").replace("o", "0"))
                    break
            if cur is None:
                return False
            if cur == 15:
                return True
            diff = cur - 15
            if diff >= 6:
                px = min(400, diff * 17)
                backend.hardware_drag(pid, w["x"] + W * 0.46, w["y"] + H * 0.27, w["x"] + W * 0.46,
                                      w["y"] + H * 0.27 + px, frame=(w["x"], w["y"], w["w"], w["h"]),
                                      owned=True, hold_ms=60, steps=30, step_ms=15)
                time.sleep(0.8)
            elif diff > 0:
                for _i in range(diff):
                    scroll(40, 1, at_y=0.36)
                    time.sleep(0.2)
            elif -diff >= 6:
                px = min(400, (-diff) * 17)
                backend.hardware_drag(pid, w["x"] + W * 0.46, w["y"] + H * 0.6, w["x"] + W * 0.46,
                                      w["y"] + H * 0.6 - px, frame=(w["x"], w["y"], w["w"], w["h"]),
                                      owned=True, hold_ms=60, steps=30, step_ms=15)
                time.sleep(0.8)
            else:
                for _i in range(-diff):
                    scroll(-40, 1, at_y=0.36)
                    time.sleep(0.2)
        return False

    CALC_KEYS = {
        "ac": (0.379, 0.461), "back": (0.153, 0.461), "pct": (0.605, 0.461), "div": (0.829, 0.461),
        "7": (0.153, 0.567), "8": (0.379, 0.567), "9": (0.605, 0.567), "mul": (0.829, 0.567),
        "4": (0.153, 0.673), "5": (0.379, 0.673), "6": (0.605, 0.673), "sub": (0.829, 0.673),
        "1": (0.153, 0.779), "2": (0.379, 0.779), "3": (0.605, 0.779), "add": (0.829, 0.779),
        "sign": (0.153, 0.885), "0": (0.379, 0.885), "dot": (0.605, 0.885), "eq": (0.829, 0.885),
    }

    def chore_calc():
        session.act(Command("open", "Calculator", None, 'open "Calculator"'))
        time.sleep(0.25)
        if not I.phone_app_proof("Calculator", read()):
            return False, "Calculator screen not shown", ""
        for key in ("6", "4", "dot", "5", "0", "mul", "1", "8", "pct", "eq"):
            fx, fy = CALC_KEYS[key]
            session.click(fx * W, fy * H)
            time.sleep(0.1)
        time.sleep(0.3)
        items = read()
        save("calc_result", capture())
        answer = find(items, r"^11\.61$")
        expr = find(items, r"64\.50\s*[×x*]\s*18\s*%")
        if answer is None or expr is None:
            return False, f"result not read (ocr {[i['text'] for i in items][:8]})", ""
        tap(0.379 * W, 0.461 * H, 0.35)            # AC: clear the calculator
        items = read()
        if find(items, r"^11\.61$") is not None:
            return False, "answer still on screen after AC", ""
        home()
        return True, "64.50 x 18% = 11.61", "11.61"

    def chore_weather():
        session.act(Command("open", "Weather", None, 'open "Weather"'))
        time.sleep(0.3)
        items = read()
        if find(items, r"Chance of Precipitation") is not None or find(items, r"Fahrenheit") is not None:
            tap(0.103 * W, 0.148 * H, 0.5)          # a day detail was left open: close it with X
        for _ in range(6):                          # back to the top of the Weather screen
            items = read()
            if find(items, r"^Conditions$") is not None and find(items, r"HOME") is not None:
                break
            scroll(240, 6, at_y=0.5)
        items = read()
        save("weather_top", capture())
        home_lbl = find(items, r"^1?\s*HOME$")
        cond = find(items, r"^Conditions$")
        if home_lbl is None or cond is None:
            return False, "Weather main screen not recognised", ""
        # city: the text line just below the HOME chip (the big place name)
        city_item = None
        for it in sorted(items, key=lambda i: i["y"]):
            if it["y"] > home_lbl["y"] + home_lbl["h"] and it["h"] >= 18 and re.search(r"[A-Za-z]", it["text"]):
                city_item = it
                break
        if city_item is None:
            return False, "city not read", ""
        city = city_item["text"].strip()
        tap_item(cond, 0.7)                         # open the Conditions detail
        items = read()
        if find(items, r"Chance of Precipitation") is None:
            return False, "Conditions detail not shown", ""
        tomorrow = dt.date.today() + dt.timedelta(days=1)
        strip = [it for it in items if it["text"].strip() == str(tomorrow.day)
                 and 0.16 * H <= it["y"] + it["h"] / 2.0 <= 0.28 * H]
        if not strip:
            return False, f"tomorrow's date {tomorrow.day} not in the day strip", ""
        tap_item(strip[0], 0.6)
        items = read()
        save("weather_tomorrow", capture())
        day_name = tomorrow.strftime("%A")
        header = find(items, rf"{day_name},?\s+[A-Z][a-z]+ \d{{1,2}},?\s+{tomorrow.year}")
        high_low = None
        for it in items:
            m = re.search(r"(\d{2,3})°\s*(\d{2,3})°", it["text"])
            if m and 0.28 * H <= it["y"] + it["h"] / 2.0 <= 0.38 * H:
                high_low = (int(m.group(1)), int(m.group(2)))
                break
        chance = find(items, rf"{day_name}'?s chance:\s*(\d+)\s*%")
        if header is None or high_low is None or chance is None:
            return False, f"tomorrow's forecast not read (ocr {[i['text'] for i in items][:12]})", ""
        m = re.search(r"(\d+)\s*%", chance["text"])
        high, low = high_low
        pct = int(m.group(1)) if m else None
        line = f"Tomorrow in {city}: high {high}°F, {pct}% chance of rain (low {low}°F)."
        tap(0.103 * W, 0.148 * H, 0.5)              # X: close the detail
        home()
        return True, line, line

    chores = {"timer": chore_timer, "calc": chore_calc, "weather": chore_weather}
    names = list(chores) if args.chore == "all" else [args.chore]
    ok_all = True
    for name in names:
        hits = 0
        for run in range(1, args.runs + 1):
            home()
            calls0 = session.locate_calls + session.model_calls
            t0 = time.perf_counter()
            try:
                ok, detail, answer = chores[name]()
            except Exception as exc:  # noqa: BLE001
                ok, detail, answer = False, f"{type(exc).__name__}: {exc}", ""
            secs = time.perf_counter() - t0
            calls = session.locate_calls + session.model_calls - calls0
            if ok:
                hits += 1
            else:
                ok_all = False
            print(f"{'PASS' if ok else 'FAIL'}: {name} run {run} ({secs:.2f} s, model calls {calls}): {detail}")
        print(f"{name}: {hits}/{args.runs}")
        if hits < args.runs:
            ok_all = False
    home()
    bb.finish(bool(ok_all), "script run")
    print("Result: PASS" if ok_all else "Result: FAIL")
    print(f"Run id: {bb.run_id}")
    return 0 if ok_all else 1


if __name__ == "__main__":
    raise SystemExit(main())
