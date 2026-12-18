"""System-neutral guards shared by every machine agent (CONTRACT section 5).

- save_path_allowed: a file dialog may confirm only an absolute path that resolves inside runs/.
- literal_keys: escape pywinauto key codes so dialog text is typed exactly as checked.
- chord_allowed(keys, system): one refusal table per system for system-level key chords.

The Windows agent imports these under its old names; the mac and linux agents use them too.
"""

from __future__ import annotations

import os
import pathlib

RUNS_DIR = pathlib.Path(__file__).resolve().parents[3] / "runs"


def literal_keys(text: str) -> str:
    """Escape pywinauto key codes so text is typed exactly as checked ({ENTER}, ~, +, ^, %, ( ) are literal)."""
    return "".join("{" + ch + "}" if ch in "{}~+^%()[]" else ch for ch in text.replace("\n", " "))


def save_path_allowed(text: str, root: pathlib.Path = RUNS_DIR) -> bool:
    """A file dialog may confirm only an absolute path that resolves inside root (runs/)."""
    text = (text or "").strip().strip('"')
    if not text or not os.path.isabs(text) or text.startswith("\\\\"):
        return False
    try:
        pathlib.Path(text).resolve().relative_to(pathlib.Path(root).resolve())
        return True
    except (ValueError, OSError):
        return False


# ---------- key chords ----------

_RAW_CODES = "{}^%~"                 # pywinauto send_keys codes and modifiers are never passed through

# Windows: no Windows key, task switching, Start menu, Ctrl+Alt+Del / Task Manager.
_WINDOWS_OS_KEYS = {"win", "lwin", "rwin", "windows", "super", "cmd", "meta", "apps"}
_WINDOWS_OS_CHORDS = {
    frozenset({"alt", "tab"}), frozenset({"alt", "esc"}), frozenset({"ctrl", "esc"}),
    frozenset({"ctrl", "alt", "delete"}), frozenset({"ctrl", "shift", "esc"}),
}

# macOS: Cmd+Tab, Cmd+Space, Cmd+Q, Cmd+Option+Esc, Ctrl+Cmd+Q, Ctrl+arrows, Mission Control, screenshots.
_MAC_OS_CHORDS = {
    frozenset({"cmd", "tab"}), frozenset({"cmd", "space"}), frozenset({"cmd", "q"}),
    frozenset({"cmd", "alt", "esc"}), frozenset({"ctrl", "cmd", "q"}),
    frozenset({"ctrl", "up"}), frozenset({"ctrl", "down"}), frozenset({"ctrl", "left"}), frozenset({"ctrl", "right"}),
    frozenset({"ctrl", "up", "down"}), frozenset({"fn", "up"}), frozenset({"fn", "down"}),
    frozenset({"cmd", "m"}), frozenset({"cmd", "h"}), frozenset({"cmd", "shift", "3"}),
    frozenset({"cmd", "shift", "4"}), frozenset({"cmd", "shift", "5"}), frozenset({"cmd", "ctrl", "shift", "3"}),
    frozenset({"cmd", "ctrl", "shift", "4"}),
}
# Explicit in-app chords only: save, copy, paste, undo/redo, select all, new document, close window.
_MAC_IN_APP_CHORDS = {
    frozenset({"cmd", "s"}), frozenset({"cmd", "c"}), frozenset({"cmd", "v"}), frozenset({"cmd", "z"}),
    frozenset({"cmd", "shift", "z"}), frozenset({"cmd", "a"}), frozenset({"cmd", "n"}), frozenset({"cmd", "w"}),
    frozenset({"cmd", "f"}), frozenset({"cmd", "shift", "s"}),
}

# Linux: Super in any combination, Alt+Tab, Alt+F2, Alt+F4, Ctrl+Alt+T, Ctrl+Alt+Delete, Ctrl+Alt+arrows.
_LINUX_OS_KEYS = {"super", "meta", "win", "windows", "cmd"}
_LINUX_OS_CHORDS = {
    frozenset({"alt", "tab"}), frozenset({"alt", "f2"}), frozenset({"alt", "f4"}),
    frozenset({"ctrl", "alt", "t"}), frozenset({"ctrl", "alt", "delete"}),
    frozenset({"ctrl", "alt", "up"}), frozenset({"ctrl", "alt", "down"}), frozenset({"ctrl", "alt", "left"}),
    frozenset({"ctrl", "alt", "right"}), frozenset({"ctrl", "esc"}),
}
# Explicit in-app chords only: save, copy, paste, undo/redo, select all, new document, close window.
_LINUX_IN_APP_CHORDS = {
    frozenset({"ctrl", "s"}), frozenset({"ctrl", "c"}), frozenset({"ctrl", "v"}), frozenset({"ctrl", "z"}),
    frozenset({"ctrl", "shift", "z"}), frozenset({"ctrl", "a"}), frozenset({"ctrl", "n"}), frozenset({"ctrl", "w"}),
    frozenset({"ctrl", "f"}), frozenset({"ctrl", "shift", "s"}),
    frozenset({"ctrl", "o"}), frozenset({"ctrl", "l"}),   # open file; location entry in a GTK file chooser
}

_MODIFIERS = {"ctrl", "control", "mod", "alt", "option", "opt", "shift", "cmd", "command", "meta", "super", "win",
              "lwin", "rwin", "windows", "fn"}


def _parse(keys: str, system: str) -> set[str]:
    aliases = {"control": "ctrl", "escape": "esc", "return": "enter"}
    if system == "mac":
        aliases.update({"command": "cmd", "meta": "cmd", "super": "cmd", "win": "cmd", "option": "alt", "opt": "alt",
                        "mod": "cmd", "control": "ctrl"})
    else:
        aliases.update({"mod": "ctrl", "option": "alt"})
        if system == "linux":
            aliases.update({"meta": "super", "win": "super", "windows": "super", "cmd": "super"})
    return {aliases.get(p, p) for p in (x.strip().lower() for x in keys.split("+")) if p}


def chord_allowed(keys: str, system: str = "windows") -> bool:
    """True only for a key or in-app chord that stays inside the window the agent launched.

    system is one of "windows", "mac", "linux". Anything system-level (task switch, launcher, lock,
    screenshot, window manager, quit) is refused; mac and linux allow only an explicit list of
    in-app chords plus single keys.
    """
    system = (system or "windows").lower()
    if system not in ("windows", "mac", "linux"):
        return False
    if any(ch in keys for ch in _RAW_CODES):          # raw send_keys codes are never passed through
        return False
    parts = _parse(keys, system)
    if not parts:
        return False
    if system == "windows":
        return not (parts & _WINDOWS_OS_KEYS) and not any(c <= parts for c in _WINDOWS_OS_CHORDS)
    if system == "mac":
        if any(c <= parts for c in _MAC_OS_CHORDS) or "fn" in parts:
            return False
        if len(parts) == 1:
            return True
        return parts in _MAC_IN_APP_CHORDS
    # linux
    if parts & _LINUX_OS_KEYS or any(c <= parts for c in _LINUX_OS_CHORDS):
        return False
    if len(parts) == 1:
        return True
    return parts in _LINUX_IN_APP_CHORDS
