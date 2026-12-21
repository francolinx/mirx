"""One command for the Mirx Dota bridge on the Spark (local lobbies / bot matches only).

    .venv/bin/python scripts/linux/dota_start.py            # start everything (receiver + bridge + page)
    .venv/bin/python scripts/linux/dota_start.py --check    # read-only: where the game files go, what exists
    .venv/bin/python scripts/linux/dota_start.py --sim      # run the simulated match end to end instead
    .venv/bin/python scripts/linux/dota_start.py --print-config   # GSI config text (token as a placeholder)

It never starts Steam or Dota 2 and never prints a token. Tokens come from .env (GSI_TOKEN, BOT_TOKEN)
or the loopback defaults mirx-gsi / mirx-bot.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts" / "linux"))

GSI_CONFIG_NAME = "gamestate_integration_mirx.cfg"

GSI_CONFIG_TEMPLATE = """"Mirx Coach"
{
    "uri"       "http://127.0.0.1:__PORT__/gsi?token=<GSI_TOKEN>"
    "timeout"   "5.0"
    "buffer"    "0.1"
    "throttle"  "0.1"
    "heartbeat" "10.0"
    "data"
    {
        "provider"  "1"
        "map"       "1"
        "player"    "1"
        "hero"      "1"
        "items"     "1"
        "abilities" "1"
        "events"    "1"
    }
}
"""


def steam_roots() -> list[Path]:
    """Steam library locations seen on Linux desktops (snap, native, flatpak)."""
    home = Path.home()
    return [
        home / "snap" / "steam" / "common" / ".local" / "share" / "Steam",
        home / ".local" / "share" / "Steam",
        home / ".var" / "app" / "com.valvesoftware.Steam" / ".local" / "share" / "Steam",
        home / ".steam" / "steam",
    ]


def find_dota(roots: list[Path] | None = None) -> dict:
    """Find the Dota 2 `game/dota` folder and the two folders Mirx files go into (read-only)."""
    roots = roots if roots is not None else steam_roots()
    found = None
    for root in roots:
        game = root / "steamapps" / "common" / "dota 2 beta" / "game" / "dota"
        if game.is_dir():
            found = {"steam_root": str(root), "dota_dir": str(game),
                     "cfg_dir": str(game / "cfg"),
                     "gsi_dir": str(game / "cfg" / "gamestate_integration"),
                     "gsi_dir_exists": (game / "cfg" / "gamestate_integration").is_dir(),
                     "gsi_config_exists": (game / "cfg" / "gamestate_integration" / GSI_CONFIG_NAME).is_file(),
                     "vscripts_dir": str(game / "scripts" / "vscripts"),
                     "bots_dir": str(game / "scripts" / "vscripts" / "bots"),
                     "bots_dir_exists": (game / "scripts" / "vscripts" / "bots").is_dir(),
                     "bots_example_dir": str(game / "scripts" / "vscripts" / "bots_example"),
                     "bots_example_exists": (game / "scripts" / "vscripts" / "bots_example").is_dir()}
            break
    if found is None:
        return {"found": False, "steam_roots_checked": [str(r) for r in roots]}
    found["found"] = True
    return found


def check_report(roots: list[Path] | None = None, port: int = 8780) -> str:
    info = find_dota(roots)
    lines = []
    if not info["found"]:
        lines.append("Dota 2 not found in the usual Steam folders (checked: " + ", ".join(info["steam_roots_checked"]) + ").")
        lines.append("Start Steam once and install Dota 2, then run --check again.")
        return "\n".join(lines)
    lines.append(f"Steam library: {info['steam_root']}")
    lines.append(f"Dota folder:   {info['dota_dir']}")
    lines.append(f"GSI cfg folder: {info['gsi_dir']} -> {'exists' if info['gsi_dir_exists'] else 'MISSING (create it)'}")
    lines.append(f"GSI config file: {GSI_CONFIG_NAME} -> {'present' if info['gsi_config_exists'] else 'not there yet'}")
    lines.append(f"Bot scripts folder: {info['bots_dir']} -> {'exists' if info['bots_dir_exists'] else 'MISSING (copy bots_example to bots)'}")
    lines.append(f"Valve example bots: {info['bots_example_dir']} -> {'present' if info['bots_example_exists'] else 'missing'}")
    lines.append("")
    lines.append("Steps (exact commands in docs/SETUP_DOTA.md):")
    lines.append(f"  1. mkdir -p \"{info['gsi_dir']}\" and put {GSI_CONFIG_NAME} there (text from --print-config,")
    lines.append("     replacing <GSI_TOKEN> with the GSI_TOKEN value from .env).")
    if not info["bots_dir_exists"] and info["bots_example_exists"]:
        lines.append(f"  2. cp -r \"{info['bots_example_dir']}\" \"{info['bots_dir']}\"")
    else:
        lines.append(f"  2. bot scripts folder: {info['bots_dir']}")
    lines.append(f"  3. copy src/mirx/dota/strategy_bridge.lua, team_desires.lua, hero_selection.lua and "
                 f"ability_item_usage_generic.lua into {info['bots_dir']}")
    lines.append(f"  4. .venv/bin/python scripts/linux/dota_start.py   then open http://127.0.0.1:{port}/")
    return "\n".join(lines)


def banner(port: int, strategy_interval: float, interval: float, gsi_dir: str | None = None) -> str:
    """Startup text for the user. Tokens are always shown as placeholders, never printed."""
    lines = [
        "Mirx Dota bridge (local lobbies / bot matches only; Mirx never starts Steam or Dota)",
        f"  Coach page:      http://127.0.0.1:{port}/",
        f"  GSI receiver:    http://127.0.0.1:{port}/gsi?token=<GSI_TOKEN>   (GSI_TOKEN from .env)",
        f"  Bot bridge:      POST http://127.0.0.1:{port}/intent  header X-Bot-Token: <BOT_TOKEN>",
        f"  Strategy:        Nexus auto picks one intent every {strategy_interval:g} s; coach tips every {interval:g} s",
        f"  Machine status:  http://127.0.0.1:{port}/status",
    ]
    if gsi_dir:
        lines.append(f"  GSI config goes in: {gsi_dir}/{GSI_CONFIG_NAME}  (text: --print-config)")
    else:
        lines.append("  GSI config folder not found; run --check after installing Dota 2.")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Mirx Dota bridge: one command to start everything")
    parser.add_argument("--port", type=int, default=8780)
    parser.add_argument("--strategy-interval", type=float, default=5.0)
    parser.add_argument("--interval", type=float, default=20.0, help="minimum seconds between coach tips")
    parser.add_argument("--every-n-posts", type=int, default=2)
    parser.add_argument("--ledger", default=str(ROOT / "runs" / "dota_coach_page.jsonl"))
    parser.add_argument("--check", action="store_true", help="read-only: show where the game files go")
    parser.add_argument("--print-config", action="store_true", help="print the GSI config text (placeholder token)")
    parser.add_argument("--sim", action="store_true", help="run the simulated match end to end and exit")
    parser.add_argument("--ticks", type=int, default=8)
    parser.add_argument("--tick", type=float, default=2.0)
    args = parser.parse_args()

    if args.check:
        print(check_report(port=args.port))
        return 0
    if args.print_config:
        print(GSI_CONFIG_TEMPLATE.replace("__PORT__", str(args.port)))
        return 0
    if args.sim:
        import dota_sim_e2e
        res = dota_sim_e2e.run(args.port, args.strategy_interval, args.tick, args.ticks, args.interval,
                               ROOT / "runs" / "dota_sim_e2e.jsonl", ROOT / "runs" / "dota_sim_e2e.json")
        summary = {k: v for k, v in res.items() if k not in ("exchanges", "decisions")}
        print(json.dumps(summary, indent=2))
        print("DOTA BRIDGE E2E:", "PASS" if res.get("pass") else "FAIL")
        return 0 if res.get("pass") else 1

    import coach_page
    info = find_dota()
    print(banner(args.port, args.strategy_interval, args.interval,
                 info.get("gsi_dir") if info.get("found") else None), flush=True)
    return coach_page.serve(args.port, args.interval, args.every_n_posts, args.strategy_interval, args.ledger)


if __name__ == "__main__":
    raise SystemExit(main())
