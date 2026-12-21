"""Install (or remove) the Mirx Dota files in a local Dota 2 install.

    .venv/bin/python scripts/linux/dota_install.py --check    # read-only: what exists, what --apply does
    .venv/bin/python scripts/linux/dota_install.py --apply    # copies example bots, Mirx Lua, GSI config
    .venv/bin/python scripts/linux/dota_install.py --undo     # removes what --apply created

You run --apply and --undo; tests run them against a temporary fake game tree. Mirx never
starts Steam or Dota 2 and never prints a token: tokens come from .env (GSI_TOKEN, BOT_TOKEN, or
the loopback defaults mirx-gsi / mirx-bot) and are written straight into the files.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts" / "linux"))

import dota_start  # noqa: E402
from mirx.env import load_dotenv  # noqa: E402

MANIFEST_DEFAULT = ROOT / "runs" / "dota_install_manifest.json"
BACKUP_DIR_DEFAULT = ROOT / "runs" / "dota_install_backup"
LUA_FILES = ("strategy_bridge.lua", "team_desires.lua", "hero_selection.lua",
             "ability_item_usage_generic.lua")
STRONGER_FILES = ("mode_mirx_roam.lua", "mode_mirx_push.lua")


def info_from_dir(dota_dir: str | Path) -> dict:
    dota = Path(dota_dir)
    return {
        "found": dota.is_dir(),
        "dota_dir": str(dota),
        "cfg_dir": str(dota / "cfg"),
        "gsi_dir": str(dota / "cfg" / "gamestate_integration"),
        "gsi_config_path": str(dota / "cfg" / "gamestate_integration" / dota_start.GSI_CONFIG_NAME),
        "vscripts_dir": str(dota / "scripts" / "vscripts"),
        "bots_dir": str(dota / "scripts" / "vscripts" / "bots"),
        "bots_example_dir": str(dota / "scripts" / "vscripts" / "bots_example"),
    }


def locate(dota_dir: str | Path | None = None, roots: list[Path] | None = None) -> dict:
    if dota_dir:
        return info_from_dir(dota_dir)
    found = dota_start.find_dota(roots)
    if not found.get("found"):
        return {"found": False, "steam_roots_checked": found.get("steam_roots_checked", [])}
    info = info_from_dir(found["dota_dir"])
    info["steam_root"] = found.get("steam_root")
    return info


def tokens() -> tuple[str, str]:
    load_dotenv()
    return (os.environ.get("GSI_TOKEN") or "mirx-gsi", os.environ.get("BOT_TOKEN") or "mirx-bot")


def gsi_config_text(gsi_token: str, port: int = 8780) -> str:
    return (dota_start.GSI_CONFIG_TEMPLATE
            .replace("__PORT__", str(port))
            .replace("<GSI_TOKEN>", gsi_token))


def patch_bridge_token(source: str, bot_token: str) -> str:
    escaped = bot_token.replace("\\", "\\\\").replace('"', '\\"')
    new, n = re.subn(r'(local BRIDGE_TOKEN = ")[^"]*(")',
                     lambda m: m.group(1) + escaped + m.group(2), source, count=1)
    if n != 1:
        raise RuntimeError("strategy_bridge.lua has no BRIDGE_TOKEN line to patch")
    return new


def check_text(info: dict, manifest: Path = MANIFEST_DEFAULT) -> str:
    if not info.get("found"):
        roots = ", ".join(info.get("steam_roots_checked", []))
        return ("Dota 2 not found" + (f" (checked: {roots})" if roots else "") +
                ".\nStart Steam once and install Dota 2, or pass --dota-dir <path to game/dota>.")
    bots_example = Path(info["bots_example_dir"])
    bots = Path(info["bots_dir"])
    cfg = Path(info["gsi_config_path"])
    gsi_token, bot_token = tokens()
    lines = [
        f"Dota folder:        {info['dota_dir']}",
        f"Valve example bots: {bots_example} -> {'present' if bots_example.is_dir() else 'MISSING'}",
        f"Bot scripts folder: {bots} -> {'present' if bots.is_dir() else 'not created yet'}",
        f"  strategy_bridge.lua -> {'present' if (bots / 'strategy_bridge.lua').is_file() else 'not there yet'}",
        f"  team_desires.lua    -> {'present' if (bots / 'team_desires.lua').is_file() else 'not there yet'}",
        f"  hero_selection.lua  -> {'present' if (bots / 'hero_selection.lua').is_file() else 'not there yet'}",
        f"GSI config file:    {cfg} -> {'present' if cfg.is_file() else 'not there yet'}",
        f"Tokens: GSI_TOKEN {'set in .env' if os.environ.get('GSI_TOKEN') else 'default mirx-gsi'}; "
        f"BOT_TOKEN {'set in .env' if os.environ.get('BOT_TOKEN') else 'default mirx-bot'} (values never printed)",
        f"Install manifest:   {manifest} -> {'present (installed)' if manifest.is_file() else 'none'}",
        "",
        "--apply would:",
        f"  1. copy {bots_example}/* into {bots}/ (skipping files already there)",
        f"  2. write strategy_bridge.lua (with BOT_TOKEN), team_desires.lua, hero_selection.lua "
        f"(never picks a hero for a human slot) and ability_item_usage_generic.lua (group movement) "
        f"into {bots}/",
        f"  3. write the GSI config (with GSI_TOKEN) to {cfg}",
        "  4. (optional, off by default) --stronger-desires adds mode_mirx_roam.lua and mode_mirx_push.lua",
        "Then run .venv/bin/python scripts/linux/dota_start.py and open http://127.0.0.1:8780/",
    ]
    return "\n".join(lines)


def _write_with_backup(path: Path, text: str, manifest: dict, backup_dir: Path) -> str:
    """Write text to path, recording created vs overwritten (with backup) in manifest."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        backup_dir.mkdir(parents=True, exist_ok=True)
        backup = backup_dir / path.name
        if not backup.exists():
            shutil.copy2(path, backup)
        manifest["overwritten"].append(str(path))
        msg = f"replaced {path} (original backed up)"
    else:
        manifest["created"].append(str(path))
        msg = f"wrote {path}"
    path.write_text(text, encoding="utf-8")
    return msg


