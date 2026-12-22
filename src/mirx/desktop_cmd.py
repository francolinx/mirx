"""Real-desktop steps for voice mode: open any installed app, type, press keys and scroll in the window
in front, close or switch windows.

    {"do": "open", "app": "Google Chrome"}     {"do": "type", "text": "fireworks ai"}
    {"do": "keys", "keys": "ctrl+t"}           {"do": "scroll", "dir": "down", "amount": 3}
    {"do": "window", "op": "close"}            {"do": "window", "op": "switch", "app": "Notepad"}

These act on the person's real desktop, so they run only after the person at this computer turned
real-desktop mode on by typing a word (src/mirx/real_gate.py), and every step passes the checks here and
the policy gate (src/mirx/policy.py) before anything is sent:

- a forbidden app is not opened, and nothing is typed or pressed while one is in front;
- text that looks like a password, key or card number is not typed, and nothing is typed into a
  password field, a terminal, the Run box or the Start menu's search (text there runs as a command);
- only the keys in ALLOWED_KEYS are pressed; Delete is not one of them, and Enter is refused while a
  mail or chat program is in front, because there it sends;
- the work stops the moment `stop()` says so (the person's hand on the mouse, the stop button, "stop").

Nothing on the screen is read here: these steps do not need it. What Nexus `auto` decides is which steps
the spoken words ask for (voice_intent.interpret_real); what may run is decided by this file.
Windows only.
"""

from __future__ import annotations

import difflib
import json
import re
import subprocess
import sys
import time

from . import window_cmd
from .commands import Command

MAX_STEPS = 8
DOS = ("open", "type", "keys", "scroll", "window", "wait")
WINDOW_OPS = window_cmd.OPS + ("close", "switch")

ALLOWED_KEYS = {
    "enter", "tab", "shift+tab", "escape", "backspace", "space", "up", "down", "left", "right", "home", "end",
    "pageup", "pagedown", "f5", "f11", "win",
    "ctrl+a", "ctrl+c", "ctrl+v", "ctrl+x", "ctrl+z", "ctrl+y", "ctrl+s", "ctrl+f", "ctrl+l", "ctrl+t", "ctrl+w",
    "ctrl+n", "ctrl+tab", "ctrl+shift+tab", "ctrl+shift+t", "ctrl+plus", "ctrl+minus", "ctrl+0",
    "alt+tab", "alt+left", "alt+right",
}
_KEY_NAMES = {"return": "enter", "esc": "escape", "del": "delete", "page up": "pageup", "page down": "pagedown",
              "pgup": "pageup", "pgdn": "pagedown", "windows": "win", "start": "win", "control": "ctrl", "cmd": "ctrl",
              "command": "ctrl", "spacebar": "space", "arrow up": "up", "arrow down": "down", "arrow left": "left",
              "arrow right": "right", "=": "plus", "+": "plus", "-": "minus"}
# programs (by the name of the executable, lower case, no .exe) where text would run as a command
NO_TYPE_APPS = {"windowsterminal", "cmd", "powershell", "pwsh", "conhost", "openconsole", "wt", "regedit", "mmc",
                "searchhost", "searchapp", "startmenuexperiencehost", "shellexperiencehost", "bash", "wsl",
                "1password", "keepass", "keepassxc", "bitwarden", "lastpass", "credentialuibroker", "consent"}
# programs where Enter sends something to another person
SEND_APPS = {"outlook", "olk", "hxoutlook", "thunderbird", "ms-teams", "teams", "msteams", "slack", "discord",
             "whatsapp", "whatsapp.root", "telegram", "signal", "messenger", "zoom", "skype", "phoneexperiencehost"}
_ALIASES = {"chrome": "google chrome", "edge": "microsoft edge", "explorer": "file explorer", "files": "file explorer",
            "file manager": "file explorer", "my files": "file explorer", "vs code": "visual studio code",
            "vscode": "visual studio code", "code": "visual studio code", "calc": "calculator", "obs": "obs studio",
            "the calculator": "calculator", "command line": "command prompt", "powerpoint": "powerpoint",
            "ms paint": "paint", "microsoft paint": "paint", "the settings": "settings"}
_BROWSER_WORDS = {"browser", "web browser", "internet browser", "default browser", "the internet", "internet"}
_BROWSER_IDS = (("brave", "Brave"), ("firefox", "Firefox"), ("msedge", "Microsoft Edge"), ("chrome", "Google Chrome"),
                ("opera", "Opera"), ("vivaldi", "Vivaldi"), ("arc", "Arc"))


