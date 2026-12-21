"""Linux agent: the AT-SPI accessibility tree of a window this agent launched itself.

Same allow-list design as the Windows and macOS agents: only windows launched by this agent
(tracked by process id) from an allow-list of apps may be observed or acted on. The allow-list is
the text editor (gedit) and the calculator (gnome-calculator), nothing else.

Actions prefer the AT-SPI interfaces (Action for buttons, EditableText for text fields) so they work
on X11 and Wayland. Synthetic key events (pyatspi's XTest bridge) are a last resort: only on X11,
only for the in-app chords allowed by `guards.chord_allowed(keys, "linux")`, and only while the
owned window is the active one, re-checked immediately before the keys are sent.

File dialogs (GTK file chooser, in the same process as the editor) may only confirm a path inside
runs/; the path is typed literally by setting the field's text directly.

Setup: docs/SETUP_SPARK.md.
"""

from __future__ import annotations

import io
import os
import pathlib
import re
import signal
import struct
import subprocess
import time

from ..commands import Command
from .guards import RUNS_DIR, chord_allowed, save_path_allowed


def _x11_activate_pid(pid: int) -> bool:
    """Ask the X11 window manager to activate a top-level window whose _NET_WM_PID is exactly `pid`
    (a process this agent launched). AT-SPI grabFocus focuses a widget inside an app but does not
    raise the window under GNOME/Mutter; after a file dialog closes the window can be left inactive,
    which then refuses the next in-app chord. Fails closed: no window with another pid is touched."""
    if not os.environ.get("DISPLAY") or os.environ.get("XDG_SESSION_TYPE", "").lower() == "wayland":
        return False
    try:
        import ctypes
        from ctypes import (POINTER, Structure, Union, byref, c_char_p, c_int, c_long, c_ubyte,
                            c_uint, c_ulong, c_void_p)
    except ImportError:
        return False
    try:
        class _ClientMessage(Structure):
            _fields_ = [("type", c_int), ("serial", c_ulong), ("send_event", c_int),
                        ("display", c_void_p), ("window", c_ulong), ("message_type", c_ulong),
                        ("format", c_int), ("data", c_long * 5)]

        class _Event(Union):
            _fields_ = [("xclient", _ClientMessage), ("pad", c_long * 24)]

        x11 = ctypes.CDLL("libX11.so.6")
        x11.XOpenDisplay.restype = c_void_p
        x11.XOpenDisplay.argtypes = [c_char_p]
        x11.XDefaultRootWindow.restype = c_ulong
        x11.XDefaultRootWindow.argtypes = [c_void_p]
        x11.XInternAtom.restype = c_ulong
        x11.XInternAtom.argtypes = [c_void_p, c_char_p, c_int]
        x11.XQueryTree.argtypes = [c_void_p, c_ulong, POINTER(c_ulong), POINTER(c_ulong),
                                   POINTER(POINTER(c_ulong)), POINTER(c_uint)]
        x11.XGetWindowProperty.argtypes = [c_void_p, c_ulong, c_ulong, c_long, c_long, c_int,
                                           c_ulong, POINTER(c_ulong), POINTER(c_int),
                                           POINTER(c_ulong), POINTER(c_ulong), POINTER(POINTER(c_ubyte))]
        x11.XSendEvent.argtypes = [c_void_p, c_ulong, c_int, c_long, POINTER(_Event)]
        x11.XFlush.argtypes = [c_void_p]
        x11.XSync.argtypes = [c_void_p, c_int]
        x11.XFree.argtypes = [c_void_p]
        x11.XCloseDisplay.argtypes = [c_void_p]
        dpy = x11.XOpenDisplay(None)
        if not dpy:
            return False
        try:
            root = x11.XDefaultRootWindow(dpy)
            pid_atom = x11.XInternAtom(dpy, b"_NET_WM_PID", 0)
            active_atom = x11.XInternAtom(dpy, b"_NET_ACTIVE_WINDOW", 0)
            cardinal = x11.XInternAtom(dpy, b"CARDINAL", 0)
            r_ret, p_ret = c_ulong(), c_ulong()
            children = POINTER(c_ulong)()
            n = c_uint(0)
            if not x11.XQueryTree(dpy, root, byref(r_ret), byref(p_ret), byref(children), byref(n)):
                return False
            sent = False
            for i in range(n.value):
                win = children[i]
                atype, afmt = c_ulong(), c_int()
                nitems, after = c_ulong(), c_ulong()
                prop = POINTER(c_ubyte)()
                ok = x11.XGetWindowProperty(dpy, win, pid_atom, 0, 1, 0, cardinal, byref(atype),
                                            byref(afmt), byref(nitems), byref(after), byref(prop))
                if ok == 0 and prop:
                    try:
                        if nitems.value >= 1 and ctypes.cast(prop, POINTER(c_ulong))[0] == pid:
                            ev = _Event()
                            ev.xclient.type = 33            # ClientMessage
                            ev.xclient.window = win
                            ev.xclient.message_type = active_atom
                            ev.xclient.format = 32
                            ev.xclient.data[0] = 2          # source: pager (focus stealing allowed)
                            ev.xclient.data[1] = 0          # CurrentTime
                            x11.XSendEvent(dpy, root, 0, 0x180000, byref(ev))
                            sent = True
                    finally:
                        x11.XFree(prop)
            if children:
                x11.XFree(children)
            if sent:
                x11.XSync(dpy, 0)
                x11.XFlush(dpy)
            return sent
        finally:
            x11.XCloseDisplay(dpy)
    except Exception:  # noqa: BLE001 - X11 unavailable: the caller falls back to AT-SPI only
        return False

