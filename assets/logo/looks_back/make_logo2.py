"""Mirx logo, second round: a round mirror that looks back at you with a small friendly face, at the open
centre of an X whose four arms touch the mirror instead of crossing. Original drawing; vector (SVG)."""
import math, sys
from pathlib import Path

C = 512
DEFS = '''<defs>
  <linearGradient id="rim" x1="0.12" y1="0.08" x2="0.88" y2="0.92">
    <stop offset="0" stop-color="#7dd3fc"/><stop offset="0.38" stop-color="#3b82f6"/>
    <stop offset="0.72" stop-color="#6366f1"/><stop offset="1" stop-color="#a78bfa"/>
  </linearGradient>
  <linearGradient id="glass" x1="0.18" y1="0.08" x2="0.82" y2="0.96">
    <stop offset="0" stop-color="#f6f9ff"/><stop offset="0.45" stop-color="#d3defa"/><stop offset="1" stop-color="#9db0e3"/>
  </linearGradient>
  <radialGradient id="depth" cx="0.5" cy="0.5" r="0.5">
    <stop offset="0.92" stop-color="#0f172a" stop-opacity="0"/><stop offset="1" stop-color="#0f172a" stop-opacity="0.30"/>
  </radialGradient>
  <linearGradient id="blue" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#7dd3fc"/><stop offset="1" stop-color="#3b82f6"/></linearGradient>
  <linearGradient id="violet" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#6366f1"/><stop offset="1" stop-color="#b79dfc"/></linearGradient>
  <linearGradient id="sweep" gradientUnits="userSpaceOnUse" x1="150" y1="150" x2="874" y2="874">
    <stop offset="0" stop-color="#7dd3fc"/><stop offset="0.4" stop-color="#3b82f6"/><stop offset="0.7" stop-color="#6366f1"/><stop offset="1" stop-color="#b79dfc"/>
  </linearGradient>
  <linearGradient id="tile" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#1c2338"/><stop offset="1" stop-color="#080b13"/></linearGradient>
</defs>'''
INK = "#111a33"

def arc(cx, cy, r, a0, a1):
    p = lambda a: (cx + r * math.sin(math.radians(a)), cy - r * math.cos(math.radians(a)))
    (x0, y0), (x1, y1) = p(a0), p(a1)
    return f"M{x0:.1f},{y0:.1f} A{r},{r} 0 {1 if (a1 - a0) % 360 > 180 else 0} 1 {x1:.1f},{y1:.1f}"

def arms(R, reach=472, width=96, split=True, colour=None):
    """Four arms of an X that stop at the mirror: they never cross. Left pair and right pair mirror each other."""
    out = []
    for sx, sy in ((-1, -1), (-1, 1), (1, -1), (1, 1)):
        k = 1 / math.sqrt(2)
        x0, y0 = C + sx * (R - 24) * k, C + sy * (R - 24) * k
        x1, y1 = C + sx * reach * k, C + sy * reach * k
        fill = colour or (("url(#blue)" if sx < 0 else "url(#violet)") if split else "url(#sweep)")
        out.append(f'<line x1="{x0:.1f}" y1="{y0:.1f}" x2="{x1:.1f}" y2="{y1:.1f}" stroke="{fill}" stroke-width="{width}" stroke-linecap="round"/>')
    return "\n".join(out)

def mirror(R, glint=True):
    rim_w = R * 0.17
    ri, rm = R - rim_w, R - rim_w / 2
    s = R / 480
    out = [f'<circle cx="{C}" cy="{C}" r="{R + 10 * s:.1f}" fill="#0b1020" fill-opacity="0.55"/>',
           f'<circle cx="{C}" cy="{C}" r="{R}" fill="url(#rim)"/>',
           f'<circle cx="{C}" cy="{C}" r="{ri:.1f}" fill="url(#glass)"/>',
           f'<circle cx="{C}" cy="{C}" r="{ri:.1f}" fill="url(#depth)"/>',
           f'<path d="{arc(C, C, rm, 262, 318)}" fill="none" stroke="#ffffff" stroke-opacity="0.38" stroke-width="{rim_w * 0.44:.1f}" stroke-linecap="round"/>',
           f'<path d="{arc(C, C, rm, 300, 336)}" fill="none" stroke="#ffffff" stroke-opacity="0.96" stroke-width="{rim_w * 0.44:.1f}" stroke-linecap="round"/>',
           f'<path d="{arc(C, C, rm, 124, 150)}" fill="none" stroke="#ffffff" stroke-opacity="0.5" stroke-width="{rim_w * 0.38:.1f}" stroke-linecap="round"/>']
    if glint:
        gx, gy, ln, wd = C - ri * 0.50, C - ri * 0.56, ri * 0.36, ri * 0.085
        out.append(f'<rect x="{gx - ln / 2:.1f}" y="{gy - wd / 2:.1f}" width="{ln:.1f}" height="{wd:.1f}" rx="{wd / 2:.1f}" fill="#ffffff" fill-opacity="0.95" transform="rotate(-45 {gx:.1f} {gy:.1f})"/>')
    return "\n".join(out), ri