# programs that may be installed without a Start-menu entry (seen: Chrome on the laptop): found by their
# executable in the App Paths registry and started directly
_KNOWN_EXES = {"chrome.exe": "Google Chrome", "msedge.exe": "Microsoft Edge", "firefox.exe": "Firefox",
               "brave.exe": "Brave", "winword.exe": "Word", "excel.exe": "Excel", "powerpnt.exe": "PowerPoint",
               "code.exe": "Visual Studio Code", "obs64.exe": "OBS Studio", "spotify.exe": "Spotify",
               "discord.exe": "Discord", "slack.exe": "Slack", "steam.exe": "Steam", "vlc.exe": "VLC media player"}


def browser_from_id(prog_id: str) -> str:
    """The browser a Windows "https" handler id names: BraveHTML is Brave, MSEdgeHTM is Microsoft Edge."""
    low = str(prog_id or "").lower()
    return next((name for key, name in _BROWSER_IDS if low.startswith(key)), "")


def is_browser_word(said: str) -> bool:
    """"the browser", "my browser": no browser was named, so the computer's default one is meant."""
    want = re.sub(r"^(?:the|my|a|an)\s+", "", _norm(said))
    return want in _BROWSER_WORDS


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9+ ]+", " ", str(text or "").lower())).strip()


def norm_keys(keys: str) -> str:
    """"Control T", "Ctrl + T", "ctrl-t" and "ctrl+t" are the same chord; modifiers come first, in one order."""
    raw = " ".join(str(keys or "").strip().lower().split())
    if raw in ("+", "=", "-"):
        return _KEY_NAMES[raw]
    for many, one in _KEY_NAMES.items():
        if " " in many:
            raw = raw.replace(many, one)
    parts = [_KEY_NAMES.get(p, p) for p in re.split(r"\s*\+\s*|\s*-\s*|\s+", raw) if p]
    if not parts:
        return ""
    mods = [m for m in ("ctrl", "alt", "shift", "win") if m in parts[:-1]]
    return "+".join(mods + [parts[-1]])


def clean_steps(steps) -> list[dict]:
    """The steps a decision asked for, kept only in the shapes this file knows. Anything else makes the
    whole list invalid (ValueError): half a plan is not run."""
    if not isinstance(steps, list) or not steps:
        raise ValueError("no steps")
    if len(steps) > MAX_STEPS:
        raise ValueError(f"more than {MAX_STEPS} steps")
    out: list[dict] = []
    for s in steps:
        if not isinstance(s, dict):
            raise ValueError("a step that is not an object")
        do = str(s.get("do") or "").strip().lower()
        if do == "open":
            app = " ".join(str(s.get("app") or "").split())[:60]
            if not app:
                raise ValueError("open without an app")
            out.append({"do": "open", "app": app})
        elif do == "type":
            text = " ".join(str(s.get("text") or "").split())[:400]
            if not text:
                raise ValueError("type without text")
            out.append({"do": "type", "text": text})
        elif do == "keys":
            keys = norm_keys(s.get("keys"))
            if not keys:
                raise ValueError("keys without a key")
            out.append({"do": "keys", "keys": keys})
        elif do == "scroll":
            direction = str(s.get("dir") or "down").strip().lower()
            if direction not in ("up", "down"):
                raise ValueError("scroll that is neither up nor down")
            try:
                amount = max(1, min(10, int(float(s.get("amount") or 3))))
            except (TypeError, ValueError):
                amount = 3
            out.append({"do": "scroll", "dir": direction, "amount": amount})
        elif do == "window":
            op = str(s.get("op") or "").strip().lower()
            if op not in WINDOW_OPS:
                raise ValueError(f"window step {op!r}")
            step = {"do": "window", "op": op}
            if op == "switch":
                app = " ".join(str(s.get("app") or "").split())[:60]
                if not app:
                    raise ValueError("switch without an app")
                step["app"] = app
            out.append(step)
        elif do == "wait":
            try:
                seconds = max(0.2, min(5.0, float(s.get("seconds") or 1.0)))
            except (TypeError, ValueError):
                seconds = 1.0
            out.append({"do": "wait", "seconds": round(seconds, 1)})
        else:
            raise ValueError(f"unknown step {do!r}")
    return out


