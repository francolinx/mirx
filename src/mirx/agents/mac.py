"""macOS desktop agent: the accessibility (AX) tree of windows this agent launched itself.

Same allow-list design as the Windows agent: only windows launched by this agent (tracked by
window id, process id and the bundle id behind the process) from an allow-list of apps may be
observed or acted on. The allow-list is TextEdit and Calculator, nothing else.

Actions prefer accessibility actions: AXPress on buttons, menu items and checkboxes; AXValue on
text fields and text areas when the attribute is settable. Keys, when needed, are posted to the
owned process (CGEventPostToPid), never to the system event stream, and only for the in-app
chords `guards.chord_allowed(keys, "mac")` allows. Pointer clicks, where there is no accessibility
action, go to a point inside an owned window after the window is re-checked as owned.

A save sheet may only confirm a path inside runs/; the path is set literally (AXValue, or unicode
text events), so key codes cannot change it after the check. A sheet that cannot be read fails
closed.

All macOS calls go through a backend (`mac_ax.PyObjCBackend` in production, a fake in offline
tests), so the guards and the tree conversion are tested without a desktop.

Setup: docs/SETUP_MAC.md.
"""

from __future__ import annotations

import os
import pathlib
import re
import struct
import time

from ..commands import Command
from .guards import RUNS_DIR, chord_allowed, save_path_allowed

# The allow-list: the text editor and the calculator, nothing else.
ALLOWED_APPS = {
    "textedit": "TextEdit", "text edit": "TextEdit", "text editor": "TextEdit", "textedit.app": "TextEdit",
    "calculator": "Calculator", "calc": "Calculator", "calculator.app": "Calculator",
}
BUNDLE_IDS = {"TextEdit": "com.apple.TextEdit", "Calculator": "com.apple.calculator"}
APP_PATHS = {"TextEdit": "/System/Applications/TextEdit.app",
             "Calculator": "/System/Applications/Calculator.app"}
DEFAULT_ALLOWED = ("TextEdit", "Calculator")

# Same role words as the Windows agent so the planner prompt works unchanged.
ROLE_MAP = {
    "AXButton": "Button", "AXTextField": "Textbox", "AXTextArea": "Textbox", "AXStaticText": "Text",
    "AXLink": "Link", "AXMenuItem": "MenuItem", "AXMenuBarItem": "MenuItem",
    "AXCheckBox": "CheckBox", "AXRadioButton": "RadioButton",
    "AXPopUpButton": "ComboBox", "AXComboBox": "ComboBox", "AXMenuButton": "ComboBox",
    "AXTabGroup": "TabGroup", "AXRow": "Row", "AXCell": "Cell", "AXSlider": "Slider",
    "AXTable": "Table", "AXOutline": "Outline", "AXDisclosureTriangle": "Button",
    "AXIncrementor": "Spinner",
}
# Roles a press/dialog is made of (a sheet is an AXSheet/AXDialog attached to the owned window).
DIALOG_ROLES = ("AXSheet", "AXDialog")
DECISION_BUTTONS = {"save", "cancel", "replace", "open", "don't save", "delete", "ok", "yes", "no",
                    "stop", "continue", "discard"}
SAFE_DIALOG_KEYS = {"esc", "escape", "tab", "shift+tab", "up", "down", "left", "right", "home", "end"}

_PRESS_ROLES = {"AXButton", "AXCheckBox", "AXRadioButton", "AXMenuItem", "AXMenuBarItem",
                "AXPopUpButton", "AXComboBox", "AXDisclosureTriangle", "AXMenuButton"}
_CALC_ALLOWED = set("0123456789+-*/=.()% ")
# Calculator's AXDescription words for its keys -> the symbol the same key shows (and the same
# word the Windows/Linux agents and the conformance tests use, e.g. "+" and "=").
_CALC_LABELS = {"add": "+", "subtract": "-", "multiply": "*", "divide": "/", "equals": "=",
                "point": ".", "percent": "%"}
# character -> (shift?, keycode) for `type #N "17+25="` in Calculator, like on Windows and Linux.
_CALC_KEYS = {"=": (0, 24), "-": (0, 27), "/": (0, 44), ".": (0, 47),
              "+": (1, 24), "*": (1, 28), "(": (1, 25), ")": (1, 29), "%": (1, 23),
              **{str(d): (0, k) for d, k in zip("1234567890", (18, 19, 20, 21, 23, 22, 26, 28, 25, 29))}}


def _clean(text) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _png_size(png: bytes) -> tuple[int, int] | None:
    """(width, height) from a PNG header, or None."""
    try:
        if png[:8] == b"\x89PNG\r\n\x1a\n" and png[12:16] == b"IHDR":
            w, h = struct.unpack(">II", png[16:24])
            return int(w), int(h)
    except Exception:  # noqa: BLE001
        pass
    return None


def _scalar(value):
    """A plain AXValue (str/int/float) as text; AXValueRefs (position/size) and others become None."""
    if isinstance(value, str):
        return value[:2000]
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, (int, float)):
        return str(value)
    return None


def _display_text(node: dict) -> str:
    title = _clean(node.get("title") or node.get("description") or "")
    return title or _clean(_scalar(node.get("value")) or "")


def tree_to_elements(tree: dict, max_elements: int = 120, refs: dict | None = None) -> dict:
    """Convert a recorded macOS accessibility tree (nested dicts with role/title/description/value/
    children) into the Mirx observation: {"app", "elements": {"#1": "Button: Save", ...}, "text"}.
    When `refs` is given, refs[ref] is set to the node's live element handle (`_el`)."""
    elements: dict[str, str] = {}
    texts: list[str] = []

    def walk(node: dict) -> None:
        if len(elements) >= max_elements:
            return
        role = ROLE_MAP.get(node.get("role"))
        title = _clean(node.get("title") or node.get("description") or "")
        value = node.get("value")
        if role == "Text":
            shown = title or _clean(_scalar(value) or "")
            if shown:
                texts.append(shown)
        elif role:
            label = f"{role}: {title[:60]}" if title else f"{role}: <unnamed>"
            if role == "Textbox" and value not in (None, ""):
                label += f" = {str(value)[:60]}"
            ref = f"#{len(elements) + 1}"
            elements[ref] = label
            if refs is not None and node.get("_el") is not None:
                refs[ref] = node["_el"]
        for child in node.get("children") or []:
            walk(child)

    walk(tree)
    app = tree.get("app") or tree.get("title") or "App"
    text = (tree.get("title") or "") + "\n" + "\n".join(dict.fromkeys(texts))[:1500]
    return {"app": app, "elements": elements, "text": text}


def _is_file_field(node: dict) -> bool:
    if node.get("role") not in ("AXTextField", "AXTextArea"):
        return False
    if node.get("enabled") is False:
        return False
    hint = " ".join(str(node.get(k) or "") for k in ("title", "description", "identifier", "placeholder")).lower()
    value = str(_scalar(node.get("value")) or "").lower()
    return ("save" in hint or "name" in hint or "file" in hint or "untitled" in value
            or value.endswith((".txt", ".rtf", ".html", ".md")))


def _pick_file_field(fields: list[dict]) -> dict | None:
    if not fields:
        return None
    for f in fields:
        if f.get("identifier") == "saveAsNameTextField":      # the real macOS save panel's name field
            return f
    for f in fields:
        if _is_file_field(f):
            return f
    return fields[0]


