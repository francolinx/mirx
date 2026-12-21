"""Regression tests for the bugs fixed from the src/mirx/agents code review."""

from __future__ import annotations

import sys
import time
import types

import pytest


def _png(w: int = 4, h: int = 4, color=(0, 0, 0)) -> bytes:
    from io import BytesIO
    from PIL import Image
    buf = BytesIO()
    Image.new("RGB", (w, h), color).save(buf, format="PNG")
    return buf.getvalue()


# ---------- 1. frames.LiveStream counts one failed call once ----------

def test_live_stream_counts_a_failed_model_call_once():
    from mirx.agents.frames import LiveStream

    class BadRouter:
        calls = 0

        def call(self, *a, **kw):
            BadRouter.calls += 1
            raise RuntimeError("model down")

    frame = _png()
    live = LiveStream(BadRouter(), lambda: frame, interval=0.01).start()
    try:
        end = time.time() + 10.0
        while time.time() < end and live.errors == 0:
            time.sleep(0.02)
        time.sleep(0.3)                       # the same unchanged frame is not sent again
    finally:
        live.stop()
    assert BadRouter.calls == 1
    assert live.errors == 1


# ---------- 2. screenshot.parse_screen handles non-object JSON ----------

@pytest.mark.parametrize("reply", ["[]", "null", "42", '"text"'])
def test_parse_screen_non_object_json_returns_unknown(reply):
    from mirx.agents.screenshot import parse_screen
    assert parse_screen(reply) == {"app": "Unknown", "elements": {}, "text": ""}


# ---------- 3. mac_ocr.ocr_items keeps original pixel coordinates when upscaling ----------

def test_ocr_items_scale_two_returns_original_picture_pixels(monkeypatch):
    from mirx.agents import mac_ocr as OCR

    class _Cand:
        def string(self):
            return "Clock"

        def confidence(self):
            return 0.9

    class _Obs:
        def boundingBox(self):
            origin = types.SimpleNamespace(x=0.5, y=0.25)
            size = types.SimpleNamespace(width=0.2, height=0.1)
            return types.SimpleNamespace(origin=origin, size=size)

        def topCandidates_(self, _n):
            return [_Cand()]

    class _Req:
        @classmethod
        def alloc(cls):
            return cls()

        def init(self):
            return self

        def setRecognitionLevel_(self, _level):
            pass

        def setUsesLanguageCorrection_(self, _flag):
            pass

        def results(self):
            return [_Obs()]

    class _Handler:
        @classmethod
        def alloc(cls):
            return cls()

        def initWithCGImage_options_(self, _cg, _opts):
            return self

        def performRequests_error_(self, _reqs, _err):
            return True, None

    fake_vision = types.SimpleNamespace(
        VNRecognizeTextRequest=_Req, VNImageRequestHandler=_Handler,
        VNRequestTextRecognitionLevelFast=0, VNRequestTextRecognitionLevelAccurate=1)
    monkeypatch.setitem(sys.modules, "Vision", fake_vision)
    monkeypatch.setattr(OCR, "_cg_image", lambda png: object())

    png = _png(100, 200)
    one = OCR.ocr_items(png, scale=1)
    two = OCR.ocr_items(png, scale=2)
    # normalized box origin (0.5, 0.25), size (0.2, 0.1) on a 100x200 picture
    for items in (one, two):
        assert len(items) == 1
        it = items[0]
        assert it["x"] == pytest.approx(50.0)
        assert it["y"] == pytest.approx(130.0)
        assert it["w"] == pytest.approx(20.0)
        assert it["h"] == pytest.approx(20.0)
    for k in ("x", "y", "w", "h"):
        assert two[0][k] == pytest.approx(one[0][k])


# ---------- 4. mac_ax.text_key handles shifted single characters ----------

def test_text_key_plus_is_shifted_equals():
    from mirx.agents import mac_ax as AX
    assert AX.text_key("+") == (AX.KEYCODES["="], AX._MOD_FLAGS["shift"])
    assert AX.text_key("*") == (AX.KEYCODES["8"], AX._MOD_FLAGS["shift"])
    assert AX.text_key("a") == (AX.KEYCODES["a"], 0)


# ---------- 5. MacAgent live picture mode scales Retina picture coordinates ----------

def test_mac_live_picture_click_uses_retina_scale():
    sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent / "mac"))
    from fake_ax import FakeBackend  # noqa: E402
    from mirx.agents import mac as M
    from mirx.commands import parse
    from mirx.router import RouteResult

    obs_text = ('{"app": "Calculator", "controls": [{"label": "Button: 7", "x": 1, "y": 1}], '
                '"text": "Calc"}')

    class Router:
        def call(self, kind, messages, **kw):
            return RouteResult(obs_text, "m-auto", 100, 10, 0, 50, None)

    backend = FakeBackend()
    agent = M.MacAgent(backend=backend, router=Router(), observe="image")   # controls picture mode
    agent._sleep = lambda _s: None
    agent.act(parse('open "Calculator"'))
    live = agent.start_live(task_id="t-retina")
    assert live is not None
    try:
        end = time.time() + 3.0
        while time.time() < end and live.frames_sent < 1:
            time.sleep(0.02)
        assert live.frames_sent >= 1
        obs = agent.observe()                 # newest streamed observation (live branch)
        assert obs["elements"]["#1"] == "Button: 7 at (1,1)"
        pid = next(iter(agent.allowed_pids))
        agent.act(parse("click #1"))
    finally:
        agent.close()
    # 2x2 PNG for a 230x408 window at (510,495): scale 115, (1,1) -> window (115,115) -> (625,610)
    clicks = [e for e in backend.events if e[0] == "click"]
    assert clicks == [("click", pid, 625.0, 610.0)]