def _ensure_dir(path: Path, manifest: dict) -> None:
    missing = []
    cur = path
    while not cur.exists():
        missing.append(cur)
        cur = cur.parent
    for d in reversed(missing):
        d.mkdir(exist_ok=True)
        manifest["created_dirs"].append(str(d))


def apply(info: dict, manifest_path: Path = MANIFEST_DEFAULT,
          backup_dir: Path = BACKUP_DIR_DEFAULT, port: int = 8780,
          stronger_desires: bool = False) -> list[str]:
    if not info.get("found"):
        raise RuntimeError("Dota 2 folder not found; run --check or pass --dota-dir")
    bots_example = Path(info["bots_example_dir"])
    if not bots_example.is_dir():
        raise RuntimeError(f"Valve example bots folder not found: {bots_example}")
    src_lua = ROOT / "src" / "mirx" / "dota"
    for name in LUA_FILES:
        if not (src_lua / name).is_file():
            raise RuntimeError(f"missing source file {src_lua / name}")
    gsi_token, bot_token = tokens()
    bots = Path(info["bots_dir"])
    cfg = Path(info["gsi_config_path"])
    manifest = {"dota_dir": info["dota_dir"], "created": [], "overwritten": [], "created_dirs": []}
    out: list[str] = []

    _ensure_dir(bots, manifest)
    copied = 0
    for src in sorted(bots_example.rglob("*")):
        if not src.is_file():
            continue
        if src.name in LUA_FILES:
            continue                              # Mirx's four Lua files replace these
        dest = bots / src.relative_to(bots_example)
        if dest.exists():
            continue
        _ensure_dir(dest.parent, manifest)
        shutil.copy2(src, dest)
        manifest["created"].append(str(dest))
        copied += 1
    out.append(f"copied {copied} example bot files into {bots}")

    bridge_src = (src_lua / "strategy_bridge.lua").read_text(encoding="utf-8")
    out.append(_write_with_backup(bots / "strategy_bridge.lua",
                                  patch_bridge_token(bridge_src, bot_token), manifest, backup_dir))
    out.append(_write_with_backup(bots / "team_desires.lua",
                                  (src_lua / "team_desires.lua").read_text(encoding="utf-8"),
                                  manifest, backup_dir))
    out.append(_write_with_backup(bots / "hero_selection.lua",
                                  (src_lua / "hero_selection.lua").read_text(encoding="utf-8"),
                                  manifest, backup_dir))
    out.append(_write_with_backup(bots / "ability_item_usage_generic.lua",
                                  (src_lua / "ability_item_usage_generic.lua").read_text(encoding="utf-8"),
                                  manifest, backup_dir))
    if stronger_desires:
        for name in STRONGER_FILES:
            src = src_lua / "modes" / name
            if not src.is_file():
                raise RuntimeError(f"missing source file {src}")
            out.append(_write_with_backup(bots / name, src.read_text(encoding="utf-8"), manifest, backup_dir))
    else:
        out.append("stronger mode desires: OFF (pass --stronger-desires to install mode_mirx_roam.lua and mode_mirx_push.lua)")

    _ensure_dir(cfg.parent, manifest)
    out.append(_write_with_backup(cfg, gsi_config_text(gsi_token, port), manifest, backup_dir))
    out.append("tokens written from .env into the GSI config and strategy_bridge.lua above (values not printed)")

    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    out.append(f"manifest: {manifest_path}")
    out.append("Done. Next: .venv/bin/python scripts/linux/dota_start.py, then open http://127.0.0.1:8780/")
    return out