def _dialog_clean(tree: dict, max_elements: int = 60, refs: dict | None = None) -> dict:
    """A save sheet/dialog: expose only the file-name field (as "Textbox: Save As") and the
    decision buttons (Save, Cancel, Replace, ...). Everything else in the sheet is not shown."""
    elements: dict[str, str] = {}
    texts: list[str] = []
    fields: list[dict] = []
    buttons: list[dict] = []

    def walk(node: dict) -> None:
        raw = node.get("role")
        if raw == "AXBrowser":
            return                       # the file browser's cells are files, not the save dialog's field
        title = _clean(node.get("title") or node.get("description") or "")
        if raw == "AXStaticText":
            shown = _display_text(node)
            if shown:
                texts.append(shown)
        elif raw in ("AXTextField", "AXTextArea"):
            if node.get("enabled") is not False:
                fields.append(node)
        elif raw in ("AXButton", "AXPopUpButton"):
            if title.lower() in DECISION_BUTTONS:
                buttons.append(node)
        for child in node.get("children") or []:
            walk(child)

    walk(tree)
    field = _pick_file_field(fields)
    if field is not None and len(elements) < max_elements:
        value = _clean(_scalar(field.get("value")) or "")
        label = "Textbox: Save As" + (f" = {value[:60]}" if value else "")
        ref = f"#{len(elements) + 1}"
        elements[ref] = label
        if refs is not None and field.get("_el") is not None:
            refs[ref] = field["_el"]
    for b in buttons:
        if len(elements) >= max_elements:
            break
        title = _clean(b.get("title") or b.get("description") or "")
        ref = f"#{len(elements) + 1}"
        elements[ref] = f"Button: {title[:60]}"
        if refs is not None and b.get("_el") is not None:
            refs[ref] = b["_el"]
    app = tree.get("app") or "App dialog"
    return {"app": app, "elements": elements, "text": "\n".join(dict.fromkeys(texts))[:1500]}


def _tree_find(tree: dict, role: str | None = None, identifier: str | None = None,
               title: str | None = None) -> dict | None:
    """First node of a dumped tree matching the given role / AXIdentifier / title."""
    if ((role is None or tree.get("role") == role)
            and (identifier is None or tree.get("identifier") == identifier)
            and (title is None or _clean(tree.get("title") or tree.get("description") or "") == title)):
        return tree
    for child in tree.get("children") or []:
        found = _tree_find(child, role, identifier, title)
        if found is not None:
            return found
    return None


def _calculator_display(tree: dict) -> str | None:
    """The main Calculator display: the last numeric static text in the tree."""
    found: list[str] = []

    def walk(node: dict) -> None:
        if node.get("role") == "AXStaticText":
            value = _clean(_scalar(node.get("value")) or node.get("title") or "")
            if value and re.fullmatch(r"-?[\d,]+(\.\d+)?", value):
                found.append(value)
        for child in node.get("children") or []:
            walk(child)

    walk(tree)
    return found[-1] if found else None


