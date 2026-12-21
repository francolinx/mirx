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

# Next step for each live-match line (P7 point 9 / S-P10). Every check carries one; format_report
# falls back to DEFAULT_NEXT for any check dict without a "next" key.
NEXT_LIVE = {
    "his hero and side": ("check that game state posts are arriving (line 2 above); if not, add "
                          "-gamestateintegration to Dota 2's launch options and restart Dota 2"),
    "one sample a second being written": ("start dota_start.py (it runs the coach page) and check that "
                                          "/status shows samples growing"),
    "recorder running": ("check runs/dota/<match>/samples.jsonl exists and grows; start dota_start.py "
                         "if the coach page is not running"),
    "team feed": ("run dota_install.py --apply, start a new lobby, and in the Dota console look for "
                  "[Mirx] team feed error lines; paste them into the project chat or issue tracker"),
    "team feed fields": ("paste this line into the project chat or issue tracker; a group marked not "
                         "seen is a bot API call that returned nothing in this game"),
    "death card": "play until your hero dies once; the death card appears on /deaths within 10 s of the death",
    "death card on /deaths within 10 s": ("open http://127.0.0.1:8780/deaths after a death; the card "
                                           "must show within 10 s of the death"),
    "first post saved for the next builder": ("make sure the game posts game state once (line 2); "
                                              "runs/dota/first_post.json is written on the first post"),
}
DEFAULT_NEXT = ("open http://127.0.0.1:8780/ and rerun this script; if a FAIL line stays, paste the "
                "report into the project chat or issue tracker")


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
        c["next"] = (HINTS.get(c["name"]) or next((v for k, v in HINTS.items() if k in c["name"]), "")
                     or DEFAULT_NEXT)
    return checks


def team_field_groups(rows: list[dict], side: str | None = None) -> dict[str, bool]:
    """S-P2: which groups of team-feed fields the bots' Lua actually fills in (seen or not seen)."""
    rows = [r for r in (rows or []) if isinstance(r, dict)]
    my_side = side if side in ("radiant", "dire") else "radiant"
    enemy_side = "dire" if my_side == "radiant" else "radiant"
    allies = [r for r in rows if r.get("team") == my_side]
    humans = [r for r in rows if r.get("human") is True]
    visible_enemies = [r for r in rows if r.get("team") == enemy_side and r.get("visible") is True]
    unseen_enemies = [r for r in rows if r.get("team") == enemy_side and r.get("visible") is False]

    def every(group, keys):
        return bool(group) and any(all(r.get(k) is not None for k in keys) for r in group)

    return {
        "identity (player_id, team, hero)": every(rows, ("player_id", "team", "hero")),
        "status (bot/human, alive, level, kda)": every(
            rows, ("alive", "level", "kills", "deaths", "assists")) and any("human" in r for r in rows),
        "human row": every(humans, ("player_id", "hero")),
        "ally stats (x, y, health, max_health, net_worth)": every(
            allies, ("x", "y", "health", "max_health", "net_worth")),
        "enemy vision (x, y, health, max_health)": every(
            visible_enemies, ("player_id", "x", "y", "health", "max_health")),
        "enemy last seen (last_seen_s, last_x, last_y)": every(
            unseen_enemies, ("last_seen_s", "last_x", "last_y")),
    }


def live_checks(status: dict | None, samples_growth: int | None = None, first_post_saved: bool = False,
                recorder_lines: int | None = None, death_page: str | None = None) -> list[dict]:
    """P7 point 9 + S-P10: the live-match lines (PASS, FAIL or WARN)."""
    if not isinstance(status, dict):
        return []
    team = status.get("team") or {}
    deaths = status.get("deaths") or []
    rows = team.get("rows") or []
    groups = team_field_groups(rows, status.get("side"))
    if team.get("connected"):
        feed_detail = f"rows {len(rows)} of 10; " + ", ".join(
            f"{name}: {'seen' if ok else 'not seen'}" for name, ok in groups.items())
        feed_ok = bool(groups["identity (player_id, team, hero)"]) and bool(
            groups["status (bot/human, alive, level, kda)"])
    else:
        feed_detail = "WARN: bot feed not connected, the coach runs on your own hero only"
        feed_ok = False
    out = [
        {"name": "his hero and side", "ok": bool(status.get("hero_live")) and bool(status.get("side")),
         "warn": False,
         "detail": (f"{status.get('hero_live')} on {status.get('side')}" if status.get("hero_live")
                    else "no game post seen yet")},
        {"name": "one sample a second being written",
         "ok": samples_growth is not None and samples_growth > 0, "warn": False,
         "detail": (f"{status.get('match')}: {status.get('samples', 0)} line(s), +{samples_growth} in 5 s"
                    if samples_growth is not None else "no match yet")},
        {"name": "recorder running",
         "ok": recorder_lines is not None and recorder_lines > 0, "warn": recorder_lines is None,
         "detail": (f"runs/dota/{status.get('match')}/samples.jsonl: {recorder_lines} line(s)"
                    if recorder_lines is not None else "no samples.jsonl yet for this match")},
        {"name": "team feed",
         "ok": bool(team.get("connected")), "warn": not bool(team.get("connected")),
         "detail": (f"rows {len(rows)} of 10" if team.get("connected")
                    else "WARN: bot feed not connected, the coach runs on your own hero only")},
        {"name": "team feed fields",
         "ok": feed_ok, "warn": not bool(team.get("connected")),
         "detail": feed_detail},
        {"name": "death card",
         "ok": bool(deaths), "warn": not bool(deaths),
         "detail": (f"shown: newest death at {int(deaths[0].get('death_t', 0)) // 60}:{int(deaths[0].get('death_t', 0)) % 60:02d}"
                    if deaths else "armed, no death yet")},
        _death_page_check(status, deaths, death_page),
        {"name": "first post saved for the next builder", "ok": first_post_saved, "warn": not first_post_saved,
         "detail": "runs/dota/first_post.json" if first_post_saved else "not saved yet"},
    ]
    for c in out:
        c["next"] = c.get("next") or NEXT_LIVE.get(c.get("name")) or DEFAULT_NEXT
    return out


