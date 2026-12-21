"""Mirx logo, third round: the mirror is the outside shape, clean and polished; the reflection in it is a
hand-drawn smiley, imperfect on purpose. Original drawing. Vector (SVG) on a 1024 canvas."""
import math
import random
import sys
from pathlib import Path

INK = "#121a36"
STOPS = ('<stop offset="0" stop-color="#7dd3fc"/><stop offset="0.36" stop-color="#3b82f6"/>'
         '<stop offset="0.70" stop-color="#6366f1"/><stop offset="1" stop-color="#a78bfa"/>')


def defs():
    return f'''<defs>
  <linearGradient id="rim" gradientUnits="userSpaceOnUse" x1="170" y1="40" x2="860" y2="1000">{STOPS}</linearGradient>
  <linearGradient id="silver" gradientUnits="userSpaceOnUse" x1="170" y1="40" x2="860" y2="1000">
    <stop offset="0" stop-color="#ffffff"/><stop offset="0.28" stop-color="#cbd5e1"/><stop offset="0.52" stop-color="#8f9db3"/>
    <stop offset="0.76" stop-color="#e2e8f0"/><stop offset="1" stop-color="#7c8aa1"/>
  </linearGradient>
  <linearGradient id="glass" x1="0.16" y1="0.04" x2="0.84" y2="0.98">
    <stop offset="0" stop-color="#f3f7ff"/><stop offset="0.5" stop-color="#cfdbfa"/><stop offset="1" stop-color="#9fb2e8"/>
  </linearGradient>
  <linearGradient id="mirror" x1="0.14" y1="0.06" x2="0.86" y2="0.96">
    <stop offset="0" stop-color="#e9f0fd"/><stop offset="0.35" stop-color="#cddaf6"/><stop offset="0.70" stop-color="#aebfec"/><stop offset="1" stop-color="#899ed8"/>
  </linearGradient>
  <linearGradient id="tile" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#1c2338"/><stop offset="1" stop-color="#080b13"/></linearGradient>
</defs>'''


# ---------------------------------------------------------------- shapes (all paths start at the top and run clockwise)
def ellipse_d(cx, cy, rx, ry):
    return (f"M{cx:.1f},{cy - ry:.1f} A{rx:.1f},{ry:.1f} 0 1 1 {cx:.1f},{cy + ry:.1f} "
            f"A{rx:.1f},{ry:.1f} 0 1 1 {cx:.1f},{cy - ry:.1f} Z")


def ellipse_len(a, b):
    return math.pi * (3 * (a + b) - math.sqrt((3 * a + b) * (a + 3 * b)))


def rrect_d(x, y, w, h, r):
    cx = x + w / 2
    return (f"M{cx:.1f},{y:.1f} L{x + w - r:.1f},{y:.1f} A{r:.1f},{r:.1f} 0 0 1 {x + w:.1f},{y + r:.1f} "
            f"L{x + w:.1f},{y + h - r:.1f} A{r:.1f},{r:.1f} 0 0 1 {x + w - r:.1f},{y + h:.1f} "
            f"L{x + r:.1f},{y + h:.1f} A{r:.1f},{r:.1f} 0 0 1 {x:.1f},{y + h - r:.1f} "
            f"L{x:.1f},{y + r:.1f} A{r:.1f},{r:.1f} 0 0 1 {x + r:.1f},{y:.1f} Z")


def rrect_len(w, h, r):
    return 2 * (w - 2 * r) + 2 * (h - 2 * r) + 2 * math.pi * r


def ellipse_lights(cx, cy, rx, ry, w):
    d, n = ellipse_d(cx, cy, rx, ry), ellipse_len(rx, ry)
    return [(d, n, 0.728, 0.155, w, 0.34), (d, n, 0.836, 0.096, w, 0.95), (d, n, 0.344, 0.072, w * 0.86, 0.5)]


# ---------------------------------------------------------------- the hand-drawn face
def spline(pts, samples=14):
    """Catmull-Rom through the points, every coordinate (the width too)."""
    P = [pts[0]] + list(pts) + [pts[-1]]
    out = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        for k in range(samples):
            t = k / samples
            out.append(tuple(0.5 * (2 * p1[d] + (-p0[d] + p2[d]) * t + (2 * p0[d] - 5 * p1[d] + 4 * p2[d] - p3[d]) * t * t
                                    + (-p0[d] + 3 * p1[d] - 3 * p2[d] + p3[d]) * t ** 3) for d in range(len(p1))))
    out.append(tuple(pts[-1]))
    return out


