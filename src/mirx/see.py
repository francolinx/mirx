"""The eyes and hands of the goal loop (src/mirx/go_task.py) on this system.

Every system has its own way to list what is in the window in front and to click and type there. Each part
answers the same few calls, so the loop, its rules and its tests are one and the same everywhere:

    look() -> {"app", "title", "browser", "address", "things": [...], "lines": [...], "private": [...], ...}
    click(thing)  type_into(thing, text, enter)  keys(chord)  scroll(direction, screens)
    open(app)  goto(address)  back()  front()  begin()

    Windows   src/mirx/see_win.py     UI Automation, SendInput              measured on Chrome 159 and Edge 159
    macOS     src/mirx/see_mac.py     the Accessibility API, Quartz events  to be run on the Mac by its session
    Linux     src/mirx/see_linux.py   AT-SPI, xdotool                       to be run on the Spark by its session
"""

from __future__ import annotations

import sys


def sight():
    """The body for this system. Raises RuntimeError with the reason when this system has none that works."""
    if sys.platform == "win32":
        from . import see_win
        return see_win.Sight()
    if sys.platform == "darwin":
        from . import see_mac
        return see_mac.Sight()
    from . import see_linux
    return see_linux.Sight()


def main(argv: list[str] | None = None) -> int:
    """A real check of the eyes and of the goal loop in whatever window is in front.

        python -m mirx.see --look                    what Mirx sees of the window in front, and how fast
        python -m mirx.see --goal "add a pack of AA batteries to the cart on amazon.com"

    It waits --wait seconds first, so the window meant can be brought to the front. With --goal it acts in THAT
    window only (it stops when another one comes to the front or a person touches the mouse), and every
    question is answered no: nothing is paid for, sent or deleted, and nothing is signed in to. Use a browser
    window opened for the check, with nothing of the person's in it."""
    import argparse
    import json
    import time
    ap = argparse.ArgumentParser(prog="python -m mirx.see")
    ap.add_argument("--look", action="store_true")
    ap.add_argument("--goal", default="")
    ap.add_argument("--steps", type=int, default=16)
    ap.add_argument("--wait", type=float, default=4.0)
    args = ap.parse_args(argv)
    try:
        from .env import load_dotenv
        load_dotenv()
    except Exception:  # noqa: BLE001
        pass
    from . import see_win
    if sys.platform == "win32":
        see_win.com_here()
    body = sight()
    time.sleep(max(0.0, args.wait))
    if not args.goal:
        for n in range(3):
            look = body.look()
            print(f"look {n + 1}: {look['ms']} ms, {len(look['things'])} things, {len(look['lines'])} lines, "
                  f"{len(look.get('raw') or [])} read, private fields: {look['private']}"
                  + (f", stopped early: {look['cut']}" if look.get("cut") else "")
                  + (f"  BLOCKED: {look['blocked']}" if look.get("blocked") else ""), flush=True)
            time.sleep(0.6)
        if hasattr(body, "below"):
            on = len(look["things"])
            look = body.below(look)
            print(f"below the screen: {len(look['things']) - on} more things in {look.get('below_ms')} ms", flush=True)
        print(see_win.describe(look))
        return 0 if look["things"] else 1
    from . import go_task
    front = body.front() or {}
    first = body.look()
    print(f"first look: {first['ms']} ms, {len(first['things'])} things, in {first.get('app')}", flush=True)
    res = go_task.run_checked(args.goal, body, max_steps=args.steps, own_hwnd=int(front.get("hwnd") or 0))
    print(f"RESULT state={res['state']} seconds={res['seconds']} steps={len(res['steps'])} asked={res.get('asked')} "
          f"touched={res.get('touched')}\n  say: {res['say']}")
    print(json.dumps([{k: r.get(k) for k in ('n', 'do', 'model_ms', 'look_ms', 'result')} for r in res["steps"]])[:2000])
    return 0 if res["state"] == "done" else 1


if __name__ == "__main__":
    raise SystemExit(main())
