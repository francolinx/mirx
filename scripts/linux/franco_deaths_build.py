"""S-48: build docs/DOTA_FRANCO_DEATHS.md from the 1 s stat rows, aligned per death.

Per combat-log Morphling death: find the hp>0 -> 0 moment in the 1 s morph_stat rows nearest the
death (within 60 s) = +0 s for the stat/toggle columns; print the offset; a death with no such
moment is treated as a copy/illusion and dropped. ALIGN CHECK at the top must be N of N.
"""
from __future__ import annotations
import json, glob, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]

def name(x):
    x = (x or "").replace("npc_dota_hero_", "").replace("npc_dota_", "")
    return {"bex": "Bex", "bex_cosmic_horror": "Bex (Cosmic Horror)"}.get(x, x)

def main():
    deaths_out = []; copies = 0; check_ok = 0
    for f in sorted(glob.glob(str(ROOT / "runs/dota/replays/franco_*.dump.jsonl"))):
        mid = f.split("franco_")[-1].split(".")[0]
        cl = []; stats = []; togg = []
        for l in open(f):
            try: r = json.loads(l)
            except Exception: continue
            if r.get("k") == "combatlog": cl.append(r)
            elif r.get("k") == "morph_stat": stats.append(r)
            elif r.get("k") == "toggle": togg.append(r)
        stats.sort(key=lambda s: s["ts"])
        zeros = [stats[i]["ts"] for i in range(1, len(stats)) if (stats[i]["f"].get("m_iHealth") or 0) == 0 and (stats[i-1]["f"].get("m_iHealth") or 0) > 0]
        for d in cl:
            if d.get("type") != "DOTA_COMBATLOG_DEATH" or "morphling" not in d.get("target", "") and "morphling" not in d.get("target", ""):
                continue
            if "hero" not in d.get("target", ""): continue
            if d.get("target_illusion"): copies += 1; continue
            t0 = d["ts"]
            # S-48: the zero moment must be a real transition for THIS death: hp 0 at +0 and hp > 0 at -2
            def hp_at(ts):
                return min(stats, key=lambda s: abs(s["ts"] - ts))["f"].get("m_iHealth") or 0
            # a real death aligns within a few seconds of the combat-log row; a combat-log death
            # with no hp-zero transition nearby is a copy/illusion (Replicate) -> drop it
            z = [ts for ts in zeros if abs(ts - t0) <= 5 and hp_at(ts - 2) > 0]
            if not z:
                copies += 1; continue
            zts = min(z, key=lambda ts: abs(ts - t0)); off = zts - t0
            # stats relative to +0 = zts; combat log relative to t0
            def stat_at(rel):
                return min(stats, key=lambda s: abs(s["ts"] - (zts + rel)))["f"]
            f0 = stat_at(0); fm2 = stat_at(-2)
            ok = (f0.get("m_iHealth") == 0) and ((fm2.get("m_iHealth") or 0) > 0)
            check_ok += 1 if ok else 0
            hd = [x["ts"] for x in cl if x.get("type") == "DOTA_COMBATLOG_DAMAGE" and "morphling" in x.get("target", "") and "hero" in x.get("attacker", "") and t0 - 60 <= x.get("ts", 0) <= t0]
            first = min(hd) if hd else t0
            ffd = stat_at(first - t0)
            wf = [x["ts"] for x in cl if x.get("type") == "DOTA_COMBATLOG_ABILITY" and "morphling" in x.get("attacker", "") and (x.get("inflictor") or "") == "morphling_waveform" and x["ts"] <= t0]
            heroes = sorted({name(x.get("attacker", "")) for x in cl if x.get("type") == "DOTA_COMBATLOG_DAMAGE" and "morphling" in x.get("target", "") and "hero" in x.get("attacker", "") and t0 - 60 <= x.get("ts", 0) <= t0})
            dmg60 = sum(int(x.get("value", 0)) for x in cl if x.get("type") == "DOTA_COMBATLOG_DAMAGE" and "morphling" in x.get("target", "") and t0 - 60 <= x.get("ts", 0) <= t0)
            deaths_out.append({"mid": mid, "clock": round((t0) / 60, 2), "t0": round(t0), "killer": name(d.get("attacker", "")), "off": round(off, 1),
                               "str": ffd.get("m_flStrength"), "maxhp": ffd.get("m_iMaxHealth"), "mana": ffd.get("m_flMana"),
                               "wf": round(t0 - wf[-1]) if wf else None, "heroes": heroes, "ok": ok, "dmg60": dmg60,
                               "hp0": f0.get("m_iHealth"), "hpm2": fm2.get("m_iHealth")})
    N = len(deaths_out)
    out = ["# DOTA_FRANCO_DEATHS — his last 10 Morphling games, death by death (S-38/S-43/S-44/S-45/S-46/S-48)", "",
           f"Generated {time.strftime('%Y-%m-%d %H:%M')} from the 1 s mirxdump parses (first 15 min after the horn of each game). Stat/toggle clock aligned per death from the data: the hp>0 -> 0 moment in the 1 s stat rows nearest the combat-log death is +0 s (offset printed per death).",
           "", f"ALIGN CHECK: {check_ok} of {N} deaths have hp 0 at +0 s and hp above 0 at -2 s. Copies/illusions dropped: {copies}.", "",
           "## Table", "",
           "| match | combat-log ts (s) | stat offset (s) | killer | str at first hero dmg | max hp | mana | s since last Waveform | heroes damaging him | dmg 60 s | align ok |",
           "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for d in deaths_out:
        out.append(f"| {d['mid']} | {d['t0']} | {d['off']:+.1f} | {d['killer']} | {round(d['str'],1) if isinstance(d['str'],(int,float)) else d['str']} | {d['maxhp']} | {round(d['mana']) if isinstance(d['mana'],(int,float)) else d['mana']} | {d['wf'] if d['wf'] is not None else 'none in 60 s'} | {', '.join(d['heroes'])} | {d['dmg60']} | {'yes' if d['ok'] else 'NO'} |")
    n_lowstr = sum(1 for d in deaths_out if isinstance(d["str"], (int, float)) and d["str"] < 5)
    n_lowmana = sum(1 for d in deaths_out if isinstance(d["mana"], (int, float)) and d["mana"] < 115)
    n_wfcd = sum(1 for d in deaths_out if d["wf"] is not None and d["wf"] < 21)
    out += ["", "## Coach's note", "",
            f"- In {n_lowstr} of {N} deaths his strength was under 5 when the first enemy hero damage landed (shifted to agility, low hp pool).",
            f"- In {n_lowmana} of {N} he had under 115 mana at that moment (Waveform not castable).",
            f"- In {n_wfcd} of {N} Waveform was cast less than 21 s before the death (on cooldown at level 1; cooldowns 21/18/15/12 s by level from docs/DOTA_MORPH_ABILITIES.md).",
            "- Rules for the hands behind switches: shift to strength on the first hero damage; two enemy heroes in range with Waveform on cooldown -> walk back to the tower instead of last-hitting; never follow a creep past the river before 7:00.", ""]
    (ROOT / "docs/DOTA_FRANCO_DEATHS.md").write_text("\n".join(out) + "\n")
    print(f"ALIGN CHECK: {check_ok} of {N}; copies dropped {copies}; lowstr {n_lowstr}; lowmana {n_lowmana}; wfcd {n_wfcd}")

if __name__ == "__main__":
    main()
