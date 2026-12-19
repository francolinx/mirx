"""Saturday kit checks that need no phone, no key and no real desktop: the first-contact script
refuses to run without its explicit flag, and the join-check wrapper delegates to the hub script."""

from __future__ import annotations

import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]


def test_first_contact_refuses_without_the_explicit_flag():
    r = subprocess.run([sys.executable, str(ROOT / "scripts/mac/iphone_first_contact.py")],
                       capture_output=True, text=True, timeout=30)
    assert r.returncode == 2
    assert "refused" in r.stdout.lower() and "--allow-iphone-mirror" in r.stdout


def test_join_check_wrapper_delegates_to_hub_join_fleet_check():
    text = (ROOT / "scripts/mac/join_check.sh").read_text(encoding="utf-8")
    assert "scripts/join_fleet_check.py" in text
    assert (ROOT / "scripts/join_fleet_check.py").exists()
    r = subprocess.run(["bash", "-n", str(ROOT / "scripts/mac/join_check.sh")], capture_output=True, text=True)
    assert r.returncode == 0


def test_probe_scripts_compile_and_document_their_shims():
    for name in ("click_probe.py", "key_probe.py", "picture_probe.py", "picture_lane_probe.py", "takeover_pause_probe.py",
                 "iphone_first_contact.py", "click_window.py", "grid_window.py"):
        path = ROOT / "scripts/mac" / name
        r = subprocess.run([sys.executable, "-m", "py_compile", str(path)], capture_output=True, text=True)
        assert r.returncode == 0, (name, r.stderr)
    probe = (ROOT / "scripts/mac/picture_probe.py").read_text(encoding="utf-8")
    assert "max_tokens=900" in probe and "120" in probe      # the documented locate token-budget shim
