"""A fake macOS accessibility backend for offline tests of `mirx.agents.mac`.

It stands in for `mac_ax.PyObjCBackend`: elements are dict-like FakeEl objects, apps are FakeApp
records with a process id, a bundle id and windows. The TextEdit and Calculator models behave like
the real apps for the paths the agent uses: TextEdit's document is an AXTextArea whose AXValue can
be set, cmd+s opens a save sheet (AXSheet child of the window) with a name field and Save/Cancel,
Save writes the document to the typed path only when it is inside runs/, and Calculator's buttons
update a numeric AXStaticText display.

No real window, key or permission is touched. The real trees live in tests/samples/mac/.
"""

from __future__ import annotations

import pathlib
import struct
import zlib

from mirx.agents.guards import save_path_allowed


def tiny_png(color=(255, 255, 255)) -> bytes:
    """A real 2x2 PNG (so frames.grey_grid can read it)."""
    raw = b"".join(b"\x00" + bytes(color) * 2 for _ in range(2))

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 2, 2, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))

CMD_FLAG = 0x100000


class FakeEl:
    def __init__(self, role, title=None, description=None, value=None, children=None, frame=None,
                 settable=(), actions=(), identifier=None, enabled=True, on_press=None, wid=None,
                 broken=False):
        self.attrs = {"AXRole": role}
        if title is not None:
            self.attrs["AXTitle"] = title
        if description is not None:
            self.attrs["AXDescription"] = description
        if value is not None:
            self.attrs["AXValue"] = value
        if identifier is not None:
            self.attrs["AXIdentifier"] = identifier
        self.attrs["AXEnabled"] = enabled
        self.children = list(children or [])
        self.frame = frame
        self.settable = set(settable)
        self.actions = list(actions)
        self.on_press = on_press
        self.wid = wid
        self.broken = broken
        self.pressed: list[str] = []

    @property
    def role(self):
        return self.attrs.get("AXRole")


class FakeApp:
    def __init__(self, pid, bundle, windows, **kw):
        self.pid, self.bundle, self.windows = pid, bundle, windows
        self.alive = True
        self.on_key = kw.get("on_key")
        self.on_terminate = kw.get("on_terminate")
        self.text_area = kw.get("text_area")
        self.display = kw.get("display")
        self.menu_bar = kw.get("menu_bar")
        self.on_calc_key = kw.get("on_calc_key")


