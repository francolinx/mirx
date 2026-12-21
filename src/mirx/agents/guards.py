"""System-neutral guards shared by every machine agent (CONTRACT section 5).

- save_path_allowed: a file dialog may confirm only an absolute path that resolves inside runs/.
- literal_keys: escape pywinauto key codes so dialog text is typed exactly as checked.
- chord_allowed(keys, system): one refusal table per system for system-level key chords.
- system_chord(keys, system): True only for a system-level key or chord (OS key, task switch,
  launcher, lock, screenshot, virtual-terminal switch), for callers that allow in-game keys.

The Windows agent imports these under its old names; the mac and linux agents use them too.
"""

from __future__ import annotations

import os
import pathlib
import threading

RUNS_DIR = pathlib.Path(__file__).resolve().parents[3] / "runs"


def literal_keys(text: str) -> str:
    """Escape pywinauto key codes so text is typed exactly as checked ({ENTER}, ~, +, ^, %, ( ) are literal)."""
    return "".join("{" + ch + "}" if ch in "{}~+^%()[]" else ch for ch in text.replace("\n", " "))


def save_path_allowed(text: str, root: pathlib.Path | None = None) -> bool:
    """A file dialog may confirm only an absolute path that resolves inside root (runs/)."""
    if root is None:
        root = RUNS_DIR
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

# Linux: Super in any combination, Alt+Tab, Alt+F2, Alt+F4, Ctrl+Alt+T, Ctrl+Alt+Delete, Ctrl+Alt+arrows,
# Ctrl+Alt+F1..F12 (virtual terminal switch), Ctrl+Alt+Backspace (X server kill on old configs).
_LINUX_OS_KEYS = {"super", "meta", "win", "windows", "cmd"}
_LINUX_OS_CHORDS = {
    frozenset({"alt", "tab"}), frozenset({"alt", "f2"}), frozenset({"alt", "f4"}),
    frozenset({"ctrl", "alt", "t"}), frozenset({"ctrl", "alt", "delete"}),
    frozenset({"ctrl", "alt", "up"}), frozenset({"ctrl", "alt", "down"}), frozenset({"ctrl", "alt", "left"}),
    frozenset({"ctrl", "alt", "right"}), frozenset({"ctrl", "esc"}),
    frozenset({"ctrl", "alt", "backspace"}),
    *[frozenset({"ctrl", "alt", f"f{n}"}) for n in range(1, 13)],
}
# Explicit in-app chords only: save, copy, paste, undo/redo, select all, new document, close window.
_LINUX_IN_APP_CHORDS = {
    frozenset({"ctrl", "s"}), frozenset({"ctrl", "c"}), frozenset({"ctrl", "v"}), frozenset({"ctrl", "z"}),
    frozenset({"ctrl", "shift", "z"}), frozenset({"ctrl", "a"}), frozenset({"ctrl", "n"}), frozenset({"ctrl", "w"}),
    frozenset({"ctrl", "f"}), frozenset({"ctrl", "shift", "s"}),
    frozenset({"ctrl", "o"}), frozenset({"ctrl", "l"}),   # open file; location entry in a GTK file chooser
}

# iPhone Mirroring (the mirrored phone lane): exactly Home, App Switcher, Spotlight and Return.
_IPHONE_ALLOWED = {
    frozenset({"cmd", "1"}), frozenset({"cmd", "2"}), frozenset({"cmd", "3"}), frozenset({"enter"}),
}

_MODIFIERS = {"ctrl", "control", "mod", "alt", "option", "opt", "shift", "cmd", "command", "meta", "super", "win",
              "lwin", "rwin", "windows", "fn"}


def _parse(keys: str, system: str) -> set[str]:
    aliases = {"control": "ctrl", "escape": "esc", "return": "enter"}
    if system in ("mac", "iphone"):
        aliases.update({"command": "cmd", "meta": "cmd", "super": "cmd", "win": "cmd", "option": "alt", "opt": "alt",
                        "mod": "cmd", "control": "ctrl"})
    else:
        aliases.update({"mod": "ctrl", "option": "alt"})
        if system == "linux":
            aliases.update({"meta": "super", "win": "super", "windows": "super", "cmd": "super"})
    return {aliases.get(p, p) for p in (x.strip().lower() for x in keys.split("+")) if p}


def chord_allowed(keys: str, system: str = "windows") -> bool:
    """True only for a key or in-app chord that stays inside the window the agent launched.

    system is one of "windows", "mac", "linux", "iphone". Anything system-level (task switch,
    launcher, lock, screenshot, window manager, quit) is refused; mac and linux allow only an
    explicit list of in-app chords plus single keys; iphone allows only its own small table.
    """
    system = (system or "windows").lower()
    if system not in ("windows", "mac", "linux", "iphone"):
        return False
    if any(ch in keys for ch in _RAW_CODES):          # raw send_keys codes are never passed through
        return False
    parts = _parse(keys, system)
    if not parts:
        return False
    if system == "windows":
        return not (parts & _WINDOWS_OS_KEYS) and not any(c <= parts for c in _WINDOWS_OS_CHORDS)
    if system == "iphone":
        return parts in _IPHONE_ALLOWED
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


