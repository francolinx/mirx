"""Read-only preflight for the Mac Mini: what is ready and what is missing before real actuation.

Prints nothing secret: .env keys are reported only as present / missing / empty, and from
`nexus claude status` only the Connection and Model lines are shown. Never raises a permission
prompt (AXIsProcessTrusted / CGPreflightScreenCaptureAccess are the read-only checks).

    .venv/bin/python scripts/mac/mac_preflight.py
"""

from __future__ import annotations

import getpass
import importlib.util
import platform
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))


def env_status() -> dict[str, str]:
    from mirx.env import load_dotenv
    load_dotenv()
    import os
    out = {}
    for key in ("FIREWORKS_API_KEY", "NEXUS_BASE_URL", "FLEET_TOKEN", "FLEET_URL"):
        val = os.environ.get(key, "")
        out[key] = "present" if val.strip() else ("empty" if key in os.environ else "missing")
    return out


def nexus_lines() -> list[str]:
    exe = "nexus" if subprocess.run(["which", "nexus"], capture_output=True).returncode == 0 else \
        str(Path.home() / ".local" / "bin" / "nexus")
    try:
        out = subprocess.run([exe, "claude", "status"], capture_output=True, text=True, timeout=20).stdout
    except Exception as exc:  # noqa: BLE001
        return [f"nexus claude status could not run ({type(exc).__name__})"]
    keep = [ln.strip() for ln in out.splitlines()
            if ln.strip().startswith(("Connection:", "Model:"))]
    return keep or ["nexus claude status gave no Connection/Model lines"]


def main() -> int:
    ok = True
    print(f"user: {getpass.getuser()}")
    print(f"macOS: {platform.mac_ver()[0]}  arch: {platform.machine()}  python: {platform.python_version()}")
    for mod in ("ApplicationServices", "Quartz", "AppKit", "playwright", "fastapi", "PIL"):
        have = importlib.util.find_spec(mod) is not None
        ok = ok and have
        print(f"{'PASS' if have else 'FAIL'} import {mod}")
    try:
        import ApplicationServices as A
        import Quartz as Q
        ax = bool(A.AXIsProcessTrusted())
        screen = bool(Q.CGPreflightScreenCaptureAccess())
    except Exception as exc:  # noqa: BLE001
        ax = screen = False
        print(f"FAIL PyObjC ({type(exc).__name__})")
    print(f"{'PASS' if ax else 'FAIL'} Accessibility (AXIsProcessTrusted) = {ax}")
    print(f"{'PASS' if screen else 'FAIL'} Screen Recording (CGPreflightScreenCaptureAccess) = {screen}")
    ok = ok and ax
    for key, state in env_status().items():
        good = state == "present"
        print(f"{'PASS' if good else 'INFO'} .env {key}: {state}")
    for line in nexus_lines():
        print(f"nexus: {line}")
    if not ax:
        print("NEXT: grant Accessibility to this Python (System Settings -> Privacy & Security -> "
              "Accessibility -> + -> .venv/bin/python); see docs/SETUP_MAC.md step 4.")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
