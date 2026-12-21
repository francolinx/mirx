"""Visual death report: one 1920x1080 page per death, built from what is in Git (frame sheets, timelines, cards)."""
import json, math, re, sys
from PIL import Image, ImageDraw, ImageFont, ImageFilter

D = json.load(open('/tmp/dv/data.json'))
CARDS, TIMES, TL = D['cards']['cards'], D['times'], D['timelines']
SRC = '/tmp/dv/src/'
FB = '/usr/share/fonts/opentype/inter/Inter-Bold.otf'; FS = '/usr/share/fonts/opentype/inter/Inter-SemiBold.otf'; FR = '/usr/share/fonts/opentype/inter/Inter-Regular.otf'
def F(path, size): return ImageFont.truetype(path, size)
BG, PANEL, INK, MUTED = (13, 17, 27), (22, 28, 42), (240, 244, 250), (150, 160, 178)
RED, GREEN, AMBER, CYAN, BLUE = (255, 92, 80), (62, 220, 132), (255, 194, 71), (90, 209, 255), (96, 148, 255)
TLMAP = {1: 'death_01.txt', 2: 'death_02.txt', 3: 'death_03.txt', 4: 'death_04.txt', 5: 'death_05.txt', 6: 'death_06.txt', 7: 'death_08.txt', 8: 'death_09.txt'}
GAME = {'9146476397': 'Game 1', '9147008536': 'Game 2', '9147121412': 'Game 3', '9156174496': 'Game 4', '9156417103': 'Game 5'}
# per death: killer, the moment (s before death), chips, the three moves, the to-be marker
SPEC = {
 1: dict(killer='Sniper', moment=-15, chips=[('HP', '149 / 260', AMBER), ('MANA', '237', BLUE), ('WAVEFORM', 'ready 51 s', GREEN)], lost='15 s at 150 hp in his range. First shift to strength 0.4 s before the end.',
         moves=["Sniper's first shot: Waveform out", 'or start the strength shift right then', '150 hp in his range is not a place to stand'], tobe='Waveform out', dmg='Sniper 541 of 588'),
 2: dict(killer='Sniper, after Wraith King', moment=-11, chips=[('HP', '212 / 540', AMBER), ('MANA', '64', RED), ('WAVEFORM', 'used at -8.6 s', MUTED)], lost='Strength shift started with Wraith King already on you; mana went to zero.',
         moves=['Strength up BEFORE you walk into his range', 'Leave while there is mana for Waveform', '358 damage is small: do not fight at 64 mana'], tobe='shift first, then walk in', dmg='Wraith King 277 of 358'),
 3: dict(killer='Sniper (three enemies near)', moment=-11, chips=[('HP', '360 / 360', GREEN), ('MANA', '369', BLUE), ('WAVEFORM', 'ready 24 s', GREEN)], lost='Full hp, three of them near, and the first button was a strength shift after they started.',
         moves=['Three near: Waveform out first', 'Strength before the burst, not during it', '360 max hp cannot take three heroes'], tobe='Waveform out', dmg='data lists Rubick 174 (incomplete)'),
 4: dict(killer='Bex', moment=-37, chips=[('HP', '288 / 520', AMBER), ('MANA', '35', RED), ('WAVEFORM', 'no mana for it', RED)], lost='Waveform spent 37 s earlier, mana under 40 for the rest: you stayed and traded with no exit.',
         moves=['Mana under 40: walk back before the trade', 'No second Waveform means no trade', 'Your four strength shifts were right, but there was no way out'], tobe='walk back', dmg='Bex 366 + Cosmic Horror 123'),
 5: dict(killer='Bex', moment=-25, chips=[('HP', '132 / 240', RED), ('MANA', '154', BLUE), ('WAVEFORM', 'ready, never used', GREEN)], lost='25 s between 72 and 143 hp, all agility, Waveform never pressed in the last minute.',
         moves=['Half of 240 hp is one combo: back off', 'Strength up before you walk up', 'Bex commits: Waveform away'], tobe='Waveform away', dmg='Bex 402 + Cosmic Horror 120'),
 6: dict(killer='Bex (first blood)', moment=-11, chips=[('HP', '109 / 200', RED), ('MANA', '124', BLUE), ('WAVEFORM', 'came at -2.7 s', AMBER)], lost='Half of a 200 hp bar and still in the lane. Waveform came 2.7 s before the end.',
         moves=['Cosmic Horror comes out: Waveform NOW', '200 max hp: no trades with Bex', '2.7 s before the end is too late'], tobe='Waveform when the Horror appears', dmg='Bex 232 + Cosmic Horror 141'),
 7: dict(killer='Bex', moment=-5, chips=[('HP', '215 / 300', AMBER), ('MANA', '202', BLUE), ('WAVEFORM', 'ready 36 s', GREEN)], lost='One burst from 215 hp to zero. No Waveform in the last 36 s.',
         moves=['Bex starts: Waveform at once', 'Keep some strength at minute 8', '300 max hp is one burst'], tobe='Waveform at once', dmg='Bex 228 + Cosmic Horror 35'),
 8: dict(killer='Sniper', moment=-5, chips=[('HP', '240 / 240', GREEN), ('MANA', '507', BLUE), ('WAVEFORM', 'ready, no cast at all', GREEN)], lost='Full hp, 536 mana, and not one button pressed in the last minute.',
         moves=['Any button', 'One Waveform, or a few seconds of strength', '245 damage against 240 hp: all agility is glass'], tobe='any button', dmg='Sniper 196 + creeps 49 = 245'),
 9: dict(killer='in the fight (the death you picked)', moment=-11, chips=[('HP', '491 / 560', GREEN), ('MANA', '264', BLUE), ('WAVEFORM', 'not used', AMBER)], lost='Strength shift came during the fight (max hp 560 to 1300). 286 mana unspent at death.',
         moves=['Strength before the fight', 'Waveform to leave it', '286 mana unspent is an unused escape'], tobe='shift first, Waveform out', dmg='read from the replay picture'),
}

