"""S-38/S-40: death-by-death review pipeline on a parsed replay dump (mirxdump JSONL).

For each death of Morphling after the horn: the 60 s before as timeline steps from the combat log
(damage taken by source, abilities cast, last hits, health/agility/strength samples), written to
runs/dota/reviews/<match>_deaths.md. No model call; data only.
"""
from __future__ import annotations
import json, sys
from pathlib import Path

def main():
    if len(sys.argv) < 2:
        print("usage: morph_death_review.py <replay dump .jsonl>")
        return 2
    dump = Path(sys.argv[1])
    mid = dump.name.split('.')[0]
    rows = []
    for l in dump.open():
        try: rows.append(json.loads(l))
        except Exception: pass
    horn = next((r['ts'] for r in rows if r.get('k')=='combatlog' and r.get('type')=='DOTA_COMBATLOG_GAME_STATE' and r.get('value')==5), None)
    if horn is None: print('no horn'); return 1
    deaths = [r for r in rows if r.get('k')=='combatlog' and r.get('type')=='DOTA_COMBATLOG_DEATH' and 'morphling' in r.get('target','') and 'hero' in r.get('target','')]
    out = [f"# Morphling deaths, {mid} (horn at replay ts {horn:.0f} s)", ""]
    for i, d in enumerate(deaths, 1):
        t0 = d['ts']
        pre = [r for r in rows if r.get('k')=='combatlog' and t0-60 <= r.get('ts',0) <= t0]
        taken = {}
        casts = []
        lh = 0
        for r in pre:
            if r.get('type')=='DOTA_COMBATLOG_DAMAGE' and 'morphling' in r.get('target',''):
                src = (r.get('attacker') or r.get('inflictor') or '?').replace('npc_dota_hero_','').replace('npc_dota_creep_','creep_')
                taken[src] = taken.get(src, 0) + int(r.get('value', 0))
            if r.get('type')=='DOTA_COMBATLOG_ABILITY' and 'morphling' in r.get('attacker',''):
                casts.append((round(r['ts']-t0,1), (r.get('inflictor') or '').replace('morphling_','')))
            if r.get('type')=='DOTA_COMBATLOG_DEATH' and 'morphling' in r.get('attacker','') and 'creep' in r.get('target',''):
                lh += 1
        out.append(f"## Death {i} at {t0-horn:.0f} s after the horn (killer: {d.get('attacker','').replace('npc_dota_hero_','')})")
        out.append(f"- damage taken in the 60 s before: " + ", ".join(f"{k} {v}" for k,v in sorted(taken.items(), key=lambda x:-x[1])[:6]))
        out.append(f"- casts in the 60 s before (s relative to death, ability): {casts[-8:]}")
        out.append(f"- last hits in the 60 s before: {lh}")
        out.append("")
    dest = Path('runs/dota/reviews'); dest.mkdir(parents=True, exist_ok=True)
    (dest / f"{mid}_deaths.md").write_text("\n".join(out))
    print("\n".join(out[:24]))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