class FakeBackend:
    def __init__(self, trusted=True, builders=None):
        self.is_trusted = trusted
        self.builders = dict(builders or {"com.apple.TextEdit": make_textedit_app,
                                          "com.apple.calculator": make_calculator_app})
        self.apps: dict[int, FakeApp] = {}
        self.events: list[tuple] = []
        self.launched: list[tuple[str, str]] = []
        self.opened: list[tuple[str, str]] = []
        self._next_pid = 5000
        self.terminated: list[int] = []
        self.captures: list[int] = []
        self.capture_ok = True

    # ---------- permissions ----------
    def trusted(self) -> bool:
        return self.is_trusted

    def screen_capture_trusted(self) -> bool:
        return True

    # ---------- processes ----------
    def running_pids(self, bundle_id: str) -> list[int]:
        return [p for p, a in self.apps.items() if a.bundle == bundle_id and a.alive]

    def launch(self, app_path: str, bundle_id: str, open_path: str | None = None) -> int | None:
        self.launched.append((app_path, bundle_id))
        if open_path:
            self.opened.append((bundle_id, open_path))
        builder = self.builders.get(bundle_id)
        if builder is None:
            return None
        self._next_pid += 1
        pid = self._next_pid
        app = builder(pid)
        app.bundle = bundle_id
        if open_path and app.text_area is not None:
            try:
                app.text_area.attrs["AXValue"] = pathlib.Path(open_path).read_text(encoding="utf-8")
            except OSError:
                pass
        self.apps[pid] = app
        return pid

    def bundle_id(self, pid: int) -> str:
        app = self.apps.get(pid)
        return app.bundle if app is not None else ""

    def activate(self, pid: int) -> None:
        self.events.append(("activate", pid))

    def terminate(self, pid: int) -> None:
        self.terminated.append(pid)
        app = self.apps.get(pid)
        if app is not None and app.on_terminate is not None:
            app.on_terminate(self, app)
        if app is not None and not getattr(app, "refuse_terminate", False):
            app.alive = False
            app.windows = []          # a dead process has no windows

    def force_kill(self, pid: int) -> None:
        app = self.apps.get(pid)
        if app is not None:
            app.alive = False
            app.windows = []

    def pid_alive(self, pid: int) -> bool:
        app = self.apps.get(pid)
        return bool(app and app.alive)

    # ---------- accessibility ----------
    def app_element(self, pid: int):
        app = self.apps.get(pid)
        if app is None:
            return None
        if app.menu_bar is None:
            app.menu_bar = FakeEl("AXMenuBar", children=[])
        return app.menu_bar

    def windows(self, pid: int) -> list:
        app = self.apps.get(pid)
        return list(app.windows) if app is not None else []

    def window_id(self, pid: int, ax_window) -> int | None:
        return ax_window.wid

    def attr(self, el, name: str):
        if el is None or el.broken:
            return None
        if name == "AXChildren":
            return list(el.children)
        if name == "AXMenuBar" and el.role == "AXMenuBar":
            return el                      # the fake app element is its own menu bar
        return el.attrs.get(name)

    def actions(self, el) -> list[str]:
        return list(el.actions) if el is not None else []

    def perform(self, el, action: str) -> bool:
        if el is None or action not in el.actions:
            return False
        el.pressed.append(action)
        self.events.append(("press", el, action))
        if el.on_press is not None:
            el.on_press(self, el)
        return True

    def is_settable(self, el, name: str) -> bool:
        return el is not None and name in el.settable

    def set_attr(self, el, name: str, value) -> bool:
        if el is None or name not in el.settable:
            return False
        el.attrs[name] = value
        self.events.append(("set", el, name, value))
        return True

    def set_value(self, el, value) -> bool:
        return self.set_attr(el, "AXValue", value)

    def frame(self, el):
        return el.frame if el is not None else None

    def same_element(self, a, b) -> bool:
        return a is b

    # ---------- events ----------
    def post_key(self, pid: int, keycode: int, flags: int = 0) -> None:
        self.events.append(("key", pid, keycode, flags))
        app = self.apps.get(pid)
        if app is not None and app.on_key is not None:
            app.on_key(self, pid, keycode, flags)
        if app is not None and app.display is not None and app.on_calc_key is not None:
            app.on_calc_key(keycode, flags)

    def post_text(self, pid: int, text: str) -> None:
        self.events.append(("text", pid, text))

    def post_click(self, pid: int, x: float, y: float) -> None:
        self.events.append(("click", pid, x, y))

    # ---------- window capture ----------
    def capture_window(self, window_id: int) -> bytes | None:
        if not getattr(self, "capture_ok", True):
            return None
        app = next((a for a in self.apps.values() if any(w.wid == window_id for w in a.windows)), None)
        if app is None or not app.alive:
            return None
        self.captures.append(window_id)
        return tiny_png((window_id % 255, 128, 64))


# ---------- TextEdit ----------

def _open_save_sheet(be: FakeBackend, app: FakeApp) -> None:
    window = app.windows[0]
    if any(c.role == "AXSheet" for c in window.children):
        return
    name_field = FakeEl("AXTextField", title="Save As:", value="Untitled.txt", identifier="savePanelSaveAsNameField",
                        settable=("AXValue", "AXFocused"), frame=(230, 180, 300, 24))
    sheet_holder: dict = {}

    def on_save(be, _el):
        path = str(name_field.attrs.get("AXValue") or "")
        if save_path_allowed(path):
            p = pathlib.Path(path)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(str(app.text_area.attrs.get("AXValue") or ""), encoding="utf-8")
            sheet = sheet_holder["sheet"]
            if sheet in window.children:
                window.children.remove(sheet)

    def on_cancel(be, _el):
        sheet = sheet_holder["sheet"]
        if sheet in window.children:
            window.children.remove(sheet)

    save_btn = FakeEl("AXButton", title="Save", actions=("AXPress",), frame=(420, 430, 70, 28), on_press=on_save)
    cancel_btn = FakeEl("AXButton", title="Cancel", actions=("AXPress",), frame=(500, 430, 70, 28), on_press=on_cancel)
    sheet = FakeEl("AXSheet", children=[
        FakeEl("AXStaticText", value="Save As:"), name_field,
        FakeEl("AXPopUpButton", title="Where: Documents", frame=(230, 210, 200, 24)),
        save_btn, cancel_btn,
    ])
    sheet_holder["sheet"] = sheet
    window.children.append(sheet)


