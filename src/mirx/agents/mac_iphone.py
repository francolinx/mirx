"""iPhone Mirroring on the Mac: prepared, never run by an agent on its own.

The mirrored phone is a video stream with no accessibility tree, so it is observed ONLY as pictures
(`mirx.agents.screenshot.observe_image`, one image turn per changed frame through the router: a
`frames.ChangeGate` drops unchanged frames before any model call).
Franco opens iPhone Mirroring himself, in his own account, at the keyboard. This module makes the
window usable only when ALL of these hold:

- the runner was started with `--allow-iphone-mirror` (`allow_iphone_mirror=True`), and
- a person typed the exact confirmation phrase at the keyboard in this session
  (`confirm_iphone_mirror()`), and
- the window belongs to the iPhone Mirroring app (bundle id `com.apple.ScreenContinuity`).

In that mode: picture observation only, every action needs approval on the phone, replay is off,
and banking, wallet, password and payment apps are refused by label. `close()` never quits iPhone
Mirroring (this module did not launch it); it only forgets the window.

The runner flags (`--allow-iphone-mirror`) live in the hub-owned `agent_runner.py`; the request is
in docs/fleet/status/mac/REQUESTS.md. See docs/IPHONE_MIRRORING.md for Franco's exact steps.
"""

from __future__ import annotations

import re
import struct

from ..commands import Command
from .frames import ChangeGate
from .guards import chord_allowed

IPHONE_BUNDLE_ID = "com.apple.ScreenContinuity"
PHRASE = "I AM AT THE KEYBOARD AND THE PHONE SHOWS NOTHING SENSITIVE"

# Banking, wallet, password and payment apps (matched against an element label, case-insensitive).
FORBIDDEN_PHONE_WORDS = (
    "bank", "wallet", "password", "passcode", "keychain", "1password", "paypal", "venmo", "zelle",
    "cash app", "payment", "credit card", "apple card", "apple pay", "debit", "chase", "wells fargo",
    "capital one", "citi", "amex", "american express", "coinbase", "robinhood", "wise", "revolut",
)


def phone_app_forbidden(label: str) -> bool:
    """True for an element label that names a banking, wallet, password or payment app."""
    low = (label or "").lower()
    return any(word in low for word in FORBIDDEN_PHONE_WORDS)


_APP_NAME = re.compile(r"^[A-Za-z0-9 &.\-]+$")
MAX_APP_NAME = 30
PHONE_PRESS = {"home": "cmd+1", "switcher": "cmd+2", "spotlight": "cmd+3"}


def phone_open_refusal(name: str) -> str | None:
    """Why `open "<name>"` on the phone must be refused before any key is sent, or None.
    Refuses banking/wallet/password/payment app names, names longer than 30 characters, and any
    character other than letters, digits, spaces, &, . or -."""
    name = name or ""
    if not name.strip():
        return "empty app name"
    if phone_app_forbidden(name):
        return f"{name!r} is a banking, wallet, password or payment app"
    if len(name) > MAX_APP_NAME:
        return f"app name longer than {MAX_APP_NAME} characters"
    if not _APP_NAME.match(name):
        return "app name has characters other than letters, digits, spaces, &, . or -"
    return None


def confirm_iphone_mirror(input_fn=None, print_fn=print, is_tty=None) -> bool:
    """A person at the keyboard must type the exact phrase. An unattended run cannot turn this on."""
    import sys
    is_tty = sys.stdin.isatty() if is_tty is None else is_tty
    if not is_tty:
        print_fn("refused: --allow-iphone-mirror needs a person at the keyboard (no interactive console here).")
        return False
    input_fn = input_fn or input
    print_fn("IPHONE MIRRORING: picture observation only; every action asks for approval on the phone; "
             "replay is off; banking, wallet, password and payment apps are refused. "
             "Make sure the mirrored phone shows nothing sensitive.")
    try:
        typed = input_fn(f"Type exactly '{PHRASE}' to continue: ")
    except (EOFError, KeyboardInterrupt):
        return False
    return typed.strip() == PHRASE


