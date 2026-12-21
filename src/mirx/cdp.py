"""Mirx's own Chrome, driven through Chrome's own debugging protocol. Nothing but the standard library.

The person's browser is worked with real mouse and keys (src/mirx/see_win.py). This is the other hand: a Chrome
that Mirx starts itself, with a profile folder of its own, that can run with no window at all. It takes neither
the pointer nor the screen, so it can work while the person uses the computer (the benchmark does), and the same
goal loop drives it through src/mirx/see_cdp.py.

    with OwnChrome(folder) as chrome:
        page = chrome.new_page("https://example.com")
        page.send("Page.reload")

The person's own Chrome is never attached to: this file only talks to the Chrome it started, by the port that
Chrome wrote into the folder it was given.
"""

from __future__ import annotations

import base64
import json
import os
import re
import shutil
import socket
import struct
import subprocess
import sys
import threading
import time
from pathlib import Path


class CDPError(RuntimeError):
    pass


class WebSocket:
    """A small WebSocket client: text messages out (masked, as the protocol wants), whole messages in."""

    def __init__(self, url: str, timeout: float = 10.0):
        m = re.match(r"^ws://([^/:]+):(\d+)(/.*)$", url)
        if not m or m.group(1) not in ("127.0.0.1", "localhost"):
            raise CDPError("only a Chrome on this computer is talked to")
        self.sock = socket.create_connection((m.group(1), int(m.group(2))), timeout=timeout)
        key = base64.b64encode(os.urandom(16)).decode()
        self.sock.sendall((f"GET {m.group(3)} HTTP/1.1\r\nHost: {m.group(1)}:{m.group(2)}\r\nUpgrade: websocket\r\n"
                           f"Connection: Upgrade\r\nSec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n").encode())
        head = b""
        while b"\r\n\r\n" not in head:
            more = self.sock.recv(4096)
            if not more:
                raise CDPError("the browser closed the connection")
            head += more
        head, self.buf = head.split(b"\r\n\r\n", 1)
        if b" 101 " not in head.split(b"\r\n", 1)[0]:
            raise CDPError(f"no WebSocket there: {head[:80]!r}")
        self.sock.settimeout(None)
        self._out = threading.Lock()

    def _need(self, n: int) -> bytes:
        while len(self.buf) < n:
            more = self.sock.recv(max(65536, n - len(self.buf)))
            if not more:
                raise CDPError("the browser closed the connection")
            self.buf += more
        got, self.buf = self.buf[:n], self.buf[n:]
        return got

    def _frame(self, op: int, data: bytes) -> None:
        mask = os.urandom(4)
        n = len(data)
        head = bytes([0x80 | op]) + (bytes([0x80 | n]) if n < 126 else
                                     bytes([0x80 | 126]) + struct.pack(">H", n) if n < 65536 else
                                     bytes([0x80 | 127]) + struct.pack(">Q", n))
        key = (mask * (n // 4 + 1))[:n]
        body = (int.from_bytes(data, "big") ^ int.from_bytes(key, "big")).to_bytes(n, "big") if n else b""
        with self._out:
            self.sock.sendall(head + mask + body)

    def send(self, text: str) -> None:
        self._frame(1, text.encode("utf-8"))

    def recv(self) -> str:
        parts = []
        while True:
            a, b = self._need(2)
            op, n = a & 0x0F, b & 0x7F
            if n == 126:
                n = struct.unpack(">H", self._need(2))[0]
            elif n == 127:
                n = struct.unpack(">Q", self._need(8))[0]
            data = self._need(n)
            if op == 8:
                raise CDPError("the browser closed the connection")
            if op == 9:
                self._frame(10, data)
                continue
            if op == 10:
                continue
            parts.append(data)
            if a & 0x80:
                return b"".join(parts).decode("utf-8", "replace")

    def close(self) -> None:
        try:
            self.sock.close()
        except OSError:
            pass


class CDP:
    """Calls and events over one connection. `call` sends and returns at once; `send` waits for the answer."""

    def __init__(self, url: str):
        self.ws = WebSocket(url)
        self.n = 0
        self.lock = threading.Lock()
        self.waiting: dict[int, dict] = {}
        self.handlers: list = []
        self.closed = False
        threading.Thread(target=self._read, name="mirx-cdp", daemon=True).start()

    def _read(self) -> None:
        try:
            while True:
                msg = json.loads(self.ws.recv())
                if "id" in msg:
                    slot = self.waiting.pop(msg["id"], None)
                    if slot is not None:
                        slot["msg"] = msg
                        slot["event"].set()
                else:
                    for fn in list(self.handlers):
                        try:
                            fn(msg.get("method"), msg.get("params") or {}, msg.get("sessionId"))
                        except Exception:  # noqa: BLE001 - a listener never breaks the connection
                            pass
        except Exception:  # noqa: BLE001 - the browser is gone: everyone waiting is told
            self.closed = True
            for slot in list(self.waiting.values()):
                slot["event"].set()

    def call(self, method: str, params: dict | None = None, session: str | None = None) -> dict:
        if self.closed:
            raise CDPError("the browser is closed")
        with self.lock:
            self.n += 1
            n = self.n
        slot = {"event": threading.Event(), "msg": None, "method": method}
        self.waiting[n] = slot
        msg = {"id": n, "method": method, "params": params or {}}
        if session:
            msg["sessionId"] = session
        self.ws.send(json.dumps(msg))
        return slot

    def result(self, slot: dict, timeout: float = 15.0) -> dict:
        if not slot["event"].wait(timeout):
            raise CDPError(f"no answer to {slot['method']} in {timeout:.0f} s")
        msg = slot["msg"]
        if msg is None:
            raise CDPError("the browser closed the connection")
        if "error" in msg:
            raise CDPError(f"{slot['method']}: {msg['error'].get('message')}")
        return msg.get("result") or {}

    def send(self, method: str, params: dict | None = None, session: str | None = None, timeout: float = 15.0) -> dict:
        return self.result(self.call(method, params, session), timeout)


def find_chrome() -> str:
    """Google Chrome on this computer (never Edge: started with a new profile folder it copies the person's Chrome
    data into that folder by itself)."""
    if sys.platform == "win32":
        spots = [Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Google/Chrome/Application/chrome.exe",
                 Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Google/Chrome/Application/chrome.exe",
                 Path(os.environ.get("LOCALAPPDATA", "")) / "Google/Chrome/Application/chrome.exe"]
    elif sys.platform == "darwin":
        spots = [Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")]
    else:
        spots = [Path(p) for p in (shutil.which("google-chrome"), shutil.which("google-chrome-stable"),
                                   shutil.which("chromium"), shutil.which("chromium-browser")) if p]
    return next((str(p) for p in spots if p.is_file()), "")


class Page:
    """One tab. `send` goes to that tab; the dialog a page puts up (alert, confirm) is kept in `dialog`."""

    def __init__(self, chrome: "OwnChrome", target: str, context: str | None = None):
        self.chrome, self.cdp, self.target, self.context = chrome, chrome.cdp, target, context
        self.session = self.cdp.send("Target.attachToTarget", {"targetId": target, "flatten": True})["sessionId"]
        self.dialog: dict | None = None
        self.loaded = threading.Event()
        self.opened: list[str] = []                              # tabs this page opened (a link to a new tab)
        self.cdp.handlers.append(self._event)
        for m in ("Page.enable", "Runtime.enable", "DOM.enable", "Accessibility.enable"):
            self.send(m)
        self.send("Emulation.setFocusEmulationEnabled", {"enabled": True})

    def _event(self, method: str, params: dict, session: str | None) -> None:
        if method == "Target.targetCreated":
            info = params.get("targetInfo") or {}
            if info.get("type") == "page" and info.get("openerId") == self.target:
                self.opened.append(info["targetId"])
        if session != self.session:
            return
        if method == "Page.javascriptDialogOpening":
            self.dialog = {"kind": params.get("type"), "text": params.get("message") or ""}
        elif method == "Page.javascriptDialogClosed":
            self.dialog = None
        elif method == "Page.loadEventFired":
            self.loaded.set()
        elif method == "Page.frameStartedLoading":
            self.loaded.clear()

    def send(self, method: str, params: dict | None = None, timeout: float = 15.0) -> dict:
        return self.cdp.send(method, params, self.session, timeout)

    def call(self, method: str, params: dict | None = None) -> dict:
        return self.cdp.call(method, params, self.session)

    def js(self, expression: str, timeout: float = 10.0):
        """The value of a JavaScript expression in the page (used to read, and to pick from a native list)."""
        r = self.send("Runtime.evaluate", {"expression": expression, "returnByValue": True, "awaitPromise": True}, timeout)
        if r.get("exceptionDetails"):
            raise CDPError(str((r["exceptionDetails"].get("exception") or {}).get("description"))[:200])
        return (r.get("result") or {}).get("value")

    def close(self) -> None:
        if self._event in self.cdp.handlers:
            self.cdp.handlers.remove(self._event)
        try:
            self.cdp.send("Target.closeTarget", {"targetId": self.target}, timeout=5)
        except CDPError:
            pass


class OwnChrome:
    """A Chrome that Mirx starts and ends itself: own profile folder, no extensions, no sync, signed in nowhere."""

    def __init__(self, folder: str | Path, *, headless: bool = True, size: tuple[int, int] = (1280, 800), exe: str = "",
                 flags: tuple = ()):
        self.folder = Path(folder)
        self.exe = exe or find_chrome()
        if not self.exe:
            raise CDPError("Google Chrome is not installed here")
        self.folder.mkdir(parents=True, exist_ok=True)
        port_file = self.folder / "DevToolsActivePort"
        try:
            port_file.unlink()
        except OSError:
            pass
        args = [self.exe, f"--user-data-dir={self.folder}", "--remote-debugging-port=0", "--no-first-run",
                "--no-default-browser-check", "--disable-extensions", "--disable-sync", "--mute-audio",
                "--hide-crash-restore-bubble", f"--window-size={size[0]},{size[1]}",
                "--force-renderer-accessibility", *(("--headless=new",) if headless else ()), *flags]
        if sys.platform.startswith("linux") and hasattr(os, "geteuid") and os.geteuid() == 0:
            args.append("--no-sandbox")                          # Chrome will not start as root without it (a container)
        self.proc = subprocess.Popen([*args, "about:blank"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                     **({"creationflags": 0x08000000} if sys.platform == "win32" else {}))
        t_end = time.time() + 25
        lines: list[str] = []
        while time.time() < t_end and len(lines) < 2:
            if self.proc.poll() is not None:
                raise CDPError(f"Chrome ended at once (code {self.proc.returncode})")
            try:
                lines = port_file.read_text(encoding="utf-8").splitlines()
            except OSError:
                pass
            time.sleep(0.05)
        if len(lines) < 2:
            self.close()
            raise CDPError("Chrome did not open its debugging port")
        self.cdp = CDP(f"ws://127.0.0.1:{int(lines[0])}{lines[1]}")
        self.cdp.send("Target.setDiscoverTargets", {"discover": True})

    def new_context(self) -> str:
        """A separate set of cookies and storage inside the same Chrome (one per task run)."""
        return self.cdp.send("Target.createBrowserContext", {"disposeOnDetach": True})["browserContextId"]

    def end_context(self, context: str) -> None:
        try:
            self.cdp.send("Target.disposeBrowserContext", {"browserContextId": context}, timeout=8)
        except CDPError:
            pass

    def new_page(self, url: str = "about:blank", context: str | None = None) -> Page:
        target = self.cdp.send("Target.createTarget", {"url": "about:blank", **({"browserContextId": context} if context else {})})
        page = Page(self, target["targetId"], context)
        if url != "about:blank":
            page.send("Page.navigate", {"url": url})
        return page

    def close(self) -> None:
        cdp = getattr(self, "cdp", None)
        if cdp is not None and not cdp.closed:
            try:
                cdp.send("Browser.close", timeout=5)
            except CDPError:
                pass
        try:
            self.proc.wait(timeout=6)
        except subprocess.TimeoutExpired:
            self.proc.kill()                                     # only the Chrome this object started

    def __enter__(self) -> "OwnChrome":
        return self

    def __exit__(self, *exc) -> None:
        self.close()