class MacAgent:
    """Launch-only-what-we-started agent on macOS. Needs PyObjC (ApplicationServices, Quartz, AppKit)."""

    name = "mac"
    _sleep = staticmethod(time.sleep)          # tests replace it to run without real waits

    def __init__(self, allowed_apps: tuple[str, ...] = DEFAULT_ALLOWED, backend=None, router=None,
                 observe: str = "text", live_enabled: bool | None = None, picture_mode: str = "controls"):
        if backend is None:                      # an injected backend (offline tests) needs no macOS
            if not _is_macos():
                raise RuntimeError("MacAgent runs only on macOS with PyObjC installed")
            try:
                from .mac_ax import PyObjCBackend
                backend = PyObjCBackend()
            except Exception as exc:  # noqa: BLE001
                raise RuntimeError("MacAgent needs PyObjC (ApplicationServices, Quartz, AppKit)") from exc
        if observe not in ("text", "image"):
            raise ValueError("observe must be 'text' or 'image'")
        if picture_mode not in ("controls", "one_call"):
            raise ValueError("picture_mode must be 'controls' or 'one_call'")
        self.backend = backend
        self.observe_mode = observe              # "image": picture mode / live stream (no AX text)
        self.picture_mode = picture_mode         # "one_call": hub PicturePlanner + locate() (D1-D3)
        self.router = router                     # needed for picture mode and live mode
        # MIRX_LIVE=0 turns live mode off (same switch as the Linux, Windows and browser agents).
        self.live_enabled = (os.environ.get("MIRX_LIVE", "1") != "0") if live_enabled is None else bool(live_enabled)
        self._live = None                        # frames.LiveStream while a task runs
        self.last_live: dict | None = None
        self._last_action_at = 0.0
        self._picture = None                     # frames.PictureStream (no live stream)
        self._ref_labels: dict[str, str] = {}    # picture-mode refs -> "Role: label at (x, y)"
        self._picture_png: bytes | None = None
        self._picture_wid: int | None = None
        self._picture_size: tuple[int, int] = (0, 0)
        self.allowed_apps = set(allowed_apps)
        self.owned: dict[int, str] = {}          # window id -> app name, windows we launched
        self.allowed_pids: set[int] = set()
        self._pid_app: dict[int, str] = {}       # pid -> allow-listed app name
        self._win_els: dict[int, object] = {}
        self._win_pids: dict[int, int] = {}
        self._refs: dict[str, tuple[int, object, str]] = {}
        self._ref_frames: dict[str, tuple[float, float, float, float] | None] = {}
        self._active: int | None = None
        self._dialog_wid: int | None = None
        self._dialog_field: object | None = None
        self._dialog_labels: dict[str, str] = {}
        self._dialog_unreadable = False
        self._sheet_el = None                    # the live AXSheet we are looking at
        self._dialog_real = False                # macOS save panel (Where popup + browser)
        self._dialog_dir: pathlib.Path | None = None   # folder the panel was navigated to
        self._pending_calc_reset: int | None = None    # Calculator pid whose Clear + Basic is due

    # ---------- launch and ownership ----------

    def is_allowed(self, window_id: int) -> bool:
        """True only for a window this agent launched, from the allow-list, whose process is still
        the allow-listed app (bundle id)."""
        app = self.owned.get(window_id)
        if app is None or app not in self.allowed_apps:
            return False
        backend = getattr(self, "backend", None)
        if backend is None:
            return True                          # constructed without __init__ (hub unit test)
        pid = self._win_pids.get(window_id)
        want = BUNDLE_IDS.get(app)
        if pid is None or pid not in self.allowed_pids or not want:
            return False
        return backend.bundle_id(pid) == want

    def launch(self, app: str, open_path: str | None = None) -> int:
        key = (app or "").strip().lower()
        name = ALLOWED_APPS.get(key)
        if not name or name not in self.allowed_apps:
            raise RuntimeError(f"refused: app not on the allow-list: {app!r}")
        if open_path is not None:
            # open "<App>" "<path>": only an absolute path inside runs/ (same guard as file dialogs)
            if not save_path_allowed(open_path):
                raise RuntimeError(f"refused: can only open a file inside runs/: {open_path!r}")
            if not os.path.isfile(open_path):
                raise RuntimeError(f"refused: no such file inside runs/: {open_path!r}")
        backend = self.backend
        takeover = getattr(backend, "takeover", None)
        if takeover is not None and hasattr(takeover, "start") and getattr(takeover, "_thread", None) is None:
            takeover.start()                 # restart the watch if close() stopped it
        if not backend.trusted():
            raise RuntimeError("refused: Accessibility permission is not granted to this Python "
                               "(System Settings -> Privacy & Security -> Accessibility; see docs/SETUP_MAC.md)")
        path = APP_PATHS[name] if os.path.exists(APP_PATHS[name]) else name
        pid = backend.launch(path, BUNDLE_IDS[name], open_path=open_path)
        if not pid:
            raise RuntimeError(f"launched {name} but no process appeared")
        end = time.time() + 10
        wins: list = []
        bundle_ok = False
        while time.time() < end:
            if backend.bundle_id(pid) == BUNDLE_IDS[name]:
                bundle_ok = True
                wins = [w for w in (backend.windows(pid) or [])
                        if str(backend.attr(w, "AXRole") or "") == "AXWindow"]
                if wins:
                    break
            self._sleep(0.02)
        if not wins:
            backend.terminate(pid)
            if not bundle_ok:
                raise RuntimeError(f"refused: the process behind the {name} window is not {name}")
            raise RuntimeError(f"launched {name} but no {name} window appeared")
        self.allowed_pids.add(pid)
        self._pid_app[pid] = name
        wids = []
        for i, w in enumerate(wins):
            wid = backend.window_id(pid, w)
            if wid is None:
                wid = self._synthetic_wid(pid, i)
            self.owned[wid] = name
            self._win_els[wid] = w
            self._win_pids[wid] = pid
            wids.append(wid)
        self._active = wids[-1]
        if name == "Calculator":
            # macOS restores the last display and keypad mode. Reset them lazily on the next
            # observation so `open "Calculator"` (the first action) returns at once.
            self._pending_calc_reset = pid
        return self._active

    def _clear_calculator(self, win_el) -> None:
        """Press the owned Calculator's Clear button after launch: macOS Calculator restores the
        previous session's display and expression, and each task must start from a clean 0."""
        backend = self.backend

        def find(el, depth: int = 0):
            if el is None or depth > 8:
                return None
            if str(backend.attr(el, "AXRole") or "") == "AXButton":
                label = _clean(backend.attr(el, "AXTitle") or backend.attr(el, "AXDescription") or "")
                if label.lower() in ("clear", "all clear", "ac", "c"):
                    return el
            for child in backend.attr(el, "AXChildren") or []:
                found = find(child, depth + 1)
                if found is not None:
                    return found
            return None

        # The window's AX tree can appear a moment after the CGWindowID does: poll briefly.
        end = time.time() + 0.8
        button = find(win_el)
        while button is None and time.time() < end:
            self._sleep(0.02)
            button = find(win_el)
        if button is not None and backend.perform(button, "AXPress"):
            self._sleep(0.05)

    def _basic_calculator(self, pid: int) -> None:
        """Put the owned Calculator back in Basic mode (View -> Basic) so its keypad is the same on
        every launch: macOS restores the last mode (Scientific/Programmer) from the previous session."""
        backend = self.backend
        try:
            menu = backend.attr(backend.app_element(pid), "AXMenuBar")
        except Exception:
            menu = None

        def find(el, depth: int = 0):
            if el is None or depth > 5:
                return None
            if str(backend.attr(el, "AXRole") or "") == "AXMenuItem" and \
                    str(backend.attr(el, "AXTitle") or "") == "Basic":
                return el
            for child in backend.attr(el, "AXChildren") or []:
                found = find(child, depth + 1)
                if found is not None:
                    return found
            return None

        end = time.time() + 0.5
        item = find(menu)
        while item is None and time.time() < end:
            self._sleep(0.02)
            item = find(menu)
        if item is not None:
            backend.perform(item, "AXPress")
            self._sleep(0.05)

    @staticmethod
    def _synthetic_wid(pid: int, index: int) -> int:
        """A stable window id when no CGWindowID could be matched (never a real CGWindowID)."""
        return 0x40000000 + (pid & 0xFFFFF) * 16 + index

    def _find_sheet(self, wid: int):
        """The sheet/dialog attached to an owned window, or None."""
        backend = self.backend
        win = self._win_els.get(wid)
        if win is None:
            return None
        for k in (backend.attr(win, "AXChildren") or []):
            role = backend.attr(k, "AXRole")
            if role is None or str(role) in DIALOG_ROLES:      # an unreadable child fails closed
                return k
        deeper = self._find_dialog_deeper(win, 0, 3)
        if deeper is not None:
            return deeper
        pid = self._win_pids.get(wid)
        for w in (backend.windows(pid) or []) if pid else []:
            role = backend.attr(w, "AXRole")
            if role is None or str(role) in DIALOG_ROLES:
                return w
        return None

    def _find_dialog_deeper(self, el, depth: int, max_depth: int):
        """A sheet/dialog nested inside groups of the owned window (explicit role only)."""
        if depth >= max_depth:
            return None
        backend = self.backend
        try:
            kids = list(backend.attr(el, "AXChildren") or [])
        except TypeError:
            return None
        for k in kids[:60]:
            role = backend.attr(k, "AXRole")
            if role is not None and str(role) in DIALOG_ROLES:
                return k
            if depth + 1 < max_depth:
                found = self._find_dialog_deeper(k, depth + 1, max_depth)
                if found is not None:
                    return found
        return None

    def _refresh_windows(self) -> None:
        """Re-scan the windows of the processes this agent launched: a new window opened by an
        owned app (e.g. `cmd+n` in TextEdit: a new document) belongs to the same process and counts
        as owned; a window that no longer exists is dropped. Nothing from another process is added."""
        backend = self.backend
        if not self.allowed_pids:
            return
        for pid in list(self.allowed_pids):
            name = self._pid_app.get(pid)
            want = BUNDLE_IDS.get(name or "")
            if not want or backend.bundle_id(pid) != want:
                continue
            try:
                wins = [w for w in (backend.windows(pid) or [])
                        if str(backend.attr(w, "AXRole") or "") == "AXWindow"]
            except Exception:  # noqa: BLE001 - an unreadable window list changes nothing
                continue
            present: list[int] = []
            for w in wins:
                wid = backend.window_id(pid, w)
                if wid is None:              # no CGWindowID: keep a synthetic id already assigned
                    wid = next((k for k, el in self._win_els.items()
                                if self._win_pids.get(k) == pid and backend.same_element(el, w)), None)
                if wid is None:
                    continue
                present.append(wid)
                if wid not in self.owned:
                    self.owned[wid] = name
                    self._win_els[wid] = w
                    self._win_pids[wid] = pid
                    self._active = wid               # a newly opened window is the front one
            for wid in [w for w, p in list(self._win_pids.items()) if p == pid and w not in present]:
                self.owned.pop(wid, None)
                self._win_els.pop(wid, None)
                self._win_pids.pop(wid, None)
        if self._active not in self.owned:
            alive = [w for w in self.owned if self.is_allowed(w)]
            self._active = alive[-1] if alive else None

    def _active_wid(self) -> int:
        self._refresh_windows()
        alive = [w for w in self.owned if self.is_allowed(w)]
        if not alive:
            raise RuntimeError('refused: no window launched by this agent is open; use: open "TextEdit"')
        for w in alive:
            if self._find_sheet(w) is not None:
                return w
        return self._active if self._active in alive else alive[-1]

    # ---------- observe ----------

    def _dump(self, el, depth: int = 0, max_depth: int = 10, max_children: int = 120,
              skip_role: str | None = None) -> dict | None:
        backend = self.backend
        role = backend.attr(el, "AXRole")
        if role is None:
            return None
        node: dict = {"role": str(role), "_el": el}
        for key, attr in (("subrole", "AXSubrole"), ("title", "AXTitle"), ("description", "AXDescription"),
                          ("identifier", "AXIdentifier")):
            v = backend.attr(el, attr)
            if v not in (None, ""):
                node[key] = str(v)
        value = _scalar(backend.attr(el, "AXValue"))
        if value not in (None, ""):
            node["value"] = value
        if backend.attr(el, "AXEnabled") is False:
            node["enabled"] = False
        if skip_role is not None and str(role) == skip_role:
            node["children"] = []          # the save sheet's file browser is not part of the dialog
            return node
        if depth < max_depth:
            try:
                kids = list(backend.attr(el, "AXChildren") or [])
            except TypeError:
                kids = []
            children = []
            for k in kids[:max_children]:
                n = self._dump(k, depth + 1, max_depth, max_children, skip_role=skip_role)
                if n is not None:
                    children.append(n)
            node["children"] = children
        return node

    # ---------- picture mode and live mode (observe="image") ----------

    def _picture_window(self) -> int | None:
        """The owned window a picture observation is taken from: the active one if alive."""
        alive = [w for w in self.owned if self.is_allowed(w)]
        if not alive:
            return None
        return self._active if self._active in alive else alive[-1]

    def _live_capture(self) -> bytes | None:
        """Called from the live thread: PNG of the owned window this agent launched (CGWindowID)."""
        wid = self._picture_window()
        if wid is None:
            return None
        return self.backend.capture_window(wid)

    def screen_capture_png(self) -> bytes | None:
        """Part I1: PNG of the owned window this agent launched, for the runner's live screen
        sender (safe to call from another thread: only reads the owned window id and captures it)."""
        try:
            return self._live_capture()
        except Exception:  # noqa: BLE001 - a failed capture is simply no frame
            return None

    def start_live(self, task_id: str | None = None):
        """Live mode (on by default during tasks): stream changed frames of the owned window to
        Nexus through frames.LiveStream (newest frame only, change gate, one image call at a time).
        In text mode the text observation stays the observation (like the Linux agent); in picture
        mode the newest streamed observation is the observation."""
        if not self.live_enabled or self.router is None:
            return None
        if self._live is not None and self._live.running:
            return self._live
        from .frames import LiveStream
        # A 64x64 grid so typing one line in a desktop window counts as a change (as on Linux).
        self._live = LiveStream(self.router, self._live_capture, task_id=task_id, size=64).start()
        return self._live

    def stop_live(self) -> None:
        live = self._live
        if live is not None:
            live.stop()
            self.last_live = {"frames_captured": live.frames_captured, "frames_sent": live.frames_sent,
                              "tokens": live.tokens, "cost_usd": round(live.cost_usd, 8), "errors": live.errors}
            self._live = None

    def _apply_pending_calc_reset(self, wid: int) -> None:
        """Run the deferred Calculator Clear + View -> Basic for the active owned window, if due."""
        pid = self._win_pids.get(wid)
        if self._pending_calc_reset is not None and self._pending_calc_reset == pid:
            self._pending_calc_reset = None
            win_el = self._win_els.get(wid)
            if win_el is not None:
                self._clear_calculator(win_el)
                self._basic_calculator(pid)

    def _observe_picture_one_call(self) -> dict:
        """One-call picture step (D1): the owned window's PNG and its pixel size. No model call
        here; the hub's PicturePlanner makes the one call per step (locate() for a named target)."""
        wid = self._picture_window()
        if wid is None:
            return {"app": "Desktop", "picture": True, "elements": {}, "text": "", "size": [0, 0], "png": None}
        if self.owned.get(wid) == "Calculator":
            self._apply_pending_calc_reset(wid)
        png = self.backend.capture_window(wid)
        size = _png_size(png) if png else None
        if not png or not size or size[0] <= 0:
            return {"app": self.owned.get(wid, "Mac"), "picture": True, "elements": {}, "text": "",
                    "size": [0, 0], "png": None}
        self._picture_png, self._picture_wid, self._picture_size = png, wid, size
        return {"app": self.owned.get(wid, "Mac"), "picture": True, "elements": {}, "text": "",
                "size": [size[0], size[1]], "png": png}

    _PAIR = re.compile(r"^\s*(-?\d+)\s*,\s*(-?\d+)\s*$")

    def _picture_pair(self, text: str) -> tuple[int, float, float]:
        """Picture pixel coordinates "x,y" (0 <= x < W, 0 <= y < H) -> owned window and window-relative
        point in points (Retina: scale by window width / PNG width)."""
        m = self._PAIR.match(text or "")
        if not m:
            raise RuntimeError(f"refused: {text!r} is not a picture coordinate pair x,y")
        px, py = int(m.group(1)), int(m.group(2))
        W, H = self._picture_size
        if not W or not H or self._picture_wid is None or not self.is_allowed(self._picture_wid):
            raise RuntimeError("refused: no picture of an owned window yet")
        if not (0 <= px < W and 0 <= py < H):
            raise RuntimeError(f"refused: coordinates ({px},{py}) are outside the picture; pick a control from the current picture")
        wid = self._picture_wid
        win_el = self._win_els.get(wid)
        frame = self.backend.frame(win_el) if win_el is not None else None
        if frame is None or frame[2] <= 0 or frame[3] <= 0:
            raise RuntimeError("refused: cannot read the owned window's frame")
        scale_x = frame[2] / float(W)
        scale_y = frame[3] / float(H)
        return wid, px * scale_x, py * scale_y

    def _observe_image(self) -> dict:
        """Picture mode: a PNG of the owned window -> change gate -> at most one observe_image call
        (through the router, `auto`). In live mode the newest streamed observation taken after the
        last action is used instead, so observation latency hides behind the planner's own call."""
        wid = self._picture_window()
        if wid is None:
            return {"app": "Desktop", "elements": {},
                    "text": "No app open. Allowed apps: TextEdit, Calculator."}
        if self.owned.get(wid) == "Calculator":
            self._apply_pending_calc_reset(wid)
        if self._live is not None and self._live.running:
            end = time.time() + 2.5
            while time.time() < end:
                obs = self._live.fresh(after=self._last_action_at)
                if obs is not None:
                    self._ref_labels = dict(obs.get("elements") or {})
                    self._picture_wid = wid
                    self._picture_png = getattr(self._live, "last_png", None)
                    return dict(obs, picture=True)
                time.sleep(0.03)
        if self._picture is None:
            if self.router is None:
                raise RuntimeError("picture mode needs a router for the image observation")
            from .frames import PictureStream
            self._picture = PictureStream(self.router)
        from .frames import settle
        png = settle(lambda: self.backend.capture_window(wid), max_wait=0.8, poll=0.05)
        if png is None:
            return {"app": self.owned.get(wid, "Mac"), "elements": {},
                    "text": "The window could not be captured."}
        self._picture.offer(png)
        obs = self._picture.observe()
        if obs is None:
            obs = {"app": self.owned.get(wid, "Screen"), "elements": {}, "text": ""}
        obs = dict(obs, picture=True)
        self._ref_labels = dict(obs.get("elements") or {})
        self._picture_png = png
        self._picture_wid = wid
        return obs

    def _picture_coords(self, ref: str) -> tuple[int, float, float]:
        """Owned window id and window-relative point for a picture-mode element ("... at (x, y)").
        Retina: the PNG can be larger than the window in points, so scale by window width / PNG width."""
        label = self._ref_labels.get(ref)
        if not label:
            raise RuntimeError(f"no element {ref} on screen")
        m = re.search(r"at \((-?\d+),\s*(-?\d+)\)", label)
        if not m:
            raise RuntimeError(f"refused: element {ref} has no coordinates")
        px, py = float(m.group(1)), float(m.group(2))
        wid = self._picture_wid if self._picture_wid is not None else self._picture_window()
        if wid is None or not self.is_allowed(wid):
            raise RuntimeError("refused: no window launched by this agent is open")
        scale = 1.0
        size = _png_size(self._picture_png or b"")
        if size and size[0] > 0:
            win_el = self._win_els.get(wid)
            frame = self.backend.frame(win_el) if win_el is not None else None
            if frame is not None and frame[2] > 0:
                scale = frame[2] / float(size[0])
        return wid, px * scale, py * scale

    def _act_picture_one_call(self, cmd: Command) -> None:
        """One-call picture commands (D1-D3): `click X,Y` (and send/delete) use pixel coordinates in
        the last picture, converted to the owned window and clicked with the hardware-level click."""
        v = cmd.verb
        if v == "wait":
            self._sleep(float(cmd.target or 1))
            return
        if v == "done":
            return
        if v == "scroll":
            raise RuntimeError("refused: scroll is not supported by this agent")
        if v == "open":
            self.launch(cmd.target or "", cmd.text or None)
            self._last_action_at = time.time()
            return
        if v in ("click", "send", "delete", "pay"):
            wid, x, y = self._picture_pair(cmd.target or "")
            self.click_at(wid, x, y)          # hardware click: front app + frame + hold checked
            self._last_action_at = time.time()
            self._sleep(0.25)
            return
        raise RuntimeError(f"refused: picture mode only supports click X,Y (and send/delete/pay); {v!r} is not available")

    def _act_picture(self, cmd: Command) -> None:
        v = cmd.verb
        if v == "wait":
            self._sleep(float(cmd.target or 1))
            return
        if v == "done":
            return
        if v == "scroll":
            raise RuntimeError("refused: scroll is not supported by this agent")
        if v == "open":
            # The allow-list launcher still applies in picture mode (it starts an owned window).
            self.launch(cmd.target or "", cmd.text or None)
            self._last_action_at = time.time()
            return
        if v in ("click", "send", "delete", "type", "pay"):
            wid, x, y = self._picture_coords(cmd.target or "")
            if not self.is_allowed(wid):
                raise RuntimeError(f"refused: window {wid} was not launched by this agent")
            self.click_at(wid, x, y)          # checks the point is inside the owned window
            if v == "type":
                pid = self._win_pids.get(wid)
                if pid is None:
                    raise RuntimeError("refused: the owned window has no process behind it")
                self.backend.activate(pid)
                self.backend.post_text(pid, cmd.text or "")
            self._last_action_at = time.time()
            self._sleep(0.3)
            return
        raise RuntimeError(f"refused: picture mode only supports click #N (and type #N \"...\", send/delete/pay); {v!r} is not available")

    def observe(self) -> dict:
        if self.observe_mode == "image":
            if self.picture_mode == "one_call":
                return self._observe_picture_one_call()
            return self._observe_image()
        backend = self.backend
        prev_sheet = self._sheet_el
        self._refs = {}
        self._ref_frames = {}
        self._dialog_wid = None
        self._dialog_field = None
        self._dialog_labels = {}
        self._dialog_unreadable = False
        self._sheet_el = None
        self._dialog_real = False
        self._refresh_windows()
        alive = [w for w in self.owned if self.is_allowed(w)]
        if not alive:
            return {"app": "Desktop", "elements": {},
                    "text": "No app open. Allowed apps: TextEdit, Calculator."}
        wid, sheet = None, None
        for w in reversed(alive):
            s = self._find_sheet(w)
            if s is not None:
                wid, sheet = w, s
                break
        if wid is None:
            wid = self._active if self._active in alive else alive[-1]
        app = self.owned[wid]
        pid = self._win_pids.get(wid)
        if sheet is not None:
            self._dialog_wid = wid
            self._sheet_el = sheet
            same_sheet = prev_sheet is not None and backend.same_element(prev_sheet, sheet)
            if not same_sheet:
                self._dialog_dir = None
            # Skip the file browser subtree (measured 347 of 460 nodes on the real panel during
            # development; not recorded in docs/RESULTS.md): the dialog
            # observation only shows the name field and the decision buttons, never browser rows.
            tree = self._dump(sheet, 0, 8, 80, skip_role="AXBrowser")
            if tree is None or not tree.get("children"):
                self._dialog_unreadable = True
                return {"app": f"{app} dialog", "elements": {},
                        "text": "The dialog could not be read."}
            tree["app"] = f"{app} dialog"
            self._dialog_real = _tree_find(tree, identifier="where popup") is not None
            refs: dict = {}
            obs = _dialog_clean(tree, refs=refs)
            for ref, el in refs.items():
                label = obs["elements"][ref]
                role = "Textbox" if label.startswith("Textbox") else "Button"
                self._refs[ref] = (wid, el, role)
                self._ref_frames[ref] = backend.frame(el)
                if label.startswith("Textbox: Save As"):
                    self._dialog_field = el
            self._dialog_labels = dict(obs["elements"])
            if self._dialog_real and self._dialog_dir is not None and self._dialog_field is not None:
                # The real panel's name field holds only the file name; show the full path the
                # Save will write (the folder this agent navigated to), like the Windows dialog.
                name = _clean(_scalar(backend.attr(self._dialog_field, "AXValue")) or "")
                if name and "/" not in name and ":" not in name:
                    for ref, label in list(obs["elements"].items()):
                        if label.startswith("Textbox: Save As"):
                            obs["elements"][ref] = f"Textbox: Save As = {self._dialog_dir / name}"
            return obs
        win_el = self._win_els.get(wid)
        if win_el is None:
            raise RuntimeError("refused: cannot read this window")
        if app == "Calculator":
            self._apply_pending_calc_reset(wid)
        tree = self._dump(win_el, 0, 10, 120)
        if tree is None:
            raise RuntimeError("refused: cannot read this window")
        if pid:
            menu = backend.attr(backend.app_element(pid), "AXMenuBar")
            if menu is not None:
                mt = self._dump(menu, 0, 4, 80)
                if mt is not None:
                    # Only the top-level menus (names, no submenus): the full menu tree (~100 items)
                    # crowds the document elements and the text out of the planner's view.
                    tops = [dict(node, children=[]) for node in list(mt.get("children") or [])[:12]]
                    tree["children"] = list(tree.get("children") or []) + tops
        tree["app"] = app
        refs = {}
        obs = tree_to_elements(tree, max_elements=120, refs=refs)
        for ref, el in refs.items():
            role = obs["elements"][ref].split(":", 1)[0]
            self._refs[ref] = (wid, el, role)
            self._ref_frames[ref] = backend.frame(el)
        if app == "TextEdit":
            # Present the active document plainly: its name, and its full text (the element label
            # cuts the textbox value at 60 chars) or that it is an empty new document.
            title = _clean((obs["text"] or "").splitlines()[0]) if obs["text"] else ""
            content = ""
            for ref, el in refs.items():
                if obs["elements"].get(ref, "").startswith("Textbox"):
                    content = _clean(_scalar(backend.attr(el, "AXValue")) or "")
                    break
            if content:
                obs["text"] = f"{title or 'Untitled'}\nDocument text: {content[:1500]}"
            else:
                obs["text"] = f"{title or 'Untitled'}\n(empty document: type the note into the Textbox, then press cmd+s)"
        if app == "Calculator":
            # Real Calculator names its keys by word ("Add", "Equals"); show the symbol too.
            for ref, label in list(obs["elements"].items()):
                if not label.startswith("Button: "):
                    continue
                name = label[len("Button: "):]
                sym = _CALC_LABELS.get(name.strip().lower())
                if sym and sym not in name:
                    obs["elements"][ref] = f"Button: {sym} ({name})"
            shown = _calculator_display(tree)
            if shown is not None:
                obs["text"] += f"\nDisplay is {shown}"
        return obs

    # ---------- element lookup ----------

    def _ref(self, ref: str, wid: int):
        if ref not in self._refs:
            raise RuntimeError(f"no element {ref} on screen")
        w, el, role = self._refs[ref]
        if w != wid or not self.is_allowed(w):
            raise RuntimeError(f"refused: {ref} belongs to a window this agent did not launch")
        if not self._still_on_screen(ref, el, role):
            raise RuntimeError(f"refused: {ref} is no longer on the window this agent launched")
        return el, role

    def _still_on_screen(self, ref: str, el, role: str) -> bool:
        """Re-read the element before acting: same role, still enabled, and not moved."""
        backend = self.backend
        ax_role = str(backend.attr(el, "AXRole") or "")
        if not ax_role or ROLE_MAP.get(ax_role) != role:
            return False
        if backend.attr(el, "AXEnabled") is False:
            return False
        before = self._ref_frames.get(ref)
        if before is not None and before[2] > 0 and before[3] > 0:
            now = backend.frame(el)
            if now is not None and (abs(now[0] - before[0]) > 8 or abs(now[1] - before[1]) > 8):
                return False
        return True

    # ---------- acting ----------

    def act(self, cmd: Command) -> None:
        if self.observe_mode == "image":
            if self.picture_mode == "one_call":
                self._act_picture_one_call(cmd)
            else:
                self._act_picture(cmd)
            return
        v = cmd.verb
        if v == "open":
            self.launch(cmd.target or "", cmd.text or None)
            return
        if v == "wait":
            self._sleep(float(cmd.target or 1))
            return
        if v == "done":
            return
        if v == "scroll":
            raise RuntimeError("refused: scroll is not supported by this agent")
        if v == "goto":
            raise RuntimeError("refused: the macOS agent has no browser; use the browser agent")
        if v == "press" and not chord_allowed(cmd.target or "", "mac"):
            raise RuntimeError(f"refused: {cmd.target!r} would act outside the launched window")
        wid = self._active_wid()
        if not self.is_allowed(wid):
            raise RuntimeError(f"refused: window {wid} was not launched by this agent")
        pid = self._win_pids.get(wid)
        app = self.owned.get(wid)
        if self._find_sheet(wid) is not None:
            self._guard_dialog(cmd)
            if v == "press":
                self._send_chord(cmd.target or "", wid, pid)
                self._sleep(0.6)
                return
            if v == "type":
                el, _role = self._ref(cmd.target or "", wid)
                if self._dialog_real:
                    self._type_dialog_path(cmd.text or "")
                else:
                    self._set_text(el, pid, cmd.text or "")
                self._sleep(0.3)
                return
            if v in ("click", "send", "delete", "pay"):
                el, role = self._ref(cmd.target or "", wid)
                self._click_element(wid, pid, el, role)
                if self._dialog_labels.get(cmd.target or "", "").lower().endswith("save"):
                    # The sheet closes when the save is done: poll for that instead of a fixed wait.
                    end = time.time() + 1.5
                    while time.time() < end and self._find_sheet(wid) is not None:
                        self._sleep(0.03)
                    self._sleep(0.08)        # let the file land after the sheet closes
                else:
                    self._sleep(0.3)
                return
            raise RuntimeError(f"macOS agent cannot do {v} in a dialog")
        if v == "press":
            chord = (cmd.target or "").strip().lower()
            if chord == "cmd+n":
                # New document: the app opens another window in the same process. Poll for it.
                before = len(self.backend.windows(pid) or [])
                self._send_chord(cmd.target or "", wid, pid)
                end = time.time() + 1.0
                while time.time() < end and len(self.backend.windows(pid) or []) <= before:
                    self._sleep(0.02)
                self._sleep(0.12)
                return
            self._send_chord(cmd.target or "", wid, pid)
            if chord == "cmd+s":
                # A save opens a sheet on a new document: wait for it to appear (poll), then let it draw.
                end = time.time() + 1.0
                while time.time() < end and self._find_sheet(wid) is None:
                    self._sleep(0.02)
                self._sleep(0.15)
            else:
                self._sleep(0.6 if chord.startswith(("cmd", "mod", "command")) else 0.25)
            return
        if v in ("click", "send", "delete", "pay"):
            el, role = self._ref(cmd.target or "", wid)
            self._click_element(wid, pid, el, role)
            self._sleep(0.5 if role == "MenuItem" else 0.3)
            return
        if v == "type":
            if app == "Calculator":
                # Calculator takes the keyboard: `type #N "17+25="` enters the whole expression.
                # The ref only has to be an element of the current observation of this owned window
                # (the prompt says "any Calculator button"); the keys go to the owned process.
                target = cmd.target or ""
                if target not in self._refs:
                    raise RuntimeError(f"no element {target} on screen")
                w, _el, _role = self._refs[target]
                if w != wid or not self.is_allowed(w):
                    raise RuntimeError(f"refused: {target} belongs to a window this agent did not launch")
                text = cmd.text or ""
                if not all(ch in _CALC_ALLOWED for ch in text):
                    raise RuntimeError("Calculator only accepts digits and + - * / = . ( ) %")
                win_el = self._win_els.get(wid)
                before = _calculator_display(self._dump(win_el, 0, 10, 120)) if win_el is not None else None
                self._send_calc_expression(pid, text)
                # The display usually updates with the last key; poll for the change instead of a
                # fixed 0.35 s wait (capped at 0.25 s when the value happens to look the same).
                if before is not None:
                    end = time.time() + 0.25
                    while time.time() < end:
                        win_el = self._win_els.get(wid)
                        now = _calculator_display(self._dump(win_el, 0, 10, 120)) if win_el is not None else None
                        if now is not None and now != before:
                            break
                        self._sleep(0.02)
                self._sleep(0.03)
                return
            el, role = self._ref(cmd.target or "", wid)
            if role != "Textbox":
                raise RuntimeError(f"refused: {cmd.target} is not a text field")
            text = cmd.text or ""
            self._set_text(el, pid, text)
            # Wait for the field to hold the text instead of a fixed sleep (an AX value set is
            # usually immediate); fall back to the old wait when it cannot be read back.
            if not self._wait_for(lambda: (_scalar(self.backend.attr(el, "AXValue")) or "") == text,
                                  timeout=0.5):
                self._sleep(0.3)
            return
        raise RuntimeError(f"macOS agent cannot do {v}")

    def _click_element(self, wid: int, pid: int, el, role: str) -> None:
        backend = self.backend
        ax_role = str(backend.attr(el, "AXRole") or "")
        actions = backend.actions(el) or []
        if ax_role in _PRESS_ROLES:
            if ("AXPress" in actions or not actions) and backend.perform(el, "AXPress"):
                return
        frame = backend.frame(el)
        if frame is None or frame[2] <= 0 or frame[3] <= 0:
            raise RuntimeError(f"cannot click {role}: no accessible action and no position")
        # Pointer click: re-check ownership immediately before, and stay inside the owned window.
        if not self.is_allowed(wid):
            raise RuntimeError(f"refused: window {wid} was not launched by this agent")
        win_el = self._win_els.get(wid)
        win_frame = backend.frame(win_el) if win_el is not None else None
        x, y = frame[0] + frame[2] / 2.0, frame[1] + frame[3] / 2.0
        if win_frame is not None:
            wx, wy, ww, wh = win_frame
            if not (wx <= x <= wx + ww and wy <= y <= wy + wh):
                raise RuntimeError("refused: the element is outside the window this agent launched")
        backend.post_click(pid, x, y)

    def click_at(self, window_id: int, x: float, y: float) -> None:
        """Click a point given in an owned window's own coordinates (0,0 = its top-left, e.g. from a
        picture observation). The point must lie inside that window; it is re-checked as owned
        immediately before the click is posted to that window's process."""
        if not self.is_allowed(window_id):
            raise RuntimeError(f"refused: window {window_id} was not launched by this agent")
        backend = self.backend
        win_el = self._win_els.get(window_id)
        frame = backend.frame(win_el) if win_el is not None else None
        if frame is None:
            raise RuntimeError("refused: cannot read the owned window's position")
        wx, wy, ww, wh = frame
        px, py = float(x), float(y)
        if not (0 <= px <= ww and 0 <= py <= wh):
            raise RuntimeError("refused: the point is outside the window this agent launched")
        if not self.is_allowed(window_id):                 # re-check immediately before the click
            raise RuntimeError(f"refused: window {window_id} was not launched by this agent")
        pid = self._win_pids.get(window_id)
        if pid is None:
            raise RuntimeError("refused: the owned window has no process behind it")
        backend.activate(pid)
        hw = getattr(backend, "hardware_click", None)
        if hw is not None:
            # Hardware-level click (part F1): confirms front app and frame, holds, releases.
            hw(pid, wx + px, wy + py, frame=frame, owned=self.is_allowed(window_id))
        else:
            backend.post_click(pid, wx + px, wy + py)

    def _set_text(self, el, pid: int, text: str) -> None:
        """Set a text field's value directly (literal text), else post unicode events to the process."""
        backend = self.backend
        if backend.is_settable(el, "AXValue") and backend.set_value(el, text):
            return
        if backend.is_settable(el, "AXFocused"):
            backend.set_attr(el, "AXFocused", True)
        backend.activate(pid)
        backend.post_text(pid, text)

    def _send_chord(self, keys: str, wid: int, pid: int) -> None:
        if not chord_allowed(keys, "mac"):
            raise RuntimeError(f"refused: {keys!r} would act outside the launched window")
        if not self.is_allowed(wid):
            raise RuntimeError(f"refused: window {wid} was not launched by this agent")
        from .mac_ax import chord_key
        kc = chord_key(keys)
        if kc is None:
            raise RuntimeError(f"refused: unsupported key or chord {keys!r}")
        self.backend.activate(pid)
        self.backend.post_key(pid, kc[0], kc[1])

    def _send_calc_expression(self, pid: int, text: str) -> None:
        from .mac_ax import _MOD_FLAGS
        self.backend.activate(pid)
        for ch in text.replace(" ", ""):
            shift, code = _CALC_KEYS[ch]
            self.backend.post_key(pid, code, _MOD_FLAGS["shift"] if shift else 0)
            self._sleep(0.03)

    # ---------- real macOS save panel (Where popup + folder browser) ----------

    def _sheet_find(self, role: str | None = None, identifier: str | None = None,
                    title: str | None = None):
        """First live element under the open sheet matching role / AXIdentifier / title."""
        backend = self.backend
        if self._sheet_el is None:
            return None

        def walk(el, depth: int):
            if el is None or depth > 12:
                return None
            # Read each attribute only when the earlier ones match (one AX call per node instead of
            # three on the big save-sheet tree; the sheet walk is on the slow path of every save).
            el_role = str(backend.attr(el, "AXRole") or "")
            if role is not None and el_role != role:
                pass
            elif identifier is not None and str(backend.attr(el, "AXIdentifier") or "") != identifier:
                pass
            elif title is not None and _clean(backend.attr(el, "AXTitle") or "") != title:
                pass
            else:
                return el
            if el_role == "AXBrowser":
                return None              # the file browser's 340+ rows hold no dialog control
            for child in backend.attr(el, "AXChildren") or []:
                found = walk(child, depth + 1)
                if found is not None:
                    return found
            return None

        return walk(self._sheet_el, 0)

    def _where_value(self) -> str | None:
        where = self._sheet_find(identifier="where popup")
        if where is None:
            return None
        return _clean(self.backend.attr(where, "AXValue") or "")

    def _browser_item(self, name: str):
        """The last-column browser cell whose text is `name`, if the save panel shows one."""
        backend = self.backend
        browser = self._sheet_find(role="AXBrowser")
        if browser is None:
            return None
        found: list = []

        def walk(el, depth: int):
            if el is None or depth > 14 or len(found) > 300:
                return
            if str(backend.attr(el, "AXRole") or "") == "AXTextField":
                if _clean(_scalar(backend.attr(el, "AXValue")) or "") == name:
                    found.append(el)
            for child in backend.attr(el, "AXChildren") or []:
                walk(child, depth + 1)

        walk(browser, 0)
        return found[-1] if found else None

    def _wait_for(self, fn, timeout: float = 2.5, interval: float = 0.05):
        """Poll `fn()` until it returns a truthy value or `timeout` seconds pass."""
        end = time.time() + timeout
        while True:
            value = fn()
            if value or time.time() >= end:
                return value
            self._sleep(interval)

    def _sheet_goto_folder(self, dir_path: pathlib.Path) -> bool:
        """Move the save panel to a folder outside the home folder with the standard
        Cmd+Shift+G "Go to the folder" sheet: post the chord to the owned process, set the
        folder field to the absolute path, confirm with its Go button or Return, then check the
        Where popup shows the folder's name."""
        backend = self.backend
        from .mac_ax import chord_key
        if not chord_allowed("cmd+shift+g", "mac"):
            return False
        kc = chord_key("cmd+shift+g")
        pid = self._win_pids.get(self._dialog_wid) if self._dialog_wid is not None else None
        if pid is None and hasattr(backend, "window_pid"):
            pid = backend.window_pid(self._sheet_el)
        if kc is None or pid is None:
            return False

        def go_field():
            cands: dict[str, list] = {"go": [], "other": []}

            def walk(el, depth: int):
                if el is None or depth > 8:
                    return
                role = str(backend.attr(el, "AXRole") or "")
                if role == "AXBrowser":
                    return
                ident = str(backend.attr(el, "AXIdentifier") or "")
                if ident == "GoToFolderTextField" or role == "AXComboBox":
                    cands["go"].append(el)
                    return
                if role == "AXTextField" and ident not in ("saveAsNameTextField", "savePanelSaveAsNameField"):
                    cands["other"].append(el)
                    return
                for child in backend.attr(el, "AXChildren") or []:
                    walk(child, depth + 1)

            walk(self._sheet_el, 0)
            found = cands["go"] or cands["other"]
            return found[0] if found else None

        backend.activate(pid)
        backend.post_key(pid, kc[0], kc[1])
        field = self._wait_for(go_field, timeout=2.0)
        if field is None or not backend.set_value(field, str(dir_path)):
            return False
        self._sleep(0.1)
        go = self._sheet_find(role="AXButton", title="Go")
        if go is not None and backend.perform(go, "AXPress"):
            pass
        else:
            kc_enter = chord_key("enter")
            if kc_enter is None:
                return False
            backend.post_key(pid, kc_enter[0], 0)
        return bool(self._wait_for(lambda: self._where_value() == dir_path.name, timeout=2.0))

    def _sheet_navigate(self, dir_path: pathlib.Path) -> bool:
        """Move the save panel to `dir_path`. Inside the home folder: Where popup -> home folder,
        then AXOpen each path component in the browser. Outside it: the Cmd+Shift+G Go to Folder
        sheet (`_sheet_goto_folder`). Each step is polled (the panel is out-of-process and may be
        slow under load); returns True only when the Where popup shows the expected folder."""
        backend = self.backend
        if self._sheet_el is None:
            return False
        home = pathlib.Path.home().resolve()
        try:
            rel = dir_path.resolve().relative_to(home)
        except ValueError:
            return self._sheet_goto_folder(dir_path)
        if self._sheet_find(role="AXBrowser") is None:
            tri = self._sheet_find(identifier="NS_OPEN_SAVE_DISCLOSURE_TRIANGLE")
            if tri is None or not backend.perform(tri, "AXPress"):
                return False
            if not self._wait_for(lambda: self._sheet_find(role="AXBrowser") is not None):
                return False
        where = self._sheet_find(identifier="where popup")
        if where is None or not backend.perform(where, "AXPress"):
            return False
        home_item = self._wait_for(lambda: self._sheet_find(role="AXMenuItem", title=home.name))
        if home_item is None or not backend.perform(home_item, "AXPress"):
            return False
        # The Where popup can already show the home folder (a fresh sheet opens there), so a poll
        # alone would race the still-closing menu and the pending selection would later undo the
        # next folder open. Keep the settle wait before moving on.
        self._sleep(0.5)                     # let the popup menu close before the next action
        if not self._wait_for(lambda: self._where_value() == home.name):
            return False
        for part in rel.parts:
            if part in ("", ".", ".."):
                return False
            cell = self._wait_for(lambda p=part: self._browser_item(p))
            if cell is None:
                return False
            backend.perform(cell, "AXOpen")
            if not self._wait_for(lambda p=part: self._where_value() == p):
                return False
        return self._where_value() == dir_path.name

    def _type_dialog_path(self, text: str) -> None:
        """`type` into the real save panel: the text is an absolute path inside runs/ (already
        checked by the guard). The panel is navigated to the parent folder by accessibility
        actions (or the Go to Folder sheet when the folder is outside the home folder) and its
        name field is set to the file name; the path itself is never typed by keyboard."""
        backend = self.backend
        target = pathlib.Path(text)
        if not target.is_absolute() or not save_path_allowed(str(target)):
            raise RuntimeError(f"refused: file dialog path {text!r} is outside {RUNS_DIR}")
        dir_path, name = target.parent.resolve(), target.name
        if not name or "/" in name or ":" in name:
            raise RuntimeError("refused: the save dialog needs a plain file name")
        if not self._sheet_navigate(dir_path):
            raise RuntimeError(
                f"refused: could not open {dir_path} in the save dialog (the folder must be inside the "
                f"home folder, or reachable through the save dialog's Go to Folder shortcut)")
        field = self._sheet_find(identifier="saveAsNameTextField") or self._dialog_field
        if field is None or not backend.set_value(field, name):
            raise RuntimeError("refused: could not set the file name in the save dialog")
        if not self._wait_for(lambda: _clean(_scalar(backend.attr(field, "AXValue")) or "") == name, timeout=0.8):
            raise RuntimeError("refused: the save dialog did not accept the file name")
        self._dialog_field = field
        self._dialog_dir = dir_path

    # ---------- save-sheet guard ----------

    def _guard_dialog(self, cmd: Command) -> None:
        """A save sheet may only confirm a path inside runs/. Typing is only into its file-name
        field and only an absolute path inside runs/. An unreadable sheet fails closed: only
        Cancel and pure navigation keys are allowed."""
        v = cmd.verb
        target = cmd.target or ""
        labels = self._dialog_labels or {}
        if v == "type":
            if self._dialog_field is None:
                raise RuntimeError("refused: cannot read this dialog (no file-name field)")
            if not labels.get(target, "").startswith("Textbox: Save As"):
                raise RuntimeError("refused: only the file-name field may be typed in a file dialog")
            if not save_path_allowed(cmd.text or ""):
                raise RuntimeError(f"refused: file dialogs may only use a full path inside {RUNS_DIR}")
            return
        if v == "press":
            if target.strip().lower() in SAFE_DIALOG_KEYS:
                return
            confirming = True
        elif v in ("click", "send", "delete", "pay"):
            label = labels.get(target)
            if label is None:
                raise RuntimeError(f"refused: {target} is not on this dialog")
            if label.startswith("Textbox:"):
                return                       # clicking the name field is not confirming
            name = label.split(":", 1)[1].strip().lower() if ":" in label else ""
            if name in ("cancel", "no", "stop"):
                return                       # Cancel is always allowed
            confirming = True
        else:
            confirming = False
        if confirming:
            if self._dialog_field is None:
                raise RuntimeError("refused: cannot read this dialog (no file-name field)")
            if self._dialog_real:
                # The real panel holds only a file name; the folder is the one this agent
                # navigated to by accessibility actions. Both must still be inside runs/.
                if self._dialog_dir is None:
                    raise RuntimeError("refused: the save dialog is not in a folder inside runs/")
                name = _clean(_scalar(self.backend.attr(self._dialog_field, "AXValue")) or "")
                if not name or "/" in name or ":" in name:
                    raise RuntimeError("refused: the save dialog needs a plain file name")
                target = str(self._dialog_dir / name)
                if not save_path_allowed(target):
                    raise RuntimeError(f"refused: file dialog path {target!r} is outside {RUNS_DIR}")
                if self._where_value() != self._dialog_dir.name:
                    raise RuntimeError("refused: the save dialog is not in the folder this agent opened")
            else:
                value = _scalar(self.backend.attr(self._dialog_field, "AXValue")) or ""
                if not save_path_allowed(value):
                    raise RuntimeError(f"refused: file dialog path {value!r} is outside {RUNS_DIR}")

    # ---------- cleanup ----------

    def reset(self) -> None:
        """Start each task clean: close what the previous task opened."""
        self._pending_calc_reset = None
        self.close()

    def _dismiss_sheet(self, sheet) -> None:
        """Press the discard/cancel button of an unsaved-changes sheet; never Save."""
        backend = self.backend
        tree = self._dump(sheet, 0, 6, 40)
        if tree is None:
            return

        def walk(node: dict) -> None:
            if node.get("role") == "AXButton":
                name = _clean(node.get("title") or node.get("description") or "").lower()
                if name in ("don't save", "delete", "discard", "cancel", "no"):
                    backend.perform(node.get("_el"), "AXPress")
            for child in node.get("children") or []:
                walk(child)

        walk(tree)

    def close(self) -> None:
        """Close everything this agent launched and leave no process or sheet behind."""
        self._pending_calc_reset = None
        try:
            self.stop_live()
        except Exception:  # noqa: BLE001 - a stopped stream never blocks cleanup
            pass
        self._picture = None
        self._ref_labels = {}
        self._picture_png = None
        self._picture_wid = None
        backend = getattr(self, "backend", None)
        pids = sorted(self.allowed_pids)
        if backend is not None:
            takeover = getattr(backend, "takeover", None)
            if takeover is not None and hasattr(takeover, "stop"):
                try:
                    takeover.stop()
                except Exception:  # noqa: BLE001 - a stopped watch never blocks cleanup
                    pass
            for pid in pids:
                backend.terminate(pid)
            deadline = time.time() + 2.0
            while time.time() < deadline:
                alive = [p for p in pids if backend.pid_alive(p)]
                if not alive:
                    break
                for p in alive:
                    for w in (backend.windows(p) or []):
                        role = str(backend.attr(w, "AXRole") or "")
                        if role in DIALOG_ROLES:
                            self._dismiss_sheet(w)
                        else:
                            for k in (backend.attr(w, "AXChildren") or []):
                                if str(backend.attr(k, "AXRole") or "") in DIALOG_ROLES:
                                    self._dismiss_sheet(k)
                time.sleep(0.2)
            for pid in pids:
                if backend.pid_alive(pid):
                    try:
                        backend.force_kill(pid)
                    except OSError:
                        pass
        self.allowed_pids.clear()
        self._pid_app.clear()
        self.owned.clear()
        self._win_els.clear()
        self._win_pids.clear()
        self._refs.clear()
        self._ref_frames.clear()
        self._active = None
        self._dialog_wid = None
        self._dialog_field = None
        self._dialog_labels = {}
        self._dialog_unreadable = False
        self._sheet_el = None
        self._dialog_real = False
        self._dialog_dir = None


def _is_macos() -> bool:
    import sys
    return sys.platform == "darwin"
