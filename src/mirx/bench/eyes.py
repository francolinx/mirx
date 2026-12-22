"""Does the model get to see what stands on the screen? Pages built the ways real sites build theirs (samples.py) and every
page of the made-up company, read by the product's eyes and held against the page itself: each text a person would see there
has to be in what the model is shown, and as often as it stands there.

    python -m mirx.bench.eyes                       Mirx's own hidden Chrome
    python -m mirx.bench.eyes --eyes windows        the product's Windows eyes, on a desktop nobody sees
    python -m mirx.bench.eyes --pages summary,form --show

No model is asked, nothing is clicked, and no window opens. Why it is there: "Tax $0.00" was shown as "Tax" when the line above
said "$0.00" too, and a page's "Payment terms: Net 30" was forgotten because the next page said the same (21 Dec). The jobs
that failed over it looked like slips of the model.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]

SEEN = r"""(() => {
  const out = [];
  const box = (n) => { const r = document.createRange(); r.selectNodeContents(n); return r.getBoundingClientRect(); };
  const up = (el) => el.parentElement || (el.getRootNode() instanceof ShadowRoot ? el.getRootNode().host : null);
  const clipped = (el, x, y) => {
    for (let a = el; a && a !== document.documentElement; a = up(a)) {
      const cs = getComputedStyle(a), r = a.getBoundingClientRect();
      if (cs.visibility === 'hidden' || cs.display === 'none' || +cs.opacity < 0.05) return true;
      if (a !== document.body && cs.overflow !== 'visible' && cs.display !== 'inline' && (x < r.left - 1 || x > r.right + 1 || y < r.top - 1 || y > r.bottom + 1)) return true;
      if (cs.overflow !== 'visible' && r.width <= 2 && r.height <= 2) return true;
    }
    return false;
  };
  const put = (t, r, el, dx, dy) => {
    t = String(t || '').replace(/\s+/g, ' ').trim();
    const x = (r.left + r.right) / 2, y = (r.top + r.bottom) / 2;
    if (!t || r.width < 2 || r.height < 2 || x + dx < 0 || y + dy < 0 || x + dx > innerWidth || y + dy > innerHeight || clipped(el, x, y)) return;
    if (!dx && !dy) {
      const at = document.elementFromPoint(x, y);
      let host = el; while (host.getRootNode() instanceof ShadowRoot) host = host.getRootNode().host;
      if (at && !host.contains(at) && !at.contains(host)) return;                      // something lies over it
    }
    out.push(t);
  };
  const silent = new Set();                                      // drawn for the eye only: "$", "15", "99" as three pieces
  const walk = (root, dx, dy) => {
    const w = root.ownerDocument ? root.ownerDocument.createTreeWalker(root, 5) : document.createTreeWalker(root, 5);
    for (let n = w.currentNode; n; n = w.nextNode()) {
      if (n.nodeType === 1) {
        const tag = n.tagName, type = (n.type || '').toLowerCase(), r = n.getBoundingClientRect();
        if (n.shadowRoot) walk(n.shadowRoot, dx, dy);
        if (tag === 'IFRAME') { try { walk(n.contentDocument.body, dx + r.left, dy + r.top); } catch (e) {} }
        if (tag === 'TEXTAREA' || (tag === 'INPUT' && !['hidden', 'checkbox', 'radio', 'image', 'password', 'range', 'color', 'file'].includes(type))) put(n.value, r, n, dx, dy);
        if (tag === 'SELECT' && n.selectedOptions[0]) put(n.selectedOptions[0].text, r, n, dx, dy);
      } else if (n.nodeType === 3) {
        const p = n.parentElement, mute = p && p.closest('[aria-hidden=true]');
        if (mute) {
          if (!silent.has(mute) && !['SCRIPT', 'STYLE'].includes(p.tagName)) { silent.add(mute); put('~' + mute.textContent.replace(/\s+/g, ''), mute.getBoundingClientRect(), mute, dx, dy); }
        } else if (p && !['SCRIPT', 'STYLE', 'NOSCRIPT', 'TEMPLATE', 'OPTION', 'TITLE', 'TEXTAREA', 'title'].includes(p.tagName)) put(n.nodeValue, box(n), p, dx, dy);
      }
    }
  };
  walk(document.body, 0, 0);
  return out;
})()"""


def squeezed(text: str) -> str:
    return re.sub(r"[\s|]+", "", str(text)).lower()


def lost(there: list[str], shown: str) -> list[tuple[str, int, int]]:
    """(text, how often it stands on the page, how often it was shown) for each text that was shown less often. A text without a
    letter or a digit (an icon, a dash) tells nothing by itself."""
    flat, out = squeezed(shown), []
    want = Counter(" ".join(t.split()) for t in there if re.search(r"\w", t))
    for t, n in want.items():
        if t.startswith("~"):                                    # pieces for the eye only: the same letters and digits will do
            have = re.sub(r"\W", "", flat).count(re.sub(r"\W", "", t).lower())
            if have < n:
                out.append((t[1:], n, have))
            continue
        sq = squeezed(t[:500])
        if len(sq) < 4:                                          # "2", "Net": as a word of its own
            have = len(re.findall(rf"(?<![\w.,]){re.escape(' '.join(t.lower().split()))}(?![\w]|[.,]\d)", shown.lower()))
        else:
            have = flat.count(sq)
        if have < n:
            out.append((t, n, have))
    return out


def on_the_screen(lines: list[str]) -> list[str]:
    from ..see_win import ABOVE, BELOW
    return lines[:min([lines.index(m) for m in (BELOW, ABOVE) if m in lines] or [len(lines)])]


def shown_text(look: dict) -> str:
    from ..see_win import words_of_page
    return "\n".join([re.sub(r'(?m)(^|\| )(?:Textbox|ComboBox|Button|CheckBox|RadioButton|Slider|Spinner) (?=")', r"\1", ln) for ln in words_of_page(look)] + list(look.get("private") or []))


def company_pages(page, start: str = "http://home.harbor.test/", most: int = 70) -> list[str]:
    """The addresses of the made-up company, a few of each kind, found by its own links."""
    todo, seen, kinds = [start], [], Counter()
    while todo and len(seen) < most:
        url = todo.pop(0)
        page.js(f"location.href = {json.dumps(url)}")
        t_end = time.time() + 5
        time.sleep(0.15)
        while time.time() < t_end and not page.js("document.readyState === 'complete' && !!document.querySelector('main')"):
            time.sleep(0.05)
        time.sleep(0.1)
        seen.append(url)
        for u in page.js("[...document.querySelectorAll('a[href]')].map(a => a.href)") or []:
            u = u.split("#")[0]
            kind = re.sub(r"[\w-]*\d[\w-]*", "N", u)
            if ".harbor.test" in u and u not in seen and u not in todo and kinds[kind] < 2:
                kinds[kind] += 1
                todo.append(u)
    return seen


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--eyes", default="chrome", choices=["chrome", "windows"])
    ap.add_argument("--pages", default="", help="only these samples")
    ap.add_argument("--no-company", action="store_true")
    ap.add_argument("--panes", action="store_true")
    ap.add_argument("--out", default="")
    ap.add_argument("--show", action="store_true", help="print what the model is shown")
    args = ap.parse_args()
    from . import winlane
    if args.eyes == "windows" and not winlane.here():
        return winlane.start_unseen(["-m", "mirx.bench.eyes", *sys.argv[1:]])
    from ..cdp import OwnChrome
    from ..see_cdp import ChromeSight
    from .samples import PAGES
    from .world import World
    out = Path(args.out or ROOT / "runs" / "bench" / f"eyes-{time.strftime('%H%M%S')}")
    out.mkdir(parents=True, exist_ok=True)
    world = World(delay=0.02)
    world.samples = PAGES
    chrome = OwnChrome(out / "profile", headless=args.eyes == "chrome", flags=(*world.chrome_flags(), *(winlane.UNSEEN_FLAGS if args.eyes == "windows" else ())))
    whole = bad = 0
    report = []
    try:
        ctx = chrome.new_context()
        page = chrome.new_page(context=ctx)
        page.send("Network.setCookie", {"name": "sid", "value": "eyes", "url": "http://home.harbor.test/", "domain": ".harbor.test", "path": "/"})
        world.new("eyes", 1, panes=args.panes)
        sight = winlane.UnseenSight(chrome, page, ctx) if args.eyes == "windows" else ChromeSight(chrome, page, ctx)
        names = [n for n in args.pages.split(",") if n] or list(PAGES)
        urls = [f"http://samples.harbor.test/{n}" for n in names]
        if not args.no_company and not args.pages:
            urls += company_pages(page)
        for url in urls:
            sight.goto(url)
            t_end = time.time() + 6
            while time.time() < t_end and not page.js("document.readyState === 'complete' && (!!document.querySelector('main') || location.host.startsWith('samples'))"):
                time.sleep(0.05)
            time.sleep(0.15)
            look = sight.look()
            there = page.js(SEEN, 10) or []
            look = sight.below(look)                             # as the model gets it; what lies under the screen does not count
            text = shown_text({**look, "lines": on_the_screen(look["lines"])})
            gone = lost(there, text)
            whole, bad = whole + len(there), bad + sum(n - h for _t, n, h in gone)
            name = re.sub(r"^https?://", "", url)
            report.append({"page": name, "texts": len(there), "lost": gone})
            print(f"{'ok  ' if not gone else 'LOST'} {name}: {len(there)} texts" + ("" if not gone else ", not shown: " + "; ".join(f'"{t[:60]}"' + (f" ({h} of {n})" if n > 1 else "") for t, n, h in gone[:12])), flush=True)
            if args.show:
                print("\n".join("      " + ln for ln in on_the_screen(look["lines"])), flush=True)
    finally:
        chrome.close()
        world.close()
        shutil.rmtree(out / "profile", ignore_errors=True)
    (out / "eyes.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    print(f"\n{whole - bad} of {whole} texts shown, {sum(bool(r['lost']) for r in report)} of {len(report)} pages with something missing")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
