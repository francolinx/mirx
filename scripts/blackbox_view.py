"""Black box viewer (M-03): a self-contained trace.html for one run, and runs/blackbox/index.html.

    .venv/bin/python scripts/blackbox_view.py <run folder>
    .venv/bin/python scripts/blackbox_view.py            # rebuilds index.html only

Local files only; nothing is uploaded.
"""

from __future__ import annotations

import base64
import html
import json
import pathlib
import statistics
import sys
from collections import defaultdict

ROOT = pathlib.Path(__file__).resolve().parents[1]


def _esc(v) -> str:
    return html.escape("" if v is None else str(v))


def _detail(line: dict) -> str:
    kind = line.get("kind")
    if kind == "command":
        return f"{_esc(line.get('text'))} <span class=dim>({_esc(line.get('source'))} → {_esc(line.get('target'))})</span>"
    if kind == "plan":
        return f"by {_esc(line.get('by'))}: {_esc(', '.join(line.get('steps') or []))}"
    if kind == "model":
        return (f"{_esc(line.get('purpose'))}: served {_esc(line.get('served_model'))}, "
                f"{_esc(line.get('latency_ms'))} ms, {_esc(line.get('prompt_tokens'))}+{_esc(line.get('completion_tokens'))} tok, "
                f"{_esc(line.get('outcome'))}")
    if kind == "look":
        return (f"want {_esc(line.get('want'))} · {_esc(line.get('how'))} · found={_esc(line.get('found'))} · "
                f"{_esc(line.get('point') or line.get('box') or '')} · {_esc(line.get('latency_ms'))} ms")
    if kind == "gate":
        return f"{_esc(line.get('action'))} → <b>{_esc(line.get('verdict'))}</b> ({_esc(line.get('rule'))})"
    if kind == "act":
        return (f"{_esc(line.get('what'))} at {_esc(line.get('where') or line.get('keys'))} "
                f"sent={_esc(line.get('sent'))}" + (f" · {_esc(line.get('text'))}" if line.get("text") else ""))
    if kind == "wait":
        return f"for {_esc(line.get('for'))}: {_esc(line.get('ms'))} ms"
    if kind == "result":
        return (f"ok={_esc(line.get('ok'))} · {_esc(line.get('total_ms'))} ms · first action "
                f"{_esc(line.get('first_action_ms'))} ms · models {_esc(line.get('model_calls'))} · "
                f"looks {_esc(line.get('looks'))} · acts {_esc(line.get('acts'))} · refused {_esc(line.get('refused'))}"
                + (f" · {_esc(line.get('reason'))}" if line.get("reason") else ""))
    if kind == "error":
        return f"{_esc(line.get('where'))}: {_esc(line.get('text'))}"
    return _esc({k: v for k, v in line.items() if k not in ("seq", "t_ms", "ms", "run_id", "machine", "kind", "prev", "hash")})


def render_run(run_dir: pathlib.Path) -> pathlib.Path:
    trace = run_dir / "trace.jsonl"
    lines = [json.loads(l) for l in trace.read_text(encoding="utf-8").splitlines() if l.strip()]
    pics: dict[str, str] = {}
    for line in lines:
        name = line.get("picture")
        if name and name not in pics:
            p = run_dir / "pictures" / name
            if p.exists():
                pics[name] = "data:image/png;base64," + base64.b64encode(p.read_bytes()).decode()
    rows = []
    for line in lines:
        kind = line.get("kind")
        cls = {"act": "act", "gate": "gate", "result": "result", "error": "error"}.get(kind, kind)
        if kind == "gate" and str(line.get("verdict")) in ("refuse", "block", "deny"):
            cls = "refuse"
        img = ""
        if line.get("picture") and line["picture"] in pics:
            img = f'<img src="{pics[line["picture"]]}" alt="{_esc(line["picture"])}">'
        rows.append(
            f'<tr class="{cls}"><td class=ms>{_esc(line.get("ms"))}</td><td class=k>{_esc(kind)}</td>'
            f'<td class=d>{_detail(line)}</td><td class=pic>{img}</td></tr>')
    doc = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>trace {_esc(lines[0].get('run_id') if lines else '')}</title>