def undo(manifest_path: Path = MANIFEST_DEFAULT, backup_dir: Path = BACKUP_DIR_DEFAULT) -> list[str]:
    if not manifest_path.is_file():
        return [f"nothing to undo (no manifest at {manifest_path})"]
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    root = Path(manifest.get("dota_dir", "")).resolve()
    out: list[str] = []
    overwritten = set(manifest.get("overwritten", []))
    for path_s in manifest.get("created", []):
        path = Path(path_s)
        if path.exists() and root in path.resolve().parents:
            path.unlink()
            out.append(f"removed {path}")
    for path_s in overwritten:
        path = Path(path_s)
        backup = backup_dir / path.name
        if backup.is_file() and root in path.resolve().parents:
            shutil.copy2(backup, path)
            out.append(f"restored {path} from backup")
    for dir_s in sorted(manifest.get("created_dirs", []), key=lambda p: len(Path(p).parts), reverse=True):
        d = Path(dir_s)
        try:
            if d.is_dir() and not any(d.iterdir()) and (root == d.resolve() or root in d.resolve().parents):
                d.rmdir()
                out.append(f"removed empty folder {d}")
        except OSError:
            pass
    manifest_path.unlink()
    if backup_dir.is_dir():
        for f in backup_dir.iterdir():
            try:
                f.unlink()
            except OSError:
                pass
        try:
            backup_dir.rmdir()
        except OSError:
            pass
    out.append("undo complete")
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description="Install or remove the Mirx Dota files")
    parser.add_argument("--check", action="store_true", help="read-only: show what exists and what --apply does")
    parser.add_argument("--apply", action="store_true", help="copy bots, write Mirx Lua files and the GSI config")
    parser.add_argument("--undo", action="store_true", help="remove what --apply created")
    parser.add_argument("--dota-dir", default=None, help="path to .../dota 2 beta/game/dota (optional)")
    parser.add_argument("--manifest", default=str(MANIFEST_DEFAULT))
    parser.add_argument("--port", type=int, default=8780)
    parser.add_argument("--stronger-desires", action="store_true",
                        help="also install the optional stronger mode desire files (off by default)")
    args = parser.parse_args()
    info = locate(args.dota_dir)
    if args.check:
        print(check_text(info, Path(args.manifest)))
        return 0
    if args.apply:
        try:
            for line in apply(info, Path(args.manifest), port=args.port,
                              stronger_desires=args.stronger_desires):
                print(line)
            return 0
        except Exception as exc:  # noqa: BLE001
            print(f"apply failed: {exc}")
            return 1
    if args.undo:
        for line in undo(Path(args.manifest)):
            print(line)
        return 0
    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
