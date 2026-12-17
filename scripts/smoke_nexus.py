"""WP01: live smoke test of Nexus Auto through fleetdive.router.Router (model id "auto").

One text call, one streamed call, and five image calls carrying a small PNG drawn in code
(a window with a labelled button). Records served model, latency and whether the image was read.

    .venv\\Scripts\\python.exe scripts\\smoke_nexus.py
"""

from __future__ import annotations

import base64
import struct
import sys
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from fleetdive.env import load_dotenv  # noqa: E402
from fleetdive.ledger import Ledger  # noqa: E402
from fleetdive.router import Router  # noqa: E402


def _png(width: int, height: int, pixels: list[list[tuple[int, int, int]]]) -> bytes:
    """Minimal PNG encoder (RGB, 8-bit) so the smoke test needs no image library."""
    raw = b"".join(b"\x00" + bytes(c for px in row for c in px) for row in pixels)

    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")


def _rect(px, x0, y0, x1, y1, color):
    for y in range(max(0, y0), min(len(px), y1)):
        for x in range(max(0, x0), min(len(px[0]), x1)):
            px[y][x] = color


def draw_button_window() -> bytes:
    """A white 96x48 window with a blue button on the right carrying a white square."""
    w, h = 96, 48
    px = [[(255, 255, 255)] * w for _ in range(h)]
    _rect(px, 0, 0, w, 2, (0, 0, 0))
    _rect(px, 0, h - 2, w, h, (0, 0, 0))
    _rect(px, 0, 0, 2, h, (0, 0, 0))
    _rect(px, w - 2, 0, w, h, (0, 0, 0))
    _rect(px, 52, 12, 88, 36, (20, 90, 220))       # blue button
    _rect(px, 64, 18, 76, 30, (255, 255, 255))     # white square label on the button
    _rect(px, 10, 14, 40, 20, (0, 0, 0))           # dark "text" bar on the left
    _rect(px, 10, 26, 32, 32, (0, 0, 0))
    return _png(w, h, px)


QUESTION = ("Look at this image. Reply in one short line: what colour is the button, "
            "what shape is on the button, and is the button on the left or the right?")


def main() -> int:
    load_dotenv()
    ledger = Ledger(Path(__file__).resolve().parents[1] / "runs" / "smoke_ledger.jsonl", machine="laptop")
    router = Router(ledger)
    out = ["# WP01: Nexus Auto smoke test", ""]
    out.append(f"Command: `.venv\\Scripts\\python.exe scripts\\smoke_nexus.py`  ")
    out.append("Model requested: `auto` for every call. Served model from the response `model` field.")
    out.append("")

    # 1. text
    r = router.call("decide", [{"role": "user", "content": "Reply with the single word: ok"}],
                    task_id="smoke-text", label="text", max_tokens=600, reasoning_effort="low")
    out += ["## Text call", "", f"- served model: `{r.served_model}`",
            f"- latency: {r.latency_ms} ms, tokens: {r.prompt_tokens}+{r.completion_tokens}",
            f"- reply: {r.text.strip()[:80]!r}", ""]

    # 2. streamed
    lines = list(router.stream_lines([{"role": "user", "content":
                 "Write exactly two lines. Line 1: click #1. Line 2: done"}],
                 task_id="smoke-stream", label="stream", max_tokens=600, reasoning_effort="low"))
    out += ["## Streamed call", "", f"- lines received: {lines!r}", ""]

    # 3-7. image x5
    b64 = base64.b64encode(draw_button_window()).decode()
    ok = 0
    out += ["## Image calls (5x)", "", "| # | served model | latency ms | tokens | reply | read correctly |",
            "| --- | --- | --- | --- | --- | --- |"]
    for i in range(5):
        try:
            r = router.call("decide", [{"role": "user", "content": [
                {"type": "text", "text": QUESTION},
                {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}},
            ]}], task_id=f"smoke-img-{i}", label="image", max_tokens=600, reasoning_effort="low")
            low = r.text.lower()
            good = "blue" in low and ("right" in low) and ("square" in low or "rectangle" in low or "block" in low)
            ok += good
            reply = r.text.strip().replace("\n", " ")[:120]
            out.append(f"| {i + 1} | `{r.served_model}` | {r.latency_ms} | {r.prompt_tokens}+{r.completion_tokens} | {reply} | {'yes' if good else 'no'} |")
        except Exception as exc:  # noqa: BLE001
            out.append(f"| {i + 1} | error | - | - | {type(exc).__name__}: {str(exc)[:80]} | no |")
    out += ["", f"Image turns read correctly: **{ok} of 5**.", ""]
    text = "\n".join(out)
    results = Path(__file__).resolve().parents[1] / "docs" / "RESULTS.md"
    old = results.read_text(encoding="utf-8") if results.exists() else "# Results\n\nEvery number here comes from a command that was run; the command, date and seed or task list are beside it. Not measured means \"not measured\".\n"
    marker = "\n---\n\n# WP01 smoke test\n"
    if marker in old:
        old = old.split(marker)[0]
    results.write_text(old.rstrip() + marker + "\n" + text, encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