def owned_iphone_windows(cg_windows: list[dict], bundle_of_pid) -> list[dict]:
    """The iPhone Mirroring windows from a CG window list (a fake list in tests), matched by the
    bundle id of the process that owns them."""
    out = []
    for w in cg_windows or []:
        try:
            if int(w.get("layer", 0)) != 0 or float(w.get("w", 0)) <= 0 or float(w.get("h", 0)) <= 0:
                continue
            if bundle_of_pid(int(w.get("pid", -1))) != IPHONE_BUNDLE_ID:
                continue
            out.append(dict(w))
        except Exception:  # noqa: BLE001 - an unreadable window is skipped, never guessed
            continue
    return out


def _png_size(png: bytes) -> tuple[int, int] | None:
    try:
        if png[:8] == b"\x89PNG\r\n\x1a\n" and png[12:16] == b"IHDR":
            w, h = struct.unpack(">II", png[16:24])
            return int(w), int(h)
    except Exception:  # noqa: BLE001
        pass
    return None


_COORD = re.compile(r"at \((-?\d+),\s*(-?\d+)\)\s*$")


class IPhoneMirrorSession:
    """The mirrored phone as a picture-only surface, only when explicitly allowed and confirmed."""

    always_ask = True          # every action needs approval on the phone
    replay = False             # saved skills are never replayed in this mode

    def __init__(self, backend, router=None, *, allow_iphone_mirror: bool = False, confirmed: bool = False,
                 observe_fn=None, capture_fn=None):
        if not (allow_iphone_mirror and confirmed):
            raise RuntimeError("refused: iPhone Mirroring needs --allow-iphone-mirror and the typed confirmation "
                               "phrase at the keyboard")
        self.backend, self.router = backend, router
        self.observe_fn = observe_fn
        self.capture_fn = capture_fn or backend.capture_window
        self.owned: dict[int, dict] = {}          # window id -> {"pid", "x", "y", "w", "h", "label"}
        self.last_observation: dict | None = None
        self.last_window: int | None = None
        self.last_png: bytes | None = None
        self.gate = ChangeGate()                  # one image turn per changed frame at most
        self.model_calls = 0

    # ---------- ownership ----------
    def discover(self) -> dict[int, dict]:
        """Find the iPhone Mirroring window(s) by the bundle id of the owning process."""
        bundle = self.backend.bundle_id
        wins = owned_iphone_windows(self.backend.cg_windows(), bundle)
        owned = {int(w["id"]): {"pid": int(w["pid"]), "x": float(w["x"]), "y": float(w["y"]),
                                "w": float(w["w"]), "h": float(w["h"]),
                                "label": str(w.get("name") or "iPhone Mirroring")} for w in wins}
        # largest first: the mirrored phone window is the big one (small helper panels come later)
        self.owned = dict(sorted(owned.items(), key=lambda kv: kv[1]["w"] * kv[1]["h"], reverse=True))
        return dict(self.owned)

    def is_allowed(self, window_id: int) -> bool:
        return int(window_id) in self.owned

    # ---------- observation (pictures only) ----------
    def observe(self, window_id: int | None = None) -> dict:
        if not self.owned:
            self.discover()
        wid = int(window_id) if window_id is not None else (self.last_window if self.last_window in self.owned
                                                             else next(iter(self.owned), None))
        if wid is None or not self.is_allowed(wid):
            return {"app": "iPhone Mirroring", "elements": {},
                    "text": "No iPhone Mirroring window is open. Open it by hand at the keyboard."}
        png = self.capture_fn(wid)
        if png is None:
            return {"app": "iPhone Mirroring", "elements": {}, "text": "The mirrored window could not be captured."}
        if not self.gate.changed(png) and self.last_observation is not None:
            return dict(self.last_observation)    # unchanged frame: no model call
        self.last_window, self.last_png = wid, png
        if self.observe_fn is None:
            from .screenshot import observe_image
            self.observe_fn = observe_image
        self.model_calls += 1
        obs = self.observe_fn(self.router, png, hint="iPhone home screen")
        # phone apps that must never be touched are not offered as targets
        obs = dict(obs)
        obs["elements"] = {r: l for r, l in (obs.get("elements") or {}).items() if not phone_app_forbidden(l)}
        obs["picture"] = True
        self.last_observation = obs
        return obs

    # ---------- acting (coordinates only, inside the owned window) ----------
    def _point(self, label: str) -> tuple[float, float]:
        m = _COORD.search(label or "")
        if not m:
            raise RuntimeError("refused: the element has no coordinates in the picture")
        return self._picture_point(float(m.group(1)), float(m.group(2)), self._owned_target())

    def _picture_point(self, px: float, py: float, w: dict) -> tuple[float, float]:
        """Picture pixel coordinates -> window-relative points (Retina: the PNG is larger than the
        window in points). Refuses a point outside the owned window."""
        scale = 1.0
        size = _png_size(self.last_png or b"")
        if size and size[0] > 0 and w["w"] > 0:
            scale = w["w"] / float(size[0])
        x, y = px * scale, py * scale
        if not (0 <= x <= w["w"] and 0 <= y <= w["h"]):
            raise RuntimeError("refused: the point is outside the iPhone Mirroring window")
        return x, y

    _PIXEL_PAIR = re.compile(r"^\s*(-?\d+)\s*,\s*(-?\d+)\s*$")

    def _drag_token(self, token: str, w: dict) -> tuple[float, float]:
        """A drag endpoint: "#N" (an element of the last picture) or "x,y" (picture pixels)."""
        token = (token or "").strip()
        m = self._PIXEL_PAIR.match(token)
        if m:
            return self._picture_point(float(m.group(1)), float(m.group(2)), w)
        if token.startswith("#"):
            label = (self.last_observation or {}).get("elements", {}).get(token)
            if label is None:
                raise RuntimeError(f"no element {token} on screen")
            if phone_app_forbidden(label):
                raise RuntimeError(f"refused: {label!r} is a banking, wallet, password or payment app")
            return self._point(label)
        raise RuntimeError(f"refused: drag needs #N or x,y points, got {token!r}")

    def swipe(self, x1: float, y1: float, x2: float, y2: float) -> None:
        """A hardware-level drag/swipe between two window-relative points, both inside the owned
        window; the backend confirms the window is owned and frontmost before any event is posted."""
        w = self._owned_target()
        if not (0 <= x1 <= w["w"] and 0 <= y1 <= w["h"] and 0 <= x2 <= w["w"] and 0 <= y2 <= w["h"]):
            raise RuntimeError("refused: the swipe point is outside the iPhone Mirroring window")
        hd = getattr(self.backend, "hardware_drag", None)
        if hd is None:
            raise RuntimeError("refused: hardware drag is not available on this backend")
        pid = int(w["pid"])
        hd(pid, w["x"] + x1, w["y"] + y1, w["x"] + x2, w["y"] + y2,
           frame=(w["x"], w["y"], w["w"], w["h"]), owned=True)

    def _scroll(self, direction: str) -> None:
        """`scroll down` swipes the finger up (shows lower items); `scroll up` the reverse."""
        d = (direction or "").strip().lower()
        if d not in ("up", "down"):
            raise RuntimeError(f"refused: scroll on the phone only goes up or down, not {direction!r}")
        w = self._owned_target()
        cx = w["w"] / 2.0
        lo, hi = w["h"] * 0.28, w["h"] * 0.72
        if d == "down":
            self.swipe(cx, hi, cx, lo)
        else:
            self.swipe(cx, lo, cx, hi)

    def _back(self) -> None:
        """`press back`: a swipe from the left edge to the right (the iPhone back gesture)."""
        w = self._owned_target()
        self.swipe(max(2.0, w["w"] * 0.02), w["h"] / 2.0, w["w"] * 0.6, w["h"] / 2.0)

    def click(self, x: float, y: float) -> None:
        w = self.owned.get(self.last_window or -1)
        if w is None:
            raise RuntimeError("refused: no owned iPhone Mirroring window")
        if not (0 <= x <= w["w"] and 0 <= y <= w["h"]):
            raise RuntimeError("refused: the point is outside the iPhone Mirroring window")
        pid = int(w["pid"])
        hw = getattr(self.backend, "hardware_click", None)
        if hw is not None:
            # Part F1: iPhone Mirroring ignores clicks posted to its process; post at the HID tap
            # after confirming the mirrored window is frontmost and the point is inside its frame.
            hw(pid, w["x"] + x, w["y"] + y, frame=(w["x"], w["y"], w["w"], w["h"]), owned=True)
        else:
            self.backend.post_click(pid, w["x"] + x, w["y"] + y)

    def _owned_target(self) -> dict:
        if not self.owned:
            self.discover()
        w = self.owned.get(self.last_window if self.last_window in self.owned else next(iter(self.owned), None))
        if w is None:
            raise RuntimeError("refused: no owned iPhone Mirroring window")
        return w

    def _send_key(self, keycode: int, flags: int = 0) -> None:
        w = self._owned_target()
        pid = int(w["pid"])
        hw = getattr(self.backend, "hardware_key", None)
        if hw is not None:
            hw(pid, keycode, flags, owned=True)
        else:
            self.backend.post_key(pid, keycode, flags)

    def _press(self, keys: str) -> None:
        """`press home` (Command-1), `press switcher` (Command-2), `press back` (a swipe from the
        left edge), or an allowed phone chord."""
        from .mac_ax import chord_key
        keys = (keys or "").strip().lower()
        if keys == "back":
            self._back()
            return
        keys = PHONE_PRESS.get(keys, keys)
        if not chord_allowed(keys, "iphone"):
            raise RuntimeError(f"refused: {keys!r} is not allowed on the phone (home, switcher or cmd+3)")
        kc = chord_key(keys)
        if kc is None:
            raise RuntimeError(f"refused: unsupported phone key {keys!r}")
        self._send_key(kc[0], kc[1])

    def _open_app(self, name: str) -> None:
        """Spotlight (Command-3), the app name typed key by key, Return. Refused before any key
        is sent for forbidden, too-long or malformed names."""
        from .mac_ax import text_key
        reason = phone_open_refusal(name)
        if reason is not None:
            raise RuntimeError(f"refused: {reason}")
        if not chord_allowed("cmd+3", "iphone") or not chord_allowed("return", "iphone"):
            raise RuntimeError("refused: phone chords are not allowed")
        keys = []
        for ch in name:
            tk = text_key(ch)
            if tk is None:
                raise RuntimeError(f"refused: cannot type {ch!r} on the phone")
            keys.append(tk)
        self._press("cmd+3")
        for kc, flags in keys:
            self._send_key(kc, flags)
        self._press("return")

    def act(self, cmd: Command) -> None:
        v = cmd.verb
        if v in ("wait", "done"):
            return
        if v == "scroll":
            self._scroll(cmd.target or "")
            return
        if v == "drag":
            w = self._owned_target()
            x1, y1 = self._drag_token(cmd.target or "", w)
            x2, y2 = self._drag_token(cmd.text or "", w)
            self.swipe(x1, y1, x2, y2)
            return
        if v == "click" or v in ("send", "delete", "pay"):
            label = (self.last_observation or {}).get("elements", {}).get(cmd.target or "")
            if label is None:
                raise RuntimeError(f"no element {cmd.target} on screen")
            if phone_app_forbidden(label):
                raise RuntimeError(f"refused: {label!r} is a banking, wallet, password or payment app")
            x, y = self._point(label)
            self.click(x, y)
            return
        if v == "press":
            self._press(cmd.target or "")
            return
        if v == "open":
            self._open_app(cmd.target or "")
            return
        if v == "type":
            raise RuntimeError("refused: type is not allowed on the phone; use open \"<app name>\"")
        raise RuntimeError(f"refused: iPhone Mirroring is picture-only; {v!r} is not available")

    def reset(self) -> None:
        """Start a new task clean: forget the last frame so the next capture is read."""
        self.gate.reset()
        self.last_observation = None
        self.last_png = None

    def close(self) -> None:
        """Never quits iPhone Mirroring (this session did not launch it); forgets the window."""
        self.owned.clear()
        self.last_observation = None
        self.last_window = None
        self.last_png = None
        self.gate.reset()
