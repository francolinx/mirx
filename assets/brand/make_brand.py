"""Writes the Mirx brand kit into this folder, from the logo's own drawing code
(assets/logo/reflection/make_logo3.py). Needs rsvg-convert, Pillow, fontTools and the Inter typeface
(SIL Open Font License; set MIRX_BRAND_FONT to the path of Inter-SemiBold.otf if it is not found).

    python3 assets/brand/make_brand.py            the kit
    python3 assets/brand/make_brand.py --big      also the 2048 and 4096 px pictures for print (not kept in Git)
"""
import glob
import json
import math
import os
import subprocess
import sys
from pathlib import Path

from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "logo" / "reflection"))
import make_logo3 as M  # noqa: E402

INK, PAPER, NIGHT = "#121a36", "#f1f5f9", "#0d1017"
FRAME_FLAT, GLASS_FLAT, LIGHT_FLAT = "#b3bdcc", "#d6e1f8", "#f3f7fe"
EXTRA = ('<linearGradient id="night" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#1c2338"/><stop offset="1" stop-color="#080b13"/></linearGradient>'
         '<linearGradient id="day" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ffffff"/><stop offset="1" stop-color="#e3e9f2"/></linearGradient>'
         '<linearGradient id="tipday" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#b3bdcc"/><stop offset="1" stop-color="#8391a8"/></linearGradient>'
         '<linearGradient id="tipnight" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#b9c8f5"/><stop offset="1" stop-color="#8196dc"/></linearGradient>'
         '<linearGradient id="tipsteel" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#a3aebf"/><stop offset="1" stop-color="#6f7c93"/></linearGradient>')
NAME = "MirX"          # the wordmark: the X stands as tall as the M (in running text the name is still written Mirx)
TIPS = {INK: "url(#tipday)", PAPER: "url(#tipnight)"}
FONT = os.environ.get("MIRX_BRAND_FONT") or (glob.glob("/usr/share/fonts/**/Inter-SemiBold.otf", recursive=True) + [""])[0]


# ---------------------------------------------------------------- drawings
def doc(body, w=1024, h=1024, gradients=True):
    d = M.defs().replace("</defs>", EXTRA + "</defs>") if gradients else ""
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">\n{d}\n{body}\n</svg>\n'


def mark(small=False):
    """The logo on its 1024 grid. small: the plainer cut for 16 to 24 px (no notches, no streaks, a bolder face)."""
    m = M.wall_octagon()
    if small:
        return M.draw(m, "final", rim="url(#silver)", mirror="plain", centre=True, scale=1.42, weight=2.1, eyes=1.5)
    return M.draw(m, "final", rim="url(#silver)", arms=(0.80, 56), mirror=True, centre=True)


def placed(body, x, y, size):
    """The 1024 drawing at another size, its top left corner at x, y."""
    return f'<g transform="translate({x:.1f} {y:.1f}) scale({size / 1024:.5f})">\n{body}\n</g>'


def notches(m, colour):
    gx, gy, hw, hh = m["glass"]
    k = 1 / math.sqrt(2)
    return "\n".join(f'<line x1="{gx + 1.05 * sx * hw * k:.1f}" y1="{gy + 1.05 * sy * hh * k:.1f}" x2="{gx + 0.80 * sx * hw * k:.1f}" '
                     f'y2="{gy + 0.80 * sy * hh * k:.1f}" stroke="{colour}" stroke-width="56" stroke-linecap="round"/>'
                     for sx, sy in ((-1, -1), (1, -1), (-1, 1), (1, 1)))


def one_colour(colour):
    """Frame, notches and face in a single flat colour; the glass is left open."""
    m = M.wall_octagon()
    gx, gy, hw, hh = m["glass"]
    return "\n".join([f'<path d="{m["out"]} {m["inn"]}" fill="{colour}" fill-rule="evenodd"/>', notches(m, colour),
                      M.face("final", gx, gy, min(hw, hh) * 1.16, colour, centre=True)])


