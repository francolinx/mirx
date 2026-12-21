"""Voice to keys (part F3), test window only.

Each spoken command word presses its key once straight from the partial transcript, using a
per-app word list in `config/keys.toml`. No model call. A tap holds 30 ms (press, sleep, release).
The helper switches itself off after 10 idle minutes.

Keys go only to a test window this helper launched itself; if the focused window is not that
window, or its process is no longer the allow-listed test app, the press is refused. Dota 2 and
Steam are refused by name and are not on the list. Allowing voice-to-keys in a local bot match is
the operator's decision, not the builder's.
"""

from __future__ import annotations

import os
import pathlib
import subprocess
import time

from ..paths import config_dir
from .linux import _KEYS

ROOT = pathlib.Path(__file__).resolve().parents[3]
KEYS_CONFIG_DEFAULT = config_dir() / "keys.toml"
TEST_WINDOW_APPS = ("gedit", "gnome-calculator")
FORBIDDEN_APP_WORDS = ("dota", "steam", "csgo", "counter-strike")


def _toml_load(path: str | pathlib.Path) -> dict:
    try:
        import tomllib
    except ModuleNotFoundError:  # pragma: no cover - Python < 3.11
        import tomli as tomllib  # type: ignore
    with open(path, "rb") as fh:
        return tomllib.load(fh)


def app_is_forbidden(app: str) -> bool:
    norm = "".join(ch for ch in str(app or "").lower() if ch.isalnum() or ch == " ")
    norm = " ".join(norm.split())
    return any(word in norm for word in FORBIDDEN_APP_WORDS)


def validate_key(key: str) -> str:
    """A tap key is one lowercase letter/digit or a named non-modifier key."""
    k = str(key or "").strip().lower()
    if len(k) == 1 and k.isalnum():
        return k
    if k in _KEYS and k not in ("ctrl", "control", "shift", "alt"):
        return k
    raise ValueError(f"refused: key {key!r} is not a single key or named non-modifier key")


def load_word_lists(path: str | pathlib.Path = KEYS_CONFIG_DEFAULT) -> dict[str, dict[str, str]]:
    data = _toml_load(path)
    apps_raw = data.get("apps") if isinstance(data, dict) else None
    if not isinstance(apps_raw, dict):
        raise ValueError(f"{path} has no [apps.<name>] tables")
    out: dict[str, dict[str, str]] = {}
    for app, words in apps_raw.items():
        if not isinstance(words, dict):
            continue
        clean: dict[str, str] = {}
        for word, key in words.items():
            w = str(word).strip().lower()
            if not w:
                continue
            try:
                clean[w] = validate_key(key)
            except ValueError:
                continue                      # unsafe key entry is ignored, never sent
        out[str(app).strip().lower()] = clean
    return out


class X11TestWindowSender:
    """Real backend: launches a test app (gedit by default) as our own process, checks the X11
    focused window belongs to that pid, and sends a press/hold/release tap through pyatspi's
    synthetic X11 key events."""

    def __init__(self, agent=None):
        self.agent = agent
        self.pid: int | None = None
        self.exe: str | None = None

    def launch(self, app: str) -> int:
        if app not in TEST_WINDOW_APPS:
            raise RuntimeError(f"refused: {app!r} is not a test window app")
        from .linux import LinuxAgent
        self.agent = LinuxAgent(allowed_apps=(app,))
        pid = self.agent.launch(app)
        self.pid, self.exe = pid, app
        return pid

    @staticmethod
    def focused_pid() -> int | None:
        """The pid of whatever X11 window currently has focus (None if it cannot be read)."""
        from .linux import _xprop
        import re
        active = _xprop(["-root", "_NET_ACTIVE_WINDOW"])
        m = re.search(r"#\s*(0x[0-9a-fA-F]+)", active)
        if not m:
            return None
        owner = _xprop(["-id", m.group(1), "_NET_WM_PID"])
        pm = re.search(r"=\s*(\d+)", owner)
        return int(pm.group(1)) if pm else None

    def owned_exe_ok(self, pid: int) -> bool:
        try:
            exe = os.path.basename(os.readlink(f"/proc/{pid}/exe"))
        except OSError:
            return False
        return exe == self.exe

    def press(self, pid: int, key: str, hold_ms: int = 30) -> None:
        session = os.environ.get("XDG_SESSION_TYPE", "").lower()
        if not os.environ.get("DISPLAY") or session == "wayland":
            raise RuntimeError("refused: synthetic keys are used only on X11")
        code = _KEYS.get(validate_key(key))
        if not code:
            raise RuntimeError(f"refused: unsupported key {key!r}")
        import pyatspi  # type: ignore
        pyatspi.Registry.generateKeyboardEvent(code, None, pyatspi.KEY_PRESS)
        try:
            time.sleep(max(0.001, hold_ms / 1000.0))
        finally:
            pyatspi.Registry.generateKeyboardEvent(code, None, pyatspi.KEY_RELEASE)

    def close(self) -> None:
        if self.agent is not None:
            try:
                self.agent.close()
            finally:
                self.agent = None
                self.pid = None