def describe(steps: list[dict]) -> str:
    """The steps in a line a person can read; typed text is shown, since it is what they just said."""
    bits = []
    for s in steps:
        if s["do"] == "open":
            bits.append(f"open {s['app']}")
        elif s["do"] == "type":
            bits.append(f"type \"{s['text'][:40]}{'...' if len(s['text']) > 40 else ''}\"")
        elif s["do"] == "keys":
            bits.append(f"press {s['keys']}")
        elif s["do"] == "scroll":
            bits.append(f"scroll {s['dir']}")
        elif s["do"] == "window":
            bits.append(f"switch to {s['app']}" if s["op"] == "switch" else
                        {"desktop": "show the desktop", "close": "close the window"}.get(s["op"], f"{s['op']} the window"))
        elif s["do"] == "wait":
            bits.append("wait")
    return ", ".join(bits)


def match_app(said: str, names: list[str]) -> str | None:
    """The installed app whose Start-menu name the spoken name means, or None when none is close enough
    or two are equally close. "Chrome" is Google Chrome; "obs" is OBS Studio (64bit)."""
    want = _norm(said)
    want = re.sub(r"^(?:the|my|a|an)\s+", "", want)
    want = re.sub(r"\s+(?:app|application|program|window)$", "", want)
    want = _ALIASES.get(want, want)
    if not want:
        return None
    table = {}
    for n in names:
        table.setdefault(_norm(n), n)
    if want in table:
        return table[want]
    plain = {re.sub(r"\s*(?:\(.*?\)|64 ?bit|32 ?bit|x64|x86)\s*", " ", k).strip(): v for k, v in table.items()}
    if want in plain:
        return plain[want]
    wt = set(want.split())
    scored = []
    for key, name in plain.items():
        kt = set(key.split())
        if wt and wt <= kt and len(wt) * 2 >= len(kt):
            score = 0.9 + 0.09 * len(wt) / len(kt)                    # the spoken words are most of the name
        elif kt and kt <= wt and len(kt) * 2 >= len(wt):
            score = 0.88                                               # the name is most of the spoken words
        else:
            # a slip of the ear ("note pad", "calculater"), never another program that only shares some
            # words or letters: "Chrome" is not "Chrome RDP for Google Cloud Platform", "Photoshop" not "Photos"
            score = difflib.SequenceMatcher(None, want.replace(" ", ""), key.replace(" ", "")).ratio()
            score = score if score >= 0.87 else 0.0
        scored.append((score, name))
    scored.sort(reverse=True)
    if not scored or scored[0][0] < 0.87:
        return None
    if len(scored) > 1 and scored[0][0] - scored[1][0] < 0.02 and scored[0][0] < 0.97:
        return None                                                    # two apps fit equally: do not guess
    return scored[0][1]


def exe_base(exe: str) -> str:
    return re.sub(r"\.exe$", "", str(exe or "").replace("\\", "/").rsplit("/", 1)[-1].strip().lower())


def check_step(step: dict, policy, front_exe: str = "", password_field: bool | None = None) -> str:
    """Why this step may not run, in words for the pill; empty when it may. `front_exe` is the program
    in front, `password_field` whether the keyboard is in a password field (None: not known)."""
    do, base = step["do"], exe_base(front_exe)
    front_name = window_cmd.app_name(front_exe) or base
    if do == "open":
        v = policy.check(Command(verb="open", target=step["app"], raw=f'open "{step["app"]}"'))
        return "" if v.decision == "allow" else f"I do not open {step['app']}: {v.rule or 'the policy says no'}."
    if do in ("type", "keys", "scroll") or (do == "window" and step["op"] == "close"):
        probe = Command(verb="type" if do == "type" else "press", target=step.get("keys"), text=step.get("text"),
                        raw=do)
        v = policy.check(probe, focused_app=front_name or None)
        if v.decision == "block":
            return (f"I do not type that: {v.rule}." if "secret" in v.rule or "pattern" in v.rule
                    else f"I leave {front_name or 'that program'} alone: {v.rule}.")
    if do == "type":
        if password_field:
            return "That is a password field: I never type into one."
        if base in NO_TYPE_APPS:
            return f"I do not type into {front_name or base}: text there runs as a command."
    if do == "keys":
        keys = step["keys"]
        if keys.split("+")[-1] == "delete":
            return "Delete is not a key I press by voice: deleting waits for you."
        if keys not in ALLOWED_KEYS:
            return f"{keys} is not a key I press by voice."
        if keys.split("+")[-1] == "enter" and base in SEND_APPS:
            return f"Enter would send something in {front_name or base}: I leave that key to you."
        if keys.split("+")[-1] == "enter" and base in NO_TYPE_APPS:
            return f"I do not press Enter in {front_name or base}: it would run a command."
    return ""


_Q_LEAD = (r"(?:(?:now|then|and|so|just|please|hey|ok|okay|alright|mirx|can you|could you|would you|will you|"
           r"i want you to|i need you to|go ahead and)\s+)*")