def face(ri, eyes="pills", mouth="smile", shine=True):
    """A small friendly face: the reflection that looks back. Nothing more than eyes and a smile."""
    ex, ey = ri * 0.36, -ri * 0.10
    ew, eh = ri * 0.17, ri * 0.31
    out = []
    for side in (-1, 1):
        x, y = C + side * ex, C + ey
        kind = eyes if isinstance(eyes, str) else eyes[0 if side < 0 else 1]
        if kind == "pills":
            out.append(f'<rect x="{x - ew / 2:.1f}" y="{y - eh / 2:.1f}" width="{ew:.1f}" height="{eh:.1f}" rx="{ew / 2:.1f}" fill="{INK}" fill-opacity="0.92"/>')
            if shine:
                out.append(f'<circle cx="{x + ew * 0.14:.1f}" cy="{y - eh * 0.22:.1f}" r="{ew * 0.20:.1f}" fill="#ffffff" fill-opacity="0.95"/>')
        elif kind == "dots":
            out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{ew * 0.62:.1f}" fill="{INK}" fill-opacity="0.92"/>')
            if shine:
                out.append(f'<circle cx="{x + ew * 0.18:.1f}" cy="{y - ew * 0.2:.1f}" r="{ew * 0.19:.1f}" fill="#ffffff" fill-opacity="0.95"/>')
        elif kind == "happy":                                     # an eye closed in a smile
            w = ew * 1.25
            out.append(f'<path d="M{x - w:.1f},{y + eh * 0.16:.1f} Q{x:.1f},{y - eh * 0.62:.1f} {x + w:.1f},{y + eh * 0.16:.1f}" fill="none" stroke="{INK}" stroke-opacity="0.92" stroke-width="{ew * 0.62:.1f}" stroke-linecap="round"/>')
    if mouth == "smile":
        mw, my0 = ri * 0.40, C + ri * 0.34
        out.append(f'<path d="M{C - mw:.1f},{my0:.1f} Q{C},{my0 + ri * 0.34:.1f} {C + mw:.1f},{my0:.1f}" fill="none" stroke="{INK}" stroke-opacity="0.92" stroke-width="{ri * 0.105:.1f}" stroke-linecap="round"/>')
    elif mouth == "small":
        mw, my0 = ri * 0.24, C + ri * 0.38
        out.append(f'<path d="M{C - mw:.1f},{my0:.1f} Q{C},{my0 + ri * 0.22:.1f} {C + mw:.1f},{my0:.1f}" fill="none" stroke="{INK}" stroke-opacity="0.92" stroke-width="{ri * 0.10:.1f}" stroke-linecap="round"/>')
    return "\n".join(out)

def antennae(R):
    out = []
    for side in (-1, 1):
        x0, y0 = C + side * R * 0.30, C - R * 0.93
        x1, y1 = C + side * R * 0.52, C - R * 1.36
        out.append(f'<line x1="{x0:.1f}" y1="{y0:.1f}" x2="{x1:.1f}" y2="{y1:.1f}" stroke="url(#rim)" stroke-width="{R * 0.085:.1f}" stroke-linecap="round"/>')
        out.append(f'<circle cx="{x1:.1f}" cy="{y1:.1f}" r="{R * 0.105:.1f}" fill="#7dd3fc"/>')
    return "\n".join(out)

def svg(body):
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1024 1024" width="1024" height="1024">\n{DEFS}\n{body}\n</svg>\n'

TILE = ('<rect x="40" y="40" width="944" height="944" rx="214" fill="url(#tile)"/>'
        '<rect x="42" y="42" width="940" height="940" rx="212" fill="none" stroke="#ffffff" stroke-opacity="0.09" stroke-width="4"/>')

def build(name):
    R = 250
    m, ri = mirror(R, glint=True)
    if name == "1_smile":
        return svg(arms(R) + m + face(ri, "pills", "smile"))
    if name == "2_wink":
        return svg(arms(R, split=False) + m + face(ri, ("pills", "happy"), "smile"))
    if name == "3_happy":
        return svg(arms(R) + m + face(ri, "happy", "small"))
    if name == "4_agent":
        return svg(arms(R, split=False) + antennae(R) + m + face(ri, "dots", "small"))
    if name == "5_quiet":
        return svg(arms(R, width=80) + m + face(ri, "dots", None))
    if name == "6_tile":
        R2 = 196
        m2, ri2 = mirror(R2)
        return svg(TILE + arms(R2, reach=372, width=86) + m2 + face(ri2, "pills", "smile"))
    if name == "small":                                        # for 16 to 24 px: the X and the mirror, no face
        m3, _ = mirror(250, glint=True)
        return svg(arms(250, reach=470, width=128) + m3)
    raise ValueError(name)

out = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
for n in ("1_smile", "2_wink", "3_happy", "4_agent", "5_quiet", "6_tile", "small"):
    (out / f"{n}.svg").write_text(build(n), encoding="utf-8")
print("written")
