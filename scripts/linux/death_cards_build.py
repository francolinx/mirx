"""S-55..S-57: build death cards, patterns card and closing card from the per-death timelines."""
from __future__ import annotations
import re, subprocess
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
try:
    import imageio_ffmpeg
except ImportError:  # only the mp4 step needs it; the parsers/helpers stay importable
    imageio_ffmpeg = None
ROOT = Path(__file__).resolve().parents[2]
F = lambda s: ImageFont.load_default(size=s)
NAMES = {'skeleton_king': 'Wraith King', 'bex_cosmic_horror': 'Bex (Cosmic Horror)', 'bex': 'Bex',
         'nevermore': 'Shadow Fiend', 'queenofpain': 'Queen of Pain', 'skywrath_mage': 'Skywrath Mage',
         'winter_wyvern': 'Winter Wyvern', 'spirit_breaker': 'Spirit Breaker', 'windrunner': 'Windranger',
         'earthshaker': 'Earthshaker', 'sniper': 'Sniper', 'rubick': 'Rubick', 'visage': 'Visage', 'weaver': 'Weaver'}
def nm(x):
    x = x.strip().replace('npc_dota_hero_', '').replace('npc_dota_', '')
    if 'creep' in x or 'neutral' in x: return 'lane creeps'
    return NAMES.get(x, x.replace('_', ' ').title())
def wrap(d, text, x, y, font, width, fill):
    words = text.split(); line = ""; yy = y
    for w in words:
        t = (line + " " + w).strip()
        if d.textlength(t, font=font) <= width: line = t
        else: d.text((x, yy), line, font=font, fill=fill); yy += font.size + 8; line = w
    if line: d.text((x, yy), line, font=font, fill=fill); yy += font.size + 8
    return yy
def parse_timeline(p):
    t = p.read_text().splitlines()
    # the committed timelines carry a wrapper line first ("death 1 of 10 (file ...)"); the header
    # with game and stat-clock is on the line after it, so search the first few lines.
    m = next((mm for mm in (re.match(r'death (\d+) game (\d+) stat-clock (\d+) s', l) for l in t[:3]) if mm), None)
    if m is None:
        raise ValueError(f"no timeline header in {p}")
    game, z = m.group(2), int(m.group(3))
    rows = []
    for l in t[1:]:
        mm = re.match(r'\s*([+-]\d+)s hp (\d+)/(\d+) mana (\S+) str (\S+) agi (\S+)', l)
        if mm: rows.append((int(mm.group(1)), int(mm.group(2)), int(mm.group(3)), float(mm.group(4)), float(mm.group(5)), float(mm.group(6))))
    # S-57: drop outlier rows (hp rising by >50 without a respawn, or max hp jumping) — hero copies / mixed clock
    clean = []
    for r in rows:
        if clean and r[1] > clean[-1][1] + 50 and r[2] == clean[-1][2]: continue
        if clean and abs(r[2] - clean[-1][2]) > 60: continue
        clean.append(r)
    dmg = next((l for l in t if l.startswith('damage in 60 s by source:')), '')
    srcs = {}
    for part in dmg.split(':', 1)[-1].split(','):
        mm = re.match(r'\s*(\S+) (\d+)', part)
        if mm: srcs[nm(mm.group(1))] = srcs.get(nm(mm.group(1)), 0) + int(mm.group(2))
    casts = [(float(a), b) for a, b in re.findall(r"\((-?[\d.]+), '([a-z_]+)'\)", next((l for l in t if l.startswith('casts:')), ''))]
    return game, z, clean, srcs, casts
def shift_rate(rows):
    """Fastest strength gain per second between consecutive (already cleaned) stat rows."""
    rate = 0.0
    for a, b in zip(rows, rows[1:]):
        dt = b[0] - a[0]
        if dt > 0 and b[4] > a[4]: rate = max(rate, (b[4] - a[4]) / dt)
    return rate
