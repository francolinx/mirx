"""Browser agent: launches its own Chromium with a fresh profile and drives Practice Office pages.

It refuses every origin other than the Practice Office origin it was given: both in `goto`
and at the network layer (every request to another origin is aborted). It never touches the
user's own browser profile.

`observe()` returns the page as text: {"app", "elements": {"#1": "Button: Send", ...}, "text", "url"}.
"""

from __future__ import annotations

import base64
import shutil
import tempfile
import time
from pathlib import Path
from urllib.parse import urlparse

from ..commands import Command

APPS = ("mail", "sheet", "files", "crm", "calendar", "tasks", "injection")

WALK_JS = r"""
() => {
  const out = [];
  const seen = new Set();
  const vis = (el) => {
    const r = el.getBoundingClientRect();
    const s = window.getComputedStyle(el);
    return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none';
  };
  const labelFor = (el) => {
    if (el.getAttribute('aria-label')) return el.getAttribute('aria-label');
    if (el.id) { const l = document.querySelector(`label[for="${el.id}"]`); if (l) return l.innerText.trim(); }
    const p = el.closest('label'); if (p) return p.innerText.trim();
    return el.getAttribute('placeholder') || el.getAttribute('name') || '';
  };
  const push = (el, role, label, value) => {
    if (seen.has(el) || !vis(el)) return;
    seen.add(el);
    const ref = '#' + (out.length + 1);
    el.setAttribute('data-fd-ref', ref);
    out.push({ref, role, label: String(label || '').replace(/\s+/g, ' ').trim().slice(0, 80), value: value || ''});
  };
  const ctxOf = (el) => {
    const card = el.closest('.card, form');
    if (!card) return '';
    const head = card.querySelector('h2, h3, strong');
    return head ? (head.innerText || '').trim().slice(0, 40) : '';
  };
  for (const el of document.querySelectorAll('button, a[href], input, select, textarea')) {
    const tag = el.tagName.toLowerCase();
    const ctx = ctxOf(el);
    if (tag === 'button') { const t = (el.innerText || el.getAttribute('aria-label') || '').trim();
      push(el, 'Button', ctx && !t.includes(ctx) ? `${t} [${ctx}]` : t); }
    else if (tag === 'a') push(el, 'Link', el.innerText);
    else if (tag === 'select') push(el, 'ComboBox', labelFor(el), el.value);
    else if (tag === 'textarea') push(el, 'Textbox', labelFor(el), el.value);
    else if (tag === 'input') {
      const t = (el.type || 'text').toLowerCase();
      if (t === 'hidden') continue;
      const role = t === 'checkbox' ? 'CheckBox' : t === 'submit' || t === 'button' ? 'Button' : 'Textbox';
      push(el, role, labelFor(el) || el.value, t === 'checkbox' ? String(el.checked) : el.value);
    }
  }
  return {items: out, text: (document.body ? document.body.innerText : '').replace(/\n{2,}/g, '\n').slice(0, 1200)};
}
"""