def parse_tl(txt):
    rows = []
    for line in txt.splitlines():
        m = re.match(r'\s*([+-]\d+)s hp (\d+)/(\d+) mana (\d+) str ([\d.]+)', line)
        if m: rows.append((int(m.group(1)), int(m.group(2)), int(m.group(3)), int(m.group(4)), float(m.group(5))))
    casts = []
    m = re.search(r'casts: \[(.*)\]', txt)
    if m:
        casts = [(float(a), b) for a, b in re.findall(r"\((-?[\d.]+), '([a-z_]+)'\)", m.group(1))]
    return rows, casts

def chip(dr, x, y, label, value, col):
    f1, f2 = F(FS, 18), F(FB, 26)
    w = int(max(dr.textlength(label, font=f1), dr.textlength(value, font=f2))) + 28
    dr.rounded_rectangle([x, y, x + w, y + 64], 10, fill=PANEL, outline=col, width=2)
    dr.text((x + 14, y + 6), label, font=f1, fill=MUTED); dr.text((x + 14, y + 28), value, font=f2, fill=col)
    return w

def arrow(dr, p0, p1, col, width=5, head=16, dash=None):
    (x0, y0), (x1, y1) = p0, p1
    L = math.hypot(x1 - x0, y1 - y0) or 1
    ux, uy = (x1 - x0) / L, (y1 - y0) / L
    if dash:
        t = 0
        while t < L - head:
            e = min(t + dash, L - head)
            dr.line([(x0 + ux * t, y0 + uy * t), (x0 + ux * e, y0 + uy * e)], fill=col, width=width); t += dash * 1.8
    else:
        dr.line([(x0, y0), (x1 - ux * head, y1 - uy * head)], fill=col, width=width)
    px, py = -uy, ux
    dr.polygon([(x1, y1), (x1 - ux * head * 1.6 + px * head * 0.7, y1 - uy * head * 1.6 + py * head * 0.7), (x1 - ux * head * 1.6 - px * head * 0.7, y1 - uy * head * 1.6 - py * head * 0.7)], fill=col)

