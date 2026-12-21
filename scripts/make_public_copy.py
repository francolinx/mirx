#!/usr/bin/env python3
"""Make a clean copy of the repository for a PUBLIC repo: one commit, no history.

The private history holds things that must not be published (a game account id in the
planner notes). This copies the tracked files of the current checkout into a new folder,
removes what should not go out, replaces the account id, scans the result, and makes one
commit there. It never pushes and never changes this repository.

    MIRX_ACCOUNT_ID=<digits> python scripts/make_public_copy.py --out ../mirx_public
    python scripts/make_public_copy.py --out ../mirx_public --account-id <digits>
    python scripts/make_public_copy.py --out ../mirx_public --allow-no-account-id   # only if the repo has no id
    # then create an empty public repo and push ../mirx_public to it
"""
from __future__ import annotations
import argparse, os, re, shutil, subprocess, sys
from pathlib import Path

# files that show other players' names from match pages and replays, or are only scratch
DROP = [
    "docs/fleet/status/spark/figures/dashboard.png",
    "docs/fleet/status/spark/figures/replay_screen.png",
    "docs/fleet/status/spark/figures/clip_frames.jpg",
    "docs/fleet/status/spark/figures/dota_clip_frame.png",
    "docs/fleet/status/spark/figures/review_clip1_frame.jpg",
]
DROP_PREFIX = ["runs/", ".nexus/", "docs/fleet/status/spark/figures/clip_frames_"]
SECRET = re.compile(r"(fw_[A-Za-z0-9]{20,}|ghp_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}|"
                    r"(FIREWORKS_API_KEY|FLEET_TOKEN)\s*=\s*[\"']?[A-Za-z0-9_\-]{16,})")
TEXT_EXT = {".md", ".py", ".txt", ".json", ".toml", ".ps1", ".sh", ".yml", ".yaml", ".html", ".js", ".css", ".go", ".lua", ".cfg", ".ini", ""}


def find_text_containing(root: Path, needle: str) -> list[str]:
    """Pure-Python replacement for `grep -rl`: relative paths of text files under root containing needle."""
    hits: list[str] = []
    for p in sorted(root.rglob("*")):
        if not p.is_file() or ".git" in p.parts:
            continue
        try:
            data = p.read_bytes()
        except OSError:
            continue
        if needle.encode("utf-8") in data:
            hits.append(p.relative_to(root).as_posix())
    return hits


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", required=True)
    ap.add_argument("--account-id", default=os.environ.get("MIRX_ACCOUNT_ID", ""),
                    help="digits to remove from every text file (or set MIRX_ACCOUNT_ID)")
    ap.add_argument("--allow-no-account-id", action="store_true",
                    help="publish without replacing an account id (only if the repo has none)")
    a = ap.parse_args()
    a.account_id = a.account_id.strip()
    if not a.account_id and not a.allow_no_account_id:
        print("refused: pass --account-id <digits> or set MIRX_ACCOUNT_ID (or --allow-no-account-id if the repo has no id)",
              file=sys.stderr); return 2
    root = Path(subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True, check=True).stdout.strip())
    out = Path(a.out).resolve()
    if out.exists() and any(out.iterdir()):
        print(f"{out} exists and is not empty", file=sys.stderr); return 2
    out.mkdir(parents=True, exist_ok=True)
    files = subprocess.run(["git", "ls-files", "-z"], cwd=root, capture_output=True, check=True).stdout.decode().split("\0")
    kept = dropped = redacted = 0
    hits = []
    for f in filter(None, files):
        name = Path(f).name
        if f in DROP or any(f.startswith(p) for p in DROP_PREFIX) or name == ".env" or (name.startswith(".env.") and name != ".env.example"):
            dropped += 1; continue
        src, dst = root / f, out / f
        if not src.is_file():
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        if src.suffix.lower() in TEXT_EXT:
            try:
                t = src.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                shutil.copy2(src, dst); kept += 1; continue
            if a.account_id and a.account_id in t:
                t = t.replace(a.account_id, "<account id removed>"); redacted += 1
            for n, line in enumerate(t.splitlines(), 1):
                if SECRET.search(line) and f != ".env.example":       # every text file except the empty template
                    hits.append(f"{f}:{n}")
            dst.write_text(t, encoding="utf-8")
        else:
            shutil.copy2(src, dst)
        kept += 1
    left = find_text_containing(out, a.account_id) if a.account_id else []
    print(f"kept {kept} files, dropped {dropped}, account id replaced in {redacted} file(s)"
          + ("" if a.account_id else " (no account id given: --allow-no-account-id was passed)"))
    if left:
        print("STOP: the account id is still in:\n" + "\n".join(left)); return 3
    if hits:
        print("STOP: secret-shaped text at:\n  " + "\n  ".join(hits)); return 3
    for cmd in (["git", "init", "-q", "-b", "main"], ["git", "add", "-A"],
                ["git", "-c", "user.name=Mirx", "-c", "user.email=mirx@users.noreply.github.com", "commit", "-q", "-m", "Mirx: public copy for the Fireworks Ultra-fast Buildathon"]):
        subprocess.run(cmd, cwd=out, check=True)
    print(f"clean copy with one commit at {out}. Nothing was pushed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
