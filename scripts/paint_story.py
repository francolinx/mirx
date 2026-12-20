"""Stick-figure Christmas stories, painted frame by frame in Paint by sketch mode.

Each frame is one Nexus Auto call (the shape plan) and one real drawing in a Paint window
this script's child launches. Frames are saved as PNG and joined into a GIF at 10 frames a
second. Five stories on one theme: one model alone against a router that picks the right
model for each job.

    .venv\\Scripts\\python.exe scripts\\paint_story.py            # all five stories, 20 frames each
    .venv\\Scripts\\python.exe scripts\\paint_story.py --story 2 --frames 20
    .venv\\Scripts\\python.exe scripts\\paint_story.py --gif-only  # join what is already painted
"""
from __future__ import annotations
import argparse, glob, json, shutil, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "runs" / "story"
GROUND = "green snowy ground along the bottom (a wide rectangle from y=520 to y=600), light blue sky, "


def fig(x: int, colour: str, pose: str = "standing", y: int = 520) -> str:
    return (f"a {colour} stick figure {pose} with its feet at x={x}, y={y} (round head about 22 px radius "
            f"at y={y-150}, straight body, two arms, two legs, thick lines)")


def lerp(a: float, b: float, t: float) -> int:
    return int(round(a + (b - a) * t))


def story1(t: float) -> str:  # one tired figure carries every gift; then the router shares them out
    if t < 0.5:
        k = t / 0.5
        return (GROUND + "a green Christmas tree with a yellow star at x=880. " + fig(lerp(120, 520, k), "red", "bent forward, walking slowly")
                + f", carrying a tall wobbling stack of {3 + int(k * 4)} gift boxes in red, blue, yellow, purple. A small sweat drop by its head.")
    k = (t - 0.5) / 0.5
    return (GROUND + "a green Christmas tree with a yellow star at x=880. "
            + fig(200, "orange", "standing with one arm pointing right, wearing a red Santa hat") + ", "
            + fig(lerp(300, 520, k), "blue", "running, holding one blue gift") + ", "
            + fig(lerp(300, 660, k), "purple", "running, holding one yellow gift") + ", "
            + fig(lerp(300, 800, k), "green", "running, holding one red gift") + ". Small snowflakes in the sky.")


def story2(t: float) -> str:  # a star to put on the tree: one figure cannot reach; three make a tower
    if t < 0.4:
        k = t / 0.4
        return (GROUND + "a tall green Christmas tree at x=500 from y=120 to y=520 with red and yellow ornaments, no star on top. "
                + fig(360, "red", f"jumping, feet {int(60 * abs((k * 4) % 2 - 1))} px above the ground, one arm stretched up holding a yellow star",
                      520 - int(60 * abs((k * 4) % 2 - 1))) + ".")
    k = (t - 0.4) / 0.6
    top = lerp(520, 250, min(1.0, k * 1.3))
    return (GROUND + "a tall green Christmas tree at x=500 from y=120 to y=520 with red and yellow ornaments"
            + (", a big yellow star on its top" if k > 0.8 else ", no star on top") + ". "
            + fig(380, "blue", "standing firm, arms up") + ", " + fig(380, "purple", "standing on the blue one's shoulders", min(520, top + 130))
            + ", " + fig(380, "red", "on top, reaching toward the tree top" + ("" if k > 0.8 else " holding a yellow star"), top)
            + ". " + fig(160, "orange", "wearing a red Santa hat, pointing at them") + ".")


def story3(t: float) -> str:  # a sleigh: one figure pulls it slowly; the router hitches a team
    x = lerp(80, 760, t)
    team = "" if t < 0.45 else (", in front of it " + fig(x + 150, "blue", "running") + " and " + fig(x + 230, "green", "running")
                               + ", ropes from them to the sleigh, speed lines behind the sleigh")
    return (GROUND + "a pale yellow moon at x=880,y=90, " + f"a red sleigh full of colourful gifts with its front at x={x}, on the ground, "
            + fig(x + 70, "red", "leaning hard, pulling the sleigh by a rope" if t < 0.45 else "running, pulling") + team
            + (". " + fig(60, "orange", "wearing a red Santa hat, waving them on") if t >= 0.45 else "") + ".")


