"""Windows desktop agent: UI Automation on windows it launched itself.

Allow-list: the agent only acts on windows it launched (tracked by window handle and process id)
from Notepad, Calculator or Paint. Any other window is refused, even if it is visible.
"""

from __future__ import annotations

import ctypes
import subprocess
import time
from ctypes import wintypes

from ..commands import Command

ALLOWED_APPS = {
    "notepad": ("notepad.exe", "Notepad"),
    "calculator": ("calc.exe", "Calculator"),
    "paint": ("mspaint.exe", "Paint"),
}
ALLOWED_EXES = {"notepad.exe", "calculatorapp.exe", "calc.exe", "mspaint.exe", "applicationframehost.exe"}
ROLE = {
    "Button": "Button", "Edit": "Textbox", "Document": "Textbox", "Text": "Text",
    "MenuItem": "MenuItem", "CheckBox": "CheckBox", "RadioButton": "RadioButton",
    "ComboBox": "ComboBox", "TabItem": "TabItem", "ListItem": "ListItem", "Hyperlink": "Link",
    "Spinner": "Spinner", "Slider": "Slider", "DataItem": "DataItem", "TreeItem": "TreeItem",
}

_user32 = ctypes.windll.user32
_GW_OWNER = 4
_WM_CLOSE = 0x0010


def _enum_visible() -> list[dict]:
    out = []

    @ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)
    def cb(h, _l):
        if _user32.IsWindowVisible(h):
            pid = wintypes.DWORD()
            _user32.GetWindowThreadProcessId(h, ctypes.byref(pid))
            title = ctypes.create_unicode_buffer(256)
            _user32.GetWindowTextW(h, title, 256)
            cls = ctypes.create_unicode_buffer(128)
            _user32.GetClassNameW(h, cls, 128)
            out.append({"hwnd": int(h), "pid": pid.value, "title": title.value, "class": cls.value,
                        "owner": int(_user32.GetWindow(h, _GW_OWNER) or 0)})
        return True

    _user32.EnumWindows(cb, 0)
    return out


def name_ok(c) -> bool:
    return (c.window_text() or "").strip() in ("Save", "Cancel", "Open", "Don't save", "Yes", "No", "OK")


def hwnd_owner(hwnd: int) -> int:
    return int(_user32.GetWindow(hwnd, _GW_OWNER) or 0)


def _exe_name(pid: int) -> str:
    try:
        from pywinauto import Application
        return (Application(backend="uia").connect(process=pid).process_module() or "").lower()
    except Exception:
        return ""