def system_chord(keys: str, system: str = "windows") -> bool:
    """True when a key or chord is system-level (OS key, task switch, launcher, lock, screenshot),
    as opposed to an in-app chord. `system` is one of "windows", "mac", "linux", "iphone"."""
    system = (system or "windows").lower()
    if system not in ("windows", "mac", "linux", "iphone"):
        return True
    parts = _parse(keys, system)
    if not parts:
        return True
    if system == "windows":
        return bool(parts & _WINDOWS_OS_KEYS) or any(c <= parts for c in _WINDOWS_OS_CHORDS)
    if system == "iphone":
        return parts not in _IPHONE_ALLOWED
    if system == "mac":
        return any(c <= parts for c in _MAC_OS_CHORDS) or "fn" in parts
    return bool(parts & _LINUX_OS_KEYS) or any(c <= parts for c in _LINUX_OS_CHORDS)


# ---------- takeover detection (part E1) ----------

class TakeoverWatch:
    """Notices that a person touched the mouse or keyboard, so a running task can pause at once.

    It reads only the event's "injected" flag and the time: never which key, never the text, never where.
    Input injected by Mirx itself carries the injected flag and must not count as a takeover.
    On systems without the low-level hook (not Windows) start() is a no-op and touched() stays False.
    """

    _INJECTED = 0x10          # LLKHF_INJECTED (keyboard) and LLRHF/LLMHF_INJECTED low bit is 0x01; see _flags
    _LLKHF_INJECTED = 0x10
    _LLMHF_INJECTED = 0x01

    def __init__(self):
        self._touched = False
        self._thread = None
        self._stop = threading.Event()
        self._tid = None

    def start(self) -> "TakeoverWatch":
        """Install the low-level mouse and keyboard hooks on Windows (a message-loop thread)."""
        import sys
        if sys.platform != "win32" or self._thread is not None:
            return self
        self._stop.clear()
        self._thread = threading.Thread(target=self._hook_loop, name="mirx-takeover", daemon=True)
        self._thread.start()
        import time
        end = time.time() + 0.5     # the thread sets _tid as soon as its message queue exists
        while self._tid is None and time.time() < end:
            time.sleep(0.005)
        return self

    def stop(self) -> None:
        self._stop.set()
        if self._tid:
            try:
                import ctypes
                ctypes.windll.user32.PostThreadMessageW(self._tid, 0x0012, 0, 0)   # WM_QUIT
            except Exception:  # noqa: BLE001
                pass
        if self._thread is not None:
            self._thread.join(timeout=1.0)
        self._thread, self._tid = None, None

    def touched(self) -> bool:
        return self._touched

    def clear(self) -> None:
        self._touched = False

    def on_flags(self, flags: int, *, mouse: bool = False) -> None:
        """One hook event: a physical (not injected) event sets touched. Only the flag is read."""
        injected = (self._LLMHF_INJECTED if mouse else self._LLKHF_INJECTED) & int(flags)
        if not injected:
            self._touched = True

    # Windows hook plumbing
    def _hook_loop(self) -> None:
        try:
            import ctypes
            from ctypes import wintypes
            user32 = ctypes.WinDLL("user32", use_last_error=True)
            kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
            kernel32.GetCurrentThreadId.restype = wintypes.DWORD
            self._tid = kernel32.GetCurrentThreadId()
            LRESULT = ctypes.c_ssize_t
            HOOKPROC = ctypes.WINFUNCTYPE(LRESULT, ctypes.c_int, wintypes.WPARAM, ctypes.c_ssize_t)
            user32.SetWindowsHookExW.argtypes = [ctypes.c_int, HOOKPROC, ctypes.c_void_p, wintypes.DWORD]
            user32.SetWindowsHookExW.restype = ctypes.c_void_p
            user32.CallNextHookEx.argtypes = [ctypes.c_void_p, ctypes.c_int, wintypes.WPARAM, ctypes.c_ssize_t]
            user32.CallNextHookEx.restype = LRESULT
            user32.UnhookWindowsHookEx.argtypes = [ctypes.c_void_p]
            user32.GetMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), ctypes.c_void_p, wintypes.UINT, wintypes.UINT]
            user32.GetMessageW.restype = ctypes.c_int

            def make_proc(mouse: bool):
                offset = 12 if mouse else 8          # MSLLHOOKSTRUCT.flags / KBDLLHOOKSTRUCT.flags

                def proc(ncode, wparam, lparam):
                    if ncode >= 0 and lparam:
                        try:
                            flags = ctypes.c_uint32.from_address(lparam + offset).value
                            self.on_flags(flags, mouse=mouse)
                        except Exception:  # noqa: BLE001 - never break the hook chain
                            pass
                    return user32.CallNextHookEx(None, ncode, wparam, lparam)
                return HOOKPROC(proc)

            kb, ms = make_proc(False), make_proc(True)
            hk = user32.SetWindowsHookExW(13, kb, None, 0)       # WH_KEYBOARD_LL
            hm = user32.SetWindowsHookExW(14, ms, None, 0)       # WH_MOUSE_LL
            msg = wintypes.MSG()
            while not self._stop.is_set() and user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                pass
            for h in (hk, hm):
                if h:
                    user32.UnhookWindowsHookEx(h)
            _ = (kb, ms)                                         # keep the callbacks alive for the hooks
        except Exception:  # noqa: BLE001 - a missing hook only means no takeover detection
            self._tid = None
