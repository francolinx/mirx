"""Screen <-> ground mapping for the hands (rung 0c). With the camera locked on the hero, a screen
point maps to a ground offset from the hero through a homography (the camera is tilted, so a
straight-line fit is not enough). Fit from move clicks (scripts/linux/dota_hands_calibrate.py).
Pure Python (no numpy on the Spark venv): least squares on the 8 unknowns with h33 = 1."""

from __future__ import annotations


def _solve(a: list[list[float]], b: list[float]) -> list[float]:
    """Gaussian elimination with partial pivoting for a small square system."""
    n = len(b)
    m = [row[:] + [b[i]] for i, row in enumerate(a)]
    for col in range(n):
        piv = max(range(col, n), key=lambda r: abs(m[r][col]))
        if abs(m[piv][col]) < 1e-12:
            raise ValueError("singular system: points are degenerate")
        m[col], m[piv] = m[piv], m[col]
        for r in range(n):
            if r != col:
                f = m[r][col] / m[col][col]
                for c in range(col, n + 1):
                    m[r][c] -= f * m[col][c]
    return [m[i][n] / m[i][i] for i in range(n)]


def fit_homography(src: list[tuple[float, float]], dst: list[tuple[float, float]]) -> list[list[float]]:
    """3x3 H (h33 = 1) with dst ~ H * src, least squares over all pairs. Needs at least 4 pairs."""
    if len(src) < 4 or len(src) != len(dst):
        raise ValueError("need at least 4 matching points")
    rows, rhs = [], []
    for (x, y), (u, v) in zip(src, dst):
        rows.append([x, y, 1, 0, 0, 0, -u * x, -u * y])
        rhs.append(u)
        rows.append([0, 0, 0, x, y, 1, -v * x, -v * y])
        rhs.append(v)
    # normal equations (A^T A) h = A^T b
    ata = [[sum(r[i] * r[j] for r in rows) for j in range(8)] for i in range(8)]
    atb = [sum(r[i] * b for r, b in zip(rows, rhs)) for i in range(8)]
    h = _solve(ata, atb)
    return [[h[0], h[1], h[2]], [h[3], h[4], h[5]], [h[6], h[7], 1.0]]


def apply_homography(h, x: float, y: float) -> tuple[float, float]:
    w = h[2][0] * x + h[2][1] * y + h[2][2]
    return ((h[0][0] * x + h[0][1] * y + h[0][2]) / w, (h[1][0] * x + h[1][1] * y + h[1][2]) / w)


def invert(h) -> list[list[float]]:
    a, b, c = h[0]
    d, e, f = h[1]
    g, i_, k = h[2]
    det = a * (e * k - f * i_) - b * (d * k - f * g) + c * (d * i_ - e * g)
    if abs(det) < 1e-15:
        raise ValueError("homography is not invertible")
    inv = [[(e * k - f * i_) / det, (c * i_ - b * k) / det, (b * f - c * e) / det],
           [(f * g - d * k) / det, (a * k - c * g) / det, (c * d - a * f) / det],
           [(d * i_ - e * g) / det, (b * g - a * i_) / det, (a * e - b * d) / det]]
    s = inv[2][2]
    return [[v / s for v in row] for row in inv]


def world_to_screen(screen_to_world, hero_xy, world_xy) -> tuple[int, int]:
    """Screen pixel for a world point, given the fitted screen->offset H and the hero position."""
    u, v = apply_homography(invert(screen_to_world), world_xy[0] - hero_xy[0], world_xy[1] - hero_xy[1])
    return int(round(u)), int(round(v))


def fit_minimap(pairs: list[tuple[tuple[float, float], tuple[float, float]]]) -> dict:
    """Straight-line world -> minimap pixel fit from two or more ((world x, y), (pixel x, y)) pairs.
    The minimap is flat and axis-aligned: px = ax*wx + bx, py = ay*wy + by (least squares)."""
    if len(pairs) < 2:
        raise ValueError("need at least 2 points")
    for idx, key in ((0, "x"), (1, "y")):
        ws = [p[0][idx] for p in pairs]
        ps = [p[1][idx] for p in pairs]
        n = len(ws)
        mw, mp = sum(ws) / n, sum(ps) / n
        den = sum((w - mw) ** 2 for w in ws)
        if abs(den) < 1e-9:
            raise ValueError("points have no spread on one axis")
        a = sum((w - mw) * (q - mp) for w, q in zip(ws, ps)) / den
        b = mp - a * mw
        if key == "x":
            out = {"ax": a, "bx": b}
        else:
            out.update({"ay": a, "by": b})
    return out


def world_to_minimap(m: dict, wx: float, wy: float) -> tuple[int, int]:
    return int(round(m["ax"] * wx + m["bx"])), int(round(m["ay"] * wy + m["by"]))