def flat():
    """Four flat colours, no gradients: for vinyl, embroidery and other printing that cannot blend."""
    m = M.wall_octagon()
    gx, gy, hw, hh = m["glass"]

    def band(c0, c1):
        far = 2.2 * hw
        pts = [(gx + c0 / 2 - far, gy + c0 / 2 + far), (gx + c0 / 2 + far, gy + c0 / 2 - far),
               (gx + c1 / 2 + far, gy + c1 / 2 - far), (gx + c1 / 2 - far, gy + c1 / 2 + far)]
        return '<polygon points="' + " ".join(f"{x:.0f},{y:.0f}" for x, y in pts) + f'" fill="{LIGHT_FLAT}"/>'

    return "\n".join([f'<path d="{m["inn"]}" fill="{GLASS_FLAT}"/>', f'<clipPath id="gf"><path d="{m["inn"]}"/></clipPath>',
                      '<g clip-path="url(#gf)">' + band(-1.05 * hw, -0.85 * hw) + band(-0.79 * hw, -0.742 * hw) + "</g>",
                      notches(m, FRAME_FLAT), f'<path d="{m["out"]} {m["inn"]}" fill="{FRAME_FLAT}" fill-rule="evenodd"/>',
                      M.face("final", gx, gy, min(hw, hh) * 1.16, INK, centre=True)])


def tile(dark=True, bleed=False, size=0.74, small=False):
    """The logo on a square: rounded for an app icon, or to the edges (bleed) where the system cuts the shape itself."""
    paint = "url(#night)" if dark else "url(#day)"
    if bleed:
        back = f'<rect width="1024" height="1024" fill="{paint}"/>'
    else:
        back = (f'<rect x="40" y="40" width="944" height="944" rx="212" fill="{paint}"/>'
                f'<rect x="42" y="42" width="940" height="940" rx="210" fill="none" stroke="{"#ffffff" if dark else "#0f172a"}" stroke-opacity="0.09" stroke-width="4"/>')
    s = 1024 * size
    return back + placed(mark(small), (1024 - s) / 2, (1024 - s) / 2, s)


def word(text, size, x, baseline, colour, tracking=-0.012, tips=None):
    """The name as outlines (no font needed to show it). Returns the drawing, its width and the capital height.
    tips: a paint for the four ends of the last letter, the X, which answer the four notches of the mirror."""
    font = TTFont(FONT)
    glyphs, cmap, upm = font.getGlyphSet(), font.getBestCmap(), font["head"].unitsPerEm
    k, pen_x, ds, last = size / upm, x, [], None
    for i, ch in enumerate(text):
        name = cmap[ord(ch)]
        pen = SVGPathPen(glyphs)
        glyphs[name].draw(TransformPen(pen, (k, 0, 0, -k, pen_x, baseline)))
        ds.append(pen.getCommands())
        if tips and i == len(text) - 1:
            box = BoundsPen(glyphs)
            glyphs[name].draw(box)
            x0, y0, x1, y1 = box.bounds
            last = (ds[-1], pen_x + k * (x0 + x1) / 2, baseline - k * (y0 + y1) / 2, 0.64 * k * math.hypot((x1 - x0) / 2, (y1 - y0) / 2),
                    pen_x + k * x0 - 4, baseline - k * y1 - 4, pen_x + k * x1 + 4, baseline - k * y0 + 4)
        pen_x += (glyphs[name].width + tracking * upm) * k
    out = f'<path d="{" ".join(ds)}" fill="{colour}"/>'
    if last:
        d, cx, cy, r, bx0, by0, bx1, by1 = last
        out += (f'<clipPath id="xt"><path clip-rule="evenodd" d="M{bx0:.1f},{by0:.1f} H{bx1:.1f} V{by1:.1f} H{bx0:.1f} Z '
                f'M{cx - r:.1f},{cy:.1f} a{r:.1f},{r:.1f} 0 1 0 {2 * r:.1f},0 a{r:.1f},{r:.1f} 0 1 0 {-2 * r:.1f},0 Z"/></clipPath>'
                f'<path d="{d}" fill="{tips}" clip-path="url(#xt)"/>')
    return out, pen_x - x - tracking * upm * k, font["OS/2"].sCapHeight * k


def horizontal(colour, tips=None):
    h, pad, gap = 512, 64, 84
    size = 0.60 * h
    _, w, cap = word(NAME, size, 0, 0, colour)
    height = h + 2 * pad
    return doc(placed(mark(), pad, pad, h) + word(NAME, size, pad + h + gap, height / 2 + cap / 2, colour, tips=tips or TIPS[colour])[0],
               round(pad + h + gap + w + pad + 12), height)


