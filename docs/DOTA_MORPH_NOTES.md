# DOTA_MORPH_NOTES (S-31/S-34 public Morphling games)

First cut 2026-12-20 03:29 from mirxdump parses (runs/dota/replays/<match>.dump.jsonl, minutes 0-15).
Route that worked: hero/ability entity snapshots (morph_stat every 1024 ticks: health, agility, strength, damage, level, position; toggle lines from m_bToggleState on Morphling_Morph_Agi/_Str) and the combat log via OnCDOTAUserMsg_CombatLogBulkData (12-15k entries per game, creep deaths available for last hits/denies).

## Game 9156407107
- combatlog entries 12723, creep death events 537, morph_stat samples 23, Attribute Shift toggle events 207
- first stat: agility 33 strength 16 damage 45-54 health 520/520 level 1
- Attribute Shift toggles: 207 events, 77 on; first on at 195s

## Game 9156407655
- combatlog entries 13964, creep death events 509, morph_stat samples 23, Attribute Shift toggle events 864
- first stat: agility 45 strength 4 damage 60-69 health 340/340 level 1
- Attribute Shift toggles: 864 events, 406 on; first on at 128s

## Game 9156408245
- combatlog entries 12702, creep death events 498, morph_stat samples 23, Attribute Shift toggle events 494
- first stat: agility 33 strength 16 damage 45-54 health 520/520 level 1
- Attribute Shift toggles: 494 events, 227 on; first on at 146s

## Game 9156422544
- combatlog entries 12856, creep death events 494, morph_stat samples 0, Attribute Shift toggle events 0

## Game 9156422820
- combatlog entries 15498, creep death events 505, morph_stat samples 0, Attribute Shift toggle events 0

## What they all do (to be filled from per-minute analysis next cycle)