def brush_ring(pts, wobble=0.0, seed=1):
    """A marker stroke: a filled outline around the curve, round ends. The hand is not steady: the line wanders
    a little to either side and the pressure changes along the way."""
    P = spline(pts)
    n = len(P)
    rnd = random.Random(seed)
    f1, f2, f3 = rnd.uniform(1.0, 1.6), rnd.uniform(2.3, 3.3), rnd.uniform(1.3, 2.2)
    q1, q2, q3 = (rnd.uniform(0, 6.283) for _ in range(3))
    mid = []
    for i, (x, y, w) in enumerate(P):
        a, b = P[max(i - 1, 0)], P[min(i + 1, n - 1)]
        tx, ty = b[0] - a[0], b[1] - a[1]
        ln = math.hypot(tx, ty) or 1.0
        t = i / (n - 1)
        off = wobble * max(0.0, math.sin(math.pi * t)) ** 0.6 * (math.sin(6.283 * f1 * t + q1) + 0.35 * math.sin(6.283 * f2 * t + q2))
        mid.append((x - ty / ln * off, y + tx / ln * off, w * (1 + 0.13 * math.sin(6.283 * f3 * t + q3))))
    left, right = [], []
    for i, (x, y, w) in enumerate(mid):
        a, b = mid[max(i - 1, 0)], mid[min(i + 1, n - 1)]
        tx, ty = b[0] - a[0], b[1] - a[1]
        ln = math.hypot(tx, ty) or 1.0
        nx, ny = -ty / ln, tx / ln
        left.append((x + nx * w / 2, y + ny * w / 2))
        right.append((x - nx * w / 2, y - ny * w / 2))

    def cap(i, j):
        x, y, w = mid[i]
        th = math.atan2(y - mid[j][1], x - mid[j][0])
        return [(x + math.cos(th + math.pi / 2 - math.pi * k / 9) * w / 2,
                 y + math.sin(th + math.pi / 2 - math.pi * k / 9) * w / 2) for k in range(1, 9)]

    return left + cap(n - 1, n - 2) + right[::-1] + cap(0, 1)


def brush(pts, wobble=0.0, seed=1):
    return "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in brush_ring(pts, wobble, seed)) + " Z"


def closed(pts, samples=12):
    """A closed Catmull-Rom loop through the points."""
    n, out = len(pts), []
    for i in range(n):
        p0, p1, p2, p3 = pts[(i - 1) % n], pts[i], pts[(i + 1) % n], pts[(i + 2) % n]
        for k in range(samples):
            t = k / samples
            out.append(tuple(0.5 * (2 * p1[d] + (-p0[d] + p2[d]) * t + (2 * p0[d] - 5 * p1[d] + 4 * p2[d] - p3[d]) * t * t
                                    + (-p0[d] + 3 * p1[d] - 3 * p2[d] + p3[d]) * t ** 3) for d in range(2)))
    return out


def blob(cx, cy, rx, ry, rot, seed, n=60, wob=0.09):
    """A dot put down by hand: nearly round, never quite."""
    rnd = random.Random(seed)
    p2, p3 = rnd.uniform(0, 6.283), rnd.uniform(0, 6.283)
    a2, a3 = wob * rnd.uniform(0.6, 1.0), wob * 0.55 * rnd.uniform(0.5, 1.0)
    a = math.radians(rot)
    pts = []
    for i in range(n):
        t = 2 * math.pi * i / n
        m = 1 + a2 * math.cos(2 * t + p2) + a3 * math.cos(3 * t + p3)
        x, y = rx * m * math.cos(t), ry * m * math.sin(t)
        pts.append((cx + x * math.cos(a) - y * math.sin(a), cy + x * math.sin(a) + y * math.cos(a)))
    return pts