def tag(dr, xy, text, col, font=None, pad=8, fg=(10, 12, 18)):
    font = font or F(FB, 22)
    w = int(dr.textlength(text, font=font)); h = font.size + 6
    x, y = xy
    dr.rounded_rectangle([x, y, x + w + pad * 2, y + h + pad], 8, fill=col)
    dr.text((x + pad, y + pad // 2), text, font=font, fill=fg)
    return w + pad * 2, h + pad

def frames_of(sheet):
    im = Image.open(SRC + sheet).convert('RGB')
    out = []
    for r in range(3):
        y = 26 + 430 * r
        out.append(dict(frame=im.crop((0, y, 640, y + 360)), clock=im.crop((650, y, 1150, y + 170)), hpmana=im.crop((1290, y + 270, 1790, y + 384)), topbar=im.crop((1160, y, 1676, y + 150))))
    return out

YOU = {}          # manual corrections, frame coordinates (640x360)

def find_you(frame, n):
    if n in YOU:
        return YOU[n]
    import colorsys
    px = frame.load(); pts = []
    for y in range(70, 290, 2):
        for x in range(190, 450, 2):
            r, g, b = px[x, y]
            h, sat, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
            if 0.47 <= h <= 0.58 and sat >= 0.45 and v >= 0.62:
                pts.append((x, y))
    if len(pts) < 12:
        return (320, 165)
    best, bn = None, 0
    for (x, y) in pts[::3]:
        near = [(a, b) for a, b in pts if abs(a - x) <= 22 and abs(b - y) <= 26]
        if len(near) > bn:
            bn, best = len(near), (sum(a for a, _ in near) / len(near), sum(b for _, b in near) / len(near))
    return best


def big(frame, w, h):
    return frame.resize((w, h), Image.LANCZOS).filter(ImageFilter.UnsharpMask(radius=2, percent=90, threshold=2))

def chart(dr, box, rows, casts, spec, tobe=False):
    x0, y0, x1, y1 = box
    dr.rounded_rectangle(box, 12, fill=PANEL)
    title, col = (('WHAT KEEPS YOU ALIVE', GREEN) if tobe else ('AS IT WENT', RED))
    dr.text((x0 + 16, y0 + 10), title, font=F(FB, 24), fill=col)
    dr.text((x1 - 16 - dr.textlength('sketch, not a simulation' if tobe else 'hp, max hp and casts, last 60 s', font=F(FR, 16)), y0 + 16), 'sketch, not a simulation' if tobe else 'hp, max hp and casts, last 60 s', font=F(FR, 16), fill=MUTED)
    px0, px1, py0, py1 = x0 + 56, x1 - 26, y0 + 70, y1 - 56
    if not tobe:
        dr.text((x0 + 16, y0 + 40), 'W Waveform    S shift to strength    A shift to agility', font=F(FR, 15), fill=MUTED)
    ymax = max(max(r[2] for r in rows), 1) * 1.08
    X = lambda t: px0 + (t + 60) / 63 * (px1 - px0)
    Y = lambda v: py1 - v / ymax * (py1 - py0)
    for v in (0, ymax / 2 / 1.08 * 1.0, ymax / 1.08):
        dr.line([(px0, Y(v)), (px1, Y(v))], fill=(40, 48, 66), width=1)
        dr.text((x0 + 8, Y(v) - 9), str(int(round(v))), font=F(FR, 15), fill=MUTED)
    for t in (-60, -45, -30, -15, 0):
        dr.text((X(t) - 14, py1 + 30), f'{t}s' if t else 'death', font=F(FR, 15), fill=MUTED)
    mt = spec['moment']
    dr.rectangle([X(mt) - 3, py0 - 4, X(mt) + 3, py1 + 4], fill=AMBER)
    tag(dr, (min(X(mt) + 8, px1 - 190), py0 - 6), 'LOST HERE' if not tobe else 'ACT HERE', AMBER, F(FB, 17), 6)
    hpmax = [(X(r[0]), Y(r[2])) for r in rows]
    hp = [(X(r[0]), Y(r[1])) for r in rows]
    dr.line(hpmax, fill=(120, 130, 150), width=2)
    dr.text((hpmax[0][0] + 4, hpmax[0][1] - 20), 'max hp', font=F(FR, 14), fill=(120, 130, 150))
    if not tobe:
        dr.polygon(hp + [(hp[-1][0], py1), (hp[0][0], py1)], fill=(92, 40, 44))
        dr.line(hp, fill=RED, width=5)
        dr.ellipse([X(0) - 13, py1 - 13, X(0) + 13, py1 + 13], fill=RED); dr.text((X(0) - 5, py1 - 12), 'x', font=F(FB, 20), fill=(20, 10, 10))
    else:
        before = [(X(r[0]), Y(r[1])) for r in rows if r[0] <= mt]
        after_hp = next((r[1] for r in rows if r[0] >= mt), rows[-1][1])
        if len(before) >= 2: dr.line(before, fill=(150, 110, 112), width=4)
        dr.line([(X(mt), Y(after_hp)), (X(3), Y(after_hp))], fill=GREEN, width=6)
        arrow(dr, (X(mt) + 30, Y(after_hp)), (X(3), Y(after_hp)), GREEN, 6, 14)
        tag(dr, (min(X(mt) + 12, px1 - 330), min(Y(after_hp) + 12, py1 - 44)), f'{spec["tobe"]}: alive at {after_hp} hp', GREEN, F(FB, 18), 6)
    sym = {'waveform': ('W', BLUE), 'morph_str': ('S', (255, 150, 90)), 'morph_agi': ('A', (90, 220, 200)), 'adaptive_strike_agi': ('Q', (200, 200, 120))}
    if not tobe:
        last_x, row = -999, 0
        for t, name in casts:
            if t < -60: continue
            s, c = sym.get(name, ('?', MUTED))
            cx = X(t)
            row = (row + 1) % 2 if cx - last_x < 24 else 0
            last_x = cx
            cy = py1 + 16 - row * 24
            dr.ellipse([cx - 11, cy - 11, cx + 11, cy + 11], fill=c); dr.text((cx - 6, cy - 10), s, font=F(FB, 16), fill=(12, 14, 20))
        if not casts:
            dr.text((px0 + 40, py1 + 6), 'no cast in the whole minute', font=F(FB, 18), fill=AMBER)
    else:
        cx, cy = X(mt), py1 + 16
        if spec['tobe'].lower().startswith(('waveform', 'any')) or 'waveform' in spec['tobe'].lower():
            dr.ellipse([cx - 13, cy - 13, cx + 13, cy + 13], fill=GREEN); dr.text((cx - 8, cy - 11), 'W', font=F(FB, 18), fill=(8, 20, 12))
        else:
            dr.ellipse([cx - 13, cy - 13, cx + 13, cy + 13], fill=GREEN); dr.text((cx - 6, cy - 11), 'S' if 'shift' in spec['tobe'] else '<', font=F(FB, 18), fill=(8, 20, 12))

def page(n):
    spec, card, tm = SPEC[n], CARDS[n - 1], TIMES[n - 1]
    fr = frames_of('clip_frames_7103r_1.jpg' if n == 9 else tm['sheet'].rsplit('/', 1)[-1])
    im = Image.new('RGB', (1920, 1080), BG); dr = ImageDraw.Draw(im)
    # header
    dr.text((28, 14), f'DEATH {n}', font=F(FB, 58), fill=INK)
    head = f"{GAME[tm['match']]}  ·  clock {tm['client_clock']}  ·  " + ('the death you picked' if n == 9 else f"killed by {spec['killer']}")
    dr.text((330, 22), head, font=F(FS, 28), fill=INK)
    dr.text((330, 58), f"match {tm['match']}  ·  damage: {spec['dmg']}", font=F(FR, 20), fill=MUTED)
    x = 1900
    for label, value, col in reversed(spec['chips']):
        f1, f2 = F(FS, 18), F(FB, 26)
        w = int(max(dr.textlength(label, font=f1), dr.textlength(value, font=f2))) + 28
        x -= w + 10; chip(dr, x, 16, label, value, col)
    # the big picture: 10 s before
    BX, BY, BW, BH = 28, 104, 1152, 648
    im.paste(big(fr[0]['frame'], BW, BH), (BX, BY)); k = BW / 640
    dr.rectangle([BX, BY, BX + BW, BY + BH], outline=AMBER, width=4)
    tag(dr, (BX + 14, BY + 14), 'AS IT WAS  ·  10 s before', AMBER, F(FB, 26))
    ux, uy = find_you(fr[0]['frame'], n)
    cx, cy = BX + ux * k, BY + uy * k
    for r, wdt in ((70, 6), (76, 2)):
        dr.ellipse([cx - r, cy - r * 0.8, cx + r, cy + r * 0.8], outline=CYAN, width=wdt)
    tag(dr, (cx + 80, cy - 62), 'YOU', CYAN, F(FB, 28))
    # HUD call-outs (same place in every frame): abilities x268..364 y312..335, hp x232..368 y338..347, mana y348..357
    ax0, ay0, ax1, ay1 = BX + 266 * k, BY + 311 * k, BX + 366 * k, BY + 336 * k
    dr.rounded_rectangle([ax0, ay0, ax1, ay1], 6, outline=GREEN if spec['chips'][2][2] == GREEN else AMBER, width=4)
    wcol = spec['chips'][2][2]
    wl = 'WAVEFORM ' + spec['chips'][2][1].upper()
    tw = dr.textlength(wl, font=F(FB, 24)) + 16
    tx, ty = ax0 + 190, ay0 - 96
    tag(dr, (tx, ty), wl, wcol if wcol != MUTED else (190, 196, 208), F(FB, 24))
    arrow(dr, (tx + 20, ty + 40), ((ax0 + ax1) / 2 + 30, ay0 - 4), wcol if wcol != MUTED else (190, 196, 208), 4, 12)
    hx0, hy0, hx1, hy1 = BX + 230 * k, BY + 337 * k, BX + 370 * k, BY + 358 * k
    dr.rounded_rectangle([hx0, hy0, hx1, hy1], 5, outline=spec['chips'][0][2], width=4)
    # crisp inset of the hp and mana numbers
    ins = fr[0]['hpmana'].resize((400, 91), Image.LANCZOS)
    ix, iy = BX + 16, BY + BH - 91 - 16
    im.paste(ins, (ix, iy)); dr.rectangle([ix, iy, ix + 400, iy + 91], outline=spec['chips'][0][2], width=4)
    arrow(dr, (ix + 400, iy + 60), (hx0 - 4, (hy0 + hy1) / 2), spec['chips'][0][2], 4, 12)
    tag(dr, (ix, iy - 44), 'hp and mana at that moment', spec['chips'][0][2], F(FB, 20))
    # the two charts or the number tiles
    CX0, CX1 = 1200, 1892
    if n in TLMAP:
        rows, casts = parse_tl(TL[TLMAP[n]])
        chart(dr, (CX0, 104, CX1, 420), rows, casts, spec, False)
        chart(dr, (CX0, 436, CX1, 752), rows, casts, spec, True)
    else:
        for i, (ttl, col, big1, small) in enumerate([('AS IT WENT', RED, '560  ->  1300 max hp', 'the strength shift ran DURING the fight; you died with 286 mana unspent'),
                                                      ('WHAT KEEPS YOU ALIVE', GREEN, 'shift first  ·  Waveform out', 'strength before the fight starts, and the 286 mana buys the way out')]):
            y = 104 + i * 332
            dr.rounded_rectangle([CX0, y, CX1, y + 316], 12, fill=PANEL)
            dr.text((CX0 + 16, y + 10), ttl, font=F(FB, 24), fill=col)
            dr.text((CX0 + 24, y + 110), big1, font=F(FB, 46), fill=col)
            line, yy = '', y + 190
            for w in small.split():
                if dr.textlength(line + ' ' + w, font=F(FR, 20)) > 640:
                    dr.text((CX0 + 24, yy), line, font=F(FR, 20), fill=INK); yy += 28; line = w
                else:
                    line = (line + ' ' + w).strip()
            dr.text((CX0 + 24, yy), line, font=F(FR, 20), fill=INK)
            dr.text((CX0 + 24, y + 270), 'no per-second data for this death: numbers read from the replay picture', font=F(FR, 15), fill=MUTED)
    # bottom: the end, 5 s after, and the three moves
    y0 = 772
    fx = 28
    im.paste(big(fr[1]['frame'], 478, 269), (fx, y0))
    dr.rectangle([fx, y0, fx + 478, y0 + 269], outline=RED, width=4)
    tag(dr, (fx + 10, y0 + 10), 'THE END', RED, F(FB, 22))
    ck = fr[1]['clock'].crop((150, 40, 350, 150)).resize((120, 66), Image.LANCZOS)
    im.paste(ck, (fx + 478 - 130, y0 + 10)); dr.rectangle([fx + 478 - 130, y0 + 10, fx + 478 - 10, y0 + 76], outline=(190, 196, 208), width=2)
    hm2 = fr[1]['hpmana'].resize((200, 46), Image.LANCZOS)
    im.paste(hm2, (fx + 10, y0 + 269 - 56)); dr.rectangle([fx + 10, y0 + 269 - 56, fx + 210, y0 + 269 - 10], outline=RED, width=2)
    fx = 528
    k2 = 478 / 640
    tb = big(fr[0]['frame'], 478, 269)
    im.paste(tb, (fx, y0))
    dr.rectangle([fx, y0, fx + 478, y0 + 269], outline=GREEN, width=4)
    tag(dr, (fx + 10, y0 + 10), 'SAME MOMENT, PLAYED RIGHT', GREEN, F(FB, 20))
    pts = [((fx + 300 * k2, y0 + 300 * k2), '1'), ((fx + 345 * k2, y0 + 300 * k2), '2'), ((fx + ux * k2, y0 + uy * k2), '3')]
    dr.rounded_rectangle([fx + 266 * k2, y0 + 310 * k2, fx + 366 * k2, y0 + 337 * k2], 4, outline=GREEN, width=3)
    for (bx, by), num in pts[:2]:
        dr.ellipse([bx - 17, by - 17, bx + 17, by + 17], fill=GREEN); dr.text((bx - 7, by - 15), num, font=F(FB, 24), fill=(8, 24, 14))
    (bx, by), num = pts[2]
    dr.ellipse([bx - 44, by - 32, bx + 44, by + 32], outline=GREEN, width=4)
    dr.ellipse([bx + 40, by - 50, bx + 74, by - 16], fill=GREEN); dr.text((bx + 50, by - 48), num, font=F(FB, 24), fill=(8, 24, 14))
    dr.text((1036, y0 + 2), 'WHY', font=F(FB, 24), fill=AMBER)
    words, line, yy = spec['lost'].split(), '', y0 + 36
    for w in words:
        if dr.textlength(line + ' ' + w, font=F(FR, 19)) > 148:
            dr.text((1036, yy), line, font=F(FR, 19), fill=INK); yy += 24; line = w
        else:
            line = (line + ' ' + w).strip()
    dr.text((1036, yy), line, font=F(FR, 19), fill=INK)
    dr.text((CX0, y0 + 2), 'DO THIS', font=F(FB, 24), fill=GREEN)
    for i, mv in enumerate(spec['moves']):
        yy = y0 + 36 + i * 80
        dr.rounded_rectangle([CX0, yy, CX1, yy + 70], 12, fill=(18, 44, 32), outline=GREEN, width=3)
        dr.ellipse([CX0 + 12, yy + 11, CX0 + 60, yy + 59], fill=GREEN); dr.text((CX0 + 28, yy + 14), str(i + 1), font=F(FB, 32), fill=(8, 24, 14))
        f = F(FB, 25 if dr.textlength(mv, font=F(FB, 25)) < 600 else 21)
        dr.text((CX0 + 76, yy + (20 if f.size == 25 else 22)), mv, font=f, fill=INK)
    dr.text((28, 1052), 'Mirx death review, visual version. Screenshots are frames of your own replay; overlays drawn from the replay data (hp, mana, casts).', font=F(FR, 15), fill=MUTED)
    return im

VIS = '/tmp/dv/vis/'
ACT = {1: 'WAVEFORM OUT', 2: 'TOO LATE: no mana left', 3: 'WAVEFORM OUT FIRST', 4: 'WALK BACK: no mana', 5: 'WAVEFORM AWAY', 6: 'WAVEFORM NOW', 7: 'WAVEFORM AT ONCE', 8: 'ANY BUTTON', 9: 'WAVEFORM OUT'}


def page2(n):
    """The same page from the 1600 px frames the Spark cut from the clips (8 s, 4 s, 1.5 s before, the death)."""
    spec, tm = SPEC[n], TIMES[n - 1]
    fr = [Image.open(f'{VIS}d{n}_{c}.jpg').convert('RGB') for c in 'abcd']
    im = Image.new('RGB', (1920, 1080), BG); dr = ImageDraw.Draw(im)
    dr.text((28, 14), f'DEATH {n}', font=F(FB, 58), fill=INK)
    head = f"{GAME[tm['match']]}  ·  clock {tm['client_clock']}  ·  " + ('the death you picked' if n == 9 else f"killed by {spec['killer']}")
    dr.text((330, 16), head, font=F(FS, 28), fill=INK)
    dr.text((330, 54), spec['lost'], font=F(FS, 21), fill=AMBER)
    wl, wv, wc = spec['chips'][2]
    f1, f2 = F(FS, 18), F(FB, 26)
    w = int(max(dr.textlength(wl, font=f1), dr.textlength(wv, font=f2))) + 28
    chip(dr, 1900 - w - 10, 16, wl, wv, wc)
    BX, BY, BW, BH = 28, 104, 1152, 648
    k = BW / 1600
    im.paste(fr[0].resize((BW, BH), Image.LANCZOS), (BX, BY))
    dr.rectangle([BX, BY, BX + BW, BY + BH], outline=AMBER, width=4)
    tag(dr, (BX + 14, BY + 60), 'AS IT WAS  ·  8 s before', AMBER, F(FB, 26))
    ux, uy = find_you(fr[0].resize((640, 360), Image.BILINEAR), n)
    cx, cy = BX + ux * 2.5 * k, BY + uy * 2.5 * k
    for r, wdt in ((74, 6), (80, 2)):
        dr.ellipse([cx - r, cy - r * 0.8, cx + r, cy + r * 0.8], outline=CYAN, width=wdt)
    tag(dr, (cx + 84, cy - 66), 'YOU', CYAN, F(FB, 28))
    acol = GREEN if wc == GREEN or n in (6, 9) else RED
    ax0, ay0, ax1, ay1 = BX + 665 * k, BY + 777 * k, BX + 915 * k, BY + 840 * k
    dr.rounded_rectangle([ax0, ay0, ax1, ay1], 6, outline=acol, width=4)
    tx, ty = ax0 + 150, ay0 - 110
    tw, th = tag(dr, (tx + 46, ty), ACT[n], acol, F(FB, 26))
    dr.ellipse([tx, ty - 3, tx + 42, ty + 39], fill=acol); dr.text((tx + 13, ty), '1', font=F(FB, 30), fill=(8, 24, 14))
    arrow(dr, (tx + 60, ty + th + 2), ((ax0 + ax1) / 2, ay0 - 4), acol, 5, 14)
    dr.text((tx + 46, ty + th + 6 - 78), 'WAVEFORM ' + wv.upper(), font=F(FB, 19), fill=INK)
    hx0, hy0, hx1, hy1 = BX + 575 * k, BY + 842 * k, BX + 925 * k, BY + 895 * k
    dr.rounded_rectangle([hx0, hy0, hx1, hy1], 5, outline=AMBER, width=4)
    ins = fr[0].crop((575, 842, 925, 895)).resize((410, 62), Image.LANCZOS)
    ix, iy = BX + 16, BY + BH - 62 - 80
    im.paste(ins, (ix, iy)); dr.rectangle([ix, iy, ix + 410, iy + 62], outline=AMBER, width=4)
    arrow(dr, (ix + 410, iy + 50), (hx0 - 4, (hy0 + hy1) / 2), AMBER, 4, 12)
    tag(dr, (ix, iy - 44), 'your hp and mana, 8 s before', AMBER, F(FB, 20))
    CX0, CX1 = 1200, 1892
    if n in TLMAP:
        rows, casts = parse_tl(TL[TLMAP[n]])
        chart(dr, (CX0, 104, CX1, 420), rows, casts, spec, False)
        chart(dr, (CX0, 436, CX1, 752), rows, casts, spec, True)
    else:
        for i, (ttl, col, big1, small) in enumerate([('AS IT WENT', RED, '560  ->  1300 max hp', 'the strength shift ran DURING the fight; you died with 286 mana unspent'),
                                                      ('WHAT KEEPS YOU ALIVE', GREEN, 'shift first  ·  Waveform out', 'strength before the fight starts, and the 286 mana buys the way out')]):
            y = 104 + i * 332
            dr.rounded_rectangle([CX0, y, CX1, y + 316], 12, fill=PANEL)
            dr.text((CX0 + 16, y + 10), ttl, font=F(FB, 24), fill=col)
            dr.text((CX0 + 24, y + 110), big1, font=F(FB, 46), fill=col)
            dr.text((CX0 + 24, y + 190), small, font=F(FR, 19), fill=INK)
            dr.text((CX0 + 24, y + 270), 'no per-second data for this death: numbers read from the replay picture', font=F(FR, 15), fill=MUTED)
    y0 = 772
    for i, (lab, col) in enumerate([('4 s before', AMBER), ('1.5 s before', AMBER), ('THE END', RED)]):
        fx = 28 + i * 390
        im.paste(fr[1 + i].resize((372, 209), Image.LANCZOS), (fx, y0))
        dr.rectangle([fx, y0, fx + 372, y0 + 209], outline=col, width=4)
        tag(dr, (fx + 8, y0 + 8), lab, col, F(FB, 20))
        hp = fr[1 + i].crop((575, 842, 925, 895)).resize((231, 35), Image.LANCZOS)
        im.paste(hp, (fx, y0 + 216)); dr.rectangle([fx, y0 + 216, fx + 231, y0 + 251], outline=col, width=2)
        if i < 2:
            arrow(dr, (fx + 374, y0 + 104), (fx + 388, y0 + 104), INK, 4, 8)
    dr.text((CX0, y0 + 2), 'DO THIS', font=F(FB, 24), fill=GREEN)
    for i, mv in enumerate(spec['moves']):
        yy = y0 + 36 + i * 80
        dr.rounded_rectangle([CX0, yy, CX1, yy + 70], 12, fill=(18, 44, 32), outline=GREEN, width=3)
        dr.ellipse([CX0 + 12, yy + 11, CX0 + 60, yy + 59], fill=GREEN); dr.text((CX0 + 28, yy + 14), str(i + 1), font=F(FB, 32), fill=(8, 24, 14))
        f = F(FB, 25 if dr.textlength(mv, font=F(FB, 25)) < 600 else 21)
        dr.text((CX0 + 76, yy + (20 if f.size == 25 else 22)), mv, font=f, fill=INK)
    dr.text((28, 1052), 'Mirx death review, visual version. Frames cut from your own replay clips; rings, boxes and charts drawn from the replay data (hp, mana, casts).', font=F(FR, 15), fill=MUTED)
    return im


def cover():
    im = Image.new('RGB', (1920, 1080), BG); dr = ImageDraw.Draw(im)
    dr.text((60, 50), 'NINE DEATHS, ONE HABIT', font=F(FB, 84), fill=INK)
    dr.text((64, 150), 'Morphling, five of your games. Each page: how it was 8 s before, the last 4 seconds in three frames, the last minute as a chart, and the same minute played right.', font=F(FR, 26), fill=MUTED)
    tiles = [('5 of 8', 'max hp 300 or less,\n10 s before the death', RED), ('4 of 8', 'whole last minute\nunder 400 damage', AMBER), ('6 of 8', 'no Waveform in the\nlast 20 seconds', RED),
             ('6 of 8', 'strength shift still\nrunning at death', AMBER), ('4 + 4', 'Bex 4 kills,\nSniper 4 kills', CYAN)]
    for i, (bigt, small, col) in enumerate(tiles):
        x = 60 + i * 364
        dr.rounded_rectangle([x, 220, x + 340, 470], 16, fill=PANEL, outline=col, width=3)
        dr.text((x + 24, 236), bigt, font=F(FB, 80), fill=col)
        for j, line in enumerate(small.split('\n')):
            dr.text((x + 24, 350 + j * 36), line, font=F(FS, 27), fill=INK)
    dr.text((60, 482), 'counted over the 8 deaths that have per-second replay data', font=F(FR, 18), fill=MUTED)
    dr.rounded_rectangle([60, 520, 1860, 640], 18, fill=(18, 44, 32), outline=GREEN, width=4)
    dr.text((90, 540), 'THE ONE HABIT', font=F(FB, 26), fill=GREEN)
    dr.text((90, 578), 'Before you walk up to a lane with Bex or Sniper in it: shift some strength back, and keep Waveform for leaving.', font=F(FB, 31), fill=INK)
    for n in range(1, 10):
        t = Image.open(f'/tmp/dv/out/death_{n}.jpg').crop((28, 104, 1180, 752)).resize((190, 107), Image.LANCZOS)
        x = 60 + (n - 1) * 200
        im.paste(t, (x, 700)); dr.rectangle([x, 700, x + 190, 807], outline=AMBER, width=2)
        dr.text((x, 814), f'{n}  ·  {TIMES[n - 1]["client_clock"]}', font=F(FB, 22), fill=INK)
        dr.text((x, 842), SPEC[n]['killer'].split(',')[0].split(' (')[0][:16], font=F(FR, 18), fill=MUTED)
    dr.text((60, 900), 'How to read a page', font=F(FB, 28), fill=INK)
    for x, col, txt in [(60, AMBER, 'amber: how it was, and the instant it was lost'), (640, RED, 'red: the end'), (900, GREEN, 'green: what keeps you alive'), (1320, CYAN, 'blue ring: you')]:
        dr.rounded_rectangle([x, 946, x + 24, 970], 5, fill=col); dr.text((x + 36, 942), txt, font=F(FR, 22), fill=INK)
    dr.text((60, 1010), 'Screenshots are frames cut from your own replay clips. Numbers and casts are from the replay data; the green lines are sketches, not simulations.', font=F(FR, 18), fill=MUTED)
    dr.text((60, 1038), 'Made by Mirx from the review of 20 December 2026. Other players\' names appear in the game pictures: keep this file out of the public repository.', font=F(FR, 18), fill=MUTED)
    return im


if __name__ == '__main__':
    which = [] if sys.argv[1:] == ['v2'] else ([int(a) for a in sys.argv[1:]] or list(range(1, 10)))
    for n in which:
        p = page(n); p.save(f'/tmp/dv/out/death_{n}.jpg', quality=90); print('page', n)
    if sys.argv[1:] == ['v2']:
        for n in range(1, 10):
            page2(n).save(f'/tmp/dv/out/death_{n}.jpg', quality=90)
    if not sys.argv[1:] or sys.argv[1:] == ['v2']:
        pages = [cover()] + [Image.open(f'/tmp/dv/out/death_{n}.jpg') for n in range(1, 10)]
        pages[0].save('/tmp/dv/out/cover.jpg', quality=90)
        pages[0].save('/tmp/dv/out/Dota deaths - visual review.pdf', save_all=True, append_images=pages[1:], resolution=160, quality=88)
        print('pdf written')
