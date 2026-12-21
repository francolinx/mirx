"""Windows: read what a program copies, and leave the person's clipboard as it was.

A sheet in Google Sheets and a text in Google Docs are drawn as a picture: no program that reads the screen by its list
finds a word in them. They do answer ctrl+c. So such a document is read the way a person takes it out: choose all, copy,
look at what was copied (`Sight.read_page`). What the person had on the clipboard is put back afterwards, whatever it
was (text, a picture, files); when it is too large to keep a copy of, nothing is copied at all.
"""

from __future__ import annotations

import sys
import time

TEXT = 13                                                          # CF_UNICODETEXT
NOT_MEMORY = {2, 3, 9, 14, 0x80, 0x81, 0x82, 0x83, 0x8E}           # kinds that are handles to drawings, not plain memory
MOST = 96 * 1024 * 1024


class Clip:
    def __init__(self):
        if sys.platform != "win32":
            raise RuntimeError("clip_win.Clip is the Windows part")
        import ctypes
        from ctypes import wintypes as wt
        self.ct = ctypes
        u, k = ctypes.WinDLL("user32", use_last_error=True), ctypes.WinDLL("kernel32", use_last_error=True)
        u.OpenClipboard.argtypes, u.OpenClipboard.restype = [wt.HWND], wt.BOOL
        u.EnumClipboardFormats.argtypes, u.EnumClipboardFormats.restype = [wt.UINT], wt.UINT
        u.GetClipboardData.argtypes, u.GetClipboardData.restype = [wt.UINT], ctypes.c_void_p
        u.SetClipboardData.argtypes, u.SetClipboardData.restype = [wt.UINT, ctypes.c_void_p], ctypes.c_void_p
        u.GetClipboardSequenceNumber.restype = wt.DWORD
        k.GlobalSize.argtypes, k.GlobalSize.restype = [ctypes.c_void_p], ctypes.c_size_t
        k.GlobalLock.argtypes, k.GlobalLock.restype = [ctypes.c_void_p], ctypes.c_void_p
        k.GlobalUnlock.argtypes = [ctypes.c_void_p]
        k.GlobalAlloc.argtypes, k.GlobalAlloc.restype = [wt.UINT, ctypes.c_size_t], ctypes.c_void_p
        k.GlobalFree.argtypes = [ctypes.c_void_p]
        self.u, self.k = u, k

    def _open(self, tries: int = 20) -> bool:
        for _ in range(tries):                                     # another program may hold it for a moment
            if self.u.OpenClipboard(None):
                return True
            time.sleep(0.02)
        return False

    def count(self) -> int:
        """A number that changes whenever something is put on the clipboard."""
        return int(self.u.GetClipboardSequenceNumber())

    def _bytes(self, kind: int) -> bytes | None:
        h = self.u.GetClipboardData(kind)
        size = self.k.GlobalSize(h) if h else 0
        at = self.k.GlobalLock(h) if size else None
        if not at:
            return None
        try:
            return self.ct.string_at(at, size)
        finally:
            self.k.GlobalUnlock(h)

    def save(self) -> list | None:
        """Everything on it now: [(kind, bytes)]. None when it cannot be read or is too large to keep."""
        if not self._open():
            return None
        try:
            kept, total, kind = [], 0, 0
            while True:
                kind = int(self.u.EnumClipboardFormats(kind))
                if not kind:
                    return kept
                if kind in NOT_MEMORY or 0x200 <= kind <= 0x3FF:
                    continue
                h = self.u.GetClipboardData(kind)
                total += int(self.k.GlobalSize(h)) if h else 0
                if total > MOST:
                    return None
                data = self._bytes(kind)
                if data is not None:
                    kept.append((kind, data))
        finally:
            self.u.CloseClipboard()

    def text(self) -> str:
        if not self._open():
            return ""
        try:
            data = self._bytes(TEXT)
            return (data or b"").decode("utf-16-le", "replace").split("\0", 1)[0]
        finally:
            self.u.CloseClipboard()

    def put(self, kept: list) -> bool:
        """The clipboard as it was."""
        if not self._open():
            return False
        try:
            self.u.EmptyClipboard()
            for kind, data in kept:
                h = self.k.GlobalAlloc(0x0002, max(1, len(data)))   # GMEM_MOVEABLE
                at = self.k.GlobalLock(h) if h else None
                if not at:
                    continue
                self.ct.memmove(at, data, len(data))
                self.k.GlobalUnlock(h)
                if not self.u.SetClipboardData(kind, h):            # it belongs to the system once it took it
                    self.k.GlobalFree(h)
            return True
        finally:
            self.u.CloseClipboard()


def sheet_text(text: str, most_rows: int = 3000) -> str:
    """Copied cells as lines with their row's number and a head line of column letters, without the empty end of the sheet:
    "row | A | B" / "1 | Order | Name". A text without cells is returned as it is."""
    text = str(text or "").replace("\r\n", "\n").replace("\r", "\n")
    if "\t" not in text:
        return text
    import csv
    import io
    rows = [[" ".join(c.split()) for c in r] for r in csv.reader(io.StringIO(text), delimiter="\t")]
    while rows and not any(rows[-1]):
        rows.pop()
    wide = max((max((i + 1 for i, c in enumerate(r) if c), default=0) for r in rows), default=0)
    if not rows or not wide:
        return ""

    def letter(i: int) -> str:
        s = ""
        i += 1
        while i:
            i, r = divmod(i - 1, 26)
            s = chr(65 + r) + s
        return s
    out = ["row | " + " | ".join(letter(i) for i in range(wide))]
    for n, r in enumerate(rows[:most_rows], 1):
        if any(r):
            out.append(f"{n} | " + " | ".join((r + [""] * wide)[:wide]).rstrip(" |"))
    if len(rows) > most_rows:
        out.append(f"({len(rows) - most_rows} more rows)")
    return "\n".join(out)
