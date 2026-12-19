"""First-contact check with Dota 2 open: one PASS or FAIL line each, then the next thing to try.

    .venv/bin/python scripts/linux/dota_first_contact.py
    .venv/bin/python scripts/linux/dota_first_contact.py --url http://127.0.0.1:8780

Checks, from the local coach page's /status (loopback only):
  1. service up
  2. game state arriving (GSI posts in the last 10 seconds)
  3. bots asking (bot requests in the last 10 seconds)
  4. intent delivered in the last 10 seconds (a decision reached the bots)
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

HINTS = {
    "service up": "run .venv/bin/python scripts/linux/dota_start.py and open http://127.0.0.1:8780/",
    "game state arriving": ("add -gamestateintegration to Dota 2's launch options in Steam, "
                            "run .venv/bin/python scripts/linux/dota_install.py --check to confirm the "
                            "cfg file is present, then restart Dota 2"),
    "bots asking": ("in the lobby Edit screen set both teams' bot script to \"Local Dev Script\", "
                    "run dota_install.py --check, then in the Dota console look for lines starting with [Mirx]"),
    "intent delivered in the last 10 seconds": ("check the page's Strategy decisions table and the Dota "
                                                "console for [Mirx] lines; if the bots ask but no [Mirx] line "
                                                "appears, rerun dota_install.py --apply (token mismatch)"),
}


def fetch_status(url: str, timeout: float = 5.0) -> dict | None:
    try:
        with urllib.request.urlopen(url.rstrip("/") + "/status", timeout=timeout) as r:
            return json.loads(r.read().decode())
    except Exception:  # noqa: BLE001
        return None


def evaluate(status: dict | None) -> list[dict]:
    """Return one check per line: name, ok, detail, next."""
    if not isinstance(status, dict):
        return [{"name": name, "ok": False, "detail": "no answer from the coach page",
                 "next": HINTS[name]} for name in HINTS]
    gs = status.get("game_state") or {}
    bot = status.get("bot") or {}
    posts = int(gs.get("posts") or 0)
    gs_age = gs.get("age_s")
    req_age = bot.get("last_request_age_s")
    delivered = bot.get("last_intent_delivered")
    intent_age = bot.get("last_intent_age_s")
    if intent_age is None:
        intent_age = status.get("age_s")
    checks = [
        {"name": "service up", "ok": True,
         "detail": "coach page answered on /status"},
        {"name": "game state arriving",
         "ok": posts > 0 and gs_age is not None and gs_age <= 10,
         "detail": f"posts {posts}, last {gs_age if gs_age is not None else 'never'} s ago"},
        {"name": "bots asking",
         "ok": bool(bot.get("connected")) and req_age is not None and req_age <= 10 and
               int(bot.get("requests") or 0) > 0,
         "detail": (f"{bot.get('requests', 0)} requests, last "
                    f"{req_age if req_age is not None else 'never'} s ago, "
                    f"{bot.get('requests_per_minute', 0)} req/min")},
        {"name": "intent delivered in the last 10 seconds",
         "ok": delivered is not None and intent_age is not None and intent_age <= 10 and
               req_age is not None and req_age <= 10,
         "detail": (f"{delivered.get('intent')} (seq {delivered.get('seq')}, {delivered.get('source')}) "
                    f"{intent_age if intent_age is not None else 'never'} s ago"
                    if delivered else "no decision delivered yet")},
    ]
    for c in checks:
        c["next"] = HINTS.get(c["name"]) or next((v for k, v in HINTS.items() if k in c["name"]), "")
    return checks


def format_report(checks: list[dict]) -> str:
    lines = []
    for c in checks:
        tag = "PASS" if c["ok"] else "FAIL"
        lines.append(f"{tag}  {c['name']} — {c['detail']}")
    failed = [c for c in checks if not c["ok"]]
    if not failed:
        lines.append("All four checks PASS. The bridge is live: watch team chat for 'Mirx: <intent>'.")
    else:
        lines.append(f"Next thing to try: {failed[0]['next']}")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="First-contact check for the Mirx Dota bridge")
    parser.add_argument("--url", default="http://127.0.0.1:8780")
    parser.add_argument("--timeout", type=float, default=5.0)
    args = parser.parse_args()
    checks = evaluate(fetch_status(args.url, args.timeout))
    print(format_report(checks))
    return 0 if all(c["ok"] for c in checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