def stacked(colour):
    h, pad, gap, size = 640, 64, 58, 230
    _, w, cap = word(NAME, size, 0, 0, colour)
    width = max(h, w) + 2 * pad
    return doc(placed(mark(), (width - h) / 2, pad, h) + word(NAME, size, (width - w) / 2, pad + h + gap + cap, colour, tips=TIPS[colour])[0],
               round(width), round(pad + h + gap + cap + pad))


def card(w, h, mark_h):
    """A dark card with the logo and the name in the middle: link previews and the repository's social picture."""
    size, gap = 0.60 * mark_h, 0.16 * mark_h
    _, tw, cap = word(NAME, size, 0, 0, PAPER)
    x0, y0 = (w - (mark_h + gap + tw)) / 2, (h - mark_h) / 2
    return doc(f'<rect width="{w}" height="{h}" fill="url(#night)"/>' + placed(mark(), x0, y0, mark_h)
               + word(NAME, size, x0 + mark_h + gap, h / 2 + cap / 2, PAPER, tips=TIPS[PAPER])[0], w, h)


# ---------------------------------------------------------------- files
def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def render(svg, out, w=None, h=None, fmt=None):
    out.parent.mkdir(parents=True, exist_ok=True)
    cmd = ["rsvg-convert"] + (["-w", str(w)] if w else []) + (["-h", str(h)] if h else []) + (["-f", fmt] if fmt else [])
    subprocess.run(cmd + [str(svg), "-o", str(out)], check=True)
    return out


def opaque(path, colour=NIGHT):
    """iOS and some stores refuse transparency: lay the picture on a solid colour."""
    im = Image.open(path).convert("RGBA")
    back = Image.new("RGBA", im.size, colour)
    back.alpha_composite(im)
    back.convert("RGB").save(path)


