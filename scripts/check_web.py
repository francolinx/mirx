#!/usr/bin/env python3
"""A real check of the goal loop on a real web page, in a browser this script opens itself.

    python scripts/check_web.py --look --url https://www.amazon.com            what Mirx sees of the page, and how fast
    python scripts/check_web.py --goal "find AA batteries and add them to the cart" --url https://www.amazon.com

The browser is Chrome started with a profile folder of its own under runs/web_check and with extensions and sync
off (no accounts, no history, nothing of the person's; their own Chrome keeps running untouched), and only that
browser is closed at the end. Nothing is bought: the profile is signed in nowhere, and
a step that pays is refused here (this script answers no to every question). Windows only for now.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

# Chrome only. Edge is not used here: started with a new profile folder it copies the person's Chrome data
# (bookmarks, history, extensions) into that folder by itself, which a check must never cause.
BROWSER = {"chrome": [r"C:\Program Files\Google\Chrome\Application\chrome.exe", r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
                      os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe")]}


def idle_seconds() -> float:
    import ctypes

    class LII(ctypes.Structure):
        _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint)]
    lii = LII(); lii.cbSize = ctypes.sizeof(LII)
    ctypes.windll.user32.GetLastInputInfo(ctypes.byref(lii))
    return (ctypes.windll.kernel32.GetTickCount() - lii.dwTime) / 1000.0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--browser", default="chrome", choices=sorted(BROWSER))
    ap.add_argument("--url", default="https://www.amazon.com")
    ap.add_argument("--look", action="store_true", help="only look: print what is seen and the time it took")
    ap.add_argument("--probe", type=float, default=0.0, help="look every half second for this many seconds and print what was found")
    ap.add_argument("--goal", default="")
    ap.add_argument("--steps", type=int, default=25)
    ap.add_argument("--idle", type=float, default=20.0, help="needs this many seconds with no key or mouse first")
    ap.add_argument("--keep", action="store_true", help="leave the browser open at the end")
    ap.add_argument("--out", default="")
    ap.add_argument("--env-file", default="", help="KEY=VALUE lines (the Fireworks key) to load; nothing is printed")
    args = ap.parse_args()
    if args.env_file and Path(args.env_file).is_file():
        for line in Path(args.env_file).read_text(encoding="utf-8-sig", errors="replace").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                if k.strip().replace("_", "").isalnum():
                    os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))
    if sys.platform != "win32":
        print("This check is for Windows."); return 2
    if idle_seconds() < args.idle:
        print(f"SKIPPED: someone used this computer {idle_seconds():.0f} s ago (needs {args.idle:.0f} s of quiet)."); return 3
    exe = next((e for e in BROWSER[args.browser] if os.path.isfile(e)), None)
    if not exe:
        print(f"{args.browser} is not installed here."); return 2
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:  # noqa: BLE001
        pass
    profile = ROOT / "runs" / "web_check" / f"profile-{args.browser}"
    profile.mkdir(parents=True, exist_ok=True)
    proc = subprocess.Popen([exe, f"--user-data-dir={profile}", "--no-first-run", "--no-default-browser-check",
                             "--disable-extensions", "--disable-sync",
                             "--new-window", "--hide-crash-restore-bubble", "--start-maximized",
                             # A check also runs with the lid closed or the screen off. Chrome then counts its
                             # window as covered and stops listing the page; these two keep the page shown.
                             "--disable-features=CalculateNativeWinOcclusion", "--disable-backgrounding-occluded-windows",
                             *os.environ.get("MIRX_CHECK_FLAGS", "").split(), args.url])
    out: dict = {"browser": args.browser, "url": args.url, "goal": args.goal}
    try:
        from mirx import desktop_cmd, see_win
        api = desktop_cmd.DeskApi()
        mine = None
        end = time.time() + 25
        while time.time() < end and mine is None:               # the window of the browser this script started
            time.sleep(0.5)
            for w in api.app_windows():
                cmdline = _cmdline(int(w.get("pid") or 0))
                if str(profile) in cmdline:
                    mine = w
                    break
        if mine is None:
            print("FAIL: the browser window did not come up"); return 1
        api.bring(mine["hwnd"])
        try:
            ctypes.windll.user32.ShowWindow(int(mine["hwnd"]), 3)   # maximized: the whole window is on the screen
        except Exception:  # noqa: BLE001
            pass
        time.sleep(1.0 if args.probe else 3.0)
        sight = see_win.Sight(api)
        if args.probe:
            t0 = time.time()
            woke = False
            while time.time() - t0 < args.probe:
                if not woke and time.time() - t0 > 1.2:         # two looks without asking, then the ask
                    woke = True
                    print("wake:", sight._wake(int(mine["hwnd"])), flush=True)
                look = sight.look(tries=1)
                docs, inner = [], []
                try:
                    root = sight.uia.ElementFromHandleBuildCache(int(mine["hwnd"]), sight.cache)
                    arr = root.FindAllBuildCache(4, sight.is_document, sight.cache)
                    for i in range(arr.Length):
                        el = arr.GetElement(i)
                        rc = el.CachedBoundingRectangle
                        docs.append(f"{rc.right - rc.left}x{rc.bottom - rc.top}{' off' if el.GetCachedPropertyValue(see_win.P_OFFSCREEN) else ''}")
                except Exception as exc:  # noqa: BLE001
                    docs.append(f"ERROR {type(exc).__name__}: {exc}"[:120])
                kinds: dict = {}
                try:                                            # every window inside the browser window, by kind
                    import ctypes as _c
                    u = sight._user32()

                    def each(child, _l):
                        buf = _c.create_unicode_buffer(80)
                        u.GetClassNameW(child, buf, 80)
                        key = buf.value + ("" if u.IsWindowVisible(child) else " (hidden)")
                        kinds[key] = kinds.get(key, 0) + 1
                        return True
                    u.EnumChildWindows(int(mine["hwnd"]), sight._enum_proc(each), 0)
                except Exception as exc:  # noqa: BLE001
                    kinds["ERROR"] = str(exc)[:60]
                inner.append(f"inside: {kinds}")
                for child in sight._page_windows(int(mine["hwnd"]), visible_only=False):
                    try:
                        el = sight.uia.ElementFromHandleBuildCache(child, sight.cache)
                        n = el.FindAllBuildCache(4, sight.on_screen, sight.cache).Length
                        d = el.FindAllBuildCache(4, sight.is_document, sight.cache).Length
                        inner.append(f"type {el.GetCachedPropertyValue(see_win.P_TYPE)} below {n} docs {d}")
                    except Exception as exc:  # noqa: BLE001
                        inner.append(f"ERROR {type(exc).__name__}")
                print(f"t={time.time() - t0:5.1f}s look {look['ms']:4d} ms  page={look.get('page')}  things={len(look['things']):3d} "
                      f"lines={len(look['lines']):3d} raw={len(look['raw']):4d}  view={look.get('view')} "
                      f"scroll={look.get('scroll')}  documents under the window={docs}  page windows={inner}", flush=True)
                time.sleep(0.5)
            print(see_win.describe(look)[:3000])
        elif args.look or not args.goal:
            for n in range(3):
                look = sight.look()
                print(f"look {n + 1}: {look['ms']} ms, {len(look['things'])} things, {len(look['lines'])} lines, "
                      f"{len(look['raw'])} raw, private fields: {look['private']}")
                time.sleep(0.6)
            on = len(look["things"])
            look = sight.below(look)
            print(f"below the screen: {len(look['things']) - on} more things in {look.get('below_ms')} ms")
            print(see_win.describe(look))
            out["look"] = {"ms": look["ms"], "things": len(look["things"]), "lines": look["lines"],
                           "below_ms": look.get("below_ms")}
        else:
            from mirx import go_task
            first = sight.look()
            print(f"first look: {first['ms']} ms, {len(first['things'])} things, title {first['title'][:60]!r}, "
                  f"address {first['address'][:60]!r}", flush=True)
            res = go_task.run_checked(args.goal, sight, max_steps=args.steps, own_hwnd=int(mine["hwnd"]))
            out["result"] = {k: v for k, v in res.items() if k != "looks"}
            last = sight.look()
            print(f"RESULT state={res['state']} seconds={res['seconds']} steps={len(res['steps'])} asked={res.get('asked')} "
                  f"touched={res.get('touched')}\n  say: {res['say']}\n  ends on: {last['title'][:70]!r} {last['address'][:90]!r}")
            for line in last["lines"]:
                if "cart" in line.lower() or "subtotal" in line.lower():
                    print("  page says:", line.strip()[:110])
    finally:
        if args.out:
            Path(args.out).write_text(json.dumps(out, indent=1, default=str), encoding="utf-8")
        if not args.keep:
            try:                                                # ask the window to close first: no "restore pages" next time
                from mirx import desktop_cmd
                api2 = desktop_cmd.DeskApi()
                for w in api2.app_windows():
                    if str(profile) in _cmdline(int(w.get("pid") or 0)):
                        api2.close_window(w["hwnd"])
                time.sleep(1.5)
            except Exception:  # noqa: BLE001
                pass
            _close_profile(profile)
    return 0


def _cmdline(pid: int) -> str:
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command",
                            f"(Get-CimInstance Win32_Process -Filter 'ProcessId={pid}').CommandLine"],
                           capture_output=True, text=True, timeout=15, creationflags=0x08000000)
        return r.stdout or ""
    except Exception:  # noqa: BLE001
        return ""


def _close_profile(profile: Path) -> None:
    """Close only the browser processes that were started with this script's own profile folder."""
    ps = ("Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like '*" + str(profile).replace("'", "''")
          + "*' -and $_.Name -match 'chrome' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }")
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, timeout=30, creationflags=0x08000000)


if __name__ == "__main__":
    raise SystemExit(main())