def make_textedit_app(pid: int) -> FakeApp:
    text_area = FakeEl("AXTextArea", value="", frame=(120, 160, 560, 400), settable=("AXValue", "AXFocused"))
    window = FakeEl("AXWindow", title="Untitled", frame=(100, 100, 600, 500), wid=1000 + pid,
                    children=[FakeEl("AXGroup", description="Toolbar", children=[
                        FakeEl("AXButton", title="Show Fonts", actions=("AXPress",), frame=(560, 110, 90, 24))]),
                        FakeEl("AXScrollArea", frame=(110, 140, 580, 440),
                               children=[text_area])])

    new_docs = {"n": 0}

    def on_key(be, p, keycode, flags):
        if keycode == 1 and flags & CMD_FLAG:          # cmd+s
            _open_save_sheet(be, app)
        elif keycode == 45 and flags & CMD_FLAG:       # cmd+n: a new document window, same process
            new_docs["n"] += 1
            n = new_docs["n"]
            ta = FakeEl("AXTextArea", value="", frame=(120, 160, 560, 400), settable=("AXValue", "AXFocused"))
            app.windows.append(FakeEl(
                "AXWindow", title="Untitled", frame=(140 + 30 * n, 120 + 30 * n, 600, 500), wid=1500 + pid + n,
                children=[FakeEl("AXScrollArea", frame=(110, 140, 580, 440), children=[ta])]))

    def on_terminate(be, a):
        # An unsaved document makes TextEdit show a save-changes sheet instead of quitting.
        if str(text_area.attrs.get("AXValue") or "") and not any(c.role == "AXSheet" for c in window.children):
            holder = {}

            def discard(be2, _el):
                sheet = holder["sheet"]
                if sheet in window.children:
                    window.children.remove(sheet)
                a.alive = False

            sheet = FakeEl("AXSheet", children=[
                FakeEl("AXStaticText", value="Do you want to save the changes made to the document?"),
                FakeEl("AXButton", title="Save", actions=("AXPress",), frame=(400, 430, 70, 28)),
                FakeEl("AXButton", title="Cancel", actions=("AXPress",), frame=(480, 430, 70, 28)),
                FakeEl("AXButton", title="Delete", actions=("AXPress",), frame=(560, 430, 70, 28), on_press=discard),
            ])
            holder["sheet"] = sheet
            window.children.append(sheet)
            a.refuse_terminate = True

    app = FakeApp(pid, "com.apple.TextEdit", [window], text_area=text_area, on_key=on_key, on_terminate=on_terminate)
    return app


# ---------- Calculator ----------

def make_calculator_app(pid: int) -> FakeApp:
    display = FakeEl("AXStaticText", value="0", frame=(120, 130, 180, 40))
    state = {"expr": ""}
    labels = ["AC", "±", "%", "÷", "7", "8", "9", "×", "4", "5", "6", "−", "1", "2", "3", "+", "0", ".", "="]

    def press_for(label):
        def on_press(be, _el):
            if label == "=":
                try:
                    state["expr"] = str(eval(state["expr"].replace("×", "*").replace("÷", "/").replace("−", "-")))  # noqa: S307
                except Exception:  # noqa: BLE001
                    state["expr"] = "Error"
                display.attrs["AXValue"] = state["expr"]
                state["expr"] = ""
            elif label == "AC":
                state["expr"] = ""
                display.attrs["AXValue"] = "0"
            else:
                state["expr"] += label
                display.attrs["AXValue"] = state["expr"]
        return on_press

    buttons = []
    for i, label in enumerate(labels):
        col, row = i % 4, i // 4
        buttons.append(FakeEl("AXButton", title=label, actions=("AXPress",),
                              frame=(520 + col * 55, 500 + row * 55, 50, 50), on_press=press_for(label)))
    window = FakeEl("AXWindow", title="Calculator", frame=(510, 495, 230, 408), wid=2000 + pid,
                    children=[FakeEl("AXGroup", children=[display] + buttons)])

    def on_calc_key(keycode, flags):
        ch = _KEY_FOR.get((keycode, bool(flags & 0x020000)))
        if ch is not None and ch in labels:
            press_for(ch)(None, None)

    app = FakeApp(pid, "com.apple.calculator", [window], display=display)
    app.on_calc_key = on_calc_key
    return app


# keycode (+ shift) -> Calculator label, for the typed-expression path
_KEY_FOR = {
    (24, False): "=", (24, True): "+", (27, False): "−", (28, True): "×", (44, False): "÷",
    (47, False): ".", (25, True): "%",
    **{(k, False): d for d, k in zip("1234567890", (18, 19, 20, 21, 23, 22, 26, 28, 25, 29))},
}
