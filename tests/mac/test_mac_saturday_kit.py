"""Saturday kit checks that need no phone, no key and no real desktop: the first-contact script
refuses to run without its explicit flag, and the join-check wrapper delegates to the hub script."""

from __future__ import annotations

import importlib.util
import pathlib
import shutil
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]


def test_first_contact_refuses_without_the_explicit_flag():
    r = subprocess.run([sys.executable, str(ROOT / "scripts/mac/iphone_first_contact.py")],
                       capture_output=True, text=True, timeout=30)
    assert r.returncode == 2
    assert "refused" in r.stdout.lower() and "--allow-iphone-mirror" in r.stdout


@pytest.mark.skipif(shutil.which("bash") is None, reason="bash is not available on Windows")
def test_join_check_wrapper_delegates_to_hub_join_fleet_check():
    text = (ROOT / "scripts/mac/join_check.sh").read_text(encoding="utf-8")
    assert "scripts/join_fleet_check.py" in text
    assert (ROOT / "scripts/join_fleet_check.py").exists()
    r = subprocess.run(["bash", "-n", str(ROOT / "scripts/mac/join_check.sh")], capture_output=True, text=True)
    assert r.returncode == 0


def test_blackbox_view_renders_a_run_and_the_index(tmp_path):
    import importlib.util
    import json as _json
    from mirx import blackbox as B
    bb = B.Blackbox("open Clock", root=tmp_path)
    name = bb.picture(b"\x89PNG\r\n\x1a\nfake", "p1")
    bb.write("look", want="Clock", how="local_text", found=True, picture=name)
    bb.write("act", what="tap", where=[1.0, 2.0], sent=1)
    bb.finish(True, "done")
    spec = importlib.util.spec_from_file_location("blackbox_view", ROOT / "scripts" / "blackbox_view.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    out = mod.render_run(bb.dir)
    text = out.read_text(encoding="utf-8")
    assert "Black box run" in text and "data:image/png;base64," in text
    idx = mod.render_index(tmp_path)
    assert "Median total ms per command" in idx.read_text(encoding="utf-8")


def test_probe_scripts_compile_and_document_their_shims():
    for name in ("click_probe.py", "key_probe.py", "picture_probe.py", "picture_lane_probe.py", "takeover_pause_probe.py",
                 "iphone_first_contact.py", "click_window.py", "grid_window.py", "phone_rung2.py",
                 "phone_rung5.py", "phone_rung3.py", "phone_rung4.py", "phone_rung6.py", "phone_m06_install.py", "phone_subway_play.py", "phone_subway_swipes.py", "phone_subway_swipe_exp.py", "phone_subway_right_probe.py", "phone_subway_keys.py", "phone_subway_roll_probe.py", "phone_subway_roll_zoom.py", "subway_death_sheets.py"):
        path = ROOT / "scripts/mac" / name
        r = subprocess.run([sys.executable, "-m", "py_compile", str(path)], capture_output=True, text=True)
        assert r.returncode == 0, (name, r.stderr)
    probe = (ROOT / "scripts/mac/picture_probe.py").read_text(encoding="utf-8")
    assert "_patch_locate_budget" not in probe              # stock locate() is used (budget 900 on main)


@pytest.mark.skipif(importlib.util.find_spec("Quartz") is None, reason="needs PyObjC Quartz (mac extra)")
def test_first_contact_flow_with_a_fake_phone_window(monkeypatch):
    """The first-contact script's whole flow on a fake mirrored window: 5 taps, press home,
    3 Weather opens, takeover check, Wallet refused -> all PASS and exit 0."""
    import importlib.util
    import sys

    sys.path.insert(0, str(ROOT / "tests" / "mac"))
    from fake_ax import tiny_png

    from mirx.agents import mac_ax as AX
    from mirx.agents import mac_iphone as I

    WHITE, BLACK, GREY = tiny_png((255, 255, 255)), tiny_png((0, 0, 0)), tiny_png((128, 128, 128))

    class FakePhoneBackend:
        def __init__(self):
            self.state = "home"
            self.keys = []
            self.clicks = []
            self.drags = []
            self.pending = 0

        def cg_windows(self, pid=None):
            return [{"id": 501, "pid": 777, "owner": "iPhone Mirroring", "name": "iPhone Mirroring",
                     "layer": 0, "x": 100.0, "y": 200.0, "w": 200.0, "h": 400.0}]

        def bundle_id(self, pid):
            return I.IPHONE_BUNDLE_ID if pid == 777 else ""

        def capture_window(self, wid):
            return {"home": WHITE, "weather": BLACK, "scrolled": GREY}.get(self.state, BLACK)

        def front_pid(self):
            return 777

        def activate(self, pid):
            pass

        def hardware_click(self, pid, x, y, **kw):
            self.clicks.append((pid, x, y))
            self.state = "clock"

        def hardware_drag(self, pid, x1, y1, x2, y2, **kw):
            self.drags.append((pid, x1, y1, x2, y2))
            self.state = "scrolled"                  # the swipe moved the list: the picture changes

        def hardware_key(self, pid, keycode, flags=0, **kw):
            self.keys.append((keycode, flags))
            if keycode == AX.KEYCODES["1"]:
                self.state = "home"
            elif keycode == AX.KEYCODES["3"]:
                self.pending = 0
            elif keycode == AX.KEYCODES["return"] and self.pending >= 7:
                self.state = "weather"
            elif keycode not in (AX.KEYCODES["2"],):
                self.pending += 1

    backend = FakePhoneBackend()
    monkeypatch.setattr(AX, "PyObjCBackend", lambda: backend)
    # Check 5b starts a takeover watch and posts an untagged mouse move. In this offline test both
    # are faked: a real event tap or a real CGEventPost would disturb anything else running on the
    # desktop (a live runner's watch would count the posted move as a person taking over).
    import mirx.agents.mac_takeover as takeover_mod

    class FakeWatch:
        live: list = []

        def __init__(self):
            self._touched = False
            self.started = False
            self.stopped = False

        def start(self):
            self.started = True
            FakeWatch.live.append(self)
            return self

        def stop(self):
            self.stopped = True

        def touched(self):
            return self._touched

        def on_event(self, _ev):
            self._touched = True

    monkeypatch.setattr(takeover_mod, "MacTakeoverWatch", FakeWatch)

    def fake_post(_tap, _ev):
        for w in FakeWatch.live:
            w.on_event(_ev)

    monkeypatch.setattr("Quartz.CGEventPost", fake_post)
    spec = importlib.util.spec_from_file_location("iphone_first_contact",
                                                  ROOT / "scripts/mac/iphone_first_contact.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    monkeypatch.setattr(mod, "_locate_target", lambda png, target: (100.0, 200.0, 200.0, 400.0))
    from mirx.agents import mac_ocr as OCR
    monkeypatch.setattr(OCR, "ocr_items",
                        lambda png, scale=1: ([{"text": "Conditions"}] if backend.state != "home"
                                     else [{"text": "Clock", "x": 0.5, "y": 1.6, "w": 1.0, "h": 0.3}]))
    monkeypatch.setattr("builtins.input", lambda _prompt="": "yes")
    monkeypatch.setattr(sys, "argv", ["iphone_first_contact.py", "--allow-iphone-mirror"])
    assert mod.main() == 0
    assert len(backend.clicks) == 5                      # five taps (opens go through phone search here)
    assert len(backend.drags) == 1                       # one approved swipe (scroll down)
    assert any(k[0] == AX.KEYCODES["1"] for k in backend.keys)
    assert any(k[0] == AX.KEYCODES["3"] for k in backend.keys)
