r"""A dark full-screen backdrop for a recorded take: it sits behind the Paint windows the book opens, so no
other window shows between pages. It closes itself after --seconds, or when the file --until appears,
or on Escape. It never takes the keyboard focus back once Paint is in front.

    .venv\Scripts\python.exe scripts\backdrop.py --title "Help Is on the Way" --seconds 900 --until runs\book\take.done
"""
import argparse
import os
import time
import tkinter as tk


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--title", default="Help Is on the Way")
    ap.add_argument("--line", default="a picture book drawn and written live in Paint by Mirx")
    ap.add_argument("--seconds", type=float, default=900.0)
    ap.add_argument("--until", default="")
    args = ap.parse_args()
    root = tk.Tk()
    root.title("Mirx book backdrop")
    root.configure(bg="#0f172a")
    root.attributes("-fullscreen", True)
    tk.Label(root, text=args.title, fg="#f8fafc", bg="#0f172a", font=("Segoe UI", 44, "bold")).place(relx=0.5, rely=0.44, anchor="center")
    tk.Label(root, text=args.line, fg="#94a3b8", bg="#0f172a", font=("Segoe UI", 18)).place(relx=0.5, rely=0.54, anchor="center")
    root.bind("<Escape>", lambda _e: root.destroy())
    t0 = time.time()

    def tick():
        if time.time() - t0 > args.seconds or (args.until and os.path.exists(args.until)):
            root.destroy()
            return
        root.after(400, tick)

    root.after(400, tick)
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