_Q_TAIL = r"(?:\s+(?:please|for me|now|right now|mirx))*"
_Q_KEYS = [
    (r"(?:open\s+)?(?:a\s+)?new tab", "ctrl+t"), (r"close\s+(?:this\s+|the\s+|that\s+)?tab", "ctrl+w"),
    (r"(?:go\s+)?back(?:\s+a page)?", "alt+left"), (r"go\s+forward", "alt+right"),
    (r"(?:refresh|reload)(?:\s+(?:the\s+|this\s+)?page)?", "f5"), (r"select all", "ctrl+a"),
    (r"copy(?:\s+(?:that|this|it))?", "ctrl+c"), (r"paste(?:\s+(?:that|this|it))?", "ctrl+v"),
    (r"undo(?:\s+(?:that|this|it))?", "ctrl+z"), (r"save(?:\s+(?:it|this|the file))?", "ctrl+s"),
    (r"(?:press|hit)\s+(enter|escape|tab|space|backspace)", None),
]
_Q_NOT_AN_APP = {"folder", "document", "website", "site", "link", "page", "email", "mail", "tab", "window",
                 "door", "it", "this", "that", "and", "then", "with", "in", "on", "to", "from", "up", "a", "new"}


def quick_plan(text: str) -> list[dict] | None:
    """The steps for one plain command, with no model call, or None when the words are anything more than
    that: "new tab", "close this window", "scroll down", "go back", "switch to Notepad", "open Brave",
    "type hello there". A sentence with "and" in it, or one that needs thought, goes to Nexus."""
    raw = " ".join(str(text or "").split()).strip(" .!?,")
    norm = re.sub(r"\s+", " ", re.sub(r"[^a-z0-9' +-]+", " ", raw.lower())).strip()
    m = re.match(rf"^{_Q_LEAD}(.*?){_Q_TAIL}$", norm)
    body = (m.group(1) if m else norm).strip()
    if not body or len(body) > 80:
        return None
    for rule, keys in _Q_KEYS:
        k = re.fullmatch(rule, body)
        if k:
            return clean_steps([{"do": "keys", "keys": keys or k.group(1)}])
    if re.fullmatch(r"close\s+(?:(?:this|the|that|my|current)\s+)*(?:window|app|application|program)", body):
        return clean_steps([{"do": "window", "op": "close"}])
    k = re.fullmatch(r"scroll\s+(up|down)(?:\s+(a bit|a little|a lot|more|some more|further))?", body)
    if k:
        return clean_steps([{"do": "scroll", "dir": k.group(1), "amount": 8 if k.group(2) == "a lot" else 3}])
    k = re.fullmatch(r"(?:switch|change)\s+(?:over\s+)?to\s+(?:the\s+)?(.+?)(?:\s+window)?", body)
    if k and not (set(k.group(1).split()) & _Q_NOT_AN_APP) and len(k.group(1).split()) <= 4:
        return clean_steps([{"do": "window", "op": "switch", "app": k.group(1)}])
    k = re.fullmatch(r"(?:open|launch)(?:\s+up)?\s+(?:the\s+|my\s+)?(.+)", body)
    if (k and not (set(k.group(1).split()) & _Q_NOT_AN_APP) and len(k.group(1).split()) <= 4
            and not re.search(r"\bfiles?\b(?!\s+(?:explorer|manager))", k.group(1))):     # "open the file ..." is not an app
        return clean_steps([{"do": "open", "app": k.group(1)}])
    if re.match(r"^(?:type|write)\s+\S", body):
        k = re.search(r"\b(?:type|write)\s+", raw, re.I)
        if k and len(raw) - k.end() >= 1 and not re.match(r"(?:a|an|the|me|us|up|down|about|something)\b", raw[k.end():], re.I):
            return clean_steps([{"do": "type", "text": raw[k.end():]}])  # the words as said, capitals kept
    return None


# ---------- doing it (Windows) ----------

_VK = {"enter": 0x0D, "tab": 0x09, "escape": 0x1B, "backspace": 0x08, "space": 0x20, "left": 0x25, "up": 0x26,
       "right": 0x27, "down": 0x28, "home": 0x24, "end": 0x23, "pageup": 0x21, "pagedown": 0x22, "f5": 0x74,
       "f11": 0x7A, "f2": 0x71, "win": 0x5B, "ctrl": 0x11, "alt": 0x12, "shift": 0x10, "plus": 0xBB, "minus": 0xBD}
_EXTENDED = {"left", "up", "right", "down", "home", "end", "pageup", "pagedown", "win"}
_apps_cache: dict = {"at": 0.0, "apps": {}}


