// mirxdump: dump what the Dota lane study needs from a .dem replay as JSON lines.
package main

import (
	"encoding/json"
	"fmt"
	"os"

	"github.com/dotabuff/manta"
)

func out(kind string, fields map[string]interface{}) {
	fields["k"] = kind
	b, _ := json.Marshal(fields)
	fmt.Println(string(b))
}

func main() {
	if len(os.Args) < 2 {
		fmt.Fprintln(os.Stderr, "usage: mirxdump replay.dem")
		os.Exit(2)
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
	counts := map[string]int{}
	p.OnGameEvent("dota_combatlog", func(ge *manta.GameEvent) error {
		t, _ := ge.GetString("type")
		counts[t]++
		if counts[t] <= 50 || t == "DOTA_COMBATLOG_DEATH" || t == "DOTA_COMBATLOG_GOLD" {
			fields := map[string]interface{}{"tick": p.Tick, "type": t}
			for _, k := range []string{"sourcename", "targetname", "attackerhero", "targethero", "attackerillusion", "targetillusion", "value", "gold_reason", "xp_reason", "damage", "health", "attackerplayer", "targetplayer", "is_target_hero", "is_source_hero"} {
				if s, err := ge.GetString(k); err == nil && s != "" {
					fields[k] = s
					continue
				}
				if v, err := ge.GetInt32(k); err == nil {
					fields[k] = v
					continue
				}
				if v, err := ge.GetFloat32(k); err == nil {
					fields[k] = v
				}
			}
			out("combatlog", fields)
		}
		return nil
	})
	p.OnEntity(func(e *manta.Entity, op manta.EntityOp) error {
		cn := e.GetClassName()
		if cn == "CDOTA_PlayerResource" || cn == "CDOTA_PlayerData" || cn == "CDOTA_Unit_Hero_Morphling" {
			if counts[cn] < 3 {
				counts[cn]++
				out("entity", map[string]interface{}{"tick": p.Tick, "class": cn, "map": e.Map()})
			}
		}
		return nil
	})
	if err := p.Start(); err != nil {
		fmt.Fprintln(os.Stderr, "parse error:", err)
	}
}