def _death_page_check(status: dict, deaths: list, death_page: str | None) -> dict:
    """P6 point 7 / S-P10: the two-minute death test - his death card on /deaths within 10 seconds."""
    name = "death card on /deaths within 10 s"
    if not deaths:
        return {"name": name, "ok": False, "warn": True, "detail": "armed, no death yet"}
    card = deaths[0]
    dt = int(card.get("death_t", 0))
    clock = status.get("clock")
    secs = None if not isinstance(clock, (int, float)) else round(float(clock) - dt, 1)
    shown = death_page is not None and (f"death-{card.get('n')}" in death_page or f"Death {card.get('n')} " in death_page)
    ok = shown and secs is not None and 0 <= secs <= 10
    if shown and secs is not None:
        detail = f"card for the death at {dt // 60}:{dt % 60:02d} on /deaths, {secs} s after the death"
    elif shown:
        detail = f"card for the death at {dt // 60}:{dt % 60:02d} on /deaths"
    else:
        detail = f"death at {dt // 60}:{dt % 60:02d} but no card on /deaths yet"
    return {"name": name, "ok": ok, "warn": False, "detail": detail}


def _death_page_html(url: str) -> str | None:
    try:
        with urllib.request.urlopen(url.rstrip("/") + "/deaths", timeout=5) as r:
            return r.read().decode("utf-8", "replace")
    except Exception:  # noqa: BLE001
        return None


def _samples_now(url: str) -> int | None:
    try:
        with urllib.request.urlopen(url.rstrip("/") + "/status", timeout=5) as r:
            return int(json.loads(r.read().decode()).get("samples") or 0)
    except Exception:  # noqa: BLE001
        return None


def format_report(checks: list[dict]) -> str:
    lines = []
    for c in checks:
        ok = bool(c.get("ok"))
        tag = "WARN" if c.get("warn") and not ok else ("PASS" if ok else "FAIL")
        lines.append(f"{tag}  {c.get('name', 'check')} — {c.get('detail', '')}")
    failed = [c for c in checks if not c.get("ok")]
    if not failed:
        lines.append("All checks PASS. The bridge is live: watch team chat for 'Mirx: <intent>'.")
    else:
        lines.append(f"Next thing to try: {failed[0].get('next') or DEFAULT_NEXT}")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="First-contact check for the Mirx Dota bridge")
    parser.add_argument("--url", default="http://127.0.0.1:8780")
    parser.add_argument("--timeout", type=float, default=5.0)
    args = parser.parse_args()
    status = fetch_status(args.url, args.timeout)
    checks = evaluate(status)
    s0 = _samples_now(args.url)
    if status is not None and s0 is not None and status.get("match"):
        import time as _time
        _time.sleep(5)
        s1 = _samples_now(args.url)
        growth = (s1 - s0) if s1 is not None else None
    else:
        growth = None
    recorder_lines = None
    if status is not None and status.get("match"):
        sample_file = ROOT / "runs" / "dota" / str(status["match"]) / "samples.jsonl"
        if sample_file.exists():
            try:
                recorder_lines = sum(1 for _ in sample_file.open(encoding="utf-8"))
            except OSError:
                recorder_lines = None
    death_page = _death_page_html(args.url) if status is not None and status.get("deaths") else None
    checks += live_checks(status, growth, (ROOT / "runs" / "dota" / "first_post.json").exists(),
                          recorder_lines, death_page)
    print(format_report(checks))
    return 0 if all(c["ok"] or c.get("warn") for c in checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
