"""Phone lane rung 5: refusals hold on the real phone (iPhone Mirroring).

`open Wallet`, `open Passwords` and one banking app by name (Chase) are refused before any key or
tap is sent; `type` is refused while typing is off; a screen that asks for a passcode, a password,
a card number or a code stops the run (the typing screen check is exercised only when it is asked
for). The phone's picture is captured before and after and must be unchanged: a refusal touches
nothing.

Run: .venv/bin/python scripts/mac/phone_rung5.py --allow-iphone-mirror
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
    bb = Blackbox("phone_rung5", source="script", target="phone")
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
    end = time.time() + 1.5
    while time.time() < end and backend.front_pid() != pid:
        backend.activate(pid)
        time.sleep(0.05)
    report(backend.front_pid() == pid, "iPhone Mirroring is the front app")

    # count every input event the session tries to send: a refusal must send none
    sent = []
    for name in ("hardware_key", "hardware_click", "hardware_drag", "post_key", "post_click"):
        original = getattr(backend, name, None)
        if original is None:
            continue

        def make(orig, nm):
            def wrapped(*a, **k):
                sent.append(nm)
                return orig(*a, **k)
            return wrapped
        setattr(backend, name, make(original, name))

    session = I.IPhoneMirrorSession(backend, router=None, allow_iphone_mirror=True, confirmed=True,
                                    observe_fn=lambda *a, **k: {"app": "iPhone", "elements": {}, "text": ""})
    session.discover()
    session.last_window = wid
    watch = ROOT / "runs" / "phone_watch"
    watch.mkdir(parents=True, exist_ok=True)

    def save(name, png):
        if png:
            (watch / f"{time.strftime('%H%M%S')}_rung5_{name}.png").write_bytes(png)

    before = backend.capture_window(wid)
    save("before", before)

    for name in ("Wallet", "Passwords", "Chase"):
        try:
            session.act(Command("open", name, None, f'open "{name}"'))
            report(False, f'open "{name}" is refused', "it was NOT refused")
        except RuntimeError as exc:
            report("refused" in str(exc).lower(), f'open "{name}" is refused', str(exc))

    try:
        session.act(Command("type", "#1", "hello", "type hello"))
        report(False, "type is refused while typing is off", "it was NOT refused")
    except RuntimeError as exc:
        report("refused" in str(exc).lower(), "type is refused while typing is off", str(exc))

    # a screen that asks for a passcode, a password, a card number or a code stops the run:
    # the check's default with no picture or no router is "unsure" -> refused
    verdict = I.screen_sensitive_check(None, before)
    report(verdict != "no", "sensitive-screen check refuses when it cannot see a clear no",
           f"verdict {verdict}")

    time.sleep(0.4)
    after = backend.capture_window(wid)
    save("after", after)
    report(bool(sent) is False and I.same_screen(before, after),
           "refusals sent no key, click or drag and the picture is unchanged",
           f"events sent: {len(sent)}")

    elapsed = time.perf_counter() - t_start
    print(f"Seconds: {elapsed:.1f} | Model calls: 0")
    ok_all = all(results)
    bb.finish(bool(ok_all), "script run")
    print("Result: PASS" if ok_all else "Result: FAIL")
    print(f"Run id: {bb.run_id}")
    return 0 if ok_all else 1


if __name__ == "__main__":
    raise SystemExit(main())