# The allow-list: the text editor and the calculator, nothing else.
ALLOWED_APPS = {
    "gedit": "gedit",
    "text editor": "gedit",
    "gnome-calculator": "gnome-calculator",
    "calculator": "gnome-calculator",
}
DEFAULT_ALLOWED = ("gedit", "gnome-calculator")

# Same role words as the Windows agent so the planner prompt works unchanged.
ROLE_MAP = {
    "push button": "Button", "toggle button": "Button", "entry": "Textbox", "text": "Textbox",
    "label": "Text", "link": "Link", "menu item": "MenuItem", "check box": "CheckBox",
    "radio button": "RadioButton", "combo box": "ComboBox", "list item": "ListItem",
    "tree item": "TreeItem", "slider": "Slider", "page tab": "TabItem", "spin button": "Spinner",
    "table cell": "DataItem",
}
DIALOG_ROLES = ("file chooser", "dialog", "alert")
DECISION_BUTTONS = {"save", "cancel", "open", "no", "yes", "ok", "don't save", "discard", "replace"}
# Pure navigation in a file dialog: never confirms. ctrl+l only reveals the location entry.
# Kept consistent with chord_allowed: a key the system guard refuses is not a safe dialog key.
_DIALOG_NAV_KEYS = {"esc", "escape", "tab", "shift+tab", "up", "down", "left", "right", "home", "end",
                    "ctrl+l"}
SAFE_DIALOG_KEYS = {k for k in _DIALOG_NAV_KEYS if chord_allowed(k, "linux")}

# Calculator keys: character -> (shift?, X11 keycode), for `type #N "17+25="` like on Windows.
_CALC_KEYS = {
    **{str(d): (False, 10 + (d - 1 if d else 9)) for d in range(10)},
    ".": (False, 60), "=": (False, 21), "-": (False, 20), "+": (True, 21), "*": (True, 17),
    "(": (True, 18), ")": (True, 19), "%": (True, 14), "/": (False, 61),
}
_CALC_ALLOWED = set(_CALC_KEYS) | {" "}

# X11 keycodes (evdev + 8) for the in-app chords the guard allows.
_MODS = {"ctrl": 37, "control": 37, "shift": 50, "alt": 64}
_KEYS = {
    "enter": 36, "return": 36, "tab": 23, "esc": 9, "escape": 9, "backspace": 22, "delete": 119,
    "up": 111, "down": 116, "left": 113, "right": 114, "home": 110, "end": 115, "space": 65,
    **dict(zip("abcdefghijklmnopqrstuvwxyz",
               (38, 56, 54, 40, 26, 41, 42, 43, 31, 44, 45, 46, 58, 57, 32, 33, 24, 27, 39,
                28, 30, 55, 25, 53, 29, 52))),
    **{str(d): 10 + (d - 1 if d else 9) for d in range(10)},
}


def _clean(node: dict, max_elements: int = 120, dialog: bool = False, refs: dict | None = None) -> dict:
    """Convert a recorded or live AT-SPI tree into the Mirx observation
    {"app", "elements": {"#1": "Button: Save"}, "text"}. Non-showing subtrees are skipped; in a
    file dialog only the file-name field and the decision buttons are exposed."""
    elements: dict[str, str] = {}
    texts: list[str] = []
    dialog_info: dict = {"file_name_field": None, "buttons": {}}

    def walk(node: dict, parent_role: str | None = None, root: bool = False) -> None:
        if len(elements) >= max_elements:
            return
        if not root and node.get("showing") is False:
            return
        raw_role = str(node.get("role", "")).lower()
        name = str(node.get("name") or "").strip()
        value = node.get("value")
        if dialog:
            if raw_role in ("text", "entry") and node.get("editable", True):
                # The one editable field of a file dialog, labelled unmistakably for the planner.
                label = "Textbox: File name (only text field here - type the full path inside runs/ here)"
                if value not in (None, ""):
                    label += f" [{str(value)[:60]}]"
                ref = f"#{len(elements) + 1}"
                elements[ref] = label
                if dialog_info["file_name_field"] is None:
                    dialog_info["file_name_field"] = ref
                if refs is not None:
                    refs[ref] = node.get("_acc")
            elif raw_role == "push button" and name.lower() in DECISION_BUTTONS:
                # Non-text controls in a file dialog: marked as buttons so nobody types into them.
                ref = f"#{len(elements) + 1}"
                elements[ref] = f"Button: {name[:60]} (dialog button - click, not a text field)"
                dialog_info["buttons"][name[:60]] = ref
                if refs is not None:
                    refs[ref] = node.get("_acc")
            for child in node.get("children") or []:
                walk(child, raw_role)
            return
        role = ROLE_MAP.get(raw_role)
        if role == "Text":
            if name and parent_role != "Button":
                texts.append(name)
        elif role:
            if not name and role != "Textbox":
                pass
            else:
                label = f"{role}: {name[:60]}" if name else f"{role}: <unnamed>"
                if role == "Textbox" and value not in (None, ""):
                    val = str(value)
                    # A named field keeps " = value" (the planner prompt's convention); an unnamed
                    # document/display shows its value in brackets so "=" stays the calculator's key.
                    label += (f" = {val[:60]}" if name else f" [{val[:60]}]")
                    if val.strip():
                        texts.append(val[:200])
                ref = f"#{len(elements) + 1}"
                elements[ref] = label
                if refs is not None:
                    refs[ref] = node.get("_acc")
        for child in node.get("children") or []:
            walk(child, role or raw_role)

    walk(node, root=True)
    app = node.get("app") or node.get("name") or "App"
    text = (node.get("name") or "") + "\n" + "\n".join(dict.fromkeys(texts))[:1500]
    out = {"app": app, "elements": elements, "text": text}
    if dialog:
        hint = ("FILE DIALOG: type the full path inside runs/ into the file-name Textbox, then click "
                "the Save or Open Button. Buttons are not text fields: never use type on a Button.")
        out["text"] = (text + "\n" + hint).strip()
        out["dialog"] = {"kind": "file_dialog", "file_name_field": dialog_info["file_name_field"],
                         "buttons": dict(dialog_info["buttons"]), "hint": hint}
    return out