FACES = {
    "lopsided": (-6, [
        ("blob", -0.34, -0.17, 0.078, 0.094, -10, 11), ("blob", 0.30, -0.27, 0.118, 0.136, 12, 12),
        ("stroke", [(-0.46, 0.16, 0.066), (-0.31, 0.34, 0.098), (-0.03, 0.43, 0.118), (0.29, 0.34, 0.106), (0.52, 0.07, 0.066)])]),
    "bigeye": (4, [
        ("blob", -0.36, -0.15, 0.068, 0.080, -8, 21), ("blob", 0.27, -0.26, 0.146, 0.164, 10, 22),
        ("stroke", [(-0.42, 0.24, 0.066), (-0.22, 0.37, 0.098), (0.06, 0.42, 0.112), (0.32, 0.32, 0.100), (0.47, 0.14, 0.066)])]),
    "goofy": (-3, [
        ("blob", -0.26, -0.28, 0.072, 0.088, -6, 31), ("blob", 0.29, -0.21, 0.098, 0.110, 8, 32),
        ("stroke", [(-0.60, 0.02, 0.066), (-0.45, 0.27, 0.098), (-0.06, 0.46, 0.120), (0.36, 0.35, 0.106), (0.61, 0.03, 0.066)])]),
    "wink": (-4, [
        ("blob", -0.32, -0.20, 0.096, 0.112, -8, 41),
        ("stroke", [(0.15, -0.17, 0.058), (0.31, -0.29, 0.086), (0.48, -0.18, 0.058)]),
        ("stroke", [(-0.42, 0.20, 0.068), (-0.20, 0.38, 0.104), (0.10, 0.42, 0.116), (0.36, 0.29, 0.100), (0.51, 0.07, 0.064)])]),
    "laugh": (3, [
        ("blob", -0.30, -0.27, 0.080, 0.098, -8, 43), ("blob", 0.29, -0.32, 0.106, 0.124, 10, 44),
        ("fill", [(-0.48, 0.06), (-0.16, 0.13), (0.17, 0.12), (0.49, 0.03), (0.36, 0.36), (0.03, 0.54), (-0.33, 0.38)])]),
    "talleyes": (-4, [
        ("blob", -0.26, -0.20, 0.066, 0.140, -6, 51), ("blob", 0.27, -0.25, 0.084, 0.182, 8, 52),
        ("stroke", [(-0.22, 0.31, 0.064), (0.00, 0.41, 0.100), (0.25, 0.37, 0.106), (0.45, 0.20, 0.068)])]),
    "mix": (-4, [                                               # the round eyes of "lopsided", the smile of "talleyes" (same hand: same seed)
        ("blob", -0.34, -0.17, 0.078, 0.094, -10, 11), ("blob", 0.30, -0.27, 0.118, 0.136, 12, 12),
        ("stroke", [(-0.22, 0.31, 0.064), (0.00, 0.41, 0.100), (0.25, 0.37, 0.106), (0.45, 0.20, 0.068)], None, sum(map(ord, "talleyes")) + 2)]),
    "final": (-4, [
        ("blob", -0.26, -0.20, 0.066, 0.140, -6, 51), ("blob", 0.27, -0.25, 0.084, 0.182, 8, 52),
        ("stroke", [(-0.31, 0.31, 0.064), (-0.09, 0.41, 0.100), (0.16, 0.37, 0.106), (0.36, 0.20, 0.068)], None, sum(map(ord, "talleyes")) + 2)]),
    "tongue": (5, [
        ("blob", -0.31, -0.24, 0.112, 0.126, -10, 61), ("blob", 0.31, -0.19, 0.078, 0.094, 8, 62),
        ("blobc", 0.205, 0.50, 0.100, 0.135, 4, 63, "#fb7185"),
        ("stroke", [(0.10, 0.40, 0.046), (0.10, 0.55, 0.052), (0.205, 0.645, 0.054), (0.305, 0.56, 0.052), (0.31, 0.38, 0.046)], 0.002),
        ("stroke", [(-0.48, 0.12, 0.068), (-0.28, 0.32, 0.100), (0.00, 0.40, 0.112), (0.30, 0.31, 0.100), (0.49, 0.10, 0.066)])]),
    "brow": (-2, [
        ("blob", -0.31, -0.15, 0.084, 0.096, -6, 71), ("blob", 0.31, -0.20, 0.104, 0.120, 8, 72),
        ("stroke", [(0.13, -0.43, 0.050), (0.30, -0.51, 0.072), (0.50, -0.45, 0.050)]),
        ("stroke", [(-0.38, 0.26, 0.066), (-0.14, 0.37, 0.100), (0.14, 0.385, 0.110), (0.38, 0.26, 0.096), (0.51, 0.08, 0.064)])]),
    "tiny": (4, [
        ("blob", -0.19, -0.30, 0.066, 0.078, -5, 81), ("blob", 0.22, -0.25, 0.088, 0.100, 6, 82),
        ("stroke", [(-0.53, -0.03, 0.066), (-0.44, 0.28, 0.100), (-0.02, 0.50, 0.122), (0.42, 0.31, 0.104), (0.55, -0.05, 0.066)])]),
}