class VoiceKeys:
    """Maps spoken command words from the partial transcript to key taps on our test window."""

    def __init__(self, word_lists: dict[str, dict[str, str]], app: str = "gedit", sender=None,
                 tap_ms: int = 30, idle_timeout_s: float = 600.0, now=None, pid: int | None = None,
                 launch: bool = True):
        self.app = str(app or "").strip().lower()
        if app_is_forbidden(self.app):
            raise RuntimeError(f"refused: {app!r} is not allowed for voice-to-keys")
        if self.app not in TEST_WINDOW_APPS:
            raise RuntimeError(f"refused: {app!r} is not a test window app ({', '.join(TEST_WINDOW_APPS)})")
        if self.app not in word_lists:
            raise RuntimeError(f"refused: no word list for {app!r} in config/keys.toml")
        self.words = dict(word_lists[self.app])
        self.sender = sender if sender is not None else X11TestWindowSender()
        self.tap_ms = int(tap_ms)
        self.idle_timeout_s = float(idle_timeout_s)
        self.now = now or time.monotonic
        self.pid = pid if pid is not None else (self.sender.launch(self.app) if launch else None)
        self.active = True
        self.last_activity = self.now()
        self._prev_tokens: list[str] = []
        self.pressed: list[dict] = []
        self.refusals: list[str] = []

    # ---- lifecycle ----
    def check_idle(self) -> bool:
        """Switch off after idle_timeout_s without a spoken command word."""
        if self.active and self.now() - self.last_activity >= self.idle_timeout_s:
            self.active = False
        return self.active

    def stop(self) -> None:
        self.active = False

    def close(self) -> None:
        self.stop()
        if self.sender is not None:
            self.sender.close()

    # ---- transcript handling ----
    @staticmethod
    def _tokens(text: str) -> list[str]:
        return [t for t in "".join(ch.lower() if (ch.isalnum() or ch == "'") else " " for ch in str(text or "")).split() if t]

    def reset_utterance(self) -> None:
        """Call when the recognizer marks the utterance final; the next words start fresh."""
        self._prev_tokens = []

    def _owned_and_focused(self) -> bool:
        if self.pid is None:
            return False
        if hasattr(self.sender, "owned_exe_ok") and not self.sender.owned_exe_ok(self.pid):
            return False
        return self.sender.focused_pid() == self.pid

    def press_word(self, word: str) -> dict | None:
        """Press the key for one spoken word. Refuses unless our test window has focus."""
        if not self.check_idle():
            return None
        key = self.words.get(str(word).strip().lower())
        if not key:
            return None
        if not self._owned_and_focused():
            raise RuntimeError("refused: the focused window is not the test window this helper launched")
        self.sender.press(self.pid, key, self.tap_ms)
        self.last_activity = self.now()
        entry = {"at": round(time.time(), 3), "word": str(word).lower(), "key": key, "pid": self.pid}
        self.pressed.append(entry)
        return entry

    def feed_partial(self, partial: str) -> list[dict]:
        """Consume a partial transcript (cumulative); press each new command word once."""
        if not self.check_idle():
            return []
        tokens = self._tokens(partial)
        if not tokens:
            return []
        # cumulative partial: process only words past the prefix shared with the previous partial.
        # A revised partial ("jump ju" -> "jump jump") shares a prefix, so the shared words are not
        # pressed again; a wholly new utterance shares none and is pressed from the start.
        shared = 0
        if self._prev_tokens:
            for a, b in zip(self._prev_tokens, tokens):
                if a != b:
                    break
                shared += 1
        new_tokens = tokens[shared:]
        self._prev_tokens = tokens
        out = []
        for word in new_tokens:
            if word not in self.words:
                continue
            try:
                entry = self.press_word(word)
            except RuntimeError as exc:
                self.refusals.append(str(exc))
                continue
            if entry is not None:
                out.append(entry)
        return out

    def status(self) -> dict:
        return {
            "app": self.app, "active": self.active, "pid": self.pid,
            "focused": self.sender.focused_pid() if self.sender is not None else None,
            "pressed": len(self.pressed), "refusals": len(self.refusals),
            "idle_remaining_s": (max(0.0, self.idle_timeout_s - (self.now() - self.last_activity))
                                 if self.active else 0.0),
            "tap_ms": self.tap_ms,
        }