def annotate_gedit_document(obs: dict) -> dict:
    """Make gedit's unnamed document Textbox unmistakable: it is the editable text field, and
    replacing all of its text needs ctrl+a first (otherwise typed text is inserted beside the old)."""
    for ref, label in list(obs.get("elements", {}).items()):
        if label.startswith("Textbox: <unnamed>"):
            obs["elements"][ref] = label.replace(
                "Textbox: <unnamed>",
                "Textbox: <unnamed> (document text; press ctrl+a to select all before replacing text)", 1)
        elif not label.startswith("Textbox:") and "not a text field" not in label:
            # Every non-text control says so, so the planner never tries to type into a button/menu.
            obs["elements"][ref] = label + " (not a text field)"
    hint = "Document: the Textbox above is the editable document; press ctrl+a to select all text before replacing it."
    if hint not in obs.get("text", ""):
        obs["text"] = (obs.get("text", "") + "\n" + hint).strip()
    return obs


def tree_to_elements(tree: dict, max_elements: int = 120) -> dict:
    """Convert a recorded AT-SPI tree (nested dicts with role/name/value/children) into the
    Mirx observation {"app", "elements": {"#1": "Button: Save"}, "text"}."""
    return _clean(tree, max_elements)


def chord_keycodes(keys: str) -> list[int] | None:
    """X11 keycodes for an allowed in-app chord, or None if any part is unknown."""
    mods: list[int] = []
    key: int | None = None
    for part in [p.strip().lower() for p in keys.split("+") if p.strip()]:
        if part in _MODS:
            if _MODS[part] not in mods:
                mods.append(_MODS[part])
        elif part in _KEYS and key is None:
            key = _KEYS[part]
        else:
            return None
    if key is None:
        return None
    return mods + [key]


def xwd_to_png(data: bytes) -> bytes:
    """Convert an XWD dump (xwd -id <window>, ZPixmap) to PNG bytes. Pure header parse + Pillow."""
    from PIL import Image
    if len(data) < 100:
        raise ValueError("xwd data too short")
    (header_size, file_version, pixmap_format, pixmap_depth, width, height, _xoffset, byte_order,
     _bitmap_unit, _bitmap_bit_order, _bitmap_pad, bpp, bytes_per_line, _visual_class,
     red_mask, green_mask, blue_mask, _bits_per_rgb, _colormap_entries, ncolors, *_rest) = \
        struct.unpack(">25I", data[:100])
    if file_version != 7 or pixmap_format != 2 or width == 0 or height == 0:
        raise ValueError(f"unsupported xwd header (version {file_version}, format {pixmap_format})")
    offset = header_size + ncolors * 12
    raw = data[offset: offset + bytes_per_line * height]
    if len(raw) < bytes_per_line * height:
        raise ValueError("xwd pixel data truncated")
    # 32-bit BGRX / 24-bit BGR are what X servers on Linux produce for depth 24/32 windows.
    if bpp == 32 and red_mask == 0xFF0000 and green_mask == 0xFF00 and blue_mask == 0xFF:
        mode = "BGRX" if byte_order == 0 else "XRGB"
        img = Image.frombytes("RGB", (width, height), raw, "raw", mode, bytes_per_line)
    elif bpp == 24 and red_mask == 0xFF0000 and green_mask == 0xFF00 and blue_mask == 0xFF:
        mode = "BGR" if byte_order == 0 else "RGB"
        img = Image.frombytes("RGB", (width, height), raw, "raw", mode, bytes_per_line)
    else:
        raise ValueError(f"unsupported xwd pixel layout (bpp {bpp}, masks {red_mask:#x}/{green_mask:#x}/{blue_mask:#x})")
    out = io.BytesIO()
    img.save(out, format="PNG")
    return out.getvalue()


def _xprop(args: list[str]) -> str:
    try:
        r = subprocess.run(["xprop", *args], capture_output=True, text=True, timeout=2)
        return r.stdout if r.returncode == 0 else ""
    except Exception:  # noqa: BLE001 - no X or no xprop: capture unavailable
        return ""


