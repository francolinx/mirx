"""aim_client: the Deixis grounding client, tested against a fake local server (no GPU, no network)."""
from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from mirx import aim_client as A


def test_prompt_is_the_model_card_wording_with_the_target():
    p = A.build_prompt("the Save button")
    assert p.startswith("Localize an element on the GUI image according to the provided target and output a click position.\n")
    assert "'not_found': {'const': True" in p
    assert p.endswith(" Your target is:\nthe Save button")


@pytest.mark.parametrize("text,want", [
    ('{"x": 115, "y": 284}', {"x": 115, "y": 284}),
    ('  {"x": 1.6, "y": 2}  ', {"x": 2, "y": 2}),
    ('{"not_found": true}', {"not_found": True}),
    ('here: {"x": 5, "y": 6} done', {"x": 5, "y": 6}),
])
def test_parse_answer_shapes(text, want):
    assert A.parse_answer(text) == want


@pytest.mark.parametrize("text", ["", "no json here", '{"x": "a", "y": 1}', "[1,2]"])
def test_parse_answer_errors_are_reported_not_raised(text):
    assert "error" in A.parse_answer(text)


def test_aim_posts_image_before_text_and_parses_the_reply():
    seen = {}

    class H(BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            seen["path"], seen["body"] = self.path, body
            out = {"choices": [{"message": {"content": '{"x": 10, "y": 20}'}}]}
            data = json.dumps(out).encode()
            self.send_response(200); self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data))); self.end_headers(); self.wfile.write(data)

        def log_message(self, *a):
            pass

    srv = HTTPServer(("127.0.0.1", 0), H)
    t = threading.Thread(target=srv.serve_forever, daemon=True); t.start()
    try:
        url = f"http://127.0.0.1:{srv.server_port}"
        assert A.aim(b"\x89PNG fake", "the OK button", url=url) == {"x": 10, "y": 20}   # not a PNG header: no scaling
    finally:
        srv.shutdown(); srv.server_close()
    assert seen["path"] == "/v1/chat/completions"
    b = seen["body"]
    assert b["temperature"] == 0 and b["max_tokens"] == 128
    content = b["messages"][0]["content"]
    assert content[0]["type"] == "image_url" and content[1]["type"] == "text"   # picture BEFORE text
    assert "the OK button" in content[1]["text"]


def test_aim_returns_error_when_server_is_down_or_input_is_bad():
    assert "error" in A.aim(b"", "x")
    assert "error" in A.aim(b"png", "  ")
    assert "error" in A.aim(b"png", "x", url="http://127.0.0.1:1", deadline_s=0.5)


def _png(w, h):
    return (b"\x89PNG\r\n\x1a\n" + (13).to_bytes(4, "big") + b"IHDR" +
            w.to_bytes(4, "big") + h.to_bytes(4, "big") + b"\x08\x02\x00\x00\x00")


def test_model_space_1920x1080_is_scaled_to_the_picture():
    assert A.png_size(_png(1280, 720)) == (1280, 720)
    assert A.png_size(b"not a png") is None
    # the model answers in 1920x1080 space; a 1280x720 picture scales by 2/3
    assert A.to_image_space({"x": 1500, "y": 900}, _png(1280, 720)) == {"x": 1000, "y": 600}
    assert A.to_image_space({"x": 1920, "y": 1080}, _png(1280, 720)) == {"x": 1279, "y": 719}
    assert A.to_image_space({"x": 1920, "y": 1080}, _png(1920, 1080)) == {"x": 1919, "y": 1079}
    assert A.to_image_space({"not_found": True}, _png(1280, 720)) == {"not_found": True}
