"""Client for the local Deixis grounding server (scripts/linux/aim_server.sh, 127.0.0.1:8459).

    from mirx.aim_client import aim
    out = aim(png_bytes, "the Save button")     # {"x": 115, "y": 284} | {"not_found": True} | {"error": "..."}

The picture goes BEFORE the text (the model card: with the text first it misses almost everything);
temperature 0, at most 128 new tokens. The prompt is the model card's, word for word.
Nothing here clicks: the caller decides whether to use the answer and puts any click behind the policy gate.
"""
from __future__ import annotations

import base64
import json
import os
import urllib.error
import urllib.request

DEFAULT_URL = "http://127.0.0.1:8459"
DEFAULT_DEADLINE_S = 5.0

PROMPT_HEAD = (
    "Localize an element on the GUI image according to the provided target and output a click position.\n"
)
# the model card's exact wording (llama-mtmd-cli example)
PROMPT = (
    "Localize an element on the GUI image according to the provided target and output a click position.\n"
    " * You must output a valid JSON following the format: {'anyOf': [{'properties': {'x': {'type': "
    "'integer'}, 'y': {'type': 'integer'}}, 'required': ['x', 'y'], 'type': 'object'}, {'properties': "
    "{'not_found': {'const': True, 'type': 'boolean'}}, 'required': ['not_found'], 'type': 'object'}]}\n"
    ' * If the target is not visible on the screen, output {"not_found": true} instead.\n'
    " Your target is:\n@@TARGET@@"
)


MODEL_SPACE = (1920.0, 1080.0)   # measured (S-94): Deixis answers in a fixed 1920x1080 space for any image size


def png_size(png_bytes: bytes) -> tuple[int, int] | None:
    """Width, height from a PNG header (IHDR), or None when it is not a PNG."""
    if len(png_bytes) >= 24 and png_bytes[:8] == b"\x89PNG\r\n\x1a\n" and png_bytes[12:16] == b"IHDR":
        return int.from_bytes(png_bytes[16:20], "big"), int.from_bytes(png_bytes[20:24], "big")
    return None


def to_image_space(out: dict, png_bytes: bytes) -> dict:
    """Model coordinates (1920x1080) -> pixels of the picture actually sent."""
    if "x" not in out:
        return out
    size = png_size(png_bytes)
    if not size:
        return out
    w, h = size
    x = max(0, min(w - 1, int(round(out["x"] * w / MODEL_SPACE[0]))))
    y = max(0, min(h - 1, int(round(out["y"] * h / MODEL_SPACE[1]))))
    return {"x": x, "y": y}


def server_url() -> str:
    return (os.environ.get("MIRX_AIM_URL") or DEFAULT_URL).rstrip("/")


def build_prompt(target: str) -> str:
    return PROMPT.replace("@@TARGET@@", str(target))


def parse_answer(text: str) -> dict:
    """Model text -> {"x","y"} | {"not_found": True} | {"error": ...}. Accepts a JSON object in prose."""
    s = (text or "").strip()
    if not s:
        return {"error": "empty answer"}
    try:
        obj = json.loads(s)
    except ValueError:
        a, b = s.find("{"), s.rfind("}")
        if a < 0 or b <= a:
            return {"error": f"no JSON in answer: {s[:80]!r}"}
        try:
            obj = json.loads(s[a:b + 1])
        except ValueError:
            return {"error": f"bad JSON in answer: {s[:80]!r}"}
    if not isinstance(obj, dict):
        return {"error": "answer is not a JSON object"}
    if obj.get("not_found") is True:
        return {"not_found": True}
    x, y = obj.get("x"), obj.get("y")
    try:
        xf, yf = float(x), float(y)
    except (TypeError, ValueError):
        return {"error": f"answer has no x,y: {s[:80]!r}"}
    return {"x": int(round(xf)), "y": int(round(yf))}


def aim(png_bytes: bytes, target: str, *, url: str | None = None,
        deadline_s: float = DEFAULT_DEADLINE_S) -> dict:
    """Ask the grounding server where `target` is in the PNG. Never raises; errors come back as {"error"}."""
    if not png_bytes:
        return {"error": "no picture"}
    if not str(target or "").strip():
        return {"error": "no target"}
    base = (url or server_url()).rstrip("/")
    b64 = base64.b64encode(png_bytes).decode("ascii")
    body = {
        "model": "deixis",
        "temperature": 0,
        "max_tokens": 128,
        "messages": [{"role": "user", "content": [
            {"type": "image_url", "image_url": {"url": "data:image/png;base64," + b64}},
            {"type": "text", "text": build_prompt(target)},
        ]}],
    }
    req = urllib.request.Request(base + "/v1/chat/completions", data=json.dumps(body).encode("utf-8"),
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=float(deadline_s)) as r:
            out = json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        return {"error": f"server HTTP {exc.code}"}
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        return {"error": f"server unreachable or timed out after {deadline_s} s: {exc}"}
    except ValueError as exc:
        return {"error": f"server sent bad JSON: {exc}"}
    try:
        msg = out["choices"][0]["message"]
        text = msg.get("content") or msg.get("reasoning_content") or ""
    except (KeyError, IndexError, TypeError):
        return {"error": "server answer has no message"}
    return to_image_space(parse_answer(text), png_bytes)
