"""docs/RESULTS.md is a list of sections separated by "\n---\n\n# <title>\n". Writers replace only
their own section and keep every other section (the old writers dropped everything after theirs)."""

from __future__ import annotations

from pathlib import Path

SEP = "\n---\n\n# "
HEAD = "# Results\n\nEvery number here comes from a command that was run; the command, date and seed or task list are beside it. Not measured means \"not measured\".\n"


def write_section(path: str | Path, title: str, body: str) -> None:
    """Replace (or append) the section whose marker is "\\n---\\n\\n# {title}\\n"."""
    path = Path(path)
    old = path.read_text(encoding="utf-8") if path.exists() else HEAD
    marker = f"{SEP}{title}\n"
    block = marker + "\n" + body.rstrip() + "\n"
    if marker in old:
        before, after = old.split(marker, 1)
        nxt = after.find(SEP)
        rest = after[nxt:] if nxt >= 0 else ""
        new = before + block + rest
    else:
        new = old.rstrip() + "\n" + block
    path.write_text(new, encoding="utf-8")


if __name__ == "__main__":
    import tempfile
    p = Path(tempfile.mkdtemp()) / "R.md"
    write_section(p, "A", "one")
    write_section(p, "B", "two")
    write_section(p, "A", "uno")
    t = p.read_text(encoding="utf-8")
    assert "uno" in t and "two" in t and "one" not in t and t.index("uno") < t.index("two"), t
    print("ok")
