#!/usr/bin/env python3
"""First run from a fresh clone: bring your Fireworks key, this does the rest and says what is missing.

    python scripts/first_run.py            make .env, a fleet token, and report what is installed
    python scripts/first_run.py --check    the same, then one small call to Nexus `auto` with your key

What it does, in order:
  1. Python 3.11 or newer.
  2. `.env` is made from `.env.example` when there is none (`.env` is git-ignored).
  3. `FLEET_TOKEN` is filled with a new random value when it is empty. It is the shared secret between
     the dispatcher on your machine and its agents; nobody has to invent one. It is never printed.
  4. `FIREWORKS_API_KEY`: set or not (never printed). This is the one thing you bring.
  5. Which parts of Mirx are installed, with the one pip line for the ones that are not.
  6. With --check and a key: one text call through `mirx.router.Router` (model `auto`); prints the model
     that served it. This is the only step that uses the network.

Nothing here needs a model, and nothing is sent anywhere without --check.

Exit status: without --check the script only reports, so it exits 0 when the only missing things are
the Fireworks key or extras (the READY / NOT READY YET line and the TODO lines are the signal) and 1
only when Python is too old. With --check it exits 1 if the key or the llm extra is missing or the
Nexus call fails.
"""
from __future__ import annotations

import argparse
import importlib.util
import os
import platform
import secrets
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

SYSTEM = {"Windows": "windows", "Darwin": "mac", "Linux": "linux"}.get(platform.system(), "linux")
PARTS = [  # (what it is for, extra, module that proves it is there, needed for the first demo)
    ("model calls through Nexus auto", "llm", "openai", True),
    ("dispatcher and cockpit", "server", "fastapi", True),
    ("tests", "dev", "pytest", True),
    ("browser agent (Practice Office)", "browser", "playwright", True),
    ("picture mode and drawing checks", "frames", "PIL", True),
    {"windows": ("Windows desktop agent (Notepad, Calculator, Paint)", "windows", "pywinauto", True),
     "mac": ("macOS desktop agent", "mac", "Quartz", True),
     "linux": ("Linux helpers (numpy; PyGObject comes from system packages)", "linux", "numpy", True)}[SYSTEM],
    ("voice on this machine's microphone (local Whisper)", "voice", "faster_whisper", False),
]


def read_env(path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if s and not s.startswith("#") and "=" in s:
            k, v = s.split("=", 1)
            out[k.strip()] = v.strip().strip('"').strip("'")
    return out


def set_env_value(path: Path, key: str, value: str) -> None:
    """Fill `key=` in place (keeps comments and order); append when the key is not in the file."""
    lines = path.read_text(encoding="utf-8").splitlines()
    for i, line in enumerate(lines):
        if line.strip().startswith(f"{key}=") and not line.split("=", 1)[1].strip():
            lines[i] = f"{key}={value}"
            break
    else:
        lines.append(f"{key}={value}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def prepare_env(root: Path = ROOT) -> dict:
    """Make .env and the fleet token when they are missing. Returns what was done; never a secret."""
    env, example = root / ".env", root / ".env.example"
    made = False
    if not env.exists():
        env.write_text(example.read_text(encoding="utf-8") if example.exists() else "FIREWORKS_API_KEY=\nFLEET_TOKEN=\n",
                       encoding="utf-8")
        made = True
    values = read_env(env)
    token_made = False
    if not values.get("FLEET_TOKEN"):
        set_env_value(env, "FLEET_TOKEN", secrets.token_urlsafe(32))
        token_made = True
    key = read_env(env).get("FIREWORKS_API_KEY") or os.environ.get("FIREWORKS_API_KEY")     # the file, or the environment
    return {"env_made": made, "token_made": token_made, "key_set": bool(key)}


def installed() -> list[tuple[str, str, bool, bool]]:
    return [(what, extra, importlib.util.find_spec(module) is not None, needed) for what, extra, module, needed in PARTS]


def chromium_cache() -> Path:
    """Where `playwright install chromium` puts the browser on this system."""
    override = os.environ.get("PLAYWRIGHT_BROWSERS_PATH")
    if override:
        return Path(override)
    home = Path.home()
    if SYSTEM == "windows":
        return Path(os.environ.get("LOCALAPPDATA", home / "AppData" / "Local")) / "ms-playwright"
    if SYSTEM == "mac":
        return home / "Library" / "Caches" / "ms-playwright"
    return home / ".cache" / "ms-playwright"


def chromium_installed(cache: Path | None = None) -> bool:
    """True when a Chromium build is already in the Playwright cache (no launch needed)."""
    root = cache or chromium_cache()
    try:
        return any(p.name.startswith(("chromium-", "chromium_headless_shell-")) for p in root.iterdir())
    except OSError:
        return False


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="also make one small call to Nexus auto with your key")
    args = ap.parse_args()
    ok = True
    py_ok = sys.version_info >= (3, 11)
    print(f"{'PASS' if py_ok else 'FAIL'}  Python {platform.python_version()} (3.11 or newer is needed)")
    ok &= py_ok
    state = prepare_env()
    print(f"PASS  .env {'made from .env.example' if state['env_made'] else 'is there'}"
          f"{'; a new FLEET_TOKEN was written into it' if state['token_made'] else '; FLEET_TOKEN is set'}")
    if state["key_set"]:
        print("PASS  FIREWORKS_API_KEY is set")
    else:
        print("TODO  FIREWORKS_API_KEY is empty: open .env and put your Fireworks key after FIREWORKS_API_KEY=  (or set it in the environment)")
    missing = []
    for what, extra, there, needed in installed():
        print(f"{'PASS' if there else ('TODO' if needed else 'OPT ')}  {what}" + ("" if there else f"  (extra: {extra})"))
        if not there:
            missing.append(extra)
    py = ".venv\\Scripts\\python.exe" if SYSTEM == "windows" else ".venv/bin/python"
    if missing:
        print(f'      install what is missing:  {py} -m pip install -e ".[{",".join(missing)}]"')
    if importlib.util.find_spec("playwright") is not None and not chromium_installed():
        print(f"NOTE  the browser agent needs Chromium once:  {py} -m playwright install chromium")
    if args.check:
        if not state["key_set"]:
            print("SKIP  the Nexus call: no key yet")
            ok = False
        elif importlib.util.find_spec("openai") is None:
            print("SKIP  the Nexus call: the llm extra is not installed")
            ok = False
        else:
            try:
                from mirx.env import load_dotenv
                from mirx.ledger import Ledger
                from mirx.router import Router
                load_dotenv()
                router = Router(Ledger(ROOT / "runs" / "first_run_ledger.jsonl", machine="first-run"))
                r = router.call("decide", [{"role": "user", "content": "Reply with the single word: ok"}],
                                task_id="first-run", label="first-run", max_tokens=600, reasoning_effort="low")
                print(f"PASS  Nexus auto answered in {r.latency_ms} ms; served by {r.served_model}")
            except Exception as exc:  # noqa: BLE001 - say what failed, in words a new user can act on
                text = str(exc)
                print("FAIL  the Nexus call: " + text[:300])
                if "401" in text or "403" in text or "nauthor" in text:
                    print("      the key was refused: check that it is a Fireworks key with access to Nexus")
                ok = False
    print("READY" if ok and state["key_set"] and not [e for _w, e, there, needed in installed() if needed and not there]
          else "NOT READY YET: see the TODO lines above")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
