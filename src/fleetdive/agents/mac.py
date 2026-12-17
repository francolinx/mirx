"""macOS agent: the accessibility tree of a window this agent launched itself (PyObjC, macOS only).

Same allow-list design as the Windows agent: only windows launched by this agent (tracked by
window handle and process id) from an allow-list of apps may be observed or acted on.
Cannot be run on the Windows build machine; `tree_to_elements` is unit-tested with a recorded tree.

Setup for Franco: docs/SETUP_MAC.md.
"""

from __future__ import annotations

import subprocess
import time

from ..commands import Command

ALLOWED_APPS = {"notepad-like": "Notes", "notes": "Notes", "calculator": "Calculator", "textedit": "TextEdit",
                "safari": "Safari", "chrome": "Google Chrome"}
BUNDLE_IDS = {"Notes": "com.apple.Notes", "Calculator": "com.apple.calculator", "TextEdit": "com.apple.TextEdit"}
ROLE_MAP = {
    "AXButton": "Button", "AXTextField": "Textbox", "AXTextArea": "Textbox", "AXStaticText": "Text",
    "AXLink": "Link", "AXMenuItem": "MenuItem", "AXCheckBox": "CheckBox", "AXRadioButton": "RadioButton",
    "AXPopUpButton": "ComboBox", "AXComboBox": "ComboBox", "AXTabGroup": "TabGroup", "AXRow": "Row",
    "AXCell": "Cell", "AXSlider": "Slider", "AXTable": "Table", "AXOutline": "Outline",
}


def tree_to_elements(tree: dict, max_elements: int = 120) -> dict:
    """Convert a recorded macOS accessibility tree (nested dicts with role/title/value/children)
    into the Fleetdive observation: {"app", "elements": {"#1": "Button: Save", ...}, "text"}."""
    elements: dict[str, str] = {}
    texts: list[str] = []

    def walk(node: dict) -> None:
        if len(elements) >= max_elements:
            return
        role = ROLE_MAP.get(node.get("role"))
        title = (node.get("title") or node.get("description") or "").strip()
        value = node.get("value")
        if role == "Text":
            if title:
                texts.append(title)
        elif role:
            label = f"{role}: {title[:60]}" if title else f"{role}: <unnamed>"
            if role == "Textbox" and value not in (None, ""):
                label += f" = {str(value)[:40]}"
            ref = f"#{len(elements) + 1}"
            elements[ref] = label
        for child in node.get("children") or []:
            walk(child)

    walk(tree)
    return {"app": tree.get("app") or tree.get("title") or "App", "elements": elements,
            "text": (tree.get("title") or "") + "\n" + "\n".join(dict.fromkeys(texts))[:1500]}


class MacAgent:
    """Launch-only-what-we-started agent. Needs macOS + PyObjC (ApplicationServices)."""

    name = "mac"

    def __init__(self, allowed_apps: tuple[str, ...] = tuple(BUNDLE_IDS)):
        if not _is_macos():
            raise RuntimeError("MacAgent runs only on macOS with PyObjC installed")
        self.allowed_apps = set(allowed_apps)
        self.owned: dict[int, str] = {}          # AXUIElement handle (id) -> app name
        self.allowed_pids: set[int] = set()
        self._procs: list[subprocess.Popen] = []
        self._refs: dict[str, tuple[int, object, str]] = {}

    def is_allowed(self, window_id: int) -> bool:
        return window_id in self.owned and self.owned[window_id] in self.allowed_apps

    def launch(self, app: str) -> int:
        key = app.strip().lower()
        bundle = BUNDLE_IDS.get(ALLOWED_APPS.get(key, app.strip()))
        if not bundle or ALLOWED_APPS.get(key, app.strip()) not in self.allowed_apps:
            raise RuntimeError(f"refused: app not on the allow-list: {app!r}")
        from ApplicationServices import AXUIElementCreateApplication, AXUIElementCopyAttributeValue  # type: ignore
        proc = subprocess.Popen(["open", "-na", app.strip()])
        self._procs.append(proc)
        time.sleep(2.5)
        import subprocess as sp
        pid = int(sp.check_output(["pgrep", "-n", "-f", app.strip()]).decode().strip())
        self.allowed_pids.add(pid)
        root = AXUIElementCreateApplication(pid)
        windows = AXUIElementCopyAttributeValue(root, "AXWindows", None)[1]
        h = int(id(windows[0]))
        self.owned[h] = app.strip()
        return h

    def _window(self, window_id: int):
        if not self.is_allowed(window_id):
            raise RuntimeError(f"refused: window {window_id} was not launched by this agent")
        from ApplicationServices import AXUIElementCopyAttributeValue  # type: ignore
        windows = AXUIElementCopyAttributeValue(self._root, "AXWindows", None)[1]
        return windows[0]

    def observe(self) -> dict:
        from ApplicationServices import AXUIElementCopyAttributeValue  # type: ignore
        if not self.owned:
            return {"app": "Desktop", "elements": {}, "text": "No app open."}
        wid = next(iter(self.owned))
        win = self._window(wid)

        def dump(el, depth=0):
            role = AXUIElementCopyAttributeValue(el, "AXRole", None)[1]
            title = AXUIElementCopyAttributeValue(el, "AXTitle", None)[1]
            value = AXUIElementCopyAttributeValue(el, "AXValue", None)[1]
            kids = AXUIElementCopyAttributeValue(el, "AXChildren", None)[1] or []
            return {"role": role, "title": title, "value": value,
                    "children": [dump(k, depth + 1) for k in list(kids)[:80]] if depth < 8 else []}

        tree = dump(win)
        tree["app"] = self.owned[wid]
        obs = tree_to_elements(tree)
        return obs

    def act(self, cmd: Command) -> None:
        raise RuntimeError("MacAgent actuation is not exercised on the Windows build machine; see docs/SETUP_MAC.md")

    def close(self) -> None:
        for h in list(self.owned):
            try:
                from ApplicationServices import AXUIElementPerformAction  # type: ignore
                AXUIElementPerformAction(h, "AXPress")
            except Exception:
                pass
        self.owned.clear()


def _is_macos() -> bool:
    import sys
    return sys.platform == "darwin"