def story4(t: float) -> str:  # snowballs: jobs of three sizes roll in; the router sends each to the right figure
    k = t
    return (GROUND + fig(500, "orange", "in the middle wearing a red Santa hat, arms out left and right like a signpost") + ", "
            + fig(820, "blue", "small, catching a small snowball") + " with a small white snowball at x=" + str(lerp(540, 790, k)) + ",y=430, "
            + fig(820, "purple", "standing higher on a brown box, catching", 400) + " with a medium white snowball at x=" + str(lerp(540, 770, k)) + ",y=300, "
            + fig(180, "red", "big, arms wide") + " with a large white snowball at x=" + str(lerp(460, 240, k)) + ",y=440. Dark blue snowflakes in the sky.")


def story5(t: float) -> str:  # lights on a house: one string at a time against all windows lit at once
    lit = int(t * 6) + 1
    cols = ["red", "yellow", "green", "blue", "purple", "orange"]
    wins = ", ".join(f"window {i + 1} {'lit ' + cols[i] if i < lit else 'dark grey'}" for i in range(6))
    return (GROUND + "a dark blue night sky instead of light blue, a brown house from x=300 to x=800, y=220 to y=520 with a red roof and six square windows in two rows: "
            + wins + ". " + fig(lerp(330, 770, t), "yellow", "on the ground in front, holding a string of lights up to the house") + ", "
            + fig(140, "orange", "wearing a red Santa hat, one arm raised") + ". A yellow star above the roof" + (" shining with rays" if t > 0.8 else "") + ".")


STORIES = [story1, story2, story3, story4, story5]


def paint(v: int, i: int, n: int) -> Path | None:
    dst = OUT / f"story{v}" / f"frame_{i:03d}.png"
    if dst.exists():
        return dst
    what = ("A simple colourful cartoon, frame %d of %d of an animation, same layout as the other frames: " % (i + 1, n)) + STORIES[v - 1](i / max(1, n - 1))
    name = f"story{v}f{i:03d}"
    t0 = time.time()
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "sketch_paint.py"), what, "--name", name, "--no-overlay",
                        "--keep", "0.4", "--point-ms", "1"], cwd=ROOT, capture_output=True, text=True, timeout=240)
    finals = sorted(glob.glob(str(ROOT / "runs" / "sketch" / f"{name}-*" / "final.png")))
    ok = bool(finals)
    if ok:
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(finals[-1], dst)
    with open(OUT / "log.jsonl", "a") as f:
        f.write(json.dumps({"story": v, "frame": i, "ok": ok, "s": round(time.time() - t0, 1), "rc": r.returncode,
                            "err": (r.stderr or "")[-200:] if not ok else ""}) + "\n")
    return dst if ok else None


def gif(v: int) -> None:
    from PIL import Image
    files = sorted(glob.glob(str(OUT / f"story{v}" / "frame_*.png")))
    if len(files) < 2:
        return
    ims = [Image.open(f).convert("RGB") for f in files]
    ims[0].save(OUT / f"story{v}.gif", save_all=True, append_images=ims[1:] + [ims[-1]] * 10, duration=100, loop=0)
    print(f"story{v}.gif: {len(files)} frames")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--story", type=int, default=0)
    ap.add_argument("--frames", type=int, default=20)
    ap.add_argument("--gif-only", action="store_true")
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    for v in ([a.story] if a.story else range(1, 6)):
        if not a.gif_only:
            for i in range(a.frames):
                try:
                    paint(v, i, a.frames)
                except Exception as e:  # one bad frame must not stop the story
                    with open(OUT / "log.jsonl", "a") as f:
                        f.write(json.dumps({"story": v, "frame": i, "ok": False, "err": str(e)[:200]}) + "\n")
        gif(v)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