class WindowsAgent:
    name = "windows"

    def __init__(self, allowed_apps: tuple[str, ...] = tuple(ALLOWED_APPS)):
        self.allowed_apps = set(allowed_apps)
        self.owned: dict[int, str] = {}          # hwnd -> app name, windows we launched
        self.allowed_pids: set[int] = set()
        self._procs: list[subprocess.Popen] = []
        self._refs: dict[str, tuple[int, object, str]] = {}
        self._active: int | None = None

    # ---------- launch and ownership ----------

    def launch(self, app: str) -> int:
        key = app.strip().lower()
        if key not in self.allowed_apps or key not in ALLOWED_APPS:
            raise RuntimeError(f"refused: app not on the allow-list: {app!r}")
        exe, token = ALLOWED_APPS[key]
        before = {w["hwnd"] for w in _enum_visible()}
        proc = subprocess.Popen([exe])
        self._procs.append(proc)
        end = time.time() + 15
        found: list[dict] = []
        while time.time() < end:
            for w in _enum_visible():
                if (w["hwnd"] not in before and token.lower() in w["title"].lower()
                        and w["class"] not in ("SysShadow", "tooltips_class32")):
                    if all(f["hwnd"] != w["hwnd"] for f in found):
                        found.append(w)
            if found:
                time.sleep(1.2)          # let splash/launcher windows settle
                alive = [w for w in _enum_visible() if any(f["hwnd"] == w["hwnd"] for f in found)]
                if alive:
                    for w in alive:
                        self.owned[w["hwnd"]] = key
                        self.allowed_pids.add(w["pid"])
                    self.allowed_pids.add(proc.pid)
                    self._active = alive[-1]["hwnd"]
                    time.sleep(0.4)
                    return self._active
            time.sleep(0.25)
        raise RuntimeError(f"launched {exe} but no {token} window appeared")

    def _owned_dialogs(self) -> list[dict]:
        wins = _enum_visible()
        out = []
        for w in wins:
            if w["class"] != "#32770":
                continue
            owner, hops = w["owner"], 0
            while owner and hops < 5:
                if owner in self.owned:
                    out.append(w)
                    break
                owner = next((x["owner"] for x in wins if x["hwnd"] == owner), 0)
                hops += 1
        return out

    def is_allowed(self, hwnd: int) -> bool:
        """A window may be acted on only if this agent launched it (or it is its own dialog)."""
        if hwnd in self.owned:
            app = self.owned[hwnd]
            return app in self.allowed_apps
        return any(d["hwnd"] == hwnd for d in self._owned_dialogs())

    def _active_hwnd(self) -> int:
        dialogs = self._owned_dialogs()
        if dialogs:
            return dialogs[0]["hwnd"]        # EnumWindows is in z-order: the top-most dialog is active
        alive = [h for h in self.owned if any(w["hwnd"] == h for w in _enum_visible())]
        if not alive:
            raise RuntimeError("no window launched by this agent is open; use: open \"Notepad\"")
        return self._active if self._active in alive else alive[-1]

    def _wrapper(self, hwnd: int):
        if not self.is_allowed(hwnd):
            raise RuntimeError(f"refused: window {hwnd} was not launched by this agent")
        from pywinauto import Desktop
        return Desktop(backend="uia").window(handle=hwnd)

    # ---------- observe / act ----------

    def observe(self) -> dict:
        try:
            hwnd = self._active_hwnd()
        except RuntimeError:
            return {"app": "Desktop", "elements": {}, "text": "No app open. Allowed apps: Notepad, Calculator, Paint."}
        win = self._wrapper(hwnd)
        is_dialog = hwnd not in self.owned
        self._refs, elements, texts = {}, {}, []
        for c in win.descendants():
            try:
                ct = c.element_info.control_type
                role = ROLE.get(ct)
                if not role:
                    continue
                if is_dialog:
                    # Dialogs: only the real fields and decision buttons matter (the file picker
                    # also exposes dozens of list properties and toolbar buttons).
                    aid = ""
                    try:
                        aid = c.automation_id() or ""
                    except Exception:
                        pass
                    cls_name = c.class_name() or ""
                    keep = (aid in ("1001", "1148", "1", "2", "1136", "6", "7") and ct in ("Edit", "Button")
                            or (ct == "Edit" and cls_name == "Edit")
                            or (ct == "Button" and name_ok(c) and not aid.startswith("DropDown")))
                    if not keep:
                        continue
                try:
                    if not c.is_visible():
                        continue
                except Exception:
                    pass
                name = (c.window_text() or "").replace("\n", " ").strip()
                if role == "Text":
                    if name:
                        texts.append(name)
                    continue
                if not name and role != "Textbox":
                    continue
                ref = f"#{len(elements) + 1}"
                label = f"{role}: {name[:60]}"
                if ct == "Edit":
                    try:
                        value = str(c.iface_value.CurrentValue or "")
                    except Exception:
                        value = name
                    if value:
                        label += f" = {value[:60]}"
                elements[ref] = label
                self._refs[ref] = (hwnd, c, ct)
                if len(elements) >= 120:
                    break
            except Exception:
                continue
        title = win.window_text()
        if is_dialog:
            owner_app = next((self.owned.get(w["hwnd"]) for w in _enum_visible() if w["hwnd"] == hwnd_owner(hwnd)), "")
            app = f"{(owner_app or 'App').title()} dialog"
        else:
            app = (self.owned.get(hwnd) or ("notepad" if "notepad" in title.lower() else
                                            "calculator" if "calculator" in title.lower() else "paint")).title()
        text = title + "\n" + "\n".join(dict.fromkeys(texts))[:1500]
        return {"app": app, "elements": elements, "text": text}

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
        if v == "goto":
            raise RuntimeError("refused: the Windows agent has no browser; use the browser agent")
        hwnd = self._active_hwnd()
        win = self._wrapper(hwnd)
        if v in ("click", "send", "delete"):
            _, c, ct = self._ref(cmd.target or "", hwnd)
            if ct == "MenuItem":
                try:
                    c.expand()
                except Exception:
                    c.invoke()
            elif ct in ("Button", "CheckBox", "RadioButton", "TabItem", "ListItem", "Hyperlink"):
                try:
                    c.invoke()
                except Exception:
                    c.click_input()
            else:
                c.click_input()
        elif v == "type":
            _, c, ct = self._ref(cmd.target or "", hwnd)
            text = cmd.text or ""
            if ct == "Edit" and (c.class_name() or "") == "Edit":
                # Dialog fields (Save as): UIA SetValue is ignored by the shell dialog; type keys.
                c.click_input()
                time.sleep(0.15)
                c.type_keys("^a")
                c.type_keys(text, with_spaces=True, pause=0.005)
            else:
                try:
                    c.iface_value.SetValue(text)        # Notepad's document control
                except Exception:
                    c.click_input()
                    c.type_keys(text, with_spaces=True, pause=0.01)
        elif v == "press":
            win.set_focus()
            from pywinauto.keyboard import send_keys
            send_keys(_chord(cmd.target or ""))
        elif v == "scroll":
            return
        else:
            raise RuntimeError(f"windows agent cannot do {v}")
        time.sleep(0.35)

    def _ref(self, ref: str, hwnd: int):
        if ref not in self._refs:
            raise RuntimeError(f"no element {ref} on screen")
        h, c, ct = self._refs[ref]
        if h != hwnd or not self.is_allowed(h):
            raise RuntimeError(f"refused: {ref} belongs to a window this agent did not launch")
        return h, c, ct

    def close(self) -> None:
        """Close every window this agent opened; dismiss its own save prompts without saving."""
        for _ in range(3):
            wins = [w for w in _enum_visible() if w["hwnd"] in self.owned]
            dialogs = self._owned_dialogs()
            if not wins and not dialogs:
                break
            for d in dialogs:
                try:
                    dw = self._wrapper(d["hwnd"])
                    btn = dw.child_window(title="Don't save", control_type="Button")
                    if btn.exists():
                        btn.invoke()
                        continue
                except Exception:
                    pass
                _user32.PostMessageW(d["hwnd"], _WM_CLOSE, 0, 0)
            for w in wins:
                _user32.PostMessageW(w["hwnd"], _WM_CLOSE, 0, 0)
            time.sleep(0.8)
        self.owned.clear()
        self._refs.clear()


def _chord(keys: str) -> str:
    names = {"enter": "{ENTER}", "tab": "{TAB}", "esc": "{ESC}", "escape": "{ESC}", "backspace": "{BACKSPACE}",
             "delete": "{DELETE}", "up": "{UP}", "down": "{DOWN}", "left": "{LEFT}", "right": "{RIGHT}",
             "home": "{HOME}", "end": "{END}", "space": " "}
    mods = {"ctrl": "^", "control": "^", "mod": "^", "alt": "%", "shift": "+"}
    out = ""
    for part in [p.strip().lower() for p in keys.split("+") if p.strip()]:
        if part in mods:
            out += mods[part]
        elif part in names:
            out += names[part]
        elif len(part) == 1:
            out += part
        else:
            out += "{" + part.upper() + "}"
    return out