<style>body{{font:13px -apple-system,Helvetica,Arial,sans-serif;margin:16px;background:#0e1116;color:#e6e6e6}}
table{{border-collapse:collapse;width:100%}}td,th{{border-bottom:1px solid #222;padding:4px 8px;vertical-align:top;text-align:left}}
td.ms{{width:70px;color:#8aa}} td.k{{width:70px;color:#9cf}} .dim{{color:#888}}
tr.act{{background:#10241a}} tr.refuse{{background:#3a1414}} tr.result{{background:#1b2433}} tr.error{{background:#3a1414}}
img{{max-height:180px;border:1px solid #333}}</style></head><body>
<h2>Black box run {_esc(lines[0].get('run_id') if lines else '')}</h2>
<table><tr><th>ms</th><th>kind</th><th>detail</th><th>picture</th></tr>{''.join(rows)}</table></body></html>"""
    out = run_dir / "trace.html"
    out.write_text(doc, encoding="utf-8")
    return out


def render_index(root: pathlib.Path | None = None) -> pathlib.Path:
    root = root or (ROOT / "runs" / "blackbox")
    index = root / "index.jsonl"
    runs = []
    if index.exists():
        runs = [json.loads(l) for l in index.read_text(encoding="utf-8").splitlines() if l.strip()]
    runs.sort(key=lambda r: r.get("started") or 0, reverse=True)
    by_cmd: dict[str, list[float]] = defaultdict(list)
    for r in runs:
        if r.get("total_ms") is not None:
            by_cmd[r.get("command") or ""].append(float(r["total_ms"]))
    med_rows = "".join(f"<tr><td>{_esc(c)}</td><td>{statistics.median(v):.0f}</td><td>{len(v)}</td></tr>"
                       for c, v in sorted(by_cmd.items(), key=lambda kv: -len(kv[1])))
    rows = "".join(
        f"<tr><td>{_esc(r.get('run_id'))}</td><td>{_esc(r.get('command'))}</td>"
        f"<td>{'ok' if r.get('ok') else 'fail'}</td><td>{_esc(r.get('total_ms'))}</td>"
        f"<td>{_esc(r.get('first_action_ms'))}</td><td>{_esc(r.get('model_calls'))}</td>"
        f"<td>{_esc(r.get('acts'))}</td><td>{_esc((r.get('slowest') or {}).get('kind'))}:"
        f"{_esc((r.get('slowest') or {}).get('ms'))}</td></tr>" for r in runs[:500])
    doc = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>black box index</title>
<style>body{{font:13px -apple-system,Helvetica,Arial,sans-serif;margin:16px;background:#0e1116;color:#e6e6e6}}
table{{border-collapse:collapse;width:100%;margin-bottom:24px}}td,th{{border-bottom:1px solid #222;padding:4px 8px;text-align:left}}</style></head><body>
<h2>Black box runs (newest first)</h2>
<table><tr><th>run</th><th>command</th><th>ok</th><th>total ms</th><th>first action ms</th><th>models</th><th>acts</th><th>slowest</th></tr>{rows}</table>
<h2>Median total ms per command</h2>
<table><tr><th>command</th><th>median ms</th><th>runs</th></tr>{med_rows}</table></body></html>"""
    out = root / "index.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(doc, encoding="utf-8")
    return out


def main() -> int:
    args = sys.argv[1:]
    if args:
        run_dir = pathlib.Path(args[0])
        if not (run_dir / "trace.jsonl").exists():
            print(f"no trace in {run_dir}")
            return 1
        out = render_run(run_dir)
        print(f"wrote {out}")
    idx = render_index()
    print(f"wrote {idx}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