def face_parts(name, cx, cy, s, ink=INK, weight=1.24, eyes=1.07):
    tilt, items = FACES[name]
    a = math.radians(tilt)

    def put(x, y):
        return cx + s * (x * math.cos(a) - y * math.sin(a)), cy + s * (x * math.sin(a) + y * math.cos(a))

    parts = []
    for k, it in enumerate(items):
        if it[0] in ("blob", "blobc"):
            g = 1.0 if it[0] == "blobc" else eyes
            parts.append(([put(x, y) for x, y in blob(it[1], it[2], it[3] * g, it[4] * g, it[5], it[6])], it[7] if it[0] == "blobc" else ink))
        elif it[0] == "fill":
            parts.append(([put(x, y) for x, y in closed(it[1])], ink))
        else:
            wob = it[2] if len(it) > 2 and it[2] is not None else (0.012 if len(it[1]) > 3 else 0.005)
            seed = it[3] if len(it) > 3 else sum(map(ord, name)) + k
            parts.append((brush_ring([put(x, y) + (w * s * weight,) for x, y, w in it[1]], wobble=wob * s, seed=seed), ink))
    return parts


def face(name, cx, cy, s, ink=INK, centre=False, weight=1.24, eyes=1.07):
    """centre=True puts the middle of what is drawn (not of the grid it was drawn on) at cx, cy."""
    if centre:
        pts = [q for part, _f in face_parts(name, 0, 0, s, ink, weight, eyes) for q in part]
        cx -= (min(x for x, _ in pts) + max(x for x, _ in pts)) / 2
        cy -= (min(y for _, y in pts) + max(y for _, y in pts)) / 2
    return "\n".join('<path d="M' + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts) + f' Z" fill="{fill}"/>'
                     for pts, fill in face_parts(name, cx, cy, s, ink, weight, eyes))


# ---------------------------------------------------------------- mirrors
def paddle_d(cx, y0, y1, wn=84, wb=134):
    """A hand mirror's handle: a narrow neck that swells towards a round end."""
    rb = wb / 2
    ln = y1 - rb - y0
    return (f"M{cx - wn / 2:.1f},{y0} C{cx - wn / 2:.1f},{y0 + 0.40 * ln:.1f} {cx - rb:.1f},{y0 + 0.52 * ln:.1f} {cx - rb:.1f},{y1 - rb:.1f} "
            f"A{rb},{rb} 0 0 0 {cx + rb:.1f},{y1 - rb:.1f} C{cx + rb:.1f},{y0 + 0.52 * ln:.1f} {cx + wn / 2:.1f},{y0 + 0.40 * ln:.1f} {cx + wn / 2:.1f},{y0} Z")


def hand_round():
    cx, cy, R, rim = 512, 376, 332, 60
    return dict(extras=[paddle_d(cx, 726, 1002), rrect_d(cx - 100, 692, 200, 54, 27)],
                shine=[(cx - 16, 790, cx - 34, 930)],
                out=ellipse_d(cx, cy, R, R), inn=ellipse_d(cx, cy, R - rim, R - rim),
                lights=ellipse_lights(cx, cy, R - rim / 2, R - rim / 2, rim * 0.42), glass=(cx, cy, R - rim, R - rim))


def hand_oval():
    cx, cy, rx, ry, rim = 512, 366, 288, 334, 58
    return dict(extras=[paddle_d(cx, 718, 1002), rrect_d(cx - 98, 684, 196, 54, 27)],
                shine=[(cx - 16, 784, cx - 34, 930)],
                out=ellipse_d(cx, cy, rx, ry), inn=ellipse_d(cx, cy, rx - rim, ry - rim),
                lights=ellipse_lights(cx, cy, rx - rim / 2, ry - rim / 2, rim * 0.42), glass=(cx, cy, rx - rim, ry - rim))


def hand_crest():
    """The dressed one: a finial on top, a collar, a grip that ends in a ball."""
    cx, cy, rx, ry, rim = 512, 404, 276, 306, 56
    grip = f"M{cx - 46},740 L{cx + 46},740 L{cx + 56},930 L{cx - 56},930 Z"
    return dict(extras=[ellipse_d(cx, cy - ry - 16, 36, 36), grip, ellipse_d(cx, 944, 60, 60), rrect_d(cx - 112, 706, 224, 50, 25)],
                shine=[(cx - 18, 792, cx - 24, 896)], join=14,
                out=ellipse_d(cx, cy, rx, ry), inn=ellipse_d(cx, cy, rx - rim, ry - rim),
                lights=ellipse_lights(cx, cy, rx - rim / 2, ry - rim / 2, rim * 0.42), glass=(cx, cy, rx - rim, ry - rim))


def wall_round():
    c, R, rim = 512, 452, 74
    return dict(extras=[], out=ellipse_d(c, c, R, R), inn=ellipse_d(c, c, R - rim, R - rim),
                lights=ellipse_lights(c, c, R - rim / 2, R - rim / 2, rim * 0.42), glass=(c, c, R - rim, R - rim))


