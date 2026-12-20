// mirxdump: dump what the Dota laning study needs from a .dem replay as JSON lines.
package main

import (
	"encoding/json"
	"fmt"
	"os"
	"strings"

	"github.com/dotabuff/manta"
	"github.com/dotabuff/manta/dota"
)

func out(kind string, fields map[string]interface{}) {
	fields["k"] = kind
	b, _ := json.Marshal(fields)
	fmt.Println(string(b))
}

func main() {
	if len(os.Args) < 2 {
		fmt.Fprintln(os.Stderr, "usage: mirxdump replay.dem [max_seconds]")
		os.Exit(2)
	}
	maxT := float32(900)
	if len(os.Args) > 2 {
		fmt.Sscanf(os.Args[2], "%f", &maxT)
	}
	f, err := os.Open(os.Args[1])
	if err != nil {
		panic(err)
	}
	defer f.Close()
	p, err := manta.NewStreamParser(f)
	if err != nil {
		panic(err)
	}
	nameOf := func(v uint32) string {
		if v == 0 {
			return ""
		}
		if s, ok := p.LookupStringByIndex("CombatLogNames", int32(v)); ok {
			return s
		}
		return ""
	}
	perType := map[string]int{}
	entSeen := map[string]int{}
	emit := func(m *dota.CMsgDOTACombatLogEntry) error {
		ts := m.GetTimestamp()
		if ts > maxT {
			return nil
		}
		tn := m.GetType().String()
		perType[tn]++
		if perType[tn] > 4000 {
			return nil
		}
		fields := map[string]interface{}{"tick": p.Tick, "ts": ts, "type": tn}
		if v := nameOf(m.GetAttackerName()); v != "" {
			fields["attacker"] = v
		}
		if v := nameOf(m.GetTargetName()); v != "" {
			fields["target"] = v
		}
		if v := nameOf(m.GetInflictorName()); v != "" {
			fields["inflictor"] = v
		}
		if v := m.GetValue(); v != 0 {
			fields["value"] = v
		}
		if v := m.GetHealth(); v != 0 {
			fields["health"] = v
		}
		if m.GetIsAttackerHero() {
			fields["attacker_hero"] = true
		}
		if m.GetIsTargetHero() {
			fields["target_hero"] = true
		}
		if m.GetIsAbilityToggleOn() {
			fields["toggle"] = "on"
		}
		if m.GetIsAbilityToggleOff() {
			fields["toggle"] = "off"
		}
		if m.GetGoldReason() != 0 {
			fields["gold_reason"] = m.GetGoldReason()
		}
		if x, y := m.GetLocationX(), m.GetLocationY(); x != 0 || y != 0 {
			fields["x"], fields["y"] = x, y
		}
		out("combatlog", fields)
		return nil
	}
	p.Callbacks.OnCMsgDOTACombatLogEntry(emit)
	p.Callbacks.OnCDOTAUserMsg_CombatLogBulkData(func(m *dota.CDOTAUserMsg_CombatLogBulkData) error {
		for _, e := range m.GetCombatEntries() {
			_ = emit(e)
		}
		return nil
	})
	toggles := map[int32]bool{}
	p.OnEntity(func(e *manta.Entity, op manta.EntityOp) error {
		cn := e.GetClassName()
		// S-34: every ~10 s of game time, Morphling's stats (health, agility, strength, damage, level, position)
		if strings.HasPrefix(cn, "CDOTA_Unit_Hero_") && strings.Contains(cn, "Morphling") && p.Tick%1024 == 0 && p.Tick <= uint32(maxT*30)+200 {
			if mm := e.Map(); mm != nil {
				pick := map[string]interface{}{}
				for k, v := range mm {
					if k == "m_iHealth" || k == "m_iMaxHealth" || k == "m_flAgility" || k == "m_flStrength" ||
						k == "m_iDamageMin" || k == "m_iDamageMax" || k == "m_iCurrentLevel" || k == "m_flMana" ||
						k == "CBodyComponent.m_cellX" || k == "CBodyComponent.m_cellY" || k == "m_flAgilityTotal" || k == "m_flStrengthTotal" {
						pick[k] = v
					}
				}
				out("morph_stat", map[string]interface{}{"tick": p.Tick, "ts": float32(p.Tick) / 30.0, "f": pick})
			}
		}
		// S-34: Attribute Shift toggle changes on ability entities
		if strings.Contains(cn, "Ability") && strings.Contains(cn, "Morphling") {
			if mm := e.Map(); mm != nil {
				if t, ok2 := mm["m_bToggleState"].(bool); ok2 {
					idx := e.GetIndex()
					if old, seen := toggles[idx]; !seen || old != t {
						toggles[idx] = t
						lvl, _ := mm["m_iLevel"].(int32)
						out("toggle", map[string]interface{}{"tick": p.Tick, "ts": float32(p.Tick) / 30.0, "class": cn,
							"on": t, "level": lvl, "name_idx": mm["m_pEntity.m_nameStringTableIndex"]})
					}
				}
			}
		}
		if strings.HasPrefix(cn, "CDOTA_Unit_Hero_") && entSeen[cn] < 2 {
			entSeen[cn]++
			mm := e.Map()
			pick := map[string]interface{}{}
			for k, v := range mm {
				if strings.Contains(k, "LastHit") || strings.Contains(k, "Denies") || strings.Contains(k, "Kills") || strings.Contains(k, "Deaths") || strings.Contains(k, "CurrentLevel") || strings.HasSuffix(k, "m_iHealth") || strings.HasSuffix(k, "m_iMaxHealth") || strings.HasSuffix(k, "m_flMana") || strings.HasSuffix(k, "m_cellX") || strings.HasSuffix(k, "m_cellY") {
					pick[k] = v
				}
			}
			out("hero_entity", map[string]interface{}{"tick": p.Tick, "class": cn, "fields": pick})
		}
		return nil
	})
	if err := p.Start(); err != nil {
		fmt.Fprintln(os.Stderr, "parse error:", err)
	}
}