class DeskApi(window_cmd.WinApi):
    """Keys, text, the wheel and app launching, on top of the window manager calls. Input is sent with
    SendInput, which marks it as injected: the hands-off watcher does not take it for the person."""

    def __init__(self):
        super().__init__()
        ct, wt = self.ct, self.wt
        ULONG_PTR = ct.c_size_t

        class KI(ct.Structure):
            _fields_ = [("wVk", wt.WORD), ("wScan", wt.WORD), ("dwFlags", wt.DWORD), ("time", wt.DWORD),
                        ("dwExtraInfo", ULONG_PTR)]

        class MI(ct.Structure):
            _fields_ = [("dx", wt.LONG), ("dy", wt.LONG), ("mouseData", wt.DWORD), ("dwFlags", wt.DWORD),
                        ("time", wt.DWORD), ("dwExtraInfo", ULONG_PTR)]

        class U(ct.Union):
            _fields_ = [("ki", KI), ("mi", MI)]

        class INPUT(ct.Structure):
            _fields_ = [("type", wt.DWORD), ("u", U)]

        self.KI, self.MI, self.INPUT = KI, MI, INPUT
        self.u.SendInput.argtypes = [ct.c_uint, ct.POINTER(INPUT), ct.c_int]
        self.u.SendInput.restype = ct.c_uint
        self.u.GetCursorPos.argtypes = [ct.POINTER(wt.POINT)]
        self.u.SetCursorPos.argtypes = [ct.c_int, ct.c_int]

    # --- what is in front ---
    def front(self) -> dict | None:
        w = window_cmd.pick_front(self.windows(), self.foreground())
        if w is not None:
            w["exe"] = self.exe_of(w)
        return w

    def keyboard_to_front(self) -> bool:
        """Mirx's own pill is a small window that can end up holding the keyboard (it does when it first
        appears). Keys typed then would go nowhere. When that is so, the keyboard is given to the application
        window that is in front, which is where the person means them to go. True when that was done."""
        try:
            fg = self.foreground()
            w = self.front()
            if not fg or w is None or int(w.get("hwnd") or 0) == int(fg):
                return False
            buf = self.ct.create_unicode_buffer(64)
            self.u.GetClassNameW(self.wt.HWND(fg), buf, 64)
            if buf.value != "TkTopLevel":                       # only the pill: the Start menu or a dialog that has
                return False                                    # the keyboard keeps it, and the rules decide there
            self.bring(int(w["hwnd"]))
            time.sleep(0.15)
            return True
        except Exception:  # noqa: BLE001
            return False

    def foreground_exe(self) -> str:
        """The program that has the keyboard right now, even when it is not an application window (the
        Start menu, a dialog): typing goes there."""
        hwnd = self.foreground()
        return self.exe_of(self.describe(hwnd)) if hwnd else ""

    def password_field(self) -> bool | None:
        """Whether the keyboard is in a password field, asked of UI Automation; None when it cannot say."""
        try:
            # COM first, in this thread, and multithreaded: importing pywinauto already makes the UI Automation object,
            # which every later thread shares (the agent's tasks too); one made in a single-threaded place dies with it
            # (seen live: nothing could read a window afterwards).
            from .see_win import com_here
            com_here()
            from pywinauto.uia_defines import IUIA
            el = IUIA().iuia.GetFocusedElement()
            return bool(el.CurrentIsPassword) if el is not None else None
        except Exception:  # noqa: BLE001 - no UI Automation here: not known
            return None

    # --- apps ---
    def start_apps(self) -> dict[str, str]:
        """Start-menu name -> application id, as Windows lists them (Get-StartApps). Kept for five minutes."""
        if _apps_cache["apps"] and time.time() - _apps_cache["at"] < 300:
            return _apps_cache["apps"]
        out = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command",
                              "[Console]::OutputEncoding=[Text.Encoding]::UTF8; "
                              "Get-StartApps | Select-Object Name, AppID | ConvertTo-Json -Compress"],
                             capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=20,
                             creationflags=0x08000000)
        rows = json.loads(out.stdout or "[]")
        rows = rows if isinstance(rows, list) else [rows]
        apps = {str(r["Name"]): str(r["AppID"]) for r in rows if r.get("Name") and r.get("AppID")}
        have = {_norm(n) for n in apps}
        for name, path in self._app_paths().items():                    # installed, but not in the Start menu
            if _norm(name) not in have:
                apps[name] = "exe:" + path
        if apps:
            _apps_cache["apps"], _apps_cache["at"] = apps, time.time()
        return apps

    def _app_paths(self) -> dict[str, str]:
        found: dict[str, str] = {}
        try:
            import os
            import winreg
            for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
                for exe, name in _KNOWN_EXES.items():
                    try:
                        with winreg.OpenKey(hive, "SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\App Paths\\" + exe) as key:
                            path = str(winreg.QueryValueEx(key, "")[0]).strip('"')
                    except OSError:
                        continue
                    if name not in found and os.path.isfile(path):
                        found[name] = path
        except Exception:  # noqa: BLE001 - no registry here
            pass
        return found

    def default_browser(self) -> str:
        """The name of the browser that opens links on this computer ("" when it cannot be told)."""
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\Shell\Associations"
                                                           r"\UrlAssociations\https\UserChoice") as key:
                return browser_from_id(winreg.QueryValueEx(key, "ProgId")[0])
        except Exception:  # noqa: BLE001 - no such setting: not known
            return ""

    def launch(self, app_id: str) -> None:
        if app_id.startswith("exe:"):
            subprocess.Popen([app_id[4:]], creationflags=0x08000000)
        else:
            subprocess.Popen(["explorer.exe", f"shell:AppsFolder\\{app_id}"], creationflags=0x08000000)

    # --- input ---
    def _send(self, items: list) -> int:
        arr = (self.INPUT * len(items))(*items)
        return int(self.u.SendInput(len(items), arr, self.ct.sizeof(self.INPUT)))

    def _key(self, vk: int = 0, scan: int = 0, flags: int = 0):
        inp = self.INPUT()
        inp.type = 1                                                    # INPUT_KEYBOARD
        inp.u.ki = self.KI(vk, scan, flags, 0, 0)
        return inp

    def type_text(self, text: str) -> None:
        units = text.encode("utf-16-le")
        codes = [int.from_bytes(units[i:i + 2], "little") for i in range(0, len(units), 2)]
        for i in range(0, len(codes), 8):                               # a few characters at a time: none is dropped
            batch = []
            for c in codes[i:i + 8]:
                batch += [self._key(0, c, 0x0004), self._key(0, c, 0x0004 | 0x0002)]    # KEYEVENTF_UNICODE, +KEYUP
            self._send(batch)
            time.sleep(0.012)

    def takes_typing(self) -> bool:
        """The program in front is a browser, or built on one (Slack, Teams, many editors): what is typed there arrives
        whole. Measured 21 Dec in Chrome 159: 30 of 30 lines of 115 characters right, 0.3 s each."""
        from .see_win import BROWSERS
        hwnd = int(self.foreground() or 0)
        if exe_base(self.foreground_exe()) + ".exe" in BROWSERS:
            return True
        ct, wt = self.ct, self.wt
        whole, one, most = wt.RECT(), wt.RECT(), [0]
        if not hwnd or not self.u.GetWindowRect(wt.HWND(hwnd), ct.byref(whole)):
            return False

        def each(child, _l):
            buf = ct.create_unicode_buffer(80)
            self.u.GetClassNameW(wt.HWND(child), buf, 80)
            if buf.value.startswith("Chrome_RenderWidgetHostHWND") and self.u.IsWindowVisible(wt.HWND(child)) \
                    and self.u.GetWindowRect(wt.HWND(child), ct.byref(one)):
                most[0] = max(most[0], (one.right - one.left) * (one.bottom - one.top))
            return True
        self.u.EnumChildWindows(wt.HWND(hwnd), ct.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)(each), 0)
        return most[0] >= 0.7 * max(1, (whole.right - whole.left) * (whole.bottom - whole.top))

    def put_text(self, text: str) -> str:
        """Text where the keyboard is, in the way the program in front takes it whole: typed into a browser, pasted
        everywhere else. The Notepad of Windows 11 got 32 of 32 typed lines wrong (letters lost and doubled, capitals
        gone, at 20 ms a key too) and every pasted one right (21 Dec). '' or what went wrong."""
        if len(text) < 2 or self.takes_typing():
            self.type_text(text)
            return ""
        return self.paste_text(text)

    def paste_text(self, text: str, limit: float = 3.0) -> str:
        """Put the text on the clipboard, press ctrl+v, see it arrive, and put back what the person had there. It is only
        put back once the text has arrived: a program that is slow to read the clipboard would paste theirs."""
        from .clip_win import Clip
        clip = self.clip = getattr(self, "clip", None) or Clip()
        kept = clip.save()
        if kept is None or not clip.offer(text):                 # what is there cannot be kept: it is left alone
            self.type_text(text)
            return ""
        here = None
        try:
            time.sleep(0.03)
            self.press("ctrl+v")
            here = self._arrived(text, limit)
            if not here:                                         # not seen, or this program does not say
                time.sleep(1.5)
        finally:
            clip.put_back(kept)
        return "the text did not arrive where the keyboard is: look at the screen before you write it again" if here is False else ""

    def _arrived(self, text: str, limit: float) -> bool | None:
        """Whether the text stands before the cursor, asked of the thing that has the keyboard. None: it cannot say."""
        try:
            from .see_win import com_here, squeezed
            com_here()
            from pywinauto.uia_defines import IUIA
            el, U = IUIA().iuia.GetFocusedElement(), IUIA().ui_automation_client
            cells = exe_base(self.foreground_exe()) == "excel"
            want = squeezed(re.split(r"[\t\n]", text.strip("\n"))[0] if cells else text)[-200:]
            if not want:
                return None
            t_end, could = time.time() + limit, False
            while time.time() < t_end:
                pat = el.GetCurrentPattern(10014)                                # the text around the cursor
                if pat:
                    sel = pat.QueryInterface(U.IUIAutomationTextPattern).GetSelection()
                    if sel.Length:
                        r = sel.GetElement(0).Clone()
                        r.MoveEndpointByUnit(0, 0, -(len(text) + 40))
                        could = True
                        if want in squeezed(r.GetText(-1)):
                            return True
                pat = el.GetCurrentPattern(10002)                                # a box's value
                if pat:
                    could = True
                    if want in squeezed(pat.QueryInterface(U.IUIAutomationValuePattern).CurrentValue):
                        return True
                if not could:
                    return None
                time.sleep(0.04)
            return False
        except Exception:  # noqa: BLE001 - it does not say
            return None

    def press(self, keys: str) -> None:
        parts = keys.split("+")
        vks = []
        for p in parts:
            vk = _VK.get(p) or (ord(p.upper()) if len(p) == 1 and p.isalnum() else None)
            if vk is None:
                raise ValueError(f"no such key: {p}")
            vks.append((vk, 0x0001 if p in _EXTENDED else 0))            # KEYEVENTF_EXTENDEDKEY
        self._send([self._key(vk, 0, ext) for vk, ext in vks] +
                   [self._key(vk, 0, ext | 0x0002) for vk, ext in reversed(vks)])

    def wheel(self, notches: int, rect: tuple | None = None) -> None:
        """Turn the wheel over the window in front (the pointer is moved onto it when it is elsewhere)."""
        ct, wt = self.ct, self.wt
        if rect:
            pt = wt.POINT()
            self.u.GetCursorPos(ct.byref(pt))
            x1, y1, x2, y2 = rect
            if not (x1 < pt.x < x2 and y1 < pt.y < y2):
                self.u.SetCursorPos((x1 + x2) // 2, (y1 + y2) // 2)
                time.sleep(0.05)
        for _ in range(abs(notches)):
            inp = self.INPUT()
            inp.type = 0                                                # INPUT_MOUSE
            inp.u.mi = self.MI(0, 0, (120 if notches > 0 else -120) & 0xFFFFFFFF, 0x0800, 0, 0)    # MOUSEEVENTF_WHEEL
            self._send([inp])
            time.sleep(0.03)

    # --- windows ---
    def close_window(self, hwnd: int) -> None:
        self.u.PostMessageW(hwnd, 0x0010, 0, 0)                          # WM_CLOSE: the program asks about unsaved work

    def app_windows(self) -> list[dict]:
        """Application windows, minimized ones too, front to back, each with its program."""
        out = []
        for w in self.windows():
            if window_cmd.is_app_window({**w, "iconic": False}):
                w["exe"] = self.exe_of(w)
                out.append(w)
        return out

    def bring(self, hwnd: int) -> None:
        """Bring a window to the front and give it the keyboard. A background program may not simply take
        the front on Windows; joining the input queue of the window that has it is the way that sends no
        key (a tapped Alt would open the window's menu and swallow the next letter typed)."""
        ct, wt = self.ct, self.wt
        if self.state(hwnd).get("iconic"):
            self.show(hwnd, window_cmd.SW_RESTORE)
            time.sleep(0.2)
        u = self.u
        u.AttachThreadInput.argtypes = [wt.DWORD, wt.DWORD, wt.BOOL]
        u.BringWindowToTop.argtypes = [wt.HWND]
        self.k.GetCurrentThreadId.restype = wt.DWORD
        mine = self.k.GetCurrentThreadId()
        other = u.GetWindowThreadProcessId(self.foreground(), None) if self.foreground() else 0
        joined = bool(other and other != mine and u.AttachThreadInput(mine, other, True))
        try:
            u.BringWindowToTop(hwnd)
            self.to_front(hwnd)
        finally:
            if joined:
                u.AttachThreadInput(mine, other, False)


def find_window(said: str, wins: list[dict]) -> dict | None:
    """The open window the spoken app name means: by the program's name, front-most first."""
    names = {}
    for w in wins:
        label = window_cmd.app_name(w.get("exe", "")) or exe_base(w.get("exe", ""))
        if label:
            names.setdefault(label, w)
    hit = match_app(said, list(names))
    return names.get(hit) if hit else None


def run_steps(steps: list[dict], policy, api=None, stop=None, on_step=None, memory: dict | None = None) -> dict:
    """Run the steps in order, each one checked first. Stops at the first step that may not or could not
    run, and when `stop()` is true. Returns ok, done (the steps that ran), said (a line for the pill),
    and why when it stopped early."""
    try:
        api = api or DeskApi()
    except Exception as exc:  # noqa: BLE001 - not Windows
        return {"ok": False, "done": [], "said": "I can only do that on Windows.", "why": str(exc)[:120]}
    done: list[dict] = []

    def end(ok: bool, said: str, why: str = "") -> dict:
        return {"ok": ok, "done": done, "said": said, **({"why": why} if why else {})}

    for step in steps:
        if stop is not None and stop():
            return end(False, "Stopped.", "stopped by the person")
        if on_step is not None:
            on_step(step)
        do = step["do"]
        if do == "wait":
            time.sleep(step["seconds"])
            done.append(step)
            continue
        if do in ("type", "keys") and hasattr(api, "keyboard_to_front"):
            api.keyboard_to_front()                             # the pill never keeps the keyboard
        front_exe = api.foreground_exe() if do in ("type", "keys", "scroll", "window") else ""
        why = check_step(step, policy, front_exe, api.password_field() if do == "type" else None)
        if why:
            return end(False, why, why)
        if do == "open":
            apps = api.start_apps()
            said = step["app"]
            if is_browser_word(said):                                   # no browser named: this computer's own
                said = api.default_browser() or "Microsoft Edge"
            name = match_app(said, list(apps))
            if not name:
                return end(False, f"I found no app called {step['app']} on this computer.", "no such app")
            why = check_step({"do": "open", "app": name}, policy)
            if why:
                return end(False, why, why)
            before = api.foreground()
            there = find_window(name, api.app_windows())
            if there is not None:                                       # open already: bring it forward, as a click
                api.bring(there["hwnd"])                                # on its taskbar button would
                time.sleep(0.4)
                done.append({"do": "open", "app": name})
                continue
            api.launch(apps[name])
            t_end = time.time() + 7.0
            while time.time() < t_end and api.foreground() == before:    # its window takes the front
                if stop is not None and stop():
                    return end(False, "Stopped.", "stopped by the person")
                time.sleep(0.1)
            came = api.foreground() != before
            time.sleep(0.6)
            done.append({"do": "open", "app": name})
            if not came and step is not steps[-1]:
                front = api.front()                 # was it in front already? otherwise the next keys would
                if front is None or find_window(name, [front]) is None:          # land in some other window
                    return end(False, f"{name} did not come to the front in time, so I stopped there.",
                               "the app did not take the front")
        elif do == "type":
            why = getattr(api, "put_text", api.type_text)(step["text"])
            if why:
                return end(False, "The text did not arrive where the keyboard is, so I stopped there.", why)
            time.sleep(0.15)
            done.append(step)
        elif do == "keys":
            api.press(step["keys"])
            time.sleep(0.35 if step["keys"] in ("enter", "alt+tab", "win", "ctrl+t", "ctrl+n") else 0.12)
            done.append(step)
        elif do == "scroll":
            w = api.front()
            api.wheel((3 if step["dir"] == "up" else -3) * step["amount"], w["rect"] if w else None)
            done.append(step)
        elif do == "window":
            op = step["op"]
            if op in window_cmd.OPS:
                res = window_cmd.run(op, api, memory)
                if not res.get("ok"):
                    return end(False, res.get("said") or "That window did not change.", res.get("why", ""))
            elif op == "close":
                w = api.front()
                if w is None:
                    return end(False, "There is no window to close: only the desktop is in front.", "no window")
                api.close_window(w["hwnd"])
                time.sleep(0.4)
            else:
                w = find_window(step["app"], api.app_windows())
                if w is None:
                    return end(False, f"I see no open window of {step['app']}.", "no such window")
                api.bring(w["hwnd"])
                time.sleep(0.4)
            done.append(step)
    return end(True, "Done: " + describe(done) + ".")