def wall_oval():
    c, rx, ry, rim = 512, 366, 464, 70
    return dict(extras=[], out=ellipse_d(c, c, rx, ry), inn=ellipse_d(c, c, rx - rim, ry - rim),
                lights=ellipse_lights(c, c, rx - rim / 2, ry - rim / 2, rim * 0.42), glass=(c, c, rx - rim, ry - rim))


def wall_square():
    x, w, r, rim = 76, 872, 232, 70
    mid = rim / 2
    d = rrect_d(x + mid, x + mid, w - rim, w - rim, r - mid)
    n = rrect_len(w - rim, w - rim, r - mid)
    q = math.pi * (r - mid) / 2
    flat = (w - rim) / 2 - (r - mid)
    lights = [(d, n, n - flat - q - 150, q + 150 + 90, rim * 0.42, 0.34, True), (d, n, n - flat - q * 0.92, q * 0.84, rim * 0.42, 0.95, True)]
    kk = (w / 2 - r) + (r - rim) / math.sqrt(2)
    return dict(extras=[], out=rrect_d(x, x, w, w, r), inn=rrect_d(x + rim, x + rim, w - 2 * rim, w - 2 * rim, r - rim),
                lights=lights, glass=(512, 512, w / 2 - rim, w / 2 - rim), diag=[(sx * kk, sy * kk) for sx, sy in ((-1, -1), (1, -1), (-1, 1), (1, 1))])


def table_mirror():
    cx, cy, R, rim = 512, 372, 328, 58
    stem = rrect_d(cx - 36, 680, 72, 230, 10)
    base = f"M{cx - 196},968 A196,84 0 0 1 {cx + 196},968 Z"
    return dict(extras=[stem, base], join=14, out=ellipse_d(cx, cy, R, R), inn=ellipse_d(cx, cy, R - rim, R - rim),
                lights=ellipse_lights(cx, cy, R - rim / 2, R - rim / 2, rim * 0.42), glass=(cx, cy, R - rim, R - rim))


def hand_square():
    cx, w, r, rim, y = 512, 636, 176, 58, 40
    x, mid = cx - w / 2, rim / 2
    d = rrect_d(x + mid, y + mid, w - rim, w - rim, r - mid)
    n = rrect_len(w - rim, w - rim, r - mid)
    q = math.pi * (r - mid) / 2
    flat = (w - rim) / 2 - (r - mid)
    lights = [(d, n, n - flat - q - 110, q + 110 + 70, rim * 0.42, 0.34, True), (d, n, n - flat - q * 0.92, q * 0.84, rim * 0.42, 0.95, True)]
    kk = (w / 2 - r) + (r - rim) / math.sqrt(2)
    return dict(extras=[paddle_d(cx, y + w + 18, 1002), rrect_d(cx - 100, y + w - 16, 200, 54, 27)], shine=[(cx - 16, y + w + 82, cx - 34, 930)],
                out=rrect_d(x, y, w, w, r), inn=rrect_d(x + rim, y + rim, w - 2 * rim, w - 2 * rim, r - rim), lights=lights,
                glass=(cx, y + w / 2, w / 2 - rim, w / 2 - rim), diag=[(sx * kk, sy * kk) for sx, sy in ((-1, -1), (1, -1), (-1, 1), (1, 1))])


def rpoly_d(pts, rc):
    """A convex polygon with rounded corners; the points run clockwise on screen."""
    n, cuts = len(pts), []
    for i in range(n):
        p0, p1, p2 = pts[i - 1], pts[i], pts[(i + 1) % n]
        v1, v2 = (p0[0] - p1[0], p0[1] - p1[1]), (p2[0] - p1[0], p2[1] - p1[1])
        l1, l2 = math.hypot(*v1), math.hypot(*v2)
        cut = rc / math.tan(math.acos((v1[0] * v2[0] + v1[1] * v2[1]) / (l1 * l2)) / 2)
        cuts.append(((p1[0] + v1[0] * cut / l1, p1[1] + v1[1] * cut / l1), (p1[0] + v2[0] * cut / l2, p1[1] + v2[1] * cut / l2)))
    d = f"M{cuts[0][1][0]:.1f},{cuts[0][1][1]:.1f}"
    for i in range(1, n + 1):
        a, b = cuts[i % n]
        d += f" L{a[0]:.1f},{a[1]:.1f} A{rc:.1f},{rc:.1f} 0 0 1 {b[0]:.1f},{b[1]:.1f}"
    return d + " Z"


