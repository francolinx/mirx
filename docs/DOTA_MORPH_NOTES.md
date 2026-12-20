# DOTA_MORPH_NOTES (S-31/S-34 public Morphling games)

Updated 2026-12-20 03:34 from mirxdump parses (runs/dota/replays/<match>.dump.jsonl, minutes 0-15).
Routes that worked: hero/ability entity snapshots (morph_stat every 1024 ticks: health, agility, strength, damage, level; toggle lines from m_bToggleState on Morphling_Morph_Agi/_Str) and the combat log via OnCDOTAUserMsg_CombatLogBulkData.

## Game 9156407107
- combat log types: DAMAGE 4000, MODIFIER_ADD 1871, MODIFIER_REMOVE 1850, HEAL 1172, XP 927, DEATH 669
- Morphling stats by time (ts: level, agility, strength, damage, health/max):
  102s: L1 agi 33 str 16 dmg 45-54 hp 520/520
  171s: L1 agi 33 str 16 dmg 48-57 hp 580/580
  239s: L1 agi 41 str 8 dmg 56-65 hp 315/420
  307s: L2 agi 45.2 str 10.8 dmg 60-69 hp 335/460
  375s: L2 agi 28.2 str 27.8 dmg 45-54 hp 139/820
  444s: L3 agi 45.4 str 17.599998 dmg 61-70 hp 289/620
  512s: L4 agi 64.6 str 5.3999987 dmg 80-89 hp 309/380
  580s: L4 agi 59.6 str 10.399998 dmg 81-90 hp 325/480
- Attribute Shift toggle events: 207 (77 on); first on: 195s Morph_Agi, 360s Morph_Str, 362s Morph_Str, 364s Morph_Str, 372s Morph_Str, 374s Morph_Str

## Game 9156407655
- combat log types: DAMAGE 4000, MODIFIER_ADD 1796, MODIFIER_REMOVE 1767, HEAL 1535, MODIFIER_STACK_EVENT 1193, XP 953
- Morphling stats by time (ts: level, agility, strength, damage, health/max):
  137s: L1 agi 45 str 4 dmg 60-69 hp 340/340
  205s: L1 agi 48 str 1 dmg 64-73 hp 300/300
  273s: L1 agi 39 str 10 dmg 55-64 hp 313/480
  341s: L2 agi 45.2 str 10.8 dmg 61-70 hp 319/480
  410s: L3 agi 25.400002 str 37.6 dmg 40-49 hp 362/1020
  478s: L4 agi 45.600002 str 24.399998 dmg 61-70 hp 395/760
  546s: L4 agi 53.600006 str 16.399998 dmg 76-85 hp 345/620
  614s: L5 agi 66.8 str 10.199997 dmg 89-98 hp 302/500
- Attribute Shift toggle events: 864 (406 on); first on: 128s Morph_Agi, 179s Morph_Agi, 229s Morph_Agi, 238s Morph_Agi, 251s Morph_Str, 261s Morph_Str

## Game 9156408245
- combat log types: DAMAGE 4000, MODIFIER_ADD 1877, MODIFIER_REMOVE 1817, HEAL 1220, XP 793, ABILITY 715
- Morphling stats by time (ts: level, agility, strength, damage, health/max):
  137s: L1 agi 33 str 16 dmg 45-54 hp 520/520
  205s: L1 agi 48 str 1 dmg 65-74 hp 320/320
  273s: L2 agi 48.2 str 7.8 dmg 60-69 hp 160/340
  341s: L2 agi 40.2 str 15.799999 dmg 58-67 hp 267/600
  410s: L3 agi 58.4 str 4.5999994 dmg 81-90 hp 332/380
  478s: L3 agi 55.4 str 7.5999994 dmg 78-87 hp 382/440
  546s: L4 agi 51.600006 str 18.400002 dmg 69-78 hp 229/560
  614s: L5 agi 52.800007 str 24.2 dmg 75-84 hp 509/780
- Attribute Shift toggle events: 494 (227 on); first on: 146s Morph_Agi, 246s Morph_Str, 248s Morph_Str, 252s Morph_Str, 265s Morph_Agi, 268s Morph_Str

## Game 9156422544
- combat log types: DAMAGE 4000, MODIFIER_ADD 2030, MODIFIER_REMOVE 1995, HEAL 1212, XP 886, DEATH 644
- no Morphling entity lines in this parse (class/hero to check)

## Game 9156422820
- combat log types: DAMAGE 4000, MODIFIER_ADD 2868, MODIFIER_REMOVE 2840, HEAL 1583, ABILITY 1249, XP 803
- no Morphling entity lines in this parse (class/hero to check)

## What they all do (next: per-minute last hits/denies from combat log, shift durations, habits -> playbook)
