"""S-48: build docs/DOTA_DEATHS_REVIEW.md from the 1 s stat rows, aligned per death.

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
        # dedupe: several entity updates can share a ts; keep the last row per ts (hp 0 only once per death)
        ded = {}
        for st in stats:
            ded[round(st["ts"], 1)] = st
        stats = [ded[k] for k in sorted(ded)]
        zeros = [stats[i]["ts"] for i in range(1, len(stats)) if (stats[i]["f"].get("m_iHealth") or 0) == 0 and (stats[i-1]["f"].get("m_iHealth") or 0) > 0]
        def hp_at(ts):
            return min(stats, key=lambda s: abs(s["ts"] - ts))["f"].get("m_iHealth") or 0
        cd = [d for d in cl if d.get("type") == "DOTA_COMBATLOG_DEATH" and "morphling" in d.get("target", "") and "hero" in d.get("target", "")]
        used = set()
        for zts in zeros:
            # S-48: the death moment IS the hp>0 -> 0 transition in the 1 s stat rows; the combat-log
            # death nearest to it (within 60 s, clocks differ) gives killer, damage and casts
            cands = [(abs(d["ts"] - zts), i, d) for i, d in enumerate(cd) if i not in used and abs(d["ts"] - zts) <= 60]
            d = min(cands, key=lambda x: x[0])[2] if cands else None
            if d is not None:
                used.add(min(cands, key=lambda x: x[0])[1])
            t0 = d["ts"] if d else zts
            def stat_at(rel):
                return min(stats, key=lambda s: abs(s["ts"] - (zts + rel)))["f"]
            f0 = stat_at(0); fm2 = stat_at(-2)
            ok = (f0.get("m_iHealth") == 0) and ((fm2.get("m_iHealth") or 0) > 0)
            check_ok += 1 if ok else 0
            hd = [x["ts"] for x in cl if x.get("type") == "DOTA_COMBATLOG_DAMAGE" and False]
            hd = [x["ts"] for x in cl if x.get("type") == "DOTA_COMBATLOG_DAMAGE" and "morphling" in x.get("target", "") and "hero" in x.get("attacker", "") and t0 - 60 <= x.get("ts", 0) <= t0]
            first = min(hd) if hd else t0
            ffd = stat_at(first - zts)
            wf = [x["ts"] for x in cl if x.get("type") == "DOTA_COMBATLOG_ABILITY" and "morphling" in x.get("attacker", "") and (x.get("inflictor") or "") == "morphling_waveform" and x["ts"] <= t0]
            heroes = sorted({name(x.get("attacker", "")) for x in cl if x.get("type") == "DOTA_COMBATLOG_DAMAGE" and "morphling" in x.get("target", "") and "hero" in x.get("attacker", "") and t0 - 60 <= x.get("ts", 0) <= t0})
            dmg60 = sum(int(x.get("value", 0)) for x in cl if x.get("type") == "DOTA_COMBATLOG_DAMAGE" and "morphling" in x.get("target", "") and t0 - 60 <= x.get("ts", 0) <= t0)
            deaths_out.append({"mid": mid, "clock": round(zts / 60, 2), "t0": round(zts), "killer": name(d.get("attacker", "")) if d else "no combat-log row", "off": round((d["ts"] - zts) if d else 0, 1),
                               "str": ffd.get("m_flStrength"), "maxhp": ffd.get("m_iMaxHealth"), "mana": ffd.get("m_flMana"),
                               "wf": round(t0 - wf[-1]) if wf else None, "heroes": heroes, "ok": ok, "dmg60": dmg60,
                               "hp0": f0.get("m_iHealth"), "hpm2": fm2.get("m_iHealth")})
        copies += sum(1 for d in cd if all(abs(d["ts"] - z) > 60 for z in zeros))
    N = len(deaths_out)
    out = ["# DOTA_DEATHS_REVIEW — his last 10 Morphling games, death by death (S-38/S-43/S-44/S-45/S-46/S-48)", "",
           f"Generated {time.strftime('%Y-%m-%d %H:%M')} from the 1 s mirxdump parses (first 15 min after the horn of each game). Each death is the hp>0 -> 0 moment in the 1 s stat rows (the combat-log death row nearest it within 60 s, clocks differ, gives killer, damage and casts; the difference is printed as combat-log lag).",
           "", f"ALIGN CHECK: {check_ok} of {N} deaths have hp 0 at +0 s and hp above 0 at -2 s. Copies/illusions dropped: {copies}.", "",
           "## Table", "",
           "| match | death ts (stat clock, s) | combat-log lag (s) | killer | str at first hero dmg | max hp | mana | s since last Waveform | heroes damaging him | dmg 60 s | align ok |",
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
    (ROOT / "docs/DOTA_DEATHS_REVIEW.md").write_text("\n".join(out) + "\n")
    print(f"ALIGN CHECK: {check_ok} of {N}; copies dropped {copies}; lowstr {n_lowstr}; lowmana {n_lowmana}; wfcd {n_wfcd}")

if __name__ == "__main__":
    main()
