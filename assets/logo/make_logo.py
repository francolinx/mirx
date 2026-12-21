"""The Mirx logo: a clean round mirror with one glint, and the pill's running light on its rim.
Writes the vector masters (SVG) and nothing else; rasterising is done by rsvg-convert."""
import math, sys
from pathlib import Path

def arc(cx, cy, r, a0, a1):
    """An SVG path along a circle from angle a0 to a1 (degrees, clockwise from 12 o'clock)."""
    p = lambda a: (cx + r * math.sin(math.radians(a)), cy - r * math.cos(math.radians(a)))
    (x0, y0), (x1, y1) = p(a0), p(a1)
    large = 1 if (a1 - a0) % 360 > 180 else 0
    return f"M{x0:.1f},{y0:.1f} A{r},{r} 0 {large} 1 {x1:.1f},{y1:.1f}"

DEFS = '''<defs>
  <linearGradient id="rim" x1="0.12" y1="0.08" x2="0.88" y2="0.92">
    <stop offset="0" stop-color="#7dd3fc"/><stop offset="0.38" stop-color="#3b82f6"/>
    <stop offset="0.72" stop-color="#6366f1"/><stop offset="1" stop-color="#a78bfa"/>
  </linearGradient>
  <linearGradient id="glass" x1="0.18" y1="0.08" x2="0.82" y2="0.96">
    <stop offset="0" stop-color="#f6f9ff"/><stop offset="0.45" stop-color="#cdd9f4"/>
    <stop offset="1" stop-color="#8ea2d8"/>
  </linearGradient>
  <linearGradient id="tile" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#1c2338"/><stop offset="1" stop-color="#080b13"/>
  </linearGradient>
  <radialGradient id="depth" cx="0.5" cy="0.5" r="0.5">
    <stop offset="0.93" stop-color="#0f172a" stop-opacity="0"/><stop offset="1" stop-color="#0f172a" stop-opacity="0.30"/>
  </radialGradient>
</defs>'''

def bar(cx, cy, length, width, alpha):
    return (f'<rect x="{cx - length / 2:.1f}" y="{cy - width / 2:.1f}" width="{length}" height="{width}" rx="{width / 2}" '
            f'fill="#ffffff" fill-opacity="{alpha}" transform="rotate(-45 {cx} {cy})"/>')

def mirror(cx=512, cy=512, R=480, letter=False):
    rim_w = R * 0.158
    ri = R - rim_w                                   # the glass
    rm = R - rim_w / 2                               # the rim's middle line
    s = R / 480.0
    out = [f'<circle cx="{cx}" cy="{cy}" r="{R}" fill="#0b1020" fill-opacity="0.55"/>',          # a dark edge: it stands on a light desktop too
           f'<circle cx="{cx}" cy="{cy}" r="{R - 7 * s:.1f}" fill="url(#rim)"/>',
           f'<circle cx="{cx}" cy="{cy}" r="{ri:.1f}" fill="url(#glass)"/>',
           f'<circle cx="{cx}" cy="{cy}" r="{ri:.1f}" fill="url(#depth)"/>',
           # the running light on the rim: a white head and a soft tail, as on the pill
           f'<path d="{arc(cx, cy, rm - 3 * s, 258, 318)}" fill="none" stroke="#ffffff" stroke-opacity="0.38" stroke-width="{rim_w * 0.46:.1f}" stroke-linecap="round"/>',
           f'<path d="{arc(cx, cy, rm - 3 * s, 300, 338)}" fill="none" stroke="#ffffff" stroke-opacity="0.96" stroke-width="{rim_w * 0.46:.1f}" stroke-linecap="round"/>',
           # the second light, opposite the first and fainter, as the pill has two
           f'<path d="{arc(cx, cy, rm - 3 * s, 122, 152)}" fill="none" stroke="#ffffff" stroke-opacity="0.55" stroke-width="{rim_w * 0.40:.1f}" stroke-linecap="round"/>']
    if letter:
        # an M whose right half is the reflection of its left: solid, then lighter
        w, h, t = 300 * s, 300 * s, 64 * s
        x0, y0 = cx - w / 2, cy - h / 2 + 10 * s
        left = (f"M{x0:.1f},{y0 + h:.1f} L{x0:.1f},{y0:.1f} L{x0 + t:.1f},{y0:.1f} L{cx:.1f},{y0 + h * 0.52:.1f} "
                f"L{cx:.1f},{y0 + h * 0.80:.1f} L{x0 + t:.1f},{y0 + t * 1.35:.1f} L{x0 + t:.1f},{y0 + h:.1f} Z")
        out += [f'<path d="{left}" fill="#0f172a" fill-opacity="0.94"/>',
                f'<path d="{left}" fill="#0f172a" fill-opacity="0.46" transform="translate({2 * cx} 0) scale(-1 1)"/>',
                f'<rect x="{cx - 2.5 * s:.1f}" y="{y0 - 34 * s:.1f}" width="{5 * s:.1f}" height="{h + 68 * s:.1f}" rx="{2.5 * s:.1f}" fill="#ffffff" fill-opacity="0.75"/>',
                bar(cx - 150 * s, cy - 205 * s, 150 * s, 30 * s, 0.9)]
    else:
        out += [bar(cx - 70 * s, cy - 70 * s, 330 * s, 50 * s, 1.0),
                bar(cx + 52 * s, cy + 58 * s, 160 * s, 32 * s, 0.78)]
    return "\n".join(out)

def svg(body, size=1024):
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1024 1024" width="{size}" height="{size}">\n{DEFS}\n{body}\n</svg>\n'

TILE = ('<rect x="40" y="40" width="944" height="944" rx="214" fill="url(#tile)"/>'
        '<rect x="42" y="42" width="940" height="940" rx="212" fill="none" stroke="#ffffff" stroke-opacity="0.09" stroke-width="4"/>')

out = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
(out / "A_mirror.svg").write_text(svg(mirror()), encoding="utf-8")
(out / "B_mirror_m.svg").write_text(svg(mirror(letter=True)), encoding="utf-8")
(out / "C_mirror_tile.svg").write_text(svg(TILE + mirror(R=330)), encoding="utf-8")
print("written")