def wall_octagon():
    c, ao, rim = 512, 450, 72

    def octa(a):
        rv = a / math.cos(math.radians(22.5))
        return [(c + rv * math.cos(math.radians(22.5 + 45 * i)), c + rv * math.sin(math.radians(22.5 + 45 * i))) for i in range(8)]

    am = ao - rim / 2
    side = 2 * am * math.tan(math.radians(22.5))

    def seg(ang, frac, op, ww):
        ca, sa = math.cos(math.radians(ang)), math.sin(math.radians(ang))
        px, py, h = c + am * ca, c + am * sa, side * frac / 2
        return (f'<line x1="{px + sa * h:.1f}" y1="{py - ca * h:.1f}" x2="{px - sa * h:.1f}" y2="{py + ca * h:.1f}" stroke="#ffffff" '
                f'stroke-opacity="{op}" stroke-width="{ww:.1f}" stroke-linecap="round"/>')

    w = rim * 0.42
    return dict(extras=[], out=rpoly_d(octa(ao), 66), inn=rpoly_d(octa(ao - rim), 30),
                lights=[seg(180, 0.60, 0.34, w), seg(225, 0.66, 0.95, w), seg(45, 0.46, 0.5, w * 0.86)], glass=(c, c, ao - rim, ao - rim),
                bevel=rpoly_d(octa(ao - rim - 20), 20))


def wall_pebble():
    """A frame that is not quite round: one smooth, uneven outline."""
    c, rim = 512, 72

    def r(t):
        return 428 * (1 + 0.066 * math.cos(t - 0.9) + 0.052 * math.cos(2 * t + 0.6) + 0.028 * math.cos(3 * t - 1.2))

    def loop(inset):
        pts = [(c + (r(t) - inset) * math.cos(t), c + (r(t) - inset) * math.sin(t)) for t in (2 * math.pi * i / 180 for i in range(180))]
        return "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts) + " Z"

    def arc(t0, t1, op, ww):
        pts = [(c + (r(t) - rim / 2) * math.cos(t), c + (r(t) - rim / 2) * math.sin(t))
               for t in (math.radians(t0 + (t1 - t0) * i / 30) for i in range(31))]
        return ('<path d="M' + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts) + f'" fill="none" stroke="#ffffff" stroke-opacity="{op}" '
                f'stroke-width="{ww:.1f}" stroke-linecap="round" stroke-linejoin="round"/>')

    gx, gy = c + 428 * 0.066 * math.cos(0.9), c + 428 * 0.066 * math.sin(0.9)
    diag = []
    for deg in (225, 315, 135, 45):
        t = math.radians(deg)
        diag.append((c + (r(t) - rim) * math.cos(t) - gx, c + (r(t) - rim) * math.sin(t) - gy))
    w = rim * 0.42
    return dict(extras=[], out=loop(0), inn=loop(rim), lights=[arc(186, 248, 0.34, w), arc(212, 250, 0.95, w), arc(30, 58, 0.5, w * 0.86)],
                glass=(gx, gy, 336, 336), diag=diag)


def silver(m, face_name="talleyes"):
    """The cut he chose: silver frame, the face of cut 16, four small notches off the frame."""
    g = min(m["glass"][2], m["glass"][3])
    return svg(draw(m, face_name, rim="url(#silver)", arms=(0.80, round(40 * g / 272))))


def levelled(deg):
    """The same face with the smile turned a little about its own middle (a trial, to compare)."""
    tilt, items = FACES["final"]
    pts = items[2][1]
    mx, my = sum(q[0] for q in pts) / len(pts), sum(q[1] for q in pts) / len(pts)
    a = math.radians(deg)
    turned = [(mx + (x - mx) * math.cos(a) - (y - my) * math.sin(a), my + (x - mx) * math.sin(a) + (y - my) * math.cos(a), w) for x, y, w in pts]
    FACES["final_level"] = (tilt, [items[0], items[1], ("stroke", turned, None, items[2][3])])
    return "final_level"


def final(face_name="final", small=False):
    """The logo: a silver octagon mirror, four notches off the frame, the hand-drawn face centred in the glass."""
    m = wall_octagon()
    if small:                                                   # 16 to 24 px: no notches, no streaks, a bolder face
        return svg(draw(m, face_name, rim="url(#silver)", mirror="plain", centre=True, scale=1.42, weight=2.1, eyes=1.5))
    return svg(draw(m, face_name, rim="url(#silver)", arms=(0.80, 56), mirror=True, centre=True))


SILVER = [  # number, label, builder
    (1, "Round hand mirror", hand_round), (2, "Oval hand mirror", hand_oval), (3, "Dressed hand mirror", hand_crest),
    (4, "Square hand mirror", hand_square), (5, "Table mirror", table_mirror), (6, "Round, no handle", wall_round),
    (7, "Oval, no handle", wall_oval), (8, "Rounded square, no handle", wall_square), (9, "Octagon, no handle", wall_octagon),
    (10, "Pebble, no handle", wall_pebble),
]


