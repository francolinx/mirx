"""Linux agent (DGX Spark): the AT-SPI accessibility tree of a window this agent launched itself.

Same allow-list design as the Windows and macOS agents: only windows launched by this agent
(tracked by window handle and process id) from an allow-list of apps may be observed or acted on.
Cannot be run on the Windows build machine; `tree_to_elements` is unit-tested with a recorded tree.

Setup for Franco: docs/SETUP_SPARK.md.
"""

from __future__ import annotations

import subprocess
import time

from ..commands import Command

ALLOWED_APPS = {"text editor": "gedit", "gedit": "gedit", "files": "nautilus", "nautilus": "nautilus",
                "terminal": None, "firefox": "firefox", "chrome": "google-chrome"}
ROLE_MAP = {
    "push button": "Button", "entry": "Textbox", "text": "Textbox", "label": "Text", "link": "Link",
    "menu item": "MenuItem", "check box": "CheckBox", "radio button": "RadioButton", "combo box": "ComboBox",
    "list item": "ListItem", "tree item": "TreeItem", "slider": "Slider", "tab": "TabItem",
}


def tree_to_elements(tree: dict, max_elements: int = 120) -> dict:
    """Convert a recorded AT-SPI tree (nested dicts with role/name/value/children) into the
    Fleetdive observation {"app", "elements": {"#1": "Button: Save"}, "text"}."""
    elements: dict[str, str] = {}
    texts: list[str] = []

    def walk(node: dict) -> None:
        if len(elements) >= max_elements:
            return
        role = ROLE_MAP.get(str(node.get("role", "")).lower())
        name = str(node.get("name") or "").strip()
        value = node.get("value")
        if role == "Text":
            if name:
                texts.append(name)
        elif role:
            label = f"{role}: {name[:60]}" if name else f"{role}: <unnamed>"
            if role == "Textbox" and value not in (None, ""):
                label += f" = {str(value)[:40]}"
            elements[f"#{len(elements) + 1}"] = label
        for child in node.get("children") or []:
            walk(child)

    walk(tree)
    return {"app": tree.get("app") or tree.get("name") or "App", "elements": elements,
            "text": (tree.get("name") or "") + "\n" + "\n".join(dict.fromkeys(texts))[:1500]}


class LinuxAgent:
    """Launch-only-what-we-started agent using AT-SPI (pyatspi) over an X11 session."""

    name = "linux"

    def __init__(self, allowed_apps: tuple[str, ...] = ("gedit", "nautilus", "firefox")):
        import sys
        if not sys.platform.startswith("linux"):
            raise RuntimeError("LinuxAgent runs only on Linux with AT-SPI (pyatspi) installed")
        self.allowed_apps = set(allowed_apps)
        self.owned: dict[int, str] = {}
        self.allowed_pids: set[int] = set()
        self._procs: list[subprocess.Popen] = []

    def is_allowed(self, window_id: int) -> bool:
        return window_id in self.owned and self.owned[window_id] in self.allowed_apps

    def launch(self, app: str) -> int:
        key = app.strip().lower()
        exe = ALLOWED_APPS.get(key)
        if not exe or exe not in self.allowed_apps:
            raise RuntimeError(f"refused: app not on the allow-list: {app!r}")
        proc = subprocess.Popen([exe])
        self._procs.append(proc)
        time.sleep(2.0)
        self.allowed_pids.add(proc.pid)
        self.owned[proc.pid] = exe          # on X11 the top-level window is matched by its _NET_WM_PID
        return proc.pid

    def observe(self) -> dict:
        import pyatspi  # type: ignore  # only available on Linux
        if not self.owned:
            return {"app": "Desktop", "elements": {}, "text": "No app open."}
        pid = next(iter(self.owned))

        def dump(acc, depth=0):
            return {"role": acc.getRoleName(), "name": acc.name, "value": None,
                    "children": [dump(acc.getChildAtIndex(i), depth + 1) for i in range(min(acc.childCount, 80))]
                    if depth < 8 else []}

        desktop = pyatspi.Registry.getDesktop(0)
        for app in desktop:
            if app is not None and app.get_process_id() == pid:
                tree = dump(app)
                tree["app"] = self.owned[pid]
                return tree_to_elements(tree)
        return {"app": "Desktop", "elements": {}, "text": "Window not found."}

    def act(self, cmd: Command) -> None:
        raise RuntimeError("LinuxAgent actuation is not exercised on the Windows build machine; see docs/SETUP_SPARK.md")

    def close(self) -> None:
        for p in self._procs:
            try:
                p.terminate()
            except Exception:
                pass
        self.owned.clear()