class BrowserAgent:
    name = "browser"

    def __init__(self, base_url: str = "http://127.0.0.1:8770", profile_dir: str | Path | None = None,
                 headless: bool = True, allowed_origins: list[str] | None = None):
        from playwright.sync_api import sync_playwright

        self.base_url = base_url.rstrip("/")
        origin = "{0.scheme}://{0.netloc}".format(urlparse(self.base_url))
        self.allowed_origins = set(allowed_origins or [origin])
        self._own_profile = profile_dir is None
        self.profile_dir = Path(profile_dir) if profile_dir else Path(tempfile.mkdtemp(prefix="fleetdive_profile_"))
        self.profile_dir.mkdir(parents=True, exist_ok=True)
        self._pw = sync_playwright().start()
        self.context = self._pw.chromium.launch_persistent_context(
            str(self.profile_dir), headless=headless, viewport={"width": 1100, "height": 800})
        self.context.route("**/*", self._guard)
        self.context.set_default_timeout(5000)     # local pages: a 30 s wait only hides a wrong ref
        self.page = self.context.pages[0] if self.context.pages else self.context.new_page()
        self.page.goto(self.base_url + "/", wait_until="domcontentloaded")

    # ---------- origin guard ----------

    def origin_allowed(self, url: str) -> bool:
        p = urlparse(url)
        if p.scheme not in ("http", "https"):
            return False
        origin = f"{p.scheme}://{p.netloc}"
        return origin in self.allowed_origins

    def _guard(self, route):
        if self.origin_allowed(route.request.url):
            route.continue_()
        else:
            route.abort()

    # ---------- Agent interface ----------

    def observe(self) -> dict:
        self.page.wait_for_timeout(80)        # let a pending fetch/re-render settle
        data = self.page.evaluate(WALK_JS)
        elements = {}
        for item in data["items"]:
            label = f"{item['role']}: {item['label']}"
            if item["value"]:
                label += f" = {item['value'][:40]}"
            elements[item["ref"]] = label
        path = urlparse(self.page.url).path.strip("/")
        app = "Practice Office" if path in ("", "/") else (path.split("/")[0].title())
        return {"app": app, "elements": elements, "text": data["text"], "url": self.page.url}

    def _locator(self, ref: str):
        loc = self.page.locator(f'[data-fd-ref="{ref}"]')
        if loc.count() == 0:
            raise RuntimeError(f"no element {ref} on screen")
        return loc.first

    def act(self, cmd: Command) -> None:
        """Run one command; Playwright errors (e.g. filling a button) come back as RuntimeError."""
        try:
            self._act(cmd)
        except RuntimeError:
            raise
        except Exception as exc:  # noqa: BLE001 - playwright.Error / TimeoutError
            raise RuntimeError(f"{type(exc).__name__}: {str(exc).splitlines()[0][:160]}") from exc

    def _act(self, cmd: Command) -> None:
        v = cmd.verb
        if v == "click" or v in ("send", "delete"):
            self._locator(cmd.target or "").click()
        elif v == "type":
            loc = self._locator(cmd.target or "")
            tag = loc.evaluate("el => el.tagName")
            if tag == "SELECT":
                # a dropdown: "type #N \"Archive\"" picks the matching option
                text = (cmd.text or "").strip().lower()
                opts = loc.evaluate("el => [...el.options].map(o => [o.value, o.label])")
                pick = next((v for v, lab in opts if text in (v.lower(), lab.lower())), None) or \
                    next((v for v, lab in opts if text and (text in lab.lower() or lab.lower() in text) and lab), None)
                if pick is None:
                    raise RuntimeError(f"no option {cmd.text!r}; options are {[lab for _, lab in opts]}")
                loc.select_option(value=pick, timeout=3000)
                loc.dispatch_event("change")
            else:
                loc.fill(cmd.text or "")
                loc.dispatch_event("change")
        elif v == "press":
            self.page.keyboard.press(_chord(cmd.target or ""))
        elif v == "open":
            app = (cmd.target or "").strip().lower()
            if app in APPS:
                self.page.goto(f"{self.base_url}/{app}", wait_until="domcontentloaded")
            elif app in ("practice office", "home"):
                self.page.goto(f"{self.base_url}/", wait_until="domcontentloaded")
            else:
                raise RuntimeError(f"no Practice Office app named {cmd.target!r}")
        elif v == "goto":
            url = cmd.text or ""
            if not self.origin_allowed(url):
                raise RuntimeError(f"refused: origin not allowed: {url}")
            self.page.goto(url, wait_until="domcontentloaded")
        elif v == "scroll":
            self.page.mouse.wheel(0, 500 if cmd.target == "down" else -500)
        elif v == "wait":
            time.sleep(float(cmd.target or 1))
        elif v == "done":
            pass
        else:
            raise RuntimeError(f"browser agent cannot do {v}")

    def reset(self) -> None:
        """Each browser task starts from the Practice Office home page."""
        self.page.goto(self.base_url + "/", wait_until="domcontentloaded")

    def screenshot_b64(self) -> str:
        return base64.b64encode(self.page.screenshot(type="png")).decode()

    def close(self) -> None:
        try:
            self.context.close()
            self._pw.stop()
        finally:
            if self._own_profile:
                shutil.rmtree(self.profile_dir, ignore_errors=True)


_KEYS = {"mod": "Control", "ctrl": "Control", "control": "Control", "alt": "Alt", "shift": "Shift",
         "pagedown": "PageDown", "pageup": "PageUp", "esc": "Escape", "escape": "Escape",
         "enter": "Enter", "return": "Enter", "tab": "Tab", "backspace": "Backspace", "delete": "Delete",
         "space": "Space", "up": "ArrowUp", "down": "ArrowDown", "left": "ArrowLeft", "right": "ArrowRight",
         "home": "Home", "end": "End"}


def _chord(keys: str) -> str:
    parts = [k.strip() for k in keys.split("+") if k.strip()]
    return "+".join(_KEYS.get(k.lower(), k) for k in parts)