def reflections(m, gx, gy, u, plain=False):
    """What makes the glass a mirror: hard streaks of light across it and a bevel inside the frame."""
    def band(c0, c1, op):                                       # the strip between the lines x + y = c0 and x + y = c1
        far = 2.2 * u
        pts = [(gx + c0 / 2 - far, gy + c0 / 2 + far), (gx + c0 / 2 + far, gy + c0 / 2 - far),
               (gx + c1 / 2 + far, gy + c1 / 2 - far), (gx + c1 / 2 - far, gy + c1 / 2 + far)]
        return '<polygon points="' + " ".join(f"{x:.0f},{y:.0f}" for x, y in pts) + f'" fill-opacity="{op}"/>'

    out = [f'<clipPath id="gc"><path d="{m["inn"]}"/></clipPath>']
    if not plain:
        out.append('<g clip-path="url(#gc)" fill="#ffffff">' + band(-1.05 * u, -0.85 * u, 0.74) + band(-0.79 * u, -0.742 * u, 0.64)
                   + band(0.70 * u, 0.96 * u, 0.26) + band(1.02 * u, 1.06 * u, 0.32) + "</g>")
    out.append(f'<path d="{m["inn"]}" fill="none" stroke="#0f172a" stroke-opacity="0.10" stroke-width="40"/>')
    out.append(f'<path d="{m["inn"]}" fill="none" stroke="#0f172a" stroke-opacity="0.18" stroke-width="14"/>')
    if m.get("bevel") and not plain:
        out.append(f'<path d="{m["bevel"]}" fill="none" stroke="#ffffff" stroke-opacity="0.75" stroke-width="5"/>')
    return "\n".join(out)


def draw(m, face_name, rim="url(#rim)", glass="url(#glass)", flat=False, ink=INK, scale=1.16, dy=-0.04, arms=False,
         mirror=False, centre=False, weight=1.24, eyes=1.07):
    gx, gy, hw, hh = m["glass"]
    u = max(hw, hh)
    join = m.get("join", 0)
    p = []
    if not flat:
        p.append('<g opacity="0.5" fill="#0b1020" stroke="#0b1020" stroke-width="20" stroke-linejoin="round">'
                 + "".join(f'<path d="{d}"/>' for d in m["extras"]) + f'<path d="{m["out"]}"/></g>')
    if m["extras"]:
        stroke = f' stroke="{rim}" stroke-width="{join}" stroke-linejoin="round"' if join else ""
        p.append(f'<g fill="{rim}"{stroke}>' + "".join(f'<path d="{d}"/>' for d in m["extras"]) + "</g>")
        if not flat:
            for x1, y1, x2, y2 in m.get("shine", []):
                p.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="#ffffff" stroke-opacity="0.34" stroke-width="13" stroke-linecap="round"/>')
    p.append(f'<path d="{m["inn"]}" fill="{"url(#mirror)" if mirror else glass}"/>')
    if mirror:
        p.append(reflections(m, gx, gy, u, plain=(mirror == "plain")))
    if not flat and not mirror:
        p.append(f'<clipPath id="gc"><path d="{m["inn"]}"/></clipPath>')
        p.append('<g clip-path="url(#gc)" fill="#ffffff">'
                 f'<polygon points="{gx - 1.3 * u:.0f},{gy - 0.10 * u:.0f} {gx - 0.10 * u:.0f},{gy - 1.3 * u:.0f} {gx + 0.30 * u:.0f},{gy - 1.3 * u:.0f} {gx - 1.3 * u:.0f},{gy + 0.30 * u:.0f}" fill-opacity="0.42"/>'
                 f'<polygon points="{gx - 1.3 * u:.0f},{gy + 0.48 * u:.0f} {gx + 0.48 * u:.0f},{gy - 1.3 * u:.0f} {gx + 0.60 * u:.0f},{gy - 1.3 * u:.0f} {gx - 1.3 * u:.0f},{gy + 0.60 * u:.0f}" fill-opacity="0.34"/>'
                 '</g>')
        p.append(f'<path d="{m["inn"]}" fill="none" stroke="#0f172a" stroke-opacity="0.10" stroke-width="40"/>')
        p.append(f'<path d="{m["inn"]}" fill="none" stroke="#0f172a" stroke-opacity="0.16" stroke-width="14"/>')
    if arms:                                                    # the X: four arms come off the frame, the centre stays open
        inner, aw = (0.76, 52) if arms is True else arms
        k = 1 / math.sqrt(2)
        diag = m.get("diag") or [(sx * hw * k, sy * hh * k) for sx, sy in ((-1, -1), (1, -1), (-1, 1), (1, 1))]
        ends = [(gx + 1.05 * ax, gy + 1.05 * ay, gx + inner * ax, gy + inner * ay) for ax, ay in diag]
        for x1, y1, x2, y2 in ends:
            p.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="#0f172a" stroke-opacity="0.22" stroke-width="{aw + 14}" stroke-linecap="round"/>')
        for x1, y1, x2, y2 in ends:
            p.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{rim}" stroke-width="{aw}" stroke-linecap="round"/>')
    p.append(f'<path d="{m["out"]} {m["inn"]}" fill="{rim}" fill-rule="evenodd"/>')
    if not flat:
        for light in m["lights"]:
            if isinstance(light, str):
                p.append(light)
                continue
            d, n, a, b, w, o, *px = light
            start, ln = (a, b) if px else (a * n, b * n)
            p.append(f'<path d="{d}" fill="none" stroke="#ffffff" stroke-opacity="{o}" stroke-width="{w:.1f}" stroke-linecap="round" '
                     f'stroke-dasharray="{ln:.1f} {n:.1f}" stroke-dashoffset="{-start:.1f}"/>')
    s = min(hw, hh) * scale
    p.append(face(face_name, gx, gy + (0 if centre else dy * s), s, ink, centre=centre, weight=weight, eyes=eyes))
    return "\n".join(p)