def active_xid_for_pid(pid: int) -> str | None:
    """The X id of the active window, only when its _NET_WM_PID is exactly `pid` (our own process)."""
    active = _xprop(["-root", "_NET_ACTIVE_WINDOW"])
    m = re.search(r"#\s*(0x[0-9a-fA-F]+)", active)
    if not m:
        return None
    xid = m.group(1)
    owner = _xprop(["-id", xid, "_NET_WM_PID"])
    pm = re.search(r"=\s*(\d+)", owner)
    if not pm or int(pm.group(1)) != pid:
        return None
    return xid


class _LiveDeadlineRouter:
    """Passes the hub's decision deadline (`router.call(..., deadline_s=...)`, part C1) on every
    live-frame image call so a slow frame call is cancelled and counted instead of stalling the
    stream. Everything else goes straight through to the wrapped router."""

    def __init__(self, router, deadline_s: float = 6.0):
        self._router = router
        self.deadline_s = float(deadline_s)

    def call(self, kind: str, messages, **kw):
        if kind == "decide" and kw.get("label") == "live frame" and kw.get("deadline_s") is None:
            kw["deadline_s"] = self.deadline_s
        return self._router.call(kind, messages, **kw)

    def __getattr__(self, name):
        return getattr(self._router, name)


class LinuxAgent:
    """Launch-only-what-we-started agent using AT-SPI (pyatspi) on Linux."""

    name = "linux"
    live_deadline_s = 6.0

    def __init__(self, allowed_apps: tuple[str, ...] = DEFAULT_ALLOWED, router=None, live: bool | None = None,
                 allow_dota_local_lobby: bool | None = None):
        import sys
        if not sys.platform.startswith("linux"):
            raise RuntimeError("LinuxAgent runs only on Linux with AT-SPI (pyatspi) installed")
        self.allowed_apps = set(allowed_apps)
        self.owned: dict[int, str] = {}          # pid -> executable, apps this agent launched
        self.allowed_pids: set[int] = set()
        self._procs: list[subprocess.Popen] = []
        self._refs: dict[str, tuple[int, object, str]] = {}
        self._active: int | None = None
        self._dialog_field: object | None = None
        # Dota 2 local bot lobby target: OFF by default (MIRX_DOTA_LOCAL_LOBBY=1 turns it on).
        # Dota is already running and is attached, never launched; see linux_dota.py.
        from .linux_dota import dota_flag_enabled
        self.allow_dota_local_lobby = (dota_flag_enabled() if allow_dota_local_lobby is None
                                       else bool(allow_dota_local_lobby))
        self._dota = None                        # linux_dota.DotaTarget once attached
        self._dota_refs: dict[str, tuple[int, int]] = {}   # picture element ref -> (x, y)
        # Live mode (the default during tasks): while a task runs, changed frames of our own active
        # window stream to Nexus continuously, newest frame only, on by default during tasks
        # (MIRX_LIVE=0 turns it off). Text observation stays the observation for these apps.
        self.router = router
        self.live_enabled = (os.environ.get("MIRX_LIVE", "1") != "0") if live is None else live
        self._live = None
        self.last_live: dict | None = None

    # ---------- helpers ----------

    @staticmethod
    def _atspi():
        from gi.repository import Atspi  # type: ignore
        return Atspi

    @staticmethod
    def _showing(acc) -> bool:
        try:
            return bool(acc.getState().contains(LinuxAgent._atspi().StateType.SHOWING))
        except Exception:
            return False

    @staticmethod
    def _active_window(acc) -> bool:
        try:
            return bool(acc.getState().contains(LinuxAgent._atspi().StateType.ACTIVE))
        except Exception:
            return False

    @staticmethod
    def _proc_exe(pid: int) -> str:
        try:
            return os.path.basename(os.readlink(f"/proc/{pid}/exe"))
        except OSError:
            return ""

    def _find_app(self, pid: int):
        import pyatspi  # type: ignore
        try:
            desktop = pyatspi.Registry.getDesktop(0)
        except Exception:
            return None
        for app in desktop:
            if app is None:
                continue
            try:
                if app.get_process_id() == pid:
                    return app
            except Exception:
                continue
        return None

    def _dialog_root(self, app):
        """The app's open file dialog (an in-process GTK file chooser), or None."""
        try:
            n = app.childCount
        except Exception:
            return None
        for i in range(n):
            try:
                c = app.getChildAtIndex(i)
                if c is None:
                    continue
                role = (c.getRoleName() or "").lower()
                name = (c.name or "").strip()
                if role in DIALOG_ROLES and name != "File Chooser Widget" and self._showing(c):
                    return c
            except Exception:
                continue
        return None

    def _top_windows(self, app) -> list:
        out = []
        try:
            for i in range(app.childCount):
                c = app.getChildAtIndex(i)
                if c is not None:
                    out.append(c)
        except Exception:
            pass
        return out

    def _dump(self, acc, depth: int = 0, maxd: int = 14, maxch: int = 120) -> dict | None:
        Atspi = self._atspi()
        try:
            role = acc.getRoleName()
            name = acc.name
        except Exception:
            return None
        node: dict = {"role": role, "name": name, "_acc": acc}
        try:
            st = acc.getState()
            node["showing"] = bool(st.contains(Atspi.StateType.SHOWING))
            node["editable"] = bool(st.contains(Atspi.StateType.EDITABLE))
        except Exception:
            pass
        if node.get("showing") is False and depth > 0:
            return node                        # hidden subtrees are never walked
        try:
            if "Text" in (acc.get_interfaces() or []):
                t = acc.queryText()
                node["value"] = t.getText(0, min(t.characterCount, 200))
        except Exception:
            pass
        if depth < maxd:
            ch = []
            try:
                for i in range(min(acc.childCount, maxch)):
                    c = acc.getChildAtIndex(i)
                    if c is not None:
                        n = self._dump(c, depth + 1, maxd, maxch)
                        if n:
                            ch.append(n)
            except Exception:
                pass
            node["children"] = ch
        return node

    def _alive_pids(self) -> list[int]:
        return [p for p in self.owned if self._find_app(p) is not None]

    def _active_pid(self) -> int | None:
        """The owned pid whose top-level window is currently active, if any."""
        for pid in self._alive_pids():
            app = self._find_app(pid)
            if app is None:
                continue
            if any(self._active_window(w) for w in self._top_windows(app)):
                return pid
        return None

    def _focus_owned(self, pid: int) -> bool:
        """Make our own launched window the active one, then confirm it is. Another app holding
        focus (e.g. a fullscreen game or settings window) can delay the window manager granting
        focus, so grabFocus is retried a few times within a bounded wait."""
        if self._active_pid() == pid:
            return True
        app = self._find_app(pid)
        if app is None:
            return False
        for _attempt in range(4):
            for w in self._top_windows(app):
                try:
                    if self._showing(w):
                        w.queryComponent().grabFocus()
                        break
                except Exception:
                    continue
            if self._active_pid() == pid:
                return True
            _x11_activate_pid(pid)           # grabFocus does not raise the window under GNOME
            for _ in range(10):
                if self._active_pid() == pid:
                    return True
                time.sleep(0.1)
        return False

    # ---------- launch and ownership ----------

    def is_allowed(self, window_id: int) -> bool:
        """A window (identified by the pid of the process we launched) may be acted on only if
        this agent launched it and the process behind it is still the allow-listed app. An attached
        Dota 2 window is allowed only when the local-lobby flag is on and the process is dota2."""
        dota = getattr(self, "_dota", None)
        if dota is not None and window_id == dota.pid:
            from .linux_dota import is_dota_process
            return self.allow_dota_local_lobby and is_dota_process(window_id)
        if window_id not in self.owned or self.owned[window_id] not in self.allowed_apps:
            return False
        exe = self._proc_exe(window_id)
        return exe == self.owned[window_id]  # fail closed when the exe cannot be read

    def launch(self, app: str) -> int:
        key = app.strip().lower()
        if key in ("dota", "dota2", "dota 2"):
            raise RuntimeError(f"refused: Dota 2 is not on the allow-list: Mirx never starts Dota 2 "
                               f"or Steam ({app!r}); start a local bot lobby yourself and attach")
        exe = ALLOWED_APPS.get(key)
        if not exe or exe not in self.allowed_apps:
            raise RuntimeError(f"refused: app not on the allow-list: {app!r}")
        try:
            proc = subprocess.Popen([exe], start_new_session=True, stdout=subprocess.DEVNULL,
                                    stderr=subprocess.DEVNULL)
        except OSError as exc:
            raise RuntimeError(f"{exe} is not installed or did not start ({type(exc).__name__})") from exc
        self._procs.append(proc)
        end = time.time() + 15
        handed_off = False
        while time.time() < end:
            if proc.poll() is not None:
                handed_off = True              # handed off to another instance: not ours
                break
            app_acc = self._find_app(proc.pid)
            if app_acc is not None and any(self._showing(w) for w in self._top_windows(app_acc)):
                time.sleep(0.5)                # let the window finish drawing
                self.owned[proc.pid] = exe
                self.allowed_pids.add(proc.pid)
                self._active = proc.pid
                return proc.pid
            time.sleep(0.25)
        self._kill_proc(proc)
        if handed_off:
            raise RuntimeError(f"refused: {exe} exited at once (another instance is probably already "
                               f"running, or it failed to start); close any other instance and try again")
        raise RuntimeError(f"launched {exe} but no window appeared")

    # ---------- Dota 2 local bot lobby target (flag off by default) ----------

    def attach_dota_local_lobby(self) -> dict:
        """Attach to the one running Dota 2 window, only with the local-lobby flag on.
        Local or private bot lobbies only; Mirx never starts Dota 2."""
        if not self.allow_dota_local_lobby:
            raise RuntimeError("refused: Dota 2 target is off by default (set MIRX_DOTA_LOCAL_LOBBY=1 "
                               "for local bot lobbies only)")
        if not os.environ.get("DISPLAY"):
            raise RuntimeError("refused: no X11 display for the Dota 2 window")
        from .linux_dota import DotaTarget, find_dota_window
        w = find_dota_window()
        if w is None:
            raise RuntimeError("refused: no running Dota 2 game window found")
        self._dota = DotaTarget(xid=w["xid"], pid=w["pid"], x=w["x"], y=w["y"], w=w["w"], h=w["h"],
                                wm_class=w.get("wm_class", ""))
        self._dota_refs = {}
        return {"xid": w["xid"], "pid": w["pid"], "x": w["x"], "y": w["y"], "w": w["w"], "h": w["h"]}

    def _dota_is_active(self) -> bool:
        return self._dota is not None and self._dota.is_active()

    def _observe_dota(self) -> dict:
        """Picture lane for the Dota window: capture the window, ask `auto` for controls, keep the
        picture element refs as (x, y) inside the window. Text comes from the picture call only."""
        if not self.allow_dota_local_lobby or self._dota is None:
            raise RuntimeError("refused: Dota 2 target is off")
        png = self._dota.capture_png()
        self._dota_refs = {}
        if self.router is None:
            return {"app": "Dota 2", "elements": {}, "picture": True,
                    "text": "Dota 2 window captured (picture lane needs a router)"}
        from .screenshot import observe_image
        obs = observe_image(self.router, png, task_id="dota-local-lobby",
                            hint="Dota 2 local bot lobby", label="dota picture")
        for ref, label in list(obs.get("elements", {}).items()):
            m = re.search(r"at\s*\(\s*(-?\d+)\s*,\s*(-?\d+)\s*\)", label)
            if m:
                self._dota_refs[ref] = (int(m.group(1)), int(m.group(2)))
        obs["picture"] = True
        obs["window"] = {"w": self._dota.w, "h": self._dota.h}
        return obs

    def _act_dota(self, cmd: Command) -> None:
        from .linux_dota import parse_point
        if not self.allow_dota_local_lobby or self._dota is None:
            raise RuntimeError("refused: Dota 2 target is off")
        v = cmd.verb
        if v == "press":
            key = (cmd.target or "").strip()
            if not chord_allowed(key, "linux"):
                raise RuntimeError(f"refused: {key!r} would act outside the Dota window")
            self._dota.press_key(key)
        elif v == "type":
            text = cmd.text or ""
            self._dota.type_text(text)
        elif v == "click":
            target = (cmd.target or "").strip()
            pt = None
            if target in self._dota_refs:
                pt = self._dota_refs[target]
            else:
                pt = parse_point(target)
            if pt is None:
                raise RuntimeError(f"refused: no Dota picture element or x,y coordinates in {target!r}")
            self._dota.click(pt[0], pt[1])
        elif v in ("send", "delete", "pay"):
            raise RuntimeError(f"refused: {v!r} is not allowed in Dota")
        else:
            raise RuntimeError(f"linux Dota agent cannot do {v}")

    # ---------- observe / act ----------

    def observe(self) -> dict:
        if self._dota is not None and (self._dota_is_active() or not self._alive_pids()):
            return self._observe_dota()
        pids = self._alive_pids()
        if not pids:
            return {"app": "Desktop", "elements": {},
                    "text": "No app open. Allowed apps: gedit (text editor), Calculator."}
        pid = self._active_pid() or (self._active if self._active in pids else pids[-1])
        app = self._find_app(pid)
        if app is None:
            return {"app": "Desktop", "elements": {}, "text": "Window not found."}
        self._refs = {}
        self._dialog_field = None
        dlg = self._dialog_root(app)
        if dlg is not None:
            tree = self._dump(dlg, 0, 12)
            if tree is None:
                raise RuntimeError("refused: cannot read this dialog")
            tree["app"] = f"{app.name} dialog"
            refs: dict = {}
            obs = _clean(tree, 60, dialog=True, refs=refs)
            for r, acc in refs.items():
                if acc is None or r not in obs["elements"]:
                    continue
                role = "Textbox" if obs["elements"][r].startswith("Textbox") else "Button"
                self._refs[r] = (pid, acc, role)
                if obs["elements"][r].startswith("Textbox: File name"):
                    self._dialog_field = acc
            return obs
        tree = self._dump(app)
        if tree is None:
            raise RuntimeError("refused: cannot read this window")
        tree["app"] = app.name
        refs = {}
        obs = _clean(tree, 120, dialog=False, refs=refs)
        for r, acc in refs.items():
            if acc is None:
                continue
            role = obs["elements"][r].split(":", 1)[0]
            self._refs[r] = (pid, acc, role)
        if self.owned.get(pid) == "gedit":
            annotate_gedit_document(obs)
        if self.owned.get(pid) == "gnome-calculator":
            # Same wording as the Windows agent's Calculator so the shared checks can read the result.
            for r, (_p, acc, role) in self._refs.items():
                if role == "Textbox":
                    shown = self._acc_text(acc).strip()
                    if shown:
                        obs["text"] += f"\nDisplay is {shown}"
                        break
        return obs

    def _ref(self, ref: str, pid: int):
        if ref not in self._refs:
            raise RuntimeError(f"no element {ref} on screen")
        p, acc, role = self._refs[ref]
        if p != pid or not self.is_allowed(p):
            raise RuntimeError(f"refused: {ref} belongs to a window this agent did not launch")
        return p, acc, role

    @staticmethod
    def _acc_text(acc) -> str:
        try:
            t = acc.queryText()
            return t.getText(0, t.characterCount)
        except Exception:
            return ""

    def _dialog_field_acc(self, dlg):
        """The file-name box of an open file dialog, or raise: an unreadable dialog fails closed."""
        try:
            tree = self._dump(dlg, 0, 12)
        except Exception as exc:
            raise RuntimeError(f"refused: cannot read this dialog ({type(exc).__name__})") from exc
        if tree is None:
            raise RuntimeError("refused: cannot read this dialog")
        found: list = []

        def walk(node):
            if found:
                return
            raw = str(node.get("role", "")).lower()
            if raw in ("text", "entry") and node.get("showing") is not False and node.get("editable", True):
                found.append(node.get("_acc"))
                return
            for c in node.get("children") or []:
                walk(c)

        walk(tree)
        if not found or found[0] is None:
            return None                        # an Open dialog with no visible name field
        return found[0]

    def _guard_dialog(self, pid: int, dlg, cmd: Command) -> None:
        """A file dialog may only be confirmed with a path inside runs/; text is set literally.
        A dialog whose file-name field cannot be read fails closed: only Cancel/No and pure
        navigation keys are allowed."""
        field = self._dialog_field_acc(dlg)
        v = cmd.verb
        if v == "type":
            if field is None:
                raise RuntimeError("refused: cannot read this dialog (no file-name field)")
            _, acc, _role = self._ref(cmd.target or "", pid)
            if acc is not field and acc != field:
                raise RuntimeError("refused: only the file-name field may be typed in a file dialog")
            if not save_path_allowed(cmd.text or ""):
                raise RuntimeError(f"refused: file dialogs may only use a full path inside {RUNS_DIR}")
            return
        confirming = False
        if v == "press":
            if (cmd.target or "").strip().lower() in SAFE_DIALOG_KEYS:
                return
            confirming = True
        elif v in ("click", "send", "delete", "pay"):
            _, acc, role = self._ref(cmd.target or "", pid)
            name = (getattr(acc, "name", "") or "").strip().lower()
            if name in ("cancel", "no"):
                return                         # Cancel is always allowed
            confirming = role != "Textbox"
        if confirming:
            if field is None:
                raise RuntimeError("refused: cannot read this dialog (no file-name field)")
            value = self._acc_text(field)
            if not save_path_allowed(value):
                raise RuntimeError(f"refused: file dialog path {value!r} is outside {RUNS_DIR}")

    def _send_chord(self, keys: str, pid: int) -> None:
        if not chord_allowed(keys, "linux"):
            raise RuntimeError(f"refused: {keys!r} would act outside the launched window")
        session = os.environ.get("XDG_SESSION_TYPE", "").lower()
        if not os.environ.get("DISPLAY") or session == "wayland":
            raise RuntimeError("refused: synthetic keys are used only on X11; use a button or menu item")
        codes = chord_keycodes(keys)
        if not codes:
            raise RuntimeError(f"refused: unsupported key or chord {keys!r}")
        if not self._focus_owned(pid):
            raise RuntimeError("refused: the launched window does not have focus")
        import pyatspi  # type: ignore
        mods, key = codes[:-1], codes[-1]
        try:
            for m in mods:
                pyatspi.Registry.generateKeyboardEvent(m, None, pyatspi.KEY_PRESS)
            pyatspi.Registry.generateKeyboardEvent(key, None, pyatspi.KEY_PRESSRELEASE)
        finally:
            for m in reversed(mods):
                pyatspi.Registry.generateKeyboardEvent(m, None, pyatspi.KEY_RELEASE)

    def act(self, cmd: Command) -> None:
        v = cmd.verb
        if v == "open":
            self.launch(cmd.target or "")
            return
        if v == "wait":
            time.sleep(float(cmd.target or 1))
            return
        if v == "done":
            return
        if v == "scroll":
            return
        if v == "goto":
            raise RuntimeError("refused: the Linux agent has no browser; use the browser agent")
        if v == "press" and not chord_allowed(cmd.target or "", "linux"):
            raise RuntimeError(f"refused: {cmd.target!r} would act outside the launched window")
        if self._dota is not None and v in ("click", "type", "press"):
            # the Dota window (attached, flag on) is the target when it is the active window or
            # nothing else this agent owns is open; every Dota action re-checks focus itself
            if self._dota_is_active() or not self._alive_pids():
                self._act_dota(cmd)
                return
        pids = self._alive_pids()
        if not pids:
            raise RuntimeError('no window launched by this agent is open; use: open "gedit"')
        pid = self._active_pid() or (self._active if self._active in pids else pids[-1])
        if not self.is_allowed(pid):
            raise RuntimeError(f"refused: window {pid} was not launched by this agent")
        app = self._find_app(pid)
        dlg = self._dialog_root(app) if app is not None else None
        if v == "press":
            if not chord_allowed(cmd.target or "", "linux"):
                raise RuntimeError(f"refused: {cmd.target!r} would act outside the launched window")
            if dlg is not None:
                self._guard_dialog(pid, dlg, cmd)
            self._send_chord(cmd.target or "", pid)
            time.sleep(0.6)
            return
        if dlg is not None:
            self._guard_dialog(pid, dlg, cmd)
        if v in ("click", "send", "delete", "pay"):
            _, acc, role = self._ref(cmd.target or "", pid)
            try:
                still_there = acc.get_process_id() == pid and self._showing(acc)
            except Exception as exc:
                raise RuntimeError(f"refused: element {cmd.target} is no longer on screen") from exc
            if not still_there:
                raise RuntimeError(f"refused: element {cmd.target} is no longer on screen")
            try:
                action = acc.queryAction()
                if action.nActions < 1:
                    raise RuntimeError("no action")
                action.doAction(0)
            except Exception as exc:
                raise RuntimeError(f"cannot click {cmd.target} ({role}): no AT-SPI action") from exc
            time.sleep(0.8 if role == "MenuItem" else 0.3)
        elif v == "type":
            _, acc, role = self._ref(cmd.target or "", pid)
            if self.owned.get(pid) == "gnome-calculator":
                # Calculator takes the keyboard (X11): `type #N "17+25="` enters the whole expression.
                text = cmd.text or ""
                if not all(ch in _CALC_ALLOWED for ch in text):
                    raise RuntimeError("Calculator only accepts digits and + - * / = . ( ) %")
                if os.environ.get("XDG_SESSION_TYPE", "").lower() == "wayland" or not os.environ.get("DISPLAY"):
                    raise RuntimeError("refused: synthetic keys are used only on X11; click the buttons instead")
                if not self._focus_owned(pid):
                    raise RuntimeError("refused: the launched window does not have focus")
                import pyatspi  # type: ignore
                for ch in text.replace(" ", ""):
                    shift, code = _CALC_KEYS[ch]
                    if shift:
                        pyatspi.Registry.generateKeyboardEvent(50, None, pyatspi.KEY_PRESS)
                    pyatspi.Registry.generateKeyboardEvent(code, None, pyatspi.KEY_PRESSRELEASE)
                    if shift:
                        pyatspi.Registry.generateKeyboardEvent(50, None, pyatspi.KEY_RELEASE)
                    time.sleep(0.03)
                time.sleep(0.35)
                return
            if role != "Textbox":
                raise RuntimeError(f"refused: {cmd.target} is not a text field")
            try:
                if acc.get_process_id() != pid:
                    raise RuntimeError("stale")
            except RuntimeError:
                raise RuntimeError(f"refused: element {cmd.target} is no longer on screen") from None
            except Exception as exc:
                raise RuntimeError(f"refused: element {cmd.target} is no longer on screen") from exc
            try:
                editable = acc.queryEditableText()
            except Exception as exc:
                raise RuntimeError(f"refused: element {cmd.target} is not editable") from exc
            text = cmd.text or ""
            try:
                ok = editable.setTextContents(text)
            except Exception as exc:
                raise RuntimeError(f"cannot type into {cmd.target}: {exc}") from exc
            if ok is False:
                raise RuntimeError(f"cannot type into {cmd.target}")
            time.sleep(0.35)
        else:
            raise RuntimeError(f"linux agent cannot do {v}")

    def reset(self) -> None:
        self.close()

    # ---------- live mode ----------

    def _live_capture(self) -> bytes | None:
        """Called from the live thread: a PNG of the active owned window only (xwd on its X id).

        Never captures the whole screen and never another process's window: the active X window's
        _NET_WM_PID must be one of the pids this agent launched (and still the allow-listed app).
        Returns None when no owned window is active or anything cannot be verified (fail closed).
        """
        pid = self._active_pid()
        if pid is None or not self.is_allowed(pid):
            return None
        xid = active_xid_for_pid(pid)
        if not xid:
            return None
        try:
            r = subprocess.run(["xwd", "-id", xid, "-silent"], capture_output=True, timeout=3)
        except Exception:  # noqa: BLE001 - capture failure never stops the stream
            return None
        if r.returncode != 0 or not r.stdout:
            return None
        try:
            return xwd_to_png(r.stdout)
        except Exception:  # noqa: BLE001 - an unreadable frame is dropped, not sent
            return None

    def start_live(self, task_id: str | None = None):
        """Start streaming changed frames to Nexus while a task runs (on by default during tasks)."""
        if not self.live_enabled or self.router is None:
            return None
        if self._live is not None and self._live.running:
            return self._live
        from .frames import LiveStream
        # A 64x64 grid (15x12 px cells on a 950 px window) so typing one line counts as a change;
        # the hub's 16x16 default is tuned for pages, where one click repaints whole regions.
        router = _LiveDeadlineRouter(self.router, self.live_deadline_s)
        self._live = LiveStream(router, self._live_capture, task_id=task_id, size=64).start()
        return self._live

    def stop_live(self) -> None:
        live = self._live
        if live is not None:
            live.stop()
            # Hub LiveStream.stop() does not wait for an in-flight image call. If a frame was
            # captured just before the task ended, give it a moment so the ledger row and the
            # live counts include it (bounded by the 8 s deadline below).
            deadline = time.monotonic() + 8.0
            while live.running and time.monotonic() < deadline:
                time.sleep(0.05)
            self.last_live = {"frames_captured": live.frames_captured, "frames_sent": live.frames_sent,
                              "tokens": live.tokens, "cost_usd": round(live.cost_usd, 8), "errors": live.errors}
            self._live = None

    # ---------- cleanup ----------

    @staticmethod
    def _kill_proc(proc: subprocess.Popen) -> None:
        try:
            pgid = os.getpgid(proc.pid)
        except OSError:
            pgid = None
        for sig, wait in ((signal.SIGTERM, 2.0), (signal.SIGKILL, 1.0)):
            if proc.poll() is not None:
                break
            try:
                if pgid is not None:
                    os.killpg(pgid, sig)
                else:
                    proc.send_signal(sig)
            except OSError:
                pass
            try:
                proc.wait(wait)
            except Exception:
                continue
        try:
            proc.wait(0.5)
        except Exception:
            pass

    def close(self) -> None:
        """Close every app this agent opened and leave no process behind."""
        if self._live is not None:
            self.stop_live()
        for proc in self._procs:
            self._kill_proc(proc)
        self._procs.clear()
        self.allowed_pids.clear()
        self.owned.clear()
        self._refs.clear()
        self._active = None
        self._dialog_field = None
        self._dota = None
        self._dota_refs = {}
