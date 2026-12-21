"""S-33: replay a recorded match's samples through hands.py offline (no game, no coach restart).

Feeds each sample of runs/dota/<match>/samples.jsonl as a GSI post to Hands in full mode (no
creep feed: the 10 Hz feed was not saved per match, so creep clicks cannot be replayed yet) and
prints per 30 s: clock, level, hp, the ladder rung, shift mode and the first action. Used to check
"no camp before 7:00, agility held in lane" before restarting the coach.

    .venv/bin/python scripts/linux/hands_replay.py runs/dota/<match>/samples.jsonl
"""
from __future__ import annotations
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from mirx.dota.hands import Hands, MODE_FULL, DEFAULT_SKILL_ORDER, default_build_parts, load_bindings  # noqa: E402

def main():
    if len(sys.argv) < 2:
        print("usage: hands_replay.py runs/dota/<match>/samples.jsonl")
        return 2
    path = Path(sys.argv[1])
    h = Hands(mode=MODE_FULL, bindings=load_bindings(Path(__file__).resolve().parents[2] / "runs/dota/controls.json"),
              skill_order=DEFAULT_SKILL_ORDER, build_parts=default_build_parts())
    last = -100
    for line in path.open():
        s = json.loads(line)
        clock = s["game_clock_s"]
        if clock < 0:
            continue
        post = {"map": {"clock_time": clock},
                "hero": {"name": (s.get("hero") or {}).get("name") if isinstance(s.get("hero"), dict) else "npc_dota_hero_morphling",
                         "alive": s.get("alive", True), "health": s.get("health"), "max_health": s.get("max_health"),
                         "level": s.get("level"), "xpos": s.get("x"), "ypos": s.get("y")},
                "player": {"gold": s.get("gold"), "last_hits": s.get("last_hits", 0), "denies": s.get("denies", 0)},
                "items": {}, "abilities": {}}
        for a in s.get("abilities") or []:
            post["abilities"][a.get("slot") or a.get("name")] = a
        rows = [dict(r) for r in s.get("team") or []]
        acts = h.step(post, None, rows=rows, towers=[])
        if clock - last >= 30:
            last = clock
            a0 = acts[0] if acts else {}
            print(f"{clock:5d}s lvl {s.get('level')} hp {s.get('health')} rung {h.last_rung:9s} shift {h.shift_mode} "
                  f"action {a0.get('kind')} {a0.get('wx', a0.get('shift', ''))}", flush=True)

if __name__ == "__main__":
    raise SystemExit(main())
