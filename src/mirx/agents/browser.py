"""Browser agent: launches its own Chromium with a fresh profile and drives Practice Office pages.

It refuses every origin other than the Practice Office origin it was given: both in `goto`
and at the network layer (every request to another origin is aborted). It never touches the
user's own browser profile.

`observe()` returns the page as text: {"app", "elements": {"#1": "Button: Send", ...}, "text", "url"}.
"""

from __future__ import annotations

import base64
import io
import os
import re
import shutil
import socket
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import urlparse

from ..commands import Command

APPS = ("mail", "sheet", "files", "crm", "calendar", "tasks", "injection", "phone")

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
                 headless: bool = True, allowed_origins: list[str] | None = None,
                 observe: str = "text", router=None, live: bool | None = None, picture_mode: str = "one_call"):
        from playwright.sync_api import sync_playwright

        if observe not in ("text", "image"):
            raise ValueError("observe must be 'text' or 'image'")
        if picture_mode not in ("one_call", "controls"):
            raise ValueError("picture_mode must be 'one_call' or 'controls'")
        self.observe_mode = observe
        # D1-D3: "one_call" = one model call per picture step (picture.PicturePlanner); "controls" = the
        # old "list 16 controls, then plan" path, kept for replay and evaluation only.
        self.picture_mode = picture_mode
        self._last_size: tuple[int, int] = (0, 0)
        self._last_png: bytes | None = None
        self._picture_dirty = True
        self._picture_obs: dict | None = None
        self.router = router
        self._ref_labels: dict[str, str] = {}
        self._picture = None
        self._picture_offset = (0, 0)
        # Live mode (on by default during tasks; MIRX_LIVE=0 turns it off): while a task runs, changed
        # screen frames stream to Nexus continuously (newest frame only). Only for screens without
        # text (observe="image"); text screens keep their text observation.
        self.live_enabled = (os.environ.get("MIRX_LIVE", "1") != "0") if live is None else live
        self._live = None
        self.last_live: dict | None = None
        self._live_ws = None
        self._live_cdp_id = 0
        self._last_action_at = 0.0
        self._canvas_box: tuple[int, int, int, int] | None = None

        self.base_url = base_url.rstrip("/")
        origin = "{0.scheme}://{0.netloc}".format(urlparse(self.base_url))
        self.allowed_origins = set(allowed_origins or [origin])
        self._own_profile = profile_dir is None
        self.profile_dir = Path(profile_dir) if profile_dir else Path(tempfile.mkdtemp(prefix="mirx_profile_"))
        self.profile_dir.mkdir(parents=True, exist_ok=True)
        self._pw = sync_playwright().start()
        s = socket.socket()
        s.bind(("127.0.0.1", 0))
        self._cdp_port = s.getsockname()[1]          # for the live-mode capture thread (CDP)
        s.close()
        self.context = self._pw.chromium.launch_persistent_context(
            str(self.profile_dir), headless=headless, viewport={"width": 1100, "height": 800},
            args=[f"--remote-debugging-port={self._cdp_port}"])
        self.context.route("**/*", self._guard)
        self.context.set_default_timeout(5000)     # local pages: a 30 s wait only hides a wrong ref
        self.page = self.context.pages[0] if self.context.pages else self.context.new_page()
        try:
            self.page.goto(self.base_url + "/", wait_until="domcontentloaded")
        except Exception as exc:  # noqa: BLE001 - name the command that starts the office
            port = urlparse(self.base_url).port or 8770
            try:
                self.close()
            except Exception:  # noqa: BLE001
                pass
            raise RuntimeError(
                f"cannot reach the Practice Office at {self.base_url}; start it with: "
                f"python -m mirx.server.practice --port {port}") from exc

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
        if self.observe_mode == "image":
            if self.picture_mode == "one_call":
                return self._observe_picture()
            return self._observe_image()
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

    # ---------- live mode ----------

    def _detect_canvas(self) -> None:
        """A page that is one canvas (the Practice Phone) is captured as that canvas: a 360x720 picture."""
        box = None
        try:
            box = self.page.evaluate(
                "() => { const cs = document.querySelectorAll('canvas'); if (cs.length !== 1) return null;"
                " const r = cs[0].getBoundingClientRect();"
                " return (r.width > 200 && r.height > 200) ? [r.left, r.top, r.width, r.height] : null; }")
        except Exception:  # noqa: BLE001
            box = None
        if box:
            self._canvas_box = (int(box[0]), int(box[1]), int(box[2]), int(box[3]))
            self._picture_offset = (self._canvas_box[0], self._canvas_box[1])
        else:
            self._canvas_box = None
            self._picture_offset = (0, 0)

    def _live_capture(self) -> bytes | None:
        """Called from the live thread: a raw Chrome DevTools screenshot of this agent's own page, over a
        plain websocket (Playwright's sync API is main-thread only; a second Playwright in this thread
        fought the main thread's event loop). Cropped to the canvas when the page is one canvas."""
        import json as _json
        import urllib.request
        if self._live_ws is None:
            targets = _json.loads(urllib.request.urlopen(f"http://127.0.0.1:{self._cdp_port}/json/list", timeout=3).read())
            pages = [t for t in targets if t.get("type") == "page" and t.get("webSocketDebuggerUrl")]
            if not pages:
                raise RuntimeError("no CDP page target")
            target = next((t for t in pages if str(t.get("url", "")).startswith(self.base_url)), pages[0])
            from websockets.sync.client import connect
            self._live_ws = connect(target["webSocketDebuggerUrl"], max_size=50_000_000, legacy=True)   # kept open across frames
            self._live_cdp_id = 0
        self._live_cdp_id += 1
        want = self._live_cdp_id
        self._live_ws.send(_json.dumps({"id": want, "method": "Page.captureScreenshot", "params": {"format": "png"}}))
        png = None
        while True:
            msg = _json.loads(self._live_ws.recv(timeout=10))
            if msg.get("id") == want:
                png = base64.b64decode(msg["result"]["data"])
                break
        box = self._canvas_box
        if box:
            from PIL import Image
            img = Image.open(io.BytesIO(png)).crop((box[0], box[1], box[0] + box[2], box[1] + box[3]))
            out = io.BytesIO()
            img.save(out, format="PNG")
            png = out.getvalue()
        return png

    def start_live(self, task_id: str | None = None):
        """Start streaming changed frames to Nexus while a task runs (on by default during tasks).
        Picture screens use the streamed frames as their observation; text screens keep their text
        observation and the frames still stream (cost per minute in the cockpit)."""
        if not self.live_enabled or self.router is None:
            return None
        if self.observe_mode == "image" and self.picture_mode == "one_call":
            return None            # one_call: each picture step sends the newest picture itself (no second stream)
        if self._live is not None and self._live.running:
            return self._live
        self._detect_canvas()
        from .frames import LiveStream
        self._live = LiveStream(self.router, self._live_capture, task_id=task_id).start()
        return self._live

    def stop_live(self) -> None:
        live = self._live
        if live is not None:
            live.stop()
            self.last_live = {"frames_captured": live.frames_captured, "frames_sent": live.frames_sent,
                              "tokens": live.tokens, "cost_usd": round(live.cost_usd, 8), "errors": live.errors}
            self._live = None
        try:
            if self._live_ws is not None:
                self._live_ws.close()
        except Exception:  # noqa: BLE001
            pass
        self._live_ws = None

    def _capture_picture(self, settle_s: float = 0.3) -> bytes | None:
        """Screenshot of this page (the canvas when the page is one canvas), settled briefly."""
        from .frames import settle
        self._detect_canvas()
        canvas = self.page.locator("canvas")
        capture = (lambda: canvas.screenshot(type="png")) if self._canvas_box is not None \
            else (lambda: self.page.screenshot(type="png"))
        return settle(capture, max_wait=settle_s, poll=0.05)

    def _observe_picture(self) -> dict:
        """Picture step observation (D1): the picture and its size. No model call here: the picture
        planner makes the one call per step. The same picture is reused until an action changes the screen."""
        if not self._picture_dirty and self._picture_obs is not None:
            return self._picture_obs
        png = self._capture_picture()
        if not png:
            obs = {"app": "Screen", "picture": True, "elements": {}, "text": "", "size": [0, 0], "png": None}
            self._picture_obs = obs
            return obs
        from io import BytesIO
        from PIL import Image
        w, h = Image.open(BytesIO(png)).size
        self._last_png, self._last_size = png, (w, h)
        obs = {"app": "Screen", "picture": True, "elements": {}, "text": "", "size": [w, h], "png": png}
        self._picture_obs, self._picture_dirty = obs, False
        return obs

    _PAIR = re.compile(r"^\s*(-?\d+)\s*,\s*(-?\d+)\s*$")

    def _coord_pair(self, text: str) -> tuple[int, int]:
        """Picture-space coordinates "x,y", bounds-checked against the last picture (with canvas offset)."""
        m = self._PAIR.match(text or "")
        if not m:
            raise RuntimeError(f"{text!r} is not a coordinate pair x,y")
        x, y = int(m.group(1)), int(m.group(2))
        w, h = self._last_size
        if not w or not h:
            raise RuntimeError("no picture of the screen yet")
        if not (0 <= x < w and 0 <= y < h):
            raise RuntimeError(f"coordinates ({x},{y}) are outside the picture; pick a control from the current picture")
        ox, oy = getattr(self, "_picture_offset", (0, 0))
        return x + ox, y + oy

    def _observe_image(self) -> dict:
        """Picture mode: screenshot of this page -> change gate -> at most one observe_image call.
        In live mode the newest streamed observation (taken after the last action) is used instead."""
        if self._live is not None and self._live.running:
            end = time.time() + 2.5
            while time.time() < end:
                obs = self._live.fresh(after=self._last_action_at)
                if obs is not None:
                    self._ref_labels = dict(obs.get("elements") or {})
                    return obs
                time.sleep(0.03)
        if self._picture is None:
            if self.router is None:
                raise RuntimeError("picture mode needs a router for the image observation")
            from .frames import PictureStream
            self._picture = PictureStream(self.router)
        from .frames import settle
        self._quiet()
        # A page that is one canvas (the Practice Phone) is captured as that canvas: a 360x720 picture
        # the model reads far more accurately than the whole 1100x800 page. Coordinates are mapped back.
        self._detect_canvas()
        canvas = self.page.locator("canvas")
        if self._canvas_box is not None:
            capture = lambda: canvas.screenshot(type="png")
        else:
            capture = lambda: self.page.screenshot(type="png")
        # quiet period: wait until two captures in a row match, or 800 ms, before reading the screen
        png = settle(capture, max_wait=0.8, poll=0.05)
        self._picture.offer(png)
        obs = self._picture.observe()
        if obs is None:
            obs = {"app": "Screen", "elements": {}, "text": ""}
        obs = dict(obs, picture=True)          # tells the planner the refs carry picture coordinates
        self._ref_labels = dict(obs.get("elements") or {})
        return obs

    def _quiet(self, timeout: float = 2000) -> None:
        """Picture mode: let pending page fetches finish (a canvas draws after its data arrives)."""
        try:
            self.page.wait_for_load_state("networkidle", timeout=timeout)
        except Exception:  # noqa: BLE001 - a busy page just gets the settle timeout
            pass

    _DANGER_LABEL = re.compile(r"(?i)\b(send|delete|remove|submit|trash|erase|pay)\b")

    def _picture_danger_guard(self, cmd: Command, label: str) -> None:
        """In picture mode `open`/`type` tap the element too; a send/delete/pay control must go through
        the gate as `click #N` (so the phone is asked), never as an open/type tap."""
        if self._DANGER_LABEL.search(label or ""):
            raise RuntimeError(f"{cmd.raw!r} would tap a send/delete/pay control ({label[:50]}); "
                               "use click #N so the phone can approve it")

    def _coords(self, ref: str) -> tuple[int, int]:
        """Coordinates of a picture-mode element, refused unless they fall inside the page."""
        label = self._ref_labels.get(ref)
        if not label:
            raise RuntimeError(f"no element {ref} on screen")
        m = re.search(r"at \((-?\d+),\s*(-?\d+)\)", label)
        if not m:
            raise RuntimeError(f"refused: element {ref} has no coordinates")
        x, y = int(m.group(1)), int(m.group(2))
        size = self.page.viewport_size or {"width": 0, "height": 0}
        ox, oy = getattr(self, "_picture_offset", (0, 0))
        px, py = x + ox, y + oy
        if not (0 <= px < size["width"] and 0 <= py < size["height"]):
            # never clicked; a model coordinate error on a picture screen is recoverable (the planner looks again)
            raise RuntimeError(f"coordinates ({px},{py}) are outside the page; pick an element from the current list")
        return px, py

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
        if self.observe_mode == "image" and cmd.verb not in ("done", "wait"):
            # every action (scroll, press, open, click, type) must be followed by a fresh picture
            self._last_action_at = time.time()
            self._picture_dirty = True

    def _act(self, cmd: Command) -> None:
        v = cmd.verb
        if self.observe_mode == "image" and self.picture_mode == "one_call" and v in ("click", "send", "delete", "pay"):
            x, y = self._coord_pair(cmd.target or "")
            self.page.mouse.click(x, y)
            self._last_action_at = time.time()
            self._quiet(1500)
            self.page.wait_for_timeout(100)
            return
        if v == "drag":
            self._drag(cmd)
            return
        if v == "hold":
            from .guards import chord_allowed
            keys, ms = cmd.target or "", int(cmd.text or "0")
            if not chord_allowed(keys, _host_system()):
                raise RuntimeError(f"refused: hold key {keys!r} is not allowed")
            self.page.keyboard.down(_chord(keys))
            try:
                time.sleep(max(0, ms) / 1000.0)
            finally:
                self.page.keyboard.up(_chord(keys))
            return
        if self.observe_mode == "image" and v == "open":
            # On a picture screen an app name is a label on screen: "open Settings" taps the element
            # whose label matches. Practice Office app names still navigate as usual.
            app = (cmd.target or "").strip().lower()
            if app not in APPS and app not in ("practice office", "home"):
                hit = next((ref for ref, label in self._ref_labels.items() if app and app in label.lower()), None)
                if hit is None:
                    raise RuntimeError(f"no on-screen element named {cmd.target!r}; use click #N on a listed element")
                self._picture_danger_guard(cmd, self._ref_labels.get(hit, ""))
                x, y = self._coords(hit)
                self.page.mouse.click(x, y)
                self._last_action_at = time.time()
                self._quiet(1500)
                self.page.wait_for_timeout(100)
                return
        if self.observe_mode == "image" and v in ("click", "send", "delete", "pay", "type"):
            # picture mode: act on the coordinates inside this page only
            if v == "type":
                self._picture_danger_guard(cmd, self._ref_labels.get(cmd.target or "", ""))
            x, y = self._coords(cmd.target or "")
            self.page.mouse.click(x, y)
            if v == "type":
                self.page.keyboard.type(cmd.text or "")
            self._last_action_at = time.time()
            self._quiet(1500)                  # a click may start a fetch (canvas redraw)
            self.page.wait_for_timeout(100)
            return
        if v == "click" or v in ("send", "delete", "pay"):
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

    def _drag_point(self, token: str) -> tuple[int, int]:
        """A drag end: picture coordinates x,y (image mode) or an element #N (text mode)."""
        if self._PAIR.match(token or ""):
            if self.observe_mode == "image" and self._last_size[0]:
                return self._coord_pair(token)
            m = self._PAIR.match(token)
            return int(m.group(1)), int(m.group(2))
        box = self._locator(token).bounding_box()
        if not box:
            raise RuntimeError(f"no element {token} on screen")
        return int(box["x"] + box["width"] / 2), int(box["y"] + box["height"] / 2)

    def _drag(self, cmd: Command) -> None:
        x1, y1 = self._drag_point(cmd.target or "")
        x2, y2 = self._drag_point(cmd.text or "")
        self.page.mouse.move(x1, y1)
        self.page.mouse.down()
        try:
            self.page.mouse.move(x2, y2, steps=12)
        finally:
            self.page.mouse.up()

    def reset(self) -> None:
        """Each browser task starts from the Practice Office home page."""
        self.stop_live()
        self.page.goto(self.base_url + "/", wait_until="domcontentloaded")
        if self._picture is not None:
            self._picture.reset()
        self._ref_labels = {}
        self._last_action_at = 0.0
        self._picture_dirty = True
        self._picture_obs = None

    def frame_hash(self) -> str:
        """G1: hash of the current page picture as captured now (no settle wait)."""
        import hashlib
        return hashlib.sha1(self.page.screenshot(type="png")).hexdigest()

    def screenshot_b64(self) -> str:
        return base64.b64encode(self.page.screenshot(type="png")).decode()

    def close(self) -> None:
        try:
            self.stop_live()
            self.context.close()
            self._pw.stop()
        finally:
            if self._own_profile:
                shutil.rmtree(self.profile_dir, ignore_errors=True)


def _host_system() -> str:
    """The guards refusal table for the machine this browser runs on."""
    return "mac" if sys.platform == "darwin" else ("windows" if sys.platform == "win32" else "linux")


_KEYS = {"ctrl": "Control", "control": "Control", "alt": "Alt", "shift": "Shift",
         "pagedown": "PageDown", "pageup": "PageUp", "esc": "Escape", "escape": "Escape",
         "enter": "Enter", "return": "Enter", "tab": "Tab", "backspace": "Backspace", "delete": "Delete",
         "space": "Space", "up": "ArrowUp", "down": "ArrowDown", "left": "ArrowLeft", "right": "ArrowRight",
         "home": "Home", "end": "End"}


def _chord(keys: str) -> str:
    """Playwright key chord. Read at call time (not import time) so the host platform decides:
    `mod` is Meta on macOS and Control elsewhere; cmd/command/meta are always Meta."""
    table = dict(_KEYS)
    table["mod"] = "Meta" if sys.platform == "darwin" else "Control"
    for name in ("cmd", "command", "meta"):
        table[name] = "Meta"
    parts = [k.strip() for k in keys.split("+") if k.strip()]
    return "+".join(table.get(k.lower(), k) for k in parts)