def main(big=False):
    svg, png, web, app, prn = HERE / "svg", HERE / "png", HERE / "web", HERE / "app", HERE / "print"
    s = {
        "mark": write(svg / "mirx-mark.svg", doc(mark())),
        "small": write(svg / "mirx-mark-small.svg", doc(mark(small=True))),
        "flat": write(svg / "mirx-mark-flat.svg", doc(flat(), gradients=False)),
        "black": write(svg / "mirx-mark-black.svg", doc(one_colour("#000000"), gradients=False)),
        "white": write(svg / "mirx-mark-white.svg", doc(one_colour("#ffffff"), gradients=False)),
        "icon-dark": write(svg / "mirx-icon-dark.svg", doc(tile(dark=True))),
        "icon-light": write(svg / "mirx-icon-light.svg", doc(tile(dark=False))),
        "horizontal": write(svg / "mirx-logo-horizontal.svg", horizontal(INK)),
        "horizontal-on-dark": write(svg / "mirx-logo-horizontal-on-dark.svg", horizontal(PAPER)),
        "stacked": write(svg / "mirx-logo-stacked.svg", stacked(INK)),
        "stacked-on-dark": write(svg / "mirx-logo-stacked-on-dark.svg", stacked(PAPER)),
    }
    tmp = HERE / ".tmp"
    bleed = write(tmp / "bleed.svg", doc(tile(dark=True, bleed=True, size=0.76)))
    mask = write(tmp / "mask.svg", doc(tile(dark=True, bleed=True, size=0.60)))
    card_og = write(tmp / "og.svg", card(1200, 630, 300))
    card_gh = write(tmp / "gh.svg", card(1280, 640, 310))

    # pictures with a clear background
    for n in (16, 24, 32, 48, 64, 96, 128, 256, 512, 1024):
        render(s["small"] if n < 32 else s["mark"], png / f"mirx-mark-{n}.png", w=n, h=n)
    for name in ("flat", "black", "white"):
        render(s[name], png / f"mirx-mark-{name}-1024.png", w=1024, h=1024)
    for name in ("icon-dark", "icon-light"):
        for n in (512, 1024):
            render(s[name], png / f"mirx-{name}-{n}.png", w=n, h=n)
    for name in ("horizontal", "horizontal-on-dark"):
        render(s[name], png / f"mirx-logo-{name}-1600.png", w=1600)
    for name in ("stacked", "stacked-on-dark"):
        render(s[name], png / f"mirx-logo-{name}-1200.png", h=1200)

    # print: vectors as PDF; large pictures only when asked
    for name in ("mark", "flat", "black", "horizontal", "stacked"):
        render(s[name], prn / (f"mirx-mark{'' if name == 'mark' else '-' + name}.pdf" if name in ("mark", "flat", "black")
                               else f"mirx-logo-{name}.pdf"), fmt="pdf")
    if big:
        render(s["mark"], prn / "mirx-mark-2048.png", w=2048, h=2048)
        render(s["mark"], prn / "mirx-mark-4096.png", w=4096, h=4096)
        render(s["horizontal"], prn / "mirx-logo-horizontal-4096.png", w=4096)
        render(s["stacked"], prn / "mirx-logo-stacked-4096.png", h=4096)

    # the web site
    write(web / "favicon.svg", doc(mark(small=True)))
    ico = [Image.open(render(s["small"] if n < 32 else s["mark"], tmp / f"f{n}.png", w=n, h=n)).convert("RGBA") for n in (48, 32, 16)]
    ico[0].save(web / "favicon.ico", format="ICO", sizes=[(48, 48), (32, 32), (16, 16)], append_images=ico[1:])
    render(s["mark"], web / "favicon-96x96.png", w=96, h=96)
    opaque(render(bleed, web / "apple-touch-icon.png", w=180, h=180))
    render(s["icon-dark"], web / "icon-192.png", w=192, h=192)
    render(s["icon-dark"], web / "icon-512.png", w=512, h=512)
    opaque(render(mask, web / "icon-maskable-512.png", w=512, h=512))
    opaque(render(card_og, web / "og-image.png", w=1200, h=630))
    opaque(render(card_gh, web / "social-preview-1280x640.png", w=1280, h=640))
    opaque(render(mask, web / "avatar-800.png", w=800, h=800))
    write(web / "site.webmanifest", json.dumps({
        "name": "Mirx", "short_name": "Mirx", "display": "standalone", "theme_color": NIGHT, "background_color": NIGHT,
        "icons": [{"src": "/icon-192.png", "sizes": "192x192", "type": "image/png"},
                  {"src": "/icon-512.png", "sizes": "512x512", "type": "image/png"},
                  {"src": "/icon-maskable-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"}]}, indent=2) + "\n")
    write(web / "head.html", '''<!-- Mirx: put the files of this folder at the root of the site and these lines in <head>. -->
<link rel="icon" href="/favicon.ico" sizes="48x48">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="icon" href="/favicon-96x96.png" type="image/png" sizes="96x96">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<link rel="manifest" href="/site.webmanifest">
<meta name="theme-color" content="#0d1017">
<meta property="og:image" content="/og-image.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
''')

    # applications
    sizes = (256, 128, 64, 48, 40, 32, 24, 20, 16)
    frames = [Image.open(render(s["small"] if n < 32 else s["mark"], tmp / f"a{n}.png", w=n, h=n)).convert("RGBA") for n in sizes]
    app.mkdir(parents=True, exist_ok=True)
    frames[0].save(app / "mirx.ico", format="ICO", sizes=[(n, n) for n in sizes], append_images=frames[1:])
    opaque(render(bleed, app / "app-icon-1024.png", w=1024, h=1024))
    try:
        big_mark = Image.open(render(s["mark"], tmp / "a1024.png", w=1024, h=1024)).convert("RGBA")
        big_mark.save(app / "mirx.icns", format="ICNS",
                      append_images=[Image.open(render(s["small"] if n < 32 else s["mark"], tmp / f"i{n}.png", w=n, h=n)).convert("RGBA")
                                     for n in (512, 256, 128, 64, 32, 16)])
    except Exception as err:                                    # noqa: BLE001 - the kit is still whole without it
        print("no .icns written:", err)
    for f in tmp.iterdir():
        f.unlink()
    tmp.rmdir()
    print("kit written:", sum(1 for f in HERE.rglob("*") if f.is_file()), "files")


if __name__ == "__main__":
    main(big="--big" in sys.argv)