def cards_from_json(data):
    """Cards list from the planner death_cards.json: either a bare list or {"cards": [...]}."""
    return data if isinstance(data, list) else (data.get('cards') or [])
def main(argv=()):
    import argparse
    ap = argparse.ArgumentParser(description='Build death cards, patterns card and closing card.')
    ap.add_argument('--planner', action='store_true',
                    help='render docs/fleet/planner/death_cards.json (S-59) instead of the timelines')
    args = ap.parse_args(list(argv))
    if args.planner:
        return render_planner_cards()
    tl = sorted((ROOT / 'runs/dota/review/timelines').glob('death_*.txt'))
    if not tl:
        print('no timelines in runs/dota/review/timelines; nothing to build')
        return 1
    cards = ROOT / 'runs/dota/review/cards'; cards.mkdir(parents=True, exist_ok=True)
    for old in cards.glob('card_*.png'): old.unlink()
    files = []; pat = {'lowstr': 0, 'wfcd': 0, 'lowmana': 0, 'multi': 0}; wf_match = 0; sample = []
    for idx, p in enumerate(tl, 1):
        game, z, rows, srcs, casts = parse_timeline(p)
        f10 = next((r for r in rows if r[0] == -10), rows[0] if rows else None)
        wf = [c for c in casts if c[1] == 'waveform']
        wf_last = min((abs(c[0]) for c in wf), default=None)
        # S-57: actual shift rate from the rows (fastest strength gain between consecutive clean rows)
        rate = shift_rate(rows)
        im = Image.new("RGB", (1280, 720), (18, 20, 28)); d = ImageDraw.Draw(im)
        d.rectangle((0, 0, 1280, 110), fill=(40, 60, 110))
        d.text((50, 25), f"Death {idx} of {len(tl)}   {z//60}:{z%60:02d}   game {game}", font=F(42), fill=(255, 255, 255))
        srcs_txt = ', '.join(f"{k} {v}" for k, v in srcs.items())
        wrap(d, f"You were killed by {next(iter(srcs), 'an unknown source')}." + (f" Also on you: {', '.join(list(srcs)[1:])}." if len(srcs) > 1 else ""), 50, 125, F(32), 1180, (255, 210, 150))
        story = (f"At -10 s you had {f10[1]}/{f10[2]} hp, {round(f10[3])} mana, strength {round(f10[4])}, agility {round(f10[5])}. " if f10 else "") + \
                (f"In the last 60 s: {srcs_txt}. " if srcs else "") + \
                (f"Your casts: {', '.join(('shifted to strength' if b=='morph_str' else 'shifted to agility' if b=='morph_agi' else 'Waveform' if b=='waveform' else b) + f' at {a:+.0f} s' for a, b in casts[-3:])}." if casts else "No casts in the last 60 s.")
        y = wrap(d, story, 50, 185, F(28), 1180, (235, 235, 235))
        d.rectangle((40, max(340, y + 10), 1240, 690), fill=(26, 44, 30))
        yy = max(355, y + 20); d.text((60, yy), "What would have kept you alive:", font=F(32), fill=(170, 240, 170)); yy += 48
        tips = []
        if f10 and round(f10[4]) < 5:
            pat['lowstr'] += 1
            tips.append(f"Strength was {round(f10[4])}: shifting strength on the first hit adds about 20 hp per point; at your measured {rate:.0f} points/s that is {20*rate:.0f} hp per second")
        if wf_last is not None:
            if wf_last < 21: pat['wfcd'] += 1
            tips.append(f"Your last Waveform was {wf_last:.0f} s before the death" + (" (on cooldown at every level)" if wf_last < 12 else " (cooldown 12-21 s by level)"))
            wf_match += 1
        if f10 and round(f10[3]) < 115:
            pat['lowmana'] += 1; tips.append(f"You had {round(f10[3])} mana, under the 115 Waveform needs")
        if len(srcs) >= 2:
            pat['multi'] += 1; tips.append(f"{len(srcs)} sources hit you: walk back to the tower after the first hit")
        if not tips: tips = [f"You took {sum(srcs.values())} damage in 60 s: step out of the wave after the first hit"]
        for tp in tips[:2]: yy = wrap(d, "- " + tp, 70, yy, F(27), 1140, (220, 240, 220))
        out = cards / f"card_{idx:02d}_{game}_{z}.png"; im.save(out); files.append(out)
        if idx == 1: sample = [f"card {idx}: " + story] + ["- " + t for t in tips[:2]]
    N = len(tl)
    im = Image.new("RGB", (1280, 720), (18, 20, 28)); d = ImageDraw.Draw(im)
    d.rectangle((0, 0, 1280, 110), fill=(60, 40, 90)); d.text((50, 25), f"Patterns across the {N} deaths with a combat-log story", font=F(40), fill=(255, 255, 255))
    for j, (k, label) in enumerate([('lowstr', 'strength under 5 at the first hero damage'), ('wfcd', 'last Waveform under 21 s before the death'), ('lowmana', 'mana under 115 at the first hero damage'), ('multi', 'two or more heroes/sources on him')]):
        d.text((70, 150 + j * 70), f"{pat[k]} of {N}: {label}", font=F(34), fill=(235, 235, 235))
    p = cards / "card_patterns.png"; im.save(p); files.append(p)
    # closing card from the aligned table rows with no combat-log story
    src = ROOT / 'docs/DOTA_FRANCO_DEATHS.md'
    if not src.exists():
        print(f"no closing card: {src} is missing (it is a personal review table, not shipped)")
        txt = ""
    else:
        txt = src.read_text()
    nolog = []
    for l in txt.splitlines():
        m = re.match(r'\| (\d{10}) \| (\d+) \| ([+-]?[\d.]+) \| ([^|]+) \| ([\d.]+) \| (\d+) \| (\d+) \| ([^|]+) \| ([^|]*) \| (\d+) \| yes \|', l)
        if m and ('no combat' in m.group(4).lower() or int(m.group(10)) == 0): nolog.append((m.group(1), int(m.group(2))))
    im = Image.new("RGB", (1280, 720), (18, 20, 28)); d = ImageDraw.Draw(im)
    d.rectangle((0, 0, 1280, 110), fill=(70, 50, 40)); d.text((50, 25), f"Deaths with no combat-log story in the replay ({len(nolog)})", font=F(36), fill=(255, 255, 255))
    for j, (g, ts) in enumerate(nolog):
        wrap(d, f"game {g} at {ts//60}:{ts%60:02d}: your hp fell to 0 in the 1 s stat rows; killer and damage are not in the replay combat log.", 60, 140 + j * 58, F(26), 1160, (230, 230, 230))
    p = cards / "card_closing_nolog.png"; im.save(p); files.append(p)
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    lst = cards / "list.txt"; lst.write_text("\n".join(f"file '{q.resolve()}'\nduration 12" for q in files) + f"\nfile '{files[-1].resolve()}'\n")
    out = ROOT / 'runs/dota/review/franco_deaths_cards.mp4'
    subprocess.run([ff, '-y', '-f', 'concat', '-safe', '0', '-i', str(lst), '-vf', 'scale=1280:720,format=yuv420p', '-r', '1', '-c:v', 'libx264', '-t', str(12 * len(files)), str(out)], capture_output=True)
    sheet = Image.new('RGB', (640 * 4, 360 * 4), (0, 0, 0))
    for i, c in enumerate(files[:16]): sheet.paste(Image.open(c).convert('RGB').resize((640, 360)), ((i % 4) * 640, (i // 4) * 360))
    sheet.save(ROOT / 'docs/fleet/status/spark/figures/death_cards.jpg', quality=85)
    (ROOT / 'docs/fleet/status/spark/death_card_sample.txt').write_text(tl[0].read_text() + "\n--- card text ---\n" + "\n".join(sample) + "\n")
    print(f"cards with a Waveform cast found in the timeline: {wf_match} of {N}; cards {len(files)}")
if __name__ == "__main__":
    import sys
    raise SystemExit(main(sys.argv[1:]))


def render_planner_cards():
    """S-59: render docs/fleet/planner/death_cards.json word for word at 1920x1080."""
    import json, subprocess
    from PIL import Image, ImageDraw, ImageFont
    src = ROOT / 'docs/fleet/planner/death_cards.json'
    if not src.exists():
        print('no planner death_cards.json yet'); return 0
    if imageio_ffmpeg is None:
        raise ImportError('imageio_ffmpeg is needed for the mp4 step')
    data = json.loads(src.read_text())
    cards = cards_from_json(data)
    outdir = ROOT / 'runs/dota/review/cards_planner'; outdir.mkdir(parents=True, exist_ok=True)
    for old in outdir.glob('*.png'): old.unlink()
    F = lambda s: ImageFont.load_default(size=s)
    def wrap(d, text, x, y, font, width, fill):
        words = str(text).split(); line = ""; yy = y
        for w in words:
            t = (line + " " + w).strip()
            if d.textlength(t, font=font) <= width: line = t
            else: d.text((x, yy), line, font=font, fill=fill); yy += font.size + 10; line = w
        if line: d.text((x, yy), line, font=font, fill=fill); yy += font.size + 10
        return yy
    files = []
    def draw_card(d, title, blocks, fill_hdr):
        d.rectangle((0, 0, 1920, 140), fill=fill_hdr)
        wrap(d, title, 70, 35, F(56), 1780, (255, 255, 255))
        yy = 180
        for label, text, col in blocks:
            if label: d.text((70, yy), label, font=F(40), fill=col); yy += 58
            yy = wrap(d, text, 80, yy, F(36), 1760, (235, 235, 235)) + 24
    for i, c in enumerate(cards, 1):
        im = Image.new('RGB', (1920, 1080), (18, 20, 28)); d = ImageDraw.Draw(im)
        draw_card(d, c.get('title', f'Death {i}'),
                  [('What happened', c.get('what_happened', ''), (255, 210, 150)),
                   ('The moment it was lost', c.get('moment_lost', ''), (255, 160, 160)),
                   ('What would have kept you alive', c.get('kept_alive', ''), (170, 240, 170))], (40, 60, 110))
        p = outdir / f'planner_{i:02d}.png'; im.save(p); files.append(p)
    for name, hdr, lines in (('patterns', data.get('patterns_title', 'Patterns across the deaths'), data.get('patterns') or []),
                             ('closing', data.get('closing_title', 'Closing'), data.get('closing') or [])):
        im = Image.new('RGB', (1920, 1080), (18, 20, 28)); d = ImageDraw.Draw(im)
        d.rectangle((0, 0, 1920, 140), fill=(60, 40, 90) if name == 'patterns' else (70, 50, 40))
        d.text((70, 35), hdr, font=F(52), fill=(255, 255, 255))
        yy = 190
        for ln in lines:
            yy = wrap(d, '- ' + str(ln), 80, yy, F(38), 1760, (235, 235, 235)) + 16
        p = outdir / f'{name}.png'; im.save(p); files.append(p)
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    lst = outdir / 'list.txt'; lst.write_text('\n'.join(f"file '{q.resolve()}'\nduration 12" for q in files) + f"\nfile '{files[-1].resolve()}'\n")
    out = ROOT / 'runs/dota/review/franco_deaths_planner.mp4'
    subprocess.run([ff, '-y', '-f', 'concat', '-safe', '0', '-i', str(lst), '-vf', 'scale=1920:1080,format=yuv420p', '-r', '1', '-c:v', 'libx264', '-t', str(12 * len(files)), str(out)], capture_output=True)
    print('planner cards rendered', len(files), out)
    return len(files)
