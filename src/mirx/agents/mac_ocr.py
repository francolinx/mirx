"""Local text read of a picture on the Mac with Apple's Vision framework (VNRecognizeTextRequest).

Used first on the phone lane: app names under Home Screen icons, tab names, buttons such as Start
and Cancel, search results and Weather's numbers are all text. Nothing leaves the Mac on this path.
Nexus is asked for a picture only when this local read cannot decide.
"""

from __future__ import annotations

from io import BytesIO


def _cg_image(png: bytes):
    import Quartz
    src = Quartz.CGImageSourceCreateWithData(png, None)
    if src is None:
        return None
    return Quartz.CGImageSourceCreateImageAtIndex(src, 0, None)


def ocr_items(png: bytes | None, *, fast: bool = False, scale: int = 1) -> list[dict]:
    """Read the text in a PNG. Returns a list of {"text", "x", "y", "w", "h", "conf"} in picture
    pixels with the origin at the top-left. Empty list when Vision is unavailable or reads nothing.
    `scale` > 1 upscales the picture before reading (small labels such as App Library icons read
    better at 2x); the boxes are returned in the original picture's pixels."""
    if not png:
        return []
    try:
        import Vision
    except Exception:  # noqa: BLE001 - Vision is optional for offline tests
        return []
    try:
        from PIL import Image
        im = Image.open(BytesIO(png))
        w, h = im.size
        if scale and int(scale) > 1:
            k = int(scale)
            buf = BytesIO()
            im.resize((w * k, h * k), Image.LANCZOS).save(buf, "PNG")
            png = buf.getvalue()
        cg = _cg_image(png)
        if cg is None:
            return []
        req = Vision.VNRecognizeTextRequest.alloc().init()
        level = (Vision.VNRequestTextRecognitionLevelFast if fast
                 else Vision.VNRequestTextRecognitionLevelAccurate)
        req.setRecognitionLevel_(level)
        req.setUsesLanguageCorrection_(False)
        handler = Vision.VNImageRequestHandler.alloc().initWithCGImage_options_(cg, None)
        ok, _err = handler.performRequests_error_([req], None)
        if not ok:
            return []
        out = []
        for obs in req.results() or []:
            cands = obs.topCandidates_(1)
            if not cands:
                continue
            text = str(cands[0].string() or "").strip()
            if not text:
                continue
            bb = obs.boundingBox()
            # Bounding boxes are normalized to the image Vision saw, so multiplying by the original
            # width/height already gives original picture pixels (also when the picture was upscaled).
            x = float(bb.origin.x) * w
            bw = float(bb.size.width) * w
            bh = float(bb.size.height) * h
            y = (1.0 - float(bb.origin.y) - float(bb.size.height)) * h
            out.append({"text": text, "x": x, "y": y, "w": bw, "h": bh,
                        "conf": float(cands[0].confidence())})
        return out
    except Exception:  # noqa: BLE001 - an unreadable picture reads as no text
        return []


def find_text(items: list[dict], target: str, *, starts_with: bool = True) -> dict | None:
    """The item whose text is the target: an exact match first (case-insensitive), then a
    one-word item starting with the target; None when there is no clear match."""
    t = (target or "").strip().lower()
    if not t:
        return None
    for it in items:
        if str(it.get("text", "")).strip().lower() == t:
            return it
    if starts_with:
        for it in items:
            s = str(it.get("text", "")).strip().lower()
            if s.startswith(t + " ") or s == t:
                return it
    return None


def item_center(it: dict) -> tuple[float, float]:
    return (float(it["x"]) + float(it["w"]) / 2.0, float(it["y"]) + float(it["h"]) / 2.0)
