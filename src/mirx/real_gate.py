"""Real-desktop mode is turned on by the person at this computer, by typing a word.

Voice mode may open apps, type, press keys (src/mirx/desktop_cmd.py) and read and click in the window in
front (scripts/mirx_voice.py, "go") on the real desktop only after `ask_typed()` returned True in this session: a small box comes up, and the person types the word and
presses Enter. A click or a spoken "yes" is not enough, on purpose: the microphone hears a room, and a
word typed at this keyboard says that the owner is sitting at it. Escape, closing the box, a wrong word
or no answer in time all mean no. There is no setting, file or environment variable that answers for
the person.

    python src/mirx/real_gate.py --ask real        the box itself (exit code 0: the word was typed)
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

WORD = "real"
TEXT = ("Let Mirx work on your real desktop for this session?\n\n"
        "It will open apps and sites, type, press keys, and read and click in the window in front to do what you ask.\n"
        "What it reads there (the names of buttons and links, and the text on the screen) goes to Nexus, which "
        "picks each step.\n"
        "It never types a password or a card number. Before any step that pays, sends or deletes it stops and "
        "asks you, each time. It stops when you take the mouse or say stop.\n\n"
        "Type  {word}  and press Enter to allow it.   Escape: no.")


def box(word: str = WORD, seconds: float = 45.0) -> int:
    """Show the box. 0 when the word was typed, 1 otherwise."""
    import tkinter as tk

    root = tk.Tk()
    root.title("Mirx: real desktop")
    root.attributes("-topmost", True)
    root.resizable(False, False)
    frame = tk.Frame(root, padx=22, pady=18)
    frame.pack()
    tk.Label(frame, text=TEXT.format(word=word), justify="left", font=("Segoe UI", 11), wraplength=470).pack(anchor="w")
    entry = tk.Entry(frame, font=("Segoe UI", 14), width=14)
    entry.pack(anchor="w", pady=(12, 0))
    said = tk.Label(frame, text="", fg="#b3261e", font=("Segoe UI", 10))
    said.pack(anchor="w")
    result = {"code": 1}

    def enter(_e=None):
        if entry.get().strip().lower() == word.lower():
            result["code"] = 0
            root.destroy()
        else:
            said.configure(text=f"That is not the word. Type {word}, or press Escape.")
            entry.delete(0, "end")

    entry.bind("<Return>", enter)
    root.bind("<Escape>", lambda _e: root.destroy())
    root.protocol("WM_DELETE_WINDOW", root.destroy)
    root.after(int(max(5.0, seconds) * 1000), root.destroy)
    root.update_idletasks()
    w, h = root.winfo_reqwidth(), root.winfo_reqheight()
    root.geometry(f"+{(root.winfo_screenwidth() - w) // 2}+{max(80, (root.winfo_screenheight() - h) // 3)}")
    root.lift()
    root.focus_force()
    entry.focus_set()
    root.mainloop()
    return result["code"]


def ask_typed(word: str = WORD, seconds: float = 45.0) -> bool:
    """Ask in a process of its own (the pill and the microphone go on meanwhile). True only when the
    person typed the word."""
    exe = Path(sys.executable)
    if exe.name.lower() == "python.exe" and exe.with_name("pythonw.exe").exists():
        exe = exe.with_name("pythonw.exe")                              # no console window
    try:
        done = subprocess.run([str(exe), str(Path(__file__).resolve()), "--ask", word, "--seconds", str(seconds)],
                              timeout=seconds + 15, stdin=subprocess.DEVNULL,
                              creationflags=0x08000000 if sys.platform == "win32" else 0)
    except Exception:  # noqa: BLE001 - no box could be shown: that is a no
        return False
    return done.returncode == 0


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--ask", default=WORD)
    ap.add_argument("--seconds", type=float, default=45.0)
    a = ap.parse_args()
    raise SystemExit(box(a.ask, a.seconds))