def svg(body):
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1024 1024" width="1024" height="1024">\n{defs()}\n{body}\n</svg>\n'


TILE = ('<rect x="40" y="40" width="944" height="944" rx="214" fill="url(#tile)"/>'
        '<rect x="42" y="42" width="940" height="940" rx="212" fill="none" stroke="#ffffff" stroke-opacity="0.09" stroke-width="4"/>')

CUTS = [  # number, row, label, builder
    (1, "Round hand mirror", "Lopsided", lambda: svg(draw(hand_round(), "lopsided"))),
    (2, "Round hand mirror", "One big eye", lambda: svg(draw(hand_round(), "bigeye"))),
    (3, "Round hand mirror", "Goofy grin", lambda: svg(draw(hand_round(), "goofy"))),
    (4, "Round hand mirror", "Big laugh", lambda: svg(draw(hand_round(), "laugh"))),
    (5, "Oval hand mirror", "Tall eyes", lambda: svg(draw(hand_oval(), "talleyes"))),
    (6, "Oval hand mirror", "Raised brow", lambda: svg(draw(hand_oval(), "brow"))),
    (7, "Oval hand mirror", "Wink", lambda: svg(draw(hand_oval(), "wink"))),
    (8, "Oval hand mirror", "Tongue out", lambda: svg(draw(hand_oval(), "tongue"))),
    (9, "Dressed hand mirror", "Lopsided", lambda: svg(draw(hand_crest(), "lopsided"))),
    (10, "Dressed hand mirror", "Tiny eyes, huge smile", lambda: svg(draw(hand_crest(), "tiny", scale=1.1))),
    (11, "Dressed hand mirror", "One big eye", lambda: svg(draw(hand_crest(), "bigeye"))),
    (12, "Dressed hand mirror", "Goofy grin", lambda: svg(draw(hand_crest(), "goofy", scale=1.1))),
    (13, "Other mirrors", "Round wall mirror", lambda: svg(draw(wall_round(), "lopsided", scale=1.1))),
    (14, "Other mirrors", "Oval wall mirror", lambda: svg(draw(wall_oval(), "bigeye", scale=1.2))),
    (15, "Other mirrors", "Rounded square", lambda: svg(draw(wall_square(), "goofy", scale=1.1))),
    (16, "Other mirrors", "Table mirror", lambda: svg(draw(table_mirror(), "talleyes"))),
    (17, "Finishes", "Silver frame", lambda: svg(draw(hand_round(), "lopsided", rim="url(#silver)"))),
    (18, "Finishes", "On a dark tile", lambda: svg(TILE + '<g transform="translate(512 512) scale(0.84) translate(-512 -523)">' + draw(hand_round(), "lopsided") + "</g>")),
    (19, "Finishes", "Flat, two colors", lambda: svg(draw(hand_round(), "lopsided", rim="#3b82f6", glass="#ffffff", flat=True, ink="#1e3a8a"))),
    (20, "Finishes", "With the X", lambda: svg(draw(wall_round(), "lopsided", scale=0.86, arms=True))),
]

if __name__ == "__main__":
    out = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
    out.mkdir(parents=True, exist_ok=True)
    for n, _row, _label, build in CUTS:
        (out / f"{n:02d}.svg").write_text(build(), encoding="utf-8")
    print("written", len(CUTS))
