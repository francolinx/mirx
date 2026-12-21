"""N13: the card stamp as a narrow Mirx window directly under Paint.

    python -m mirx.stamp_window "<stamp line>" <x> <y> <width>

Shows one line of true numbers (for example `live, 42 strokes, 3.1 s, <served model>`) in a small
always-on-top window. Paint's Text tool could not be driven reliably for small text, so this is the
sanctioned fallback: the same line in a narrow Mirx window directly under Paint. The stamp cannot
be switched off: the card runner always starts this window when a card finishes.
"""

from __future__ import annotations

import sys


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if len(argv) < 4:
        print("usage: python -m mirx.stamp_window <text> <x> <y> <width>")
        return 2
    try:
        x, y, width = int(argv[1]), int(argv[2]), max(160, int(argv[3]))
    except ValueError:
        print(f"stamp_window: <x> <y> <width> must be whole numbers (got {argv[1:4]!r})\n"
              "usage: python -m mirx.stamp_window <text> <x> <y> <width>")
        return 2
    text = argv[0]
    import tkinter as tk
    root = tk.Tk()
    root.title("Mirx stamp")
    root.overrideredirect(True)             # no title bar: a clean strip under Paint
    root.attributes("-topmost", True)
    root.configure(bg="#0f172a")
    root.geometry(f"{width}x34+{x}+{y}")
    label = tk.Label(root, text=text, bg="#0f172a", fg="#e2e8f0", font=("Segoe UI", 11),
                     anchor="w", padx=10)
    label.pack(fill="both", expand=True)
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
